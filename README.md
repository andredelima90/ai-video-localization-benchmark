# Blind evaluation of AI dubbing
https://andredelima90.github.io/ai-video-localization-benchmark/

**André de Lima · Applied AI engineering**

I designed a blind review framework to separate four questions. Does the translation preserve meaning? Does the delivery sound natural? Does the voice fit the speaker? Does the mouth follow the right line?

This portfolio demonstration uses **synthetic data only**. Its 40 fictional pairs illustrate five scene types across eight simulated language groups in a fourteen-language design. No human ratings, recordings or vendor rankings are included.

## Review instrument

![Illustrative waveforms and anonymous score sheets](screens/review.png)

Open [index.html](index.html) locally and choose **Review instrument → Two speakers**. Enter sample scores for A and B, select a favorite and reveal the methods. Shuffle to try another order. Playback is disabled because the waveforms are schematic. The page keeps your choices in memory and never adds them to the example dataset.

## Scoring and interpretation

![Synthetic scores by scene and criterion](screens/results.png)

The report separates explicit preferences from paired scores. Filter by scene, inspect each criterion and expand the language groups. [Scoring protocol](findings.md) explains the denominators and synthetic fixtures.

## Proposed architecture

![Functional diagram of a modular localization workflow](screens/pipeline.png)

I mapped multimodal failures to checks at individual stages of a [proposed localization workflow](workflow.md). Selecting a node shows what to inspect and how data passes between stages.

## Experiments to run

![A proposed test plan for localization, voice matching and agent orchestration](screens/discussion.png)

A language-specific adaptation skill, speaker-to-face mapping and agent-managed retries address different failure modes. Each proposal includes a controlled comparison and an evaluation measure. No performance or cost improvement is claimed.

## Local demo and tests

The static demo runs in a browser without dependencies or a server.

Run `node --test study.test.js` from this directory.
