"""Timing utilities. Public timestamps are seconds, rounded to milliseconds."""

from bisect import bisect_right
from math import ceil, floor, isfinite


def finite_number(value):
    return type(value) in (int, float) and abs(value) <= 1_000_000 and isfinite(value)


def merge_words(words, cuts, duration, max_gap=0.35):
    """Group adjacent timed words or turns by speaker, delivery mode and scene.

    A source word crossing a cut is assigned to the window with greatest overlap.
    The source text is preserved and clipping is recorded for operator review.
    """
    boundaries = [0, *cuts, duration]
    blocks = []
    for word in sorted(words, key=lambda item: item["start"]):
        start, end = word["start"], word["end"]
        first_scene = bisect_right(cuts, start)
        last_scene = bisect_right(cuts, end)
        scene = max(
            range(first_scene, last_scene + 1),
            key=lambda i: min(end, boundaries[i + 1]) - max(start, boundaries[i]),
        )
        left, right = boundaries[scene:scene + 2]
        clipped = start < left or end > right
        start, end = max(start, left), min(end, right)
        key = (word["speaker"], word["kind"], scene)
        if blocks and blocks[-1]["key"] == key and start - blocks[-1]["end"] <= max_gap:
            block = blocks[-1]
            block["text"] += " " + word["text"].strip()
            block["end"] = max(block["end"], end)
            block["clipped"] |= clipped
        else:
            blocks.append({
                "key": key, "start": start, "end": end,
                "text": word["text"].strip(), "clipped": clipped,
            })
    return blocks


def snap_window(start, end, left, right, tolerance):
    """Clamp to the assigned scene and snap near boundaries outward."""
    start = left if start - left <= tolerance else start
    end = right if right - end <= tolerance else end
    start, end = max(left, start), min(right, end)
    if start >= end:
        raise ValueError("segment has no duration inside its scene")
    return start, end


def duration_budget(segment, scene_end, policy, next_turn_start=None):
    """Compare a reading-time estimate against the window and source ratio."""
    start = segment["start"]
    limit = min(scene_end, next_turn_start) if next_turn_start is not None else scene_end
    scene_window = max(0, limit - start)
    edit_window = segment["end"] - start
    reference = segment["source_end"] - segment["source_start"]
    allowed = min(scene_window, edit_window, reference * policy["max_duration_ratio"])
    count = len(" ".join(segment["localized_text"].split()))
    estimated = count / policy["characters_per_second"]
    return {
        "characters": count,
        "max_characters": floor(round(allowed * policy["characters_per_second"], 6)),
        "window_seconds": round(scene_window, 3),
        "budget_seconds": round(allowed, 3),
        "estimated_seconds": round(estimated, 3),
        "duration_ratio": round(estimated / reference, 3),
        "overrun": estimated > allowed + 1e-9,
    }


def timeline_budgets(segments, boundaries, policy):
    """Reserve room for a later turn by the same speaker in the same scene."""
    by_track = {}
    for segment in segments:
        track = (segment["scene"], segment["speaker"])
        by_track.setdefault(track, []).append(segment)
    budgets = {}
    for track, turns in by_track.items():
        turns.sort(key=lambda item: item["start"])
        for index, segment in enumerate(turns):
            following = turns[index + 1]["start"] if index + 1 < len(turns) else None
            budgets[segment["id"]] = duration_budget(
                segment, boundaries[track[0] + 1], policy, following
            )
    return budgets


def _timecode(ms):
    seconds, millis = divmod(ms, 1000)
    minutes, second = divmod(seconds, 60)
    hour, minute = divmod(minutes, 60)
    return f"{hour:02}:{minute:02}:{second:02},{millis:03}"


def export_srt(segments):
    """Write non-overlapping cues, stacking simultaneous speakers in one cue.

    Callers supply validated windows. Blank-line and cue delimiters are removed
    from text so operator edits cannot introduce a second cue.
    """
    events = {}
    for index, segment in enumerate(segments):
        start = ceil(round(segment["start"] * 1000, 6))
        end = floor(round(segment["end"] * 1000, 6))
        text = " ".join(segment["localized_text"].split()).replace("-->", "→")
        if start >= end or not text:
            continue
        events.setdefault(start, []).append((index, text))
        events.setdefault(end, []).append((index, None))
    positions = sorted(events)
    active = {}
    cues = []
    for start, end in zip(positions, positions[1:]):
        for index, text in events[start]:
            if text is None:
                active.pop(index, None)
            else:
                active[index] = text
        if active:
            lines = "\n".join(active[index] for index in sorted(active))
            cues.append(f"{len(cues) + 1}\n{_timecode(start)} --> {_timecode(end)}\n{lines}\n")
    return "\n".join(cues)
