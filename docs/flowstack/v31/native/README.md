# One million rows

[Scoring session](https://github.com/TheHalfmoon/Flowstack/actions/runs/52849585596/job/163603555912) · [Daily scoring results](daily1m.json) · [End-to-end session](https://github.com/TheHalfmoon/Flowstack/actions/runs/52838642451/job/163566339225) · [Full import results](million.json)

These are distinct five-trial workloads on Linux x86-64 using generated records. The JSON files preserve the original runner measurements. No customer records, databases or executables are included.

## Daily scoring on stored history

The source was f8142cdc, tested on bf9fce4b. Source hashes in the report match the current engines and native kernels. The comparison uses processes isolated by language. All 20 trials produced the same output digest. The differential checks covered 519 cases and 56,674 rows, plus 328 extra frame pairs. The projection oracle covered 1,000 rows.

| Backend | p95 end to end | Gain over Python |
|---|---:|---:|
| Python | 5153.741 ms | — |
| C | 5155.331 ms | −0.031% |
| C++ | 5108.320 ms | 0.881% |
| Rust | 5060.801 ms | 1.803% |

Peak RSS was 50,102,272 bytes for each. No result clears the 20% adoption criterion. Python remains the default. Rust scoring took 878.5 ms at p95 inside a 5.06 s overall path. Processing a batch without repeatedly decoding the same inputs deserves measurement before a runtime switch.

## Earlier full import

The earlier c2c00a76 run loaded a 331,393,020-byte input in 10,000-row batches. Median throughput was 5,326 rows per second across preview, commit and comparison. The five-run median was 187.753 s and p95 was 190.447 s. Peak process memory reached 3,748,438,016 bytes. All five output hashes agreed. The ledger changed subsequently. This run cannot establish current production throughput or a native speedup. A full-scale comparison needs fresh replay and the same inputs and hardware.

Both workloads use the maximum observation as p95 with five trials. Neither measures hosted network latency, real provider freshness, inference quality or a production service objective. See the historical [native workflow](../../../../.github/workflows/verify.yml) and [profile workflow](../../../../.github/workflows/scale.yml) for the build and measurement commands.
