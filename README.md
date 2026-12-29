# Video ad localization with operator control

[Open the interactive demo](https://andredelima90.github.io/ai-video-localization-benchmark/)

- **Python pipeline** — Plan, approve and rerun individual localization segments. Test with `python -m unittest discover -s pipeline`.
- **Evaluation CLI** — Validate blind-review submissions and report paired scores and rater agreement. Test with `node --test cli/evaluate.test.mjs`.
- **Interactive demo** — Score anonymous A/B examples and reveal the methods. Test the scoring logic with `node --test web/study.test.js`.

**André de Lima · Applied AI engineering**

## The problem

A localized ad has to land the same message within roughly the same running time. The translated line should sound natural, the right face should move in sync, and the cut, music and call to action should still work. In a blind review, viewers should be able to follow the ad without obvious dubbing artifacts drawing their attention.

End-to-end dubbing can speed up a first pass. The production trade-off shows up when a specific line runs long, the wrong mouth moves or a brand term needs to stay intact. Operators may have limited ways to correct one stage, and rerendering the entire ad can add time and cost.

## The December 2026 proposal

I proposed a modular workflow that gives operators a checkpoint at each stage. They can approve the localized script, map speakers to faces, choose authorized voices, preserve the source timing and redo only the segment that fails review. [The proposed workflow and public model candidates on fal](workflow.md) show where these controls belong.

I designed a blind review framework to check translation, delivery, voice fit and lip sync, with explicit preferences recorded separately. The workflow aims for better perceived quality and more predictable revisions. Those outcomes require testing with authorized footage.

This portfolio demonstration uses **synthetic data only**. Its 40 fictional pairs illustrate five scene types across eight simulated language groups in a fourteen-language design. No human ratings, recordings or vendor rankings are included.

## Review instrument

![Illustrative waveforms and anonymous score sheets](screens/review.jpg)

Open the [live review instrument](https://andredelima90.github.io/ai-video-localization-benchmark/#review) and choose **Two speakers**. The same controls are available in [index.html](index.html) locally. Enter sample scores for A and B, select a favorite and reveal the methods. Shuffle to try another order. Playback is disabled because the waveforms are schematic. The page keeps your choices in memory and never adds them to the example dataset.

## Scoring and interpretation

![Synthetic scores by scene and criterion](screens/results.jpg)

The report separates explicit preferences from paired scores. Filter by scene, inspect each criterion and expand the language groups. [Scoring protocol](findings.md) explains the denominators and synthetic fixtures.

## Executable Python localization pipeline

Plan the synthetic ad, review the draft manifest, and run the approved segments with Python 3.11 or later and the standard library.

```sh
python -m pipeline.run plan --transcript pipeline/fixtures/sample_transcript.json --scenes pipeline/fixtures/sample_scenes.json --out manifest.json
python -m pipeline.run validate --manifest manifest.json
python -m pipeline.run execute --manifest manifest.json --out localization-output --dry-run
```

Between `plan` and `validate`, edit `manifest.json`. For a first run, set `seg-001` to `approved` and give it the sample localized line `Meet LumaFold.` Leave the other segments in `draft`. Check the face map, timing budget and protected glossary term before approving each line. Narration skips lip sync. The runner writes an execution trace, retimed subtitles and a manifest snapshot. To exercise a partial rerun, change a single segment in that snapshot to `needs_retry` and use a new output directory.

Dry-run simulates the stages locally. The explicit `--live` mode requires `FAL_KEY` in the environment and authorized per-segment audio and video URLs plus a voice ID in the manifest's `media` object. For lip sync, provide a clip isolated to the mapped face and set `media.face` to that face ID. For other shots, supply a silent video plate. Use the reviewed source manifest for live execution and review the rendered clip before evaluating it. No live calls are needed to run the demo.

Run `python -m unittest discover -s pipeline` to test the pipeline.

## Executable evaluation CLI

Run from the repository root with Node.js 24 LTS.

```sh
node cli/evaluate.mjs cli/sample-reviews.jsonl
```

This prints JSON followed by a Markdown summary. Use `--format json` or `--format markdown` for a single format, or append `--out evaluation-output` to write `report.json` and `summary.md` into a new directory.

The synthetic sample contains **8 submissions on 5 pairs**. Modular receives **4 wins, 2 ties and 2 losses**. Two of four comparable rater pairs agree on the exact preference.

Each JSONL row includes a synthetic reviewer and pair ID, scene, language group, A/B workflow order, scores for both slots and an explicit preference. The validator reports source line numbers for malformed JSON, missing or extra fields, invalid scores or categories, duplicate reviewer/pair submissions and inconsistent metadata across reviewers. Narration must omit lip sync.

The report averages applicable criteria within each submission and groups paired scores by scene and language. Preferences are independent of the numeric scores. Agreement is the share of rater pairs that selected the same preference on the same item. A variance flag marks a criterion whose modular-minus-end-to-end scores span at least two points across raters. These are descriptive diagnostics for synthetic fixtures.

## Proposed architecture

![Functional diagram of a modular localization workflow](screens/pipeline.jpg)

Selecting a node shows its inputs, output and quality check. For example, when the wrong mouth moves, the operator can check the speaker map before replacing the voice or rerendering the ad.

## Experiments to run

![A proposed test plan for localization, voice matching and agent orchestration](screens/discussion.jpg)

A language-specific adaptation skill, speaker-to-face mapping and agent-managed retries address different failure modes. Each proposal includes a controlled comparison and an evaluation measure. No performance or cost improvement is claimed.

## Local demo and tests

The static demo runs in a browser without dependencies or a server.

The site starts at `index.html`. Browser code and scoring tests live in `web/`, the evaluation CLI and its sample submissions in `cli/`, and the segment workflow and its fixtures in `pipeline/`. The screenshots used here live in `screens/`.

Run `node --test web/study.test.js cli/evaluate.test.mjs` from this directory to test the scoring instrument and CLI.
