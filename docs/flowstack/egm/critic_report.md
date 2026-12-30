# Stage 7 · Feature critique

Scope is Research-design.md lines 1–16. Independent read-only reviews, classic format.

|ID|Severity|Section|Finding|
|---|---|---|---|
|D1|Major|Decision and scope, User experience|Persistence and recovery rely on unspecified shared logic between browser and standard input. Clarify which state changes atomically and what the operator can recover.|
|D2|Major|User experience|State size and row limits, inert rendering, error handling and the workload the analyst should expect.|
|D3|Major|User experience|Comparison group, minimum support, tie breaks and expected fixture outputs need explicit definitions.|
|Y1|Major|User experience|“Sparse history” and “enough sources” need thresholds.|
|Y2|Nit|Decision and scope|Name the conditions for revisiting a decision.|
|Y3|Nit|Success and alternative|Replace the broad claim about spreadsheet reliability with the shared decision requirement.|
|T1|Major|User experience|Show the path from import to persistence, ranking and export for both clients.|
|T2|Major|Decision and scope|Address local exposure of imports and exports, interruption and size limits.|
|T3|Nit|Success and alternative|Separate criteria and alternatives.|

The structural reviewer found valid Markdown and heading hierarchy in the active range.
