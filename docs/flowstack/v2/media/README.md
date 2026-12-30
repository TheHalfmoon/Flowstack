# FS04 · Evidence and timed-text editing

**Local cuts and editing passed. Automatic speech remains optional and unqualified.** The Windows run used the pinned [Google FLEURS](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd) test release by Conneau et al., licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source audio and labels stay in the local evaluation cache. The first six labeled WAVs in each language archive were selected in archive order before inference, without screening error rates. Each was decoded to 16 kHz mono and combined with a blank video track for the local pipeline. The additional splice test concatenated paired utterances in alternating language order. Its speech is real but the transitions are artificial. These short reading samples do not measure customer video quality.

[Measurements and input hashes](measurements.json) · [Runner](../../../../tests/test_media_eval.py) · [Offline tests](../../../../tests/test_media.py)

|Cohort|Clips|Reference words|WER|CER|Mean start / end gap|Analysis time|
|---|---:|---:|---:|---:|---:|---:|
|Arabic, ar_eg|6|132|49.24%|17.30%|0.18 / 0.89 s|10.83 s|
|English, en_us|6|124|16.13%|5.92%|0.00 / 0.89 s|6.49 s|
|Paired stress test|6|256|70.31%|48.50%|4.60 / 3.30 s|17.18 s|
|Saudi dialect|0|—|—|—|—|Inconclusive|
|Natural Arabic and English code-switching|0|—|—|—|—|Inconclusive|

The FLEURS labels were created independently of this run. Their transcript column supplies reference words, not human word boundaries. We sum edit distances and divide by total reference units after NFC, case-folding and Unicode word tokenization. Character scoring concatenates those tokens. Gaps are absolute differences from audio-file edges and include silence. For four of six splices the second script appeared, with 0.385 s mean absolute difference from the inserted boundary. The other two had no detectable switch. One English model token was rejected at validation. Invalid ASR intervals are retained in rejected_asr for inspection. Manual intervals fail before output if invalid.

A second test used the six-second synthetic bilingual V1 card video, three distinct frames, and Tesseract 5.4 with English and Arabic models. All ten reference words matched across three cards. Shot starts were 0, 2 and 4 seconds, with zero timing error at these controlled transitions and a 3.0-second silent opening export. This exact fixture does not establish OCR or shot accuracy on natural videos.

Windows 11 x64, 12 logical processors, Python 3.12.13, faster-whisper 1.2.1 tiny CPU int8 with two threads and beam 2. Lifetime peak RSS of the runner was 366,956,544 bytes (350 MiB), excluding child processes. Times include model loading per clip and local decoding. The [Saudi SADA source](https://www.kaggle.com/datasets/sdaiancai/sada2022) has a noncommercial limitation. A mirror describing itself as CC BY references that same restriction in its text. An Arabic and English compilation includes recordings from videos without clear individual rights. Neither corpus was used. To qualify, obtain permitted natural Saudi and mixed clips with independently timed annotations. Set product-specific acceptance thresholds before evaluation. Preserve manual editing until then.

## Operator workflow

Run these commands from the V2 source directory. The media command requires FFmpeg and ffprobe. OCR and ASR use explicitly supplied local tools or models. Provide a trusted video and a real observation identifier from the selected workspace. The analysis binds the supplied identifier to a SHA-256 digest of the video. The sidecar lives outside the main workspace. Back up and retire both separately. Never give an agent arbitrary filesystem access through a clip argument.

```
python -B media.py authorized.mp4 --observation OBSERVATION_ID --transcript original.json --opening intro.mp4 --storyboard frames --save clip.sqlite
python -B transcript.py clip.sqlite show --revision 1 --shot 2
python -B transcript.py clip.sqlite edit 1 corrected.json
python -B transcript.py clip.sqlite export clip-bundle.json
python -B transcript.py restored.sqlite restore clip-bundle.json
python -B transcript.py restored.sqlite show --revision 2 --shot 2
```

Supply a complete array of timed text, for example `[{"start":0,"end":1.2,"text":"شاهد"}]`. Times are seconds in start order. Every interval must lie inside the clip with a positive duration. The midpoint determines its shot. Midpoints on a boundary go to the later shot. Words overlapping the first three seconds appear in the opening. Shot and revision numbers start at 1. Each correction appends a revision under a SQLite write transaction and rejects a stale expected revision. Existing exports and restore destinations are never overwritten. For automatic recognition replace the transcript argument with `--asr LOCAL_MODEL` and optionally `--speech-language ar` or `en`. Add `--ocr TESSERACT --tessdata LANGUAGE_DIRECTORY --lang eng+ara` for OCR. Without any model or transcript the clip can be transcribed manually in the first edit. Exported bundles contain text, OCR and metadata. The raw video and storyboard PNGs remain separate.

## Attach a reviewed analysis for agents

Set FLOWSTACK_MEDIA to the directory of reviewed exports before starting the server. Use a filename formed from the lowercase SHA-256 of the observation ID’s UTF-8 bytes plus `.json`. This filename uses the observation ID, independently of the clip hash in the bundle. Keep attachments under 10 MiB. The analyze_video MCP call accepts the exact video observation id, a 1-based revision and a 1-based shot. A mismatched observation is rejected. Use a separate attachment directory per workspace and retire these files when removing the underlying data.

## Verification

```
python -B -m unittest discover -s tests -p "test_media*.py" -v
python -B tests/test_media_eval.py scratch/fleurs --fetch
python -X utf8 -B tests/test_media_eval.py scratch/fleurs --libs scratch/media_lib --model scratch/whisper-tiny --fixture scratch/fixture01/cuts.mp4 --ocr "C:/Program Files/Tesseract-OCR/tesseract.exe" --tessdata ../../work --out scratch/recheck-media.json
```

Nine unit and integration tests passed, including competing edits, rollback on stale revision, CLI export and restore, full-clip evidence, cut boundaries, independent evaluator input validation and a real stdio MCP subprocess resolving two revisions and rejecting a mismatched observation. Fetching the optional fixed corpus requires a network connection once. The third command runs against the cached data without an external service. The local model and system tools are optional external dependencies and are not redistributed.

For a private labeled set replace the fixture, OCR and tessdata options with `--manifest approved/labels.json`. The manifest is a nonempty array with one entry per distinct local clip, including file (path under the manifest folder), sha256 (lowercase file digest), cohort (arabic, saudi_dialect, mixed_natural or english), reference (independent transcript), start and end (first and last speech times), authorized and independent (both must be true). Private timing errors use these annotations. The operator must verify rights and independent labeling. The runner checks attestations and digests, and does not publish or record private text in the result.
