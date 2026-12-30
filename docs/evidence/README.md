# Evidence index

[Current 83-component matrix](matrix/current.md) · [CSV](matrix/current.csv) · [Continuous engineering evidence](continuous.md) · [External dependencies](external.md)

The [FS00–FS11 summary](../../STATUS.md) references the [original work orders](../flowstack/v2/input/Plan.md). [Component decisions](matrix/README.md) include a gap and action per item. [Machine-readable record](release.json) identifies the historical build, checks and commands. The incoming snapshot identifiers refer to the original private staging process. They are trace labels and are not GitHub checkout instructions.

- [Architecture and controls](../flowstack/Master-Plan-V2.md), [V1 review](../flowstack/egm/consolidated_review_report.md), [V2 review](../flowstack/v2/egm/consolidated_review_report.md)
- [Public evidence register](../flowstack/deep-rea/evidence-ledger.json), [interactive dashboard](../flowstack/deep-rea/REA-41-Dashboard.html), [donor inventory](../flowstack/deep-rea/opencreative-files.csv)
- [Final local profiles](benchmark.json), [native experiments](../flowstack/v2/performance/README.md), [speech](../flowstack/v2/media/README.md) and [historical evaluation](../flowstack/v2/providers/README.md)
- [Windows independent retest](windows-independent.json), [Linux namespace](linux-check.json), [SDK client calls](packaged-operations.json), [bilingual founder runs](founder-runs.json) and [historical replay](recheck-data.json)

The operator's historical trial measured a first integrated build, found four gaps and repeated the corrected build. Of 83 original components, 15 met the local check, 43 were partial and 25 absent. Hosted parity was not established. Neither exact transcripts nor signed release packages are implied. Raw client logs, private prompts, original local paths, cache contents, binaries, package archives and user data are excluded.

The public architecture retains the original root entry points and docs/flowstack hierarchy. Moving the live files into parallel app and package trees would break linked research, packaged runtime lookups and baseline reproduction. The verified Python service, domain code, client, native sources, tests, packaging, providers and reports each remain in their existing paths. Run the Actions workflow on the exact checkout to reproduce the public results.
