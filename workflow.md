# Simplified modular localization workflow

[Overview](README.md) · [Scoring protocol](findings.md)

This December 2026 proposal keeps the source edit and its timing as the reference. Operators can inspect and approve individual outputs, including the translated script, speaker map, voice tracks and final mix. The interactive diagram shows the stages and their dependencies.

| Stage | Output | Check |
| --- | --- | --- |
| Source video | Reference picture and timeline | Confirm permitted use and duration. |
| Separate audio | Speech and background | Listen for residual dialogue. |
| Transcribe | Timed words and turns | Check short replies and interruptions. |
| Speaker map | Speaker identities and visible faces | Identify off-screen speech and occlusions. |
| Assign voices | Authorized voice per speaker | Check continuity across turns. |
| Adapt script | Localized lines | Check terminology, meaning and timing. |
| Synthesize | Speech per line | Preserve simultaneous speakers. |
| Level audio | Dialogue track | Compare perceived loudness across turns. |
| Lip sync | Aligned visible speech | Check face assignment and skip narration. |
| Final edit | Picture, dialogue and background | Review timing, mix and intelligibility. |

## Public model candidates on fal

These catalog entries illustrate how to implement interchangeable stages. They are candidates for a future test. The demo runs locally with synthetic ratings.

| Stage | Public candidate | What to verify |
| --- | --- | --- |
| Separate audio | [SAM Audio](https://fal.ai/models/fal-ai/sam-audio/separate) | Music and ambience are usable, and source speech does not leak into the new mix. |
| Transcribe | [Whisper](https://fal.ai/models/fal-ai/whisper) | Timestamps and words are accurate enough to define each speech window. Check the speaker map separately. |
| Synthesize | [MiniMax Speech 2.8 HD](https://fal.ai/models/fal-ai/minimax/speech-2.8-hd) | The chosen voice is authorized, pronounces key terms correctly and fits the time available. |
| Lip sync | [LatentSync](https://fal.ai/models/fal-ai/latentsync) | Check the visible speaker and mouth timing, especially across interruptions and cuts. |

Keep the approved script, speaker map, timeline and mix settings available to the operator. The candidate services can produce intermediate outputs while the operator controls what gets approved and rerun.

## Acceptance criteria

- **Message and delivery.** A reviewer fluent in the target language checks meaning, terminology, the call to action and natural emphasis.
- **Timing.** Compare source and output runtime, set a tolerance before the test, and verify dialogue windows and cut points individually.
- **Mouth and voice.** Check that the right face moves and the voice remains consistent across turns. Omit lip sync when no speaker is visible.
- **Perceived quality.** Show authorized outputs in randomized order and ask reviewers to flag noticeable dubbing artifacts. Log latency, retries and cost per accepted output alongside the quality scores.

## Isolating a failure

If the wrong mouth moves, inspect the speaker map before changing alignment. If a line runs late, compare its translated duration with the speech window before adjusting the voice. To test a single stage, keep its inputs and all other settings fixed.

## Proposed automation

An agent could validate intermediate outputs, record configuration and retry failed turns. Route ambiguous speaker matches and uncertain wording to a reviewer. Compare human effort, retries and cost per accepted minute against a manual baseline at a fixed quality threshold.
