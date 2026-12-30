# REA-22 · Video evidence and its limits

**Finding [B]** [M003 and M008](mcp-evidence.json) describe post and hook inspection, timing, sources and contrary examples. The [published guidance](https://tryvolume.app/mcp/skill.md) supports an analyst's need to inspect openings. [A] The [OpenCreative brief](../../../third_party/opencreative/skills/opencreative/SKILL.md) distinguishes opening motion, speech and overlays. [F] The hosted decoder, sample cadence, training data, languages, accuracy, recognition models and decision thresholds remain unknown.

**Decision [E]** The [local reference](../../../media.py) gives a reviewer a timeline and source frames. It uses only local inputs. It is a standalone CLI. Its synthetic results cannot establish parity with an external service. Keep product claims, prices, purchase intent and semantic interpretation under human review.

## What runs [E · independent implementation]

| Stage | Contract and behavior | Failure mode or next test |
|---|---|---|
| Ingest and metadata | Resolve a local path. FFprobe reads the first video stream, codec, geometry, nominal rate and container duration. Accept positive durations up to 600 s. | Use trusted, authorized local files. Container duration can differ from the video track. Isolate decoders and cap pixel count before accepting arbitrary uploads. |
| Decode and sample | FFmpeg streams up to 2,400 grayscale 96 × 54 frames at four samples per second. Retain the previous frame and a compact timeline. | Sample times have quarter-second granularity. Test variable frame rates and rotations separately. |
| Opening | Export up to three seconds as a silent H.264 clip. Include words intersecting [0, 3). | Short utterances straddling 3 s retain their full text. No first-frame claim follows from a midpoint thumbnail. |
| Cut, transition, storyboard | Mean absolute difference of 32 or more on an 8-bit scale starts a hard-cut candidate. Save one PNG at each shot midpoint on request. | Flashes create false cuts, slow fades and equal-luminance edits can disappear. Scene grouping beyond these boundaries remains open. |
| Speech and timestamps | Accept a JSON array of start, end and text, or decode mono 16 kHz float samples into a local faster-whisper model. Assign each word once by its midpoint in a half-open shot interval. | Word times remain estimates. A word can begin over the previous image. Use the original timed transcript to review that case. |
| Visual text | Normalize dark backgrounds, then Tesseract block and single-line modes. With Pillow, retry empty reads on a cropped sparse line in raw-line mode. Keep uncorrected output. | A nonempty guess may be wrong. Record script, language order and mode. Require human approval of numbers and brand names. |
| Appearance | Case-insensitive text mentions and fixed-location RGB patch matches are separate signals. The patch test uses mean absolute error ≤12 per channel. | A patch only supports appearance of that patch. A moving product, altered crop or new scale needs labeled object tracking. |
| Narrative and creative class | Report single take or edited sequence, with positional opening, body and close. The extractive summary uses the first five shots, up to 90 characters each, preferring OCR over speech. | These are structural labels. Meaning, creative strategy, causal claims and abstractive summaries need a separate evidence-linked model and rubric. |
| Similarity | Compare eight horizontal brightness bands from shot starts by one minus their absolute distance divided by 2,040. | Candidate retrieval only. Different words on similar backgrounds can score almost identically. Never delete or merge automatically. |

## Functional results [E · local fixture only]

The [raw report](fixture-qa.json) records a generated six-second 960 × 540 H.264 clip at 20 fps, a synthetic English voice and three alternating high-contrast caption cards. Two complete analyses returned identical dictionaries, including timestamps and text. Ten structural checks passed. Language correctness was scored separately.

| Test | Observation | Interpretation |
|---|---|---|
| Cut recovery | 24 samples. Starts 0, 2, 4 s. Two of two true cuts, no extra cuts. | Both cuts coincided with sample times. No general detection rate follows. |
| Extracted evidence | Three midpoint PNGs, a 3.000 s video-only opening and seven overlapping opening words. A separate Arabic timestamp fixture included a token ending at 3 s and excluded the one starting then. | Interval and single-assignment checks passed. No manual word-time accuracy reference was available. |
| English speech | All ten words recognized after case and punctuation normalization, zero word edits. “Check” spans 3.82–4.04 s, placing its midpoint in the middle card. | The spoken sentence and final card cross the cut. Only one clean synthesized voice was exercised. Arabic ASR remains untested. |
| English OCR | Both lines matched exactly. | One font and large, high-contrast text only. |
| Arabic video OCR | [Initial run](media-evaluation.json) returned an empty line. Cropping and raw-line recognition yielded “أضف الماع” for “أضف الماء”. One substitution in eight scored characters, 12.5% character error, exact match failed. | The retry was developed on this fixture. It is a regression case, with no held-out claim. |
| Additional Arabic stills | [Eight separate generated captions](arabic-caption-qa.json). Five exact strings. Two edits in 80 normalized characters, 2.5% error. “١٢” became Latin “VY”. | Do not quote an OCR-derived price without checking the frame. Added punctuation and a missed shadda also broke exact matches. |
| Patch and text | Opening caption patch matched only shot one. Mean errors 0.452, 218.336, 38.466. “cup” was detected only in shot one. | The template came from the first card itself. This checks plumbing, with no real product footage or general object-recognition score. |
| Similarity | White cards with different text scored 0.993. White versus dark scored 0.025. | Clear false-positive risk for a naive duplicate rule. |

Character error divides Levenshtein distance by the count of case-folded Unicode word characters, ignoring whitespace, punctuation, combining marks and direction controls. Word error uses the corresponding word tokens. Exact string equality retains punctuation and marks. Keep the separate scores, since normalization can hide meaningful errors.

## Runtime [E]

With OCR, two-thread CPU int8 speech, marker comparison, opening and board export enabled, the two Windows runs took **9.08 s and 6.18 s**, or **0.110 and 0.162 videos/s**. The model was constructed per call. The Python process used 41.3% and 46.3% of one core on average and reached cumulative peak resident memory of 222.2 and 239.8 MiB. These measurements exclude child CPU and memory, while elapsed time includes child work. This is a two-run observation on a shared machine. Do not project fleet capacity from it.

[Eight one-second Windows GPU samples](gpu-sample.json) on Intel UHD Graphics saw peak individual host counters between 3.02% and 3.35%. The parent had no matching GPU engine counters. Process utilization is unavailable. The host values include unrelated activity. Hardware acceleration was disabled by design and no GPU-versus-CPU comparison is supported. [REA-32](REA-32-Native.md) reports the independent CPU-only arithmetic and structural comparison.

## Reproduce locally

Use a fresh scratch directory outside the deliverables. The report records model, language file and font hashes, library versions and observed transcript. The recorded run used Python 3.12.13, FFmpeg and FFprobe 8.1.1, Tesseract 5.4 with ara and eng, Arial, Pillow, python-bidi, arabic-reshaper, NumPy and a local converted multilingual Whisper tiny directory for faster-whisper. Dependencies and weights are optional and unbundled. No recognition service is called.

Generate the voice in Windows PowerShell using the default Microsoft David Desktop voice at default rate, or supply an authorized equivalent for the same sentence. Different voices can change measured edits.

```powershell
New-Item -ItemType Directory -Path scratch
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice.SetOutputToWaveFile((Join-Path (Get-Location) 'scratch/voice.wav'))
    $voice.Speak('Start with a clean cup. Add water. Check the lid.')
} finally { $voice.Dispose() }
```

From the Flowstack root, point tessdata and whisper-tiny at the prepared local folders. The generated fixture directory must be new. Omit both voice and model switches to run the visual checks alone.

```text
python native/fixture.py scratch/fixture scratch/qa.json --tessdata scratch/tessdata --voice scratch/voice.wav --model scratch/whisper-tiny
python native/captions.py tesseract scratch/tessdata C:/Windows/Fonts/arial.ttf scratch/arabic.json
python media.py scratch/fixture/cuts.mp4 --opening scratch/first.mp4 --storyboard scratch/board
```

The optional [GPU sampler](../../../native/gpu-sample.ps1) accepts a running Python process ID and a JSON destination. Start concurrently from another PowerShell session. Hardware metrics vary. The [fixture script](../../../native/fixture.py) and [caption checks](../../../native/captions.py) create all test images locally.

**Remaining validation [E]** Use separately licensed real video across dialects, mixed Arabic and English, fast edits, changing backgrounds and prices. Split by creator before tuning. Have independent reviewers annotate speech, word intervals, visible products, transitions and summary claims. Report cut precision and recall at ±0.25 s, word and character error by language, raw numeric exact match, time overlap, patch false positives and source-supported claim rate. Check process-tree memory and sustained latency on each intended platform before scaling.
