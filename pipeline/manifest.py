"""Strict manifest and source-input validation for operator checkpoints."""

from dataclasses import dataclass
from itertools import pairwise
import re
from urllib.parse import urlsplit

from .timing import finite_number, merge_words, snap_window, timeline_budgets

ID = re.compile(r"[a-z][a-z0-9-]{0,39}\Z")
STATES = {"draft", "approved", "needs_retry", "rendered"}
KINDS = {"on_camera", "narration"}
RUNNABLE = {"approved", "needs_retry"}
POLICY_FIELDS = {"characters_per_second", "max_duration_ratio", "snap_tolerance"}
SCENE_FIELDS = {"duration", "cuts", "timing", "speaker_faces", "glossary"}
SEGMENT_FIELDS = {
    "id", "scene", "speaker", "kind", "state", "lip_sync", "source_text",
    "localized_text", "source_start", "source_end", "start", "end", "source_clipped",
}


@dataclass(frozen=True)
class Issue:
    severity: str
    path: str
    message: str


def _shape(value, required, optional=()):
    return isinstance(value, dict) and required <= value.keys() <= required.union(optional)


def _identifier(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _choice(value, choices):
    return isinstance(value, str) and value in choices


def _interval(start, end, left, right):
    return (
        finite_number(start) and finite_number(end) and left <= start < end <= right
        and round((end - start) * 1000, 6) >= 1
        and abs(start - round(start, 3)) <= 1e-9 and abs(end - round(end, 3)) <= 1e-9
    )


def public_media_url(value):
    if not isinstance(value, str) or len(value) > 2048 or re.search(r"[\s\\%]", value):
        return False
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        return (
            parsed.scheme == "https" and parsed.netloc == host
            and re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]*", host) is not None
            and not host.endswith((".local", ".internal", ".localhost", ".test", ".invalid"))
            and bool(parsed.path.strip("/")) and not parsed.query and not parsed.fragment
        )
    except ValueError:
        return False


def _base_issues(value, root_fields):
    if not _shape(value, root_fields):
        return [Issue("error", "manifest", "Expected exactly these fields: " + ", ".join(sorted(root_fields)))]
    issues = []
    duration = value["duration"]
    if not finite_number(duration) or not 0.001 <= duration <= 86400 or duration != round(duration, 3):
        issues.append(Issue("error", "duration", "Use seconds with millisecond precision, from 0.001 to 86400."))
    cuts = value["cuts"]
    if (
        not isinstance(cuts, list)
        or any(not finite_number(cut) or cut != round(cut, 3) for cut in cuts)
        or any(a >= b for a, b in pairwise(cuts))
        or (cuts and (cuts[0] <= 0 or not finite_number(duration) or cuts[-1] >= duration))
    ):
        issues.append(Issue("error", "cuts", "List unique, increasing cut times strictly inside the duration."))
    policy = value["timing"]
    if not _shape(policy, POLICY_FIELDS):
        issues.append(Issue("error", "timing", "Specify characters_per_second, max_duration_ratio and snap_tolerance."))
    else:
        for key, low, high in (("characters_per_second", 1, 80), ("max_duration_ratio", 0.1, 3), ("snap_tolerance", 0, 1)):
            if not finite_number(policy[key]) or not low <= policy[key] <= high:
                issues.append(Issue("error", f"timing.{key}", f"Use a number between {low} and {high}."))
    mapping = value["speaker_faces"]
    if not isinstance(mapping, dict) or any(not _identifier(key) or not _identifier(face) for key, face in mapping.items()):
        issues.append(Issue("error", "speaker_faces", "Map speaker IDs to face IDs using lowercase letters, digits and hyphens."))
    glossary = value["glossary"]
    if not isinstance(glossary, list):
        issues.append(Issue("error", "glossary", "Use a list of source and target term pairs."))
    else:
        seen = set()
        for i, entry in enumerate(glossary):
            if not _shape(entry, {"source", "target"}) or any(
                not _text(term) or term != term.strip() or "\n" in term or "\r" in term
                for term in entry.values()
            ):
                issues.append(Issue("error", f"glossary[{i}]", "Provide two nonempty, single-line terms: source and target."))
            elif entry["source"] in seen:
                issues.append(Issue("error", f"glossary[{i}]", "Source term is already registered."))
            else:
                seen.add(entry["source"])
    return issues


def _has_term(text, term):
    return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text) is not None


