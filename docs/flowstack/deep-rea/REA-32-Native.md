# REA-32 · Where native code pays off

**Decision [E]** Keep the portable Python path and expose the three native frame-difference kernels only as an explicit option. C++ accelerated the arithmetic by about 152× on Windows. Its median elapsed time on the six-second clip was 0.9 ms **longer** than Python's. A production library split is premature.

## Experiment [E · independent implementation and local measurements]

The reference in [media.py](../../../media.py) computes the sum of absolute differences of two equal-length grayscale byte arrays. The [C11](../../../native/delta.c), [C++17](../../../native/delta.cpp) and [Rust 2021](../../../native/delta.rs) variants expose the same C calling convention. Python invokes each via ctypes. Whole-video runs include FFprobe, FFmpeg, Python orchestration, shot decisions and fingerprints. They exclude speech, OCR, patch comparison and thumbnail export. [REA-22](REA-22-Media.md) measures those options together.

| Implementation | Windows ms / 200 pairs | WSL2 ms / 200 pairs | Windows pairs/s | Windows ms / clip | Clips/s | Parent CPU %, batch / clip |
|---|---:|---:|---:|---:|---:|---:|
| Python | 99.366 | 85.012 | 2,013 | 168.712 | 5.93 | 93.2 / 11.1 |
| C | 0.847 | 0.762 | 236,211 | 166.587 | 6.00 | 98.5 / 1.8 |
| C++ | 0.652 | 0.662 | 306,607 | 169.588 | 5.90 | 100.9 / 3.7 |
| Rust | 1.311 | 1.716 | 152,497 | 177.832 | 5.62 | 96.1 / 4.9 |

[Windows observations](windows-kernel.json) and [Linux observations](linux-kernel.json) retain raw times. Nine batches per variant, each with 200 pre-generated pairs of 96 × 54 frames, five clip trials per variant, serial fixed order, medians shown. The six-second synthetic video only needs 23 comparisons. The spreads overlap. Windows C++ reached 1,429 ms in one trial and Rust reached 575 ms. System contention and startup cost can dominate. The small 2.1 ms median advantage for C is inconclusive. The Linux run tested the kernel alone in Ubuntu under WSL2 on the same Intel Core i5-13420H host. This provides another ABI and toolchain check, with no independent hardware replication.

Peak resident memory for the entire benchmark process reached 28.28 MiB on Windows and 19.65 MiB on Linux. Do not attribute this cumulative high-water mark to individual libraries. A separate tracemalloc call measures Python allocations only. Parent CPU equals process time divided by elapsed time, where one fully occupied core is 100%. Samples shorter than 500 ms get an additional sustained loop of at least 650 ms. Clock quantization explains small overshoots. Child CPU and RAM are excluded. No accelerated GPU path was requested.

**Correctness** All variants matched 114 seeded cases per platform including zero length, embedded zeros, maximum contrast, identical and irregular lengths. The binding rejected unequal lengths. Windows also compared the entire structural analysis dictionary with Python for each kernel. All returned shot starts at 0, 2 and 4 seconds. Equality verifies this contract only. There was no comparison with private hosted output [F].

**Full recognition differential [E]** A separate [Windows test](../../../native/recognition_parity.py) enabled the local speech model, bilingual OCR, thumbnails, opening export and marker test for each library. [All nine returned fields](recognition-parity.json) matched the [Python reference](fixture-qa.json) for C, C++ and Rust, including the Arabic OCR error. The check compares structured results, including thumbnail names, and does not compare encoded file bytes. No recognition timings enter the benchmark table.

## Native boundary and release decision [E]

- The symbol `fs_delta(const uint8_t *, const uint8_t *, size_t) -> uint64_t` uses caller-owned immutable buffers valid until return. Explicit byte length preserves embedded zeros. No callback, allocation, retained pointer or cross-runtime free is needed. Null and overflow guards return the maximum unsigned 64-bit value. Production bindings should use an explicit status and output parameter if supporting arbitrary lengths. Rust additionally requires readable, contiguous allocations within its slice length limit.
- Keep one previous and one current frame for comparison. Sampling is linear in pixels processed. Result arrays still grow with clip length. Text alignment scans transcript words per scene. OCR subprocesses and random seeks scale with scene count. Before adding another native boundary, compare one-pass extraction, batched OCR and a persistent transcription worker on licensed clips.
- Build in a scratch directory from trusted source. Use a local absolute path to load only the selected library. Windows used GCC/G++ 13.2 and rustc 1.100.0 with CPython 3.14.7. Ubuntu used GCC/G++ 15.2 and rustc 1.97.1 with CPython 3.14.4. macOS, ARM, unattended installation, sustained concurrent throughput and binary redistribution remain unqualified.

## Migration map [A · acquired material, E · proposals]

The [source inventory](opencreative-files.csv) identifies a single acquired OpenCreative tree. Its prompts and evaluator supply no media or hosted ranking kernel [F for the hosted implementation]. Each row identifies the prototype, differential and comparative evidence currently available.

| Original and contract | Native candidate | Prototype and differential | Performance and decision |
|---|---|---|---|
| OpenCreative skill, research, format, hook, voice and testing references. Preserve evidence, quotes, timing and cost ceilings. | Batch matching of source spans using byte offsets, return IDs and ranges to the prompt layer. | Local creative engine and [donor checks](REA-33-source-donors.md). Compare multilingual quotes and rounding before a port. | No native span benchmark. Keep prompts and policy high-level. |
| Python evaluator, scenarios, votes and example. Preserve anonymous order, paired votes and rubric means. | Fixed-width score arrays with explicit missing values. | [Stored-vote audit](opencreative-vote-audit.json) recomputes 12 outcomes. Fresh generation was outside the test. | No measured native gain. Keep the evaluator in Python. |
| Plugin manifests, installation notes, license and ignore file. Preserve discovery and attribution. | No runtime library. | Compare paths and digests with the source inventory, retain the MIT notice. | No compute workload to port. |
| Independent Flowstack frame comparison. Preserve the exact unsigned sum. | Single C ABI behind the Python adapter. | Three working libraries and a full structural differential. | Table above. Retain as optional experiments. |

**Library choices** Defer `libflowstack_core` until multiple callers need stable ownership rules. Keep the optional kernel beside the media adapter instead of packaging `libflowstack_media`. Require measured grouping or scoring bottlenecks for `libflowstack_analytics` and `libflowstack_ranking`, including exact tie order and empty baselines. For `libflowstack_search`, first compare the database index against a labeled recall set. Existing CTranslate2 already runs native inference. Consider `libflowstack_inference` only if profiling identifies orchestration overhead. None of the six separations is approved.

## Reproduction

From the Flowstack root with the listed compilers on PATH and a locally generated clip from [REA-22](REA-22-Media.md), use a fresh scratch folder. Omit the video argument for the Linux kernel-only run.

```text
python native/build.py scratch/libs
python native/bench.py scratch/libs scratch/results.json scratch/fixture/cuts.mp4
python media.py scratch/fixture/cuts.mp4 --kernel scratch/libs/delta_cpp.dll
python native/recognition_parity.py scratch/fixture scratch/qa.json scratch/libs tesseract scratch/tessdata scratch/whisper-tiny scratch/parity.json
```

Use the corresponding .so on Linux. For a promotion decision, randomize method order across longer clips, isolate each process tree, measure tail latency and energy, and include the enabled recognition stages. Require exact output parity and a repeatable end-to-end benefit on the intended machines.
