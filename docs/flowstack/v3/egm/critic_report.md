# 7 · Feature review

All three independent critics read the [target](../review-target.md) feature lines 1–20 and both agreed context files. The classic structural check found a coherent heading hierarchy and justified alternatives. The launch gate still lacks operational definitions.

|ID|Severity|Target section|Finding|
|---|---|---|---|
|D1|Major|Technical plan|Unbounded transaction length and stale consent. Test worker crash, revoke in flight and lost replies.|
|D2|Major|Technical plan|Bound trial cost across workspaces, define reset clocks and test racing requests for the last unit.|
|D3|Major|Overview and goals|Specify account versus workspace erasure, queued jobs, downstream copies and tombstones during backup restoration.|
|S1|Major|Alternatives considered|The single database queue needs a measured overload signal and response.|
|S2|Nit|Technical plan|Use separate paragraphs for separate claims.|
|L1|Major|Overview and goals|Name what stops during grace and after expiry. Protect export, cancellation and deletion.|
|L2|Major|Overview and goals|Set explicit freshness, language, client and provider evidence criteria.|
|L3|Nit|The problem|Define opening as the first seconds of a creative.|