def plan_manifest(transcript, scenes):
    config_issues = _base_issues(scenes, SCENE_FIELDS)
    if config_issues:
        first = config_issues[0]
        raise ValueError(f"{first.path}: {first.message}")
    if not _shape(transcript, {"words"}) or not isinstance(transcript["words"], list) or not transcript["words"]:
        raise ValueError("transcript.words: provide a nonempty list of timed words or turns")
    for index, word in enumerate(transcript["words"]):
        label = f"transcript.words[{index}]"
        if not _shape(word, {"start", "end", "speaker", "kind", "text"}):
            raise ValueError(f"{label}: require start, end, speaker, kind and text")
        if not _interval(word["start"], word["end"], 0, scenes["duration"]):
            raise ValueError(f"{label}: use increasing times inside the video, at millisecond precision")
        if not _identifier(word["speaker"]) or not _choice(word["kind"], KINDS) or not _text(word["text"]):
            raise ValueError(f"{label}: use a valid speaker ID, kind and nonempty text")
    boundaries = [0, *scenes["cuts"], scenes["duration"]]
    segments = []
    for index, block in enumerate(merge_words(transcript["words"], scenes["cuts"], scenes["duration"]), 1):
        speaker, kind, scene = block["key"]
        left, right = boundaries[scene:scene + 2]
        start, end = snap_window(block["start"], block["end"], left, right, scenes["timing"]["snap_tolerance"])
        segments.append({
            "id": f"seg-{index:03}", "scene": scene, "speaker": speaker, "kind": kind,
            "state": "draft", "lip_sync": kind == "on_camera",
            "source_text": block["text"], "localized_text": "",
            "source_start": block["start"], "source_end": block["end"],
            "start": start, "end": end, "source_clipped": block["clipped"],
        })
    return {"schema_version": 1, **scenes, "segments": segments}


def validate_manifest(manifest):
    issues = _base_issues(manifest, SCENE_FIELDS | {"schema_version", "segments"})
    if issues:
        return issues
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        issues.append(Issue("error", "schema_version", "Expected schema version 1."))
    if not isinstance(manifest["segments"], list) or not manifest["segments"]:
        return [*issues, Issue("error", "segments", "Provide at least one segment.")]
    boundaries = [0, *manifest["cuts"], manifest["duration"]]
    seen = set()
    timed = []
    for i, segment in enumerate(manifest["segments"]):
        path = f"segments[{i}]"

        def emit(message, severity="error"):
            issues.append(Issue(severity, path, message))

        if not _shape(segment, SEGMENT_FIELDS, {"media"}):
            emit("Check segment fields against the manifest schema. Only media is optional.")
            continue
        sid, scene = segment["id"], segment["scene"]
        if not _identifier(sid) or sid in seen:
            emit("Use a valid, unique segment ID.")
            continue
        seen.add(sid)
        path += f" ({sid})"
        if type(scene) is not int or not 0 <= scene < len(boundaries) - 1:
            emit("scene must index a window defined by cuts, starting at zero.")
            continue
        left, right = boundaries[scene:scene + 2]
        valid_times = (
            _interval(segment["start"], segment["end"], left, right)
            and _interval(segment["source_start"], segment["source_end"], left, right)
        )
        if not valid_times:
            emit("Keep source and output intervals of at least one millisecond inside their scene.")
        state = segment["state"]
        if not _choice(state, STATES):
            emit("state must be draft, approved, needs_retry or rendered.")
            continue
        severity = "warning" if state == "draft" else "error"
        if not _identifier(segment["speaker"]) or not _choice(segment["kind"], KINDS):
            emit("Use a valid speaker ID and kind (on_camera or narration).")
            continue
        if type(segment["lip_sync"]) is not bool or type(segment["source_clipped"]) is not bool:
            emit("lip_sync and source_clipped must be booleans.")
        elif segment["kind"] == "narration" and segment["lip_sync"]:
            emit("Disable lip sync for narration.")
        elif segment["lip_sync"] and segment["speaker"] not in manifest["speaker_faces"]:
            emit("Assign a face to this speaker before enabling lip sync.", severity)
        if segment["source_clipped"] is True:
            emit("Source timing met a hard cut. Verify the clipped word and scene assignment.", "warning")
        if not _text(segment["source_text"]) or not isinstance(segment["localized_text"], str):
            emit("Use nonempty source_text and a string for localized_text.")
            continue
        if not _text(segment["localized_text"]):
            emit("Add localized_text before approving this segment.", severity)
        else:
            for entry in manifest["glossary"]:
                if _has_term(segment["source_text"], entry["source"]) and not _has_term(segment["localized_text"], entry["target"]):
                    emit(f"Restore the protected target term {entry['target']!r} in localized_text.", severity)
        if "media" in segment:
            media = segment["media"]
            if not _shape(media, {"audio_url", "video_url", "voice"}, {"face"}):
                emit("media requires audio_url, video_url and voice. face is optional.")
            elif (
                not all(public_media_url(media[key]) for key in ("audio_url", "video_url"))
                or not _text(media["voice"]) or len(media["voice"]) > 80
                or ("face" in media and not _identifier(media["face"]))
            ):
                emit("Use public HTTPS media URLs without credentials or query strings, and a valid voice or face label.")
        if valid_times:
            timed.append(segment)
    budgets = timeline_budgets(timed, boundaries, manifest["timing"])
    for segment in timed:
        budget = budgets[segment["id"]]
        severity = "warning" if segment["state"] == "draft" else "error"
        if budget["window_seconds"] < round(segment["end"] - segment["start"], 3):
            issues.append(Issue(severity, segment["id"], "Output overlaps the next turn by this speaker. Trim the window."))
        if budget["overrun"]:
            issues.append(Issue(
                severity, segment["id"],
                f"Timing overrun: estimated {budget['estimated_seconds']}s "
                f"exceeds {budget['budget_seconds']}s. Aim for {budget['max_characters']} characters or revise the window.",
            ))
    return issues
