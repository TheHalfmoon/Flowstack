# REA-18 · Hook intelligence

**B · Context U006. F · Private implementation.** An opening can be visual, spoken or overlaid. An opening text field cannot establish first-frame visibility. Track times and modality in the media adapter.

**E · Independent model specifications.** Costs are per collection with n input rows and k result groups. References are candidate libraries. Only the local test record establishes execution.

## A09 · Hook extraction

From opening annotation or timed transcript, return opening with source and style.

- **Rule** — select spans intersecting [0,3) s, tag questions by punctuation or Arabic question words, preserve untrimmed source.
- **Reference and cost** — re, FFmpeg, O(characters + spans).
- **Acceptance experiment** — align a boundary at 3 seconds, measure text overlap.

## A10 · Content classification

From type, opening, provided format, return auditable labels.

- **Rule** — validate declared type, distinguish numeric, interrogative and direct phrasing. No forced semantic class.
- **Reference and cost** — re, O(characters).
- **Acceptance experiment** — Arabic digits, missing punctuation, no claims of trained accuracy.

## A11 · Content breakdown

From record and history, return source, opening, structure, response and reach.

- **Rule** — assemble annotations and benchmarks on a stable ID, flag missing observations.
- **Reference and cost** — sqlite3, json, O(n plus scoring).
- **Acceptance experiment** — round trip ID, language, quote and count unchanged.
