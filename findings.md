# Scoring protocol and synthetic example

[Overview](README.md) · [Proposed workflow](workflow.md)

## Unit of comparison

One pair contains two anonymous versions of the same scene in the same language. Score each independently on a 1–5 scale. A score of 1 indicates a major failure, 3 indicates a usable result with noticeable issues, and 5 indicates no noticeable issue for that criterion.

| Criterion | Question | Example failure |
| --- | --- | --- |
| Translation | Is the intended meaning natural in the target language? | A literal idiom changes the meaning. |
| Intonation | Does emphasis match the speaker’s intent? | A question sounds like a statement. |
| Voice fit | Does the voice match the character and remain consistent? | Identity changes between turns. |
| Lip sync | Does the correct mouth move at the right time? | A silent participant appears to speak. |

The reviewer can mark lip sync inapplicable. Narration excludes it automatically. The simulator requires a favorite before revealing the randomized method labels. No audio or video is included.

## Reproducing the example

[study.js](web/study.js) constructs five scenes crossed with eight fictional language codes. Six remaining design slots contain no data. Integer scores follow a deterministic rule using the scene, group, method and criterion indices. A separate rule assigns a mock favorite. No source records are imported. The fixtures exercise the interface and do not model human behavior.

Average applicable criteria within a version, then average versions of the same method over the selected pairs. A narration score therefore has the same weight as a dialogue score in the overall mean. Lip sync alone uses 32 pairs. The displayed difference subtracts the end-to-end mean from the modular mean before rounding.

For example, scores of 4, 3, 5 and 4 yield 4.00. If the paired version averages 3.50, the difference is +0.50. A reviewer can still prefer the second version. Preferences and numeric scores answer different questions.

## Limits

Synthetic differences cannot establish a better method, language or provider. A real study would need authorized examples, matched inputs, independent reviewers, a prespecified analysis and uncertainty estimates that account for repeated observations.
