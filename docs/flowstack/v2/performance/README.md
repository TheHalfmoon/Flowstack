# Engineering profiles · FS09

These [Windows measurements](windows.json) document a frozen development revision. The source hashes accompany the raw trials. The product subsequently changed timestamp normalization and legacy recovery handling. Use the independent release evidence for the packaged revision.

Five trials start a new Python process per size under Windows 11 on one shared 12-logical-CPU Intel host with 15.7 GiB RAM. The benchmark uses Python 3.14.7, SQLite 3.50.4 and psutil 7.2.2. Generated inputs contain 25 consecutive days per account, alternating Arabic and English brand names and mixed text. Each trial uses a new database and imports batches of at most 10,000 rows. A preview executes validation and insertion then rolls back. An approved commit repeats validation and saves the batch. The comparison groups both brands and serializes every cited ID. Counts, uniqueness and repeatable output hashes are asserted.

Cold startup measures launching a new Python interpreter through the first empty workspace response. The OS disk cache was not flushed. Ingestion includes reading, framing, preview and commit. End to end includes startup, ingestion, comparison and UTF-8 response serialization. It excludes fixture generation, HTTP, browser paint and media processing. Peak memory is the worker process lifetime high-water working set. Each timing below shows the median and nearest-rank p95 in seconds. With only five trials p95 equals the largest result. Other host workloads were active and these samples should not be used as a service guarantee.

|Rows|Cold p50 / p95|Ingest p50 / p95|Compare p50 / p95|Total p50 / p95|Ingest rows/s p50|Max MiB|
|---:|---:|---:|---:|---:|---:|---:|
|1,000|0.271 / 0.292|0.194 / 0.242|0.058 / 0.068|0.529 / 0.593|5147|32.0|
|10,000|0.321 / 0.495|2.785 / 3.145|0.880 / 1.025|4.078 / 4.526|3590|74.7|
|100,000|0.250 / 0.379|34.530 / 123.842|8.618 / 20.986|43.385 / 145.069|2896|436.4|

The slow 100,000-row run took 145.07 s while the other four ranged from 42.01 to 44.22 s. The host was busier during the last trial. No sample was discarded. The full comparison response at that scale was 13,800,183 bytes. Before increasing scale, bound the comparison response independently from scoring and avoid materializing all rows for an aggregate. A million-row run was deferred. A linear screening estimate from 100,000 rows gives roughly 4.6 GB of worker memory, while available RAM fell to 3.5 GB during testing and free disk to about 2.5 GB. This is a feasibility estimate. No million-row performance claim follows.

## Native comparison

The [Windows media report](media-windows.json) contains 80 complete calls. Each backend processed two FFmpeg-generated clips ten times in rotating order after one untimed Python reference. Every structured result matched, including shot times and mixed English/Arabic text. All figures are elapsed milliseconds. A positive gain indicates lower p95 than Python. The measurement includes FFprobe, FFmpeg decoding, data movement into the kernel, fingerprints, shot detection and manual timed text. Speech recognition, OCR, thumbnail writing and model loading were disabled.

|Backend|Cuts p50 / p95|Motion p50 / p95|Cuts p95 gain|Motion p95 gain|
|---|---:|---:|---:|---:|
|Python|124.97 / 157.14|237.58 / 278.21|—|—|
|C|121.62 / 140.52|234.35 / 264.76|10.57%|4.83%|
|C++|120.57 / 139.89|247.99 / 274.54|10.98%|1.32%|
|Rust|124.68 / 131.49|243.48 / 273.38|16.32%|1.73%|

**Retain Python as default.** No backend met the 20% p95 gate on both jobs even on this host. Revert any experimental selection by omitting the explicit native library. Per-backend memory equivalence and battery impact remain unproven. The primitive compares grayscale bytes. Additional byte tests included UTF-8, Arabic diacritics, embedded zeroes and malformed UTF-8 as opaque bytes, plus seven unequal length rejections for every backend on Windows and [Ubuntu under WSL2](ubuntu-buffer.json). No language understanding follows from a byte comparison. The earlier [Windows](../verify/delta.json) and [Linux](../linux.json) tests cover 114 byte pairs per backend. No Linux video timing was obtained in this run because FFmpeg was absent in that installation. macOS requires its own build.

## Commands

Run in the V2 source root with Python, psutil for the benchmark only, FFmpeg, FFprobe, GCC, G++ and Rust. The compiled libraries and synthetic clips stay in scratch. Supply an output path outside the source tree when repeating the measurements.

```
python -B native/build.py scratch/win
python -B -X utf8 tests/benchmark_v2.py --libs scratch/win --scratch scratch/measure --output scratch/measure/windows.json
python -B -X utf8 tests/benchmark_media_v2.py --libs scratch/win --scratch scratch/measure --output scratch/measure/media-windows.json
```
