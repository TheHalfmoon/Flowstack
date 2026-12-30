# REA-07 · User journeys and acceptance boundaries

The paths below combine documented steps and visible entry points. Sequences and stop conditions are proposed tests (E U024). No end-to-end upstream success is asserted.

| Actor and need | Route through components | Evidence | Test on owned fixtures |
|---|---|---|---|
| Founder preparing a profile | Market input → product detail → preview → continue (P002, P006–008) | U008, U010 | A handle resolves to multiple candidates. Require confirmation before creating a watch. Steps 2–6 unknown. |
| Analyst checking a category | Index → brand ranking → format → post → dated reference (P011, P016–019, P024) | U011, U012, U007 | Preserve date, source type and metric unit. Reopen the same historical view. |
| Creator looking for a reusable opening | Niche → standout → format support → opening → script (P020–022, P036, P046) | U007, U015, U025 | Reject a draft that cites only an unavailable example. |
| Media buyer comparing advertisers | Research → ad lifecycle → opposing examples → draft (P033, P040–041, P047, P046) | U003, U015, U025 | With one missing scan, show uncertain status and exclude profitability claims. |
| Strategist studying buyer objections | Inspect comments → cluster → examine quotation → propose response (P043–044) | U025 | A paraphrase must be distinguishable from evidence. Deleted material no longer appears. |
| Agency preparing a weekly brief | Choose brand → memory → watch → alert → digest (P048, P050, P052–054) | U003, U005, U025 | Two workspaces sharing a competitor must receive only their own notes. |
| Team connecting an AI assistant | Choose client → grant access → conduct research → save findings → revoke (P027, P058, P033, P049, P058) | U005, U006, U015 | Reject a revoked grant. Keep anonymous queries separate. |
| Reader following a public report | Dated summary → email request → unsubscribe (P024, P055–056) | U005, U027 | No paid workspace is implied. Retried jobs respect opt-outs. |
| Administrator considering a plan | Compare → trial → upgrade or cancel → verify access end (P062, P061, P063, P065) | U002, U003, U016 | Simulate paid expiry and overdue payment separately. No real billing. |
| Legacy creator | Edit → review → configure destination → approve → queue → disconnect (P071, P075, P074, P067) | U018–020, U014 | Revoke before queued job. No send. An existing remote post needs a separate deletion action. |
| Privacy administrator | Revoke client → cancel renewal → erase → follow up (P058, P065, P069) | U005, U014, U020 | Track retained legal records and backup expiry independently. |
| Enterprise buyer | Compare → submit target scope → request pilot (P062, P010) | U003, U026 | A submitted lead never creates an active enterprise subscription. |
