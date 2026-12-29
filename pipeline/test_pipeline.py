from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline.adapters import DryRunAdapter, FalAdapter, StageError
from pipeline.manifest import plan_manifest, validate_manifest
from pipeline.run import execute
from pipeline.timing import duration_budget, export_srt, merge_words, snap_window


FIXTURES = Path(__file__).with_name("fixtures")
TRANSLATIONS = ["Meet LumaFold.", "Fold it and clear the desk.", "Take the stand with you.", "See how it fits."]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def planned():
    return plan_manifest(load(FIXTURES / "sample_transcript.json"), load(FIXTURES / "sample_scenes.json"))


def approved():
    manifest = planned()
    for segment, text in zip(manifest["segments"], TRANSLATIONS):
        segment.update(localized_text=text, state="approved")
    return manifest


class TimingTests(unittest.TestCase):
    def test_blocks_keep_speakers_and_scenes_separate(self):
        words = [
            {"start": 0.2, "end": 0.4, "speaker": "a", "kind": "on_camera", "text": "First"},
            {"start": 0.45, "end": 0.6, "speaker": "a", "kind": "on_camera", "text": "line"},
            {"start": 0.62, "end": 0.8, "speaker": "b", "kind": "on_camera", "text": "Reply"},
            {"start": 0.9, "end": 1.2, "speaker": "b", "kind": "on_camera", "text": "After"},
        ]
        blocks = merge_words(words, [1.0], 2)
        self.assertEqual([block["text"] for block in blocks], ["First line", "Reply", "After"])
        self.assertTrue(blocks[-1]["clipped"])
        self.assertEqual(blocks[-1]["start"], 1.0)

    def test_snap_clamps_and_extends_only_to_assigned_scene(self):
        self.assertEqual(snap_window(3.14, 6.4, 3.0, 6.0, 0.2), (3.0, 6.0))
        self.assertEqual(snap_window(3.5, 5.5, 3.0, 6.0, 0.2), (3.5, 5.5))
        with self.assertRaisesRegex(ValueError, "no duration"):
            snap_window(6.5, 7.0, 3.0, 6.0, 0.2)

    def test_scene_and_duration_ratio_limit_budget(self):
        segment = {"start": 2.0, "end": 4.0, "source_start": 2.0, "source_end": 2.8, "localized_text": "One long sentence"}
        policy = {"characters_per_second": 10, "max_duration_ratio": 1.25}
        budget = duration_budget(segment, 4, policy)
        self.assertEqual(budget["budget_seconds"], 1.0)
        self.assertEqual(budget["max_characters"], 10)
        self.assertTrue(budget["overrun"])
        self.assertEqual(duration_budget(segment, 2.5, policy)["budget_seconds"], 0.5)

    def test_srt_splits_overlapping_captions_and_preserves_cut(self):
        result = export_srt([
            {"start": 0, "end": 1.5, "localized_text": "First"},
            {"start": 1, "end": 1.5, "localized_text": "Second"},
            {"start": 1.5, "end": 2, "localized_text": "After cut"},
        ])
        self.assertIn("00:00:01,000 --> 00:00:01,500\nFirst\nSecond", result)
        self.assertIn("00:00:01,500 --> 00:00:02,000\nAfter cut", result)


