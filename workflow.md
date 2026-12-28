# Simplified modular localization workflow

[Overview](README.md) · [Scoring protocol](findings.md)

This is a proposed architecture for diagnosing localization errors. The interactive diagram describes functions and data dependencies. It does not execute a production pipeline.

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

## Isolating a failure

If the wrong mouth moves, inspect the speaker map before changing alignment. If a line runs late, compare its translated duration with the speech window before adjusting the voice. To test a single stage, keep its inputs and all other settings fixed.

## Proposed automation

An agent could validate intermediate outputs, record configuration and retry failed turns. Route ambiguous speaker matches and uncertain wording to a reviewer. Compare human effort, retries and cost per accepted minute against a manual baseline at a fixed quality threshold.
