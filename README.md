# Video ad localization with operator control
[Open the interactive demo](https://andredelima90.github.io/ai-video-localization-benchmark/)

**André de Lima · Applied AI engineering**

## The problem

A localized ad has to land the same message within roughly the same running time. The translated line should sound natural, the right face should move in sync, and the cut, music and call to action should still work. In a blind review, viewers should be able to follow the ad without obvious dubbing artifacts drawing their attention.

End-to-end dubbing can speed up a first pass. The production trade-off shows up when a specific line runs long, the wrong mouth moves or a brand term needs to stay intact. Operators may have limited ways to correct one stage, and rerendering the entire ad can add time and cost.

## The December 2026 proposal

I proposed a modular workflow that gives operators a checkpoint at each stage. They can approve the localized script, map speakers to faces, choose authorized voices, preserve the source timing and redo only the segment that fails review. [The proposed workflow and public model candidates on fal](workflow.md) show where these controls belong.

I designed a blind review framework to check translation, delivery, voice fit and lip sync, with explicit preferences recorded separately. The workflow aims for better perceived quality and more predictable revisions. Those outcomes require testing with authorized footage.

This portfolio demonstration uses **synthetic data only**. Its 40 fictional pairs illustrate five scene types across eight simulated language groups in a fourteen-language design. No human ratings, recordings or vendor rankings are included.

## Review instrument

![Illustrative waveforms and anonymous score sheets](screens/review.png)

[Open the interactive demo](https://andredelima90.github.io/ai-video-localization-benchmark/) and choose **Review instrument → Two speakers**. Enter sample scores for A and B, select a favorite and reveal the methods. Shuffle to try another order. Playback is disabled because the waveforms are schematic. The page keeps your choices in memory and never adds them to the example dataset.

## Scoring and interpretation

![Synthetic scores by scene and criterion](screens/results.png)

The report separates explicit preferences from paired scores. Filter by scene, inspect each criterion and expand the language groups. [Scoring protocol](findings.md) explains the denominators and synthetic fixtures.

## Proposed architecture

![Functional diagram of a modular localization workflow](screens/pipeline.png)

Selecting a node shows its inputs, output and quality check. For example, when the wrong mouth moves, the operator can check the speaker map before replacing the voice or rerendering the ad.

## Experiments to run

![A proposed test plan for localization, voice matching and agent orchestration](screens/discussion.png)

A language-specific adaptation skill, speaker-to-face mapping and agent-managed retries address different failure modes. Each proposal includes a controlled comparison and an evaluation measure. No performance or cost improvement is claimed.

## Local demo and tests

The static demo runs in a browser without dependencies or a server.

Run `node --test study.test.js` from this directory.