class ManifestTests(unittest.TestCase):
    def test_plan_builds_operator_checkpoints(self):
        manifest = planned()
        self.assertEqual(len(manifest["segments"]), 4)
        self.assertEqual({segment["state"] for segment in manifest["segments"]}, {"draft"})
        self.assertEqual(manifest["segments"][1]["end"], 4)
        self.assertEqual(manifest["segments"][2]["start"], 4)
        self.assertFalse(manifest["segments"][2]["lip_sync"])
        self.assertTrue(all(issue.severity == "warning" for issue in validate_manifest(manifest)))
        self.assertEqual(validate_manifest(approved()), [])

    def test_glossary_and_overrun_warn_in_draft_and_block_approval(self):
        manifest = approved()
        segment = manifest["segments"][0]
        segment["localized_text"] = "LumaFolded " + "word " * 30
        for state, severity in (("draft", "warning"), ("approved", "error")):
            segment["state"] = state
            issues = validate_manifest(manifest)
            self.assertTrue(any(issue.severity == severity and "protected target" in issue.message for issue in issues))
            self.assertTrue(any(issue.severity == severity and "Timing overrun" in issue.message for issue in issues))

    def test_rejects_narration_sync_missing_face_and_cross_cut(self):
        manifest = approved()
        manifest["segments"][2]["lip_sync"] = True
        manifest["segments"][1]["end"] = 4.1
        del manifest["speaker_faces"]["speaker-a"]
        messages = [issue.message for issue in validate_manifest(manifest) if issue.severity == "error"]
        self.assertTrue(any("Disable lip sync" in message for message in messages))
        self.assertTrue(any("Assign a face" in message for message in messages))
        self.assertTrue(any("inside their scene" in message for message in messages))

    def test_invalid_fields_report_segment(self):
        manifest = approved()
        manifest["segments"][0]["state"] = []
        manifest["segments"][1]["localized_text"] = None
        manifest["segments"].append(deepcopy(manifest["segments"][2]))
        messages = [issue.message for issue in validate_manifest(manifest)]
        self.assertTrue(any("state must" in message for message in messages))
        self.assertTrue(any("string for localized_text" in message for message in messages))
        self.assertTrue(any("unique segment ID" in message for message in messages))


class ExecutionTests(unittest.TestCase):
    def test_selective_rerender_and_narration(self):
        manifest = approved()
        for segment, state in zip(manifest["segments"], ["rendered", "draft", "approved", "needs_retry"]):
            segment["state"] = state
        with TemporaryDirectory() as folder:
            output = Path(folder)
            self.assertEqual(execute(manifest, output, DryRunAdapter()), 0)
            trace = load(output / "execution-trace.json")
            rows = trace["segments"]
            self.assertEqual([row["status"] for row in rows], ["skipped", "skipped", "completed", "completed"])
            self.assertEqual(rows[0]["stages"], [])
            self.assertIn({"name": "lip_sync", "status": "skipped", "reason": "not_applicable"}, rows[2]["stages"])
            subtitles = (output / "subtitles.srt").read_text(encoding="utf-8")
            self.assertIn("Meet LumaFold.", subtitles)
            self.assertNotIn("Fold it and clear the desk.", subtitles)
            self.assertEqual(manifest["segments"][3]["state"], "needs_retry")

    def test_stage_failure_is_retryable_and_later_segments_continue(self):
        class FailingAdapter(DryRunAdapter):
            def synthesize_voice(self, segment, budget):
                if segment["id"] == "seg-001":
                    raise StageError("Voice duration exceeded the available window.")
                return super().synthesize_voice(segment, budget)

        with TemporaryDirectory() as folder:
            output = Path(folder)
            self.assertEqual(execute(approved(), output, FailingAdapter()), 1)
            rows = load(output / "execution-trace.json")["segments"]
            self.assertEqual(rows[0]["after"], "needs_retry")
            self.assertEqual(rows[0]["stages"][-1]["status"], "failed")
            self.assertEqual(rows[1]["after"], "rendered")
            self.assertNotIn("Meet LumaFold.", (output / "subtitles.srt").read_text(encoding="utf-8"))

    def test_live_requires_key_without_attempting_a_network_request(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(StageError, "Set FAL_KEY"):
                FalAdapter()

    def test_cli_plan_validate_and_execute(self):
        def command(*args):
            return subprocess.run(
                [sys.executable, "-m", "pipeline.run", *map(str, args)],
                check=True, capture_output=True, text=True, encoding="utf-8",
                env={key: value for key, value in os.environ.items() if key != "FAL_KEY"},
            )

        with TemporaryDirectory() as folder:
            manifest_path = Path(folder) / "manifest.json"
            output = Path(folder) / "output"
            command("plan", "--transcript", FIXTURES / "sample_transcript.json",
                    "--scenes", FIXTURES / "sample_scenes.json", "--out", manifest_path)
            manifest = load(manifest_path)
            for segment, text in zip(manifest["segments"], TRANSLATIONS):
                segment.update(localized_text=text, state="approved")
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            command("validate", "--manifest", manifest_path)
            command("execute", "--manifest", manifest_path, "--out", output, "--dry-run")
            self.assertEqual(load(output / "execution-trace.json")["mode"], "dry-run")
            self.assertTrue(all(item["state"] == "rendered" for item in load(output / "manifest.json")["segments"]))
            self.assertIn("00:00:04,000 --> 00:00:08,000", (output / "subtitles.srt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
