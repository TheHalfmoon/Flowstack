# Opening review and speech qualification

## Review the first seconds

Use an authorized local video and a new output path. FFmpeg must include the libvpx VP9 encoder. Keep the HTML private. It contains the actual opening frames and every supplied word that overlaps those frames, including the full text of a cue crossing the end. It omits audio, later cues, OCR, paths, observation IDs and the rest of the video.

```sh
python -B media.py clip.mp4 --observation ID --transcript words.json --player start.html --player-language ar
```

Open the HTML offline in a WebM-capable browser. The video starts paused. Select Play with Tab, then use Enter or Space to play and pause. Uncheck Repeat to stop at the end. Select a shot or a timed cue to pause at its start. Choose `en` for English. Omit `--transcript` to review frames only. The [sidecar instructions](flowstack/v2/media/README.md) describe manual corrections, local speech models and a separate silent MP4 export.

The review encodes the first video stream at 25 fps, up to three seconds, with dimensions bounded by 960 pixels. Partial frames round down. A video shorter than one review frame has no usable preview. FFprobe verifies a single silent video stream and its duration. The page contains the bounded video itself, so seeking never opens the original. This resampled view cannot establish frame-accurate source timing. The shot detector samples four times per second.

For a reviewed revision, pass `transcript.resolve(bundle, revision)` to `opening_player.opening_timeline`. It returns the opening duration, 1-based shot intervals and overlapping words with end times clipped to that duration. It does not change the source or the saved revision.

## Evaluate speech

Automatic recognition remains unqualified. The [original measurements](flowstack/v2/media/measurements.json) cover six Arabic and six English read utterances. Their aggregate word error rates were 49.24% and 16.13%. The six paired splices yielded 70.31%. There are zero independently evaluated Saudi or natural code-switching clips in that evidence. Neither splices nor rendered captions establish speech quality for those populations.

The optional public fetch streams the [pinned Google FLEURS test release](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd) by Conneau et al. under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Use a new cache outside the checkout on an approved machine. Keep recordings and transcripts out of Git. The runner checks the original selection order, waveform SHA-256 and reference word and character counts on fetch and reuse. Those counts alone cannot authenticate reference text. For exact labels use a fresh fetch from the pinned release. Model weights are never fetched by this runner.

```sh
python -B tests/test_media_eval.py scratch/fleurs --fetch
python -B tests/test_media_eval.py scratch/fleurs --model local-model --out scratch/public.json
```

### Independent evaluation

Use only rights-cleared private material on the operator's machine. Follow the [manifest format](flowstack/v2/media/README.md). Keep speakers separate from tuning sets. For qualification, add `natural` set to true and `timed_reference` to each manifest row. Supply one independently timed entry per normalized word, with start, end and text. Their tokens must reproduce the complete reference in order. Their outer boundaries must equal the annotated speech start and end. Mixed clips must contain both scripts. A human reviewer must still establish dialect, natural switching, consent and independence.

Before running recognition, freeze the manifest, model and a JSON policy. Record the policy digest separately before inspecting predictions. Set the following fields using predeclared product criteria.

|Field|Meaning|
|---|---|
|`manifest_sha256`, `model_sha256`|Lowercase SHA-256 of the exact manifest and local model.bin respectively|
|`thresholds`|Object with separate rules for `arabic`, `english`, `saudi_dialect` and `mixed_natural`|
|`min_clips`, `min_words`|Positive integer support floors in each rule|
|`max_wer`, `max_cer`|Nonnegative error ratios, using total edit distance divided by total reference units|
|`min_timing_coverage`|Required fraction of reference tokens aligned exactly, greater than zero and at most one|
|`max_word_start_mae_s`, `max_word_end_mae_s`|Nonnegative mean absolute error limits in seconds over exact token matches|

```sh
python -B tests/test_media_eval.py scratch --model local-model --manifest approved/labels.json --policy approved/policy.json --out scratch/assessment.json
```

The evaluator case-folds, normalizes to NFC and counts Unicode word tokens. It matches exact tokens on one minimum-edit path, preferring diagonal steps on ties. Tokens from one ASR interval share its timestamps. Unmatched tokens reduce coverage and have no imputed timestamp. Use short labeled clips. Word alignment rejects more than four million reference-by-recognition token pairs.

Choose a new output path for private results. Read every cohort decision in the output. Process completion means the calculation finished. Missing support or incomplete labels produce INCONCLUSIVE. Insufficient coverage, rejected ASR intervals or excess errors fail a supported cohort. Meeting the declared thresholds still requires a label audit. Without a policy, scores remain diagnostic. File-edge gaps for FLEURS include silence and cannot substitute for independent word timing.

## Reproduce the checks

```sh
python -B -m unittest discover -s tests -p "test_media*.py" -v
python -B tests/test_media_player.py --browser
```

The second check needs Playwright Chromium, FFmpeg and ffprobe. It generates two- and six-second synthetic clips, opens each exported page offline, checks the two- and three-second playback limits, pauses using the keyboard, verifies repeat across the boundary and seeks by cue. These are player checks only. They supply no speech accuracy evidence.
