"""Command-line entry point for planning, validating and rendering segments."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

from .adapters import DryRunAdapter, FalAdapter, StageError
from .manifest import RUNNABLE, plan_manifest, validate_manifest
from .timing import export_srt, timeline_budgets


def _unique_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate JSON field {name!r}")
        result[name] = value
    return result


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path.name}: invalid JSON on line {error.lineno}, column {error.colno}") from None


def _write(path, text):
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _write_json(path, value):
    _write(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def _check(manifest):
    issues = validate_manifest(manifest)
    for issue in issues:
        print(f"{issue.severity}: {issue.path}: {issue.message}", file=sys.stderr)
    return not any(issue.severity == "error" for issue in issues)


def _check_live(manifest):
    eligible = [segment for segment in manifest["segments"] if segment["state"] in RUNNABLE]
    if not eligible:
        raise ValueError("no segments are approved or marked for retry")
    for segment in eligible:
        media = segment.get("media")
        if not media:
            raise ValueError(f"{segment['id']}: add authorized segment media and a voice before live execution")
        if segment["lip_sync"] and media.get("face") != manifest["speaker_faces"][segment["speaker"]]:
            raise ValueError(f"{segment['id']}: confirm that the face-isolated video matches the speaker map")


def execute(manifest, output, adapter, *, live=False):
    """Run validated segments and write a restartable snapshot and execution trace."""
    snapshot = deepcopy(manifest)
    segments = snapshot["segments"]
    boundaries = [0, *snapshot["cuts"], snapshot["duration"]]
    budgets = timeline_budgets(segments, boundaries, snapshot["timing"])
    traces = []
    failures = 0
    for segment in segments:
        entry = {
            "id": segment["id"],
            "before": segment["state"],
            "after": segment["state"],
            "stages": [],
        }
        traces.append(entry)
        if segment["state"] not in RUNNABLE:
            entry["status"] = "skipped"
            continue

        def step(name, action, public_fields=()):
            stage = {"name": name, "status": "failed"}
            entry["stages"].append(stage)
            result = action()
            stage["status"] = "completed"
            stage.update({key: result[key] for key in public_fields if key in result})
            return result

        budget = budgets[segment["id"]]
        entry["timing"] = budget
        try:
            step("transcribe", lambda: adapter.transcribe(segment), ("source_characters",))
            stems = step("separate_audio", lambda: adapter.separate_audio(segment))
            voice = step("synthesize_voice", lambda: adapter.synthesize_voice(segment, budget), ("duration_seconds",))
            if segment["lip_sync"]:
                picture = step("lip_sync", lambda: adapter.lip_sync(segment, voice))
            else:
                picture = None
                entry["stages"].append({"name": "lip_sync", "status": "skipped", "reason": "not_applicable"})
            step("mix", lambda: adapter.mix(segment, stems, voice, picture, output), ("artifact", "duration_seconds"))
        except StageError as error:
            failures += 1
            segment["state"] = "needs_retry"
            entry.update(status="failed", message=str(error), after=segment["state"])
        else:
            segment["state"] = "rendered"
            entry.update(status="completed", after=segment["state"])
    _write_json(output / "execution-trace.json", {
        "schema_version": 1, "mode": "live" if live else "dry-run", "segments": traces,
    })
    _write_json(output / "manifest.json", snapshot)
    subtitles = [segment for segment in segments if segment["state"] == "rendered"]
    _write(output / "subtitles.srt", export_srt(subtitles))
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description="Plan and run a modular localization workflow.")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("--transcript", type=Path, required=True)
    plan.add_argument("--scenes", type=Path, required=True)
    plan.add_argument("--out", type=Path, required=True, help="new manifest file")
    validate = commands.add_parser("validate")
    validate.add_argument("--manifest", type=Path, required=True)
    run = commands.add_parser("execute")
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True, help="new output directory")
    mode = run.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="simulate locally (default)")
    mode.add_argument("--live", action="store_true", help="send authorized media to the public provider")
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            manifest = plan_manifest(_read(args.transcript), _read(args.scenes))
            if not _check(manifest):
                return 1
            _write_json(args.out, manifest)
            print(f"Planned {len(manifest['segments'])} draft segments. Add translations and approve selected turns.")
            return 0
        manifest = _read(args.manifest)
        if not _check(manifest):
            return 1
        if args.command == "validate":
            print(f"Validated {len(manifest['segments'])} segments.")
            return 0
        if args.live:
            _check_live(manifest)
        adapter = FalAdapter() if args.live else DryRunAdapter()
        args.out.mkdir()
        failures = execute(manifest, args.out, adapter, live=args.live)
        print(f"Reports saved. {failures} segment(s) need another attempt.")
        return 1 if failures else 0
    except (OSError, ValueError, StageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
