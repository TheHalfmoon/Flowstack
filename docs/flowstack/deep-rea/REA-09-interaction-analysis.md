# REA-09 · Interaction contracts and failure cases

**C · U008–U012, U026, U027.** The initial public surface presents clickable directories, short forms, deep links carrying company context and actions for copying, subscribing or opening an assistant. **B · U025.** The marketing page describes hover playback. **F · U023.** No evidence establishes the actual spinner, dialog, shortcut, sort order options, pagination model, debounce interval or cancellation semantics of the paid product.

## Independent acceptance scenarios · E U024

| Starting point | Action and state change | Negative test |
|---|---|---|
| Draft profile | Read locally supplied text, show suggested classifications and explicitly accept edits | A late response for a prior value cannot overwrite the current value. |
| Search | Apply source, period and metric, show matched count, sort with stable tie-break, then reset | Distinguish filters excluding results, inaccessible data, stale data and a genuinely empty cohort. Keep focus after retry. |
| Media card | Request playback by keyboard, touch or pointer and show the opening with aligned text | Respect reduced motion and provide pause. No autoplaying sound. Missing rights leave an evidence link only. |
| Report | Change locale or switch to a dated view and preserve the source reference | Arabic text order, timestamps and numbers survive round-trip export. No source material crosses workspaces. |
| Watchlist | Preview target identity, commit an idempotent save and display next eligible check | A concurrent save cannot consume two slots. Deletion cancels future jobs. |
| Editor | Change title or crop, show preview and confirm output for one destination | Changes after approval invalidate that approval. A cancelled operation cannot schedule a post. |
| Destructive settings | Explain effects and retained exceptions, require explicit confirmation and give a receipt | Closing the dialog leaves state unchanged. An unauthorized role cannot submit. |
| External action | Show target, content and consequences before enabling send | A local draft never implies permission to distribute content, submit feedback or start a trial. |

These are proposed checks against controlled data. They carry no upstream pass result. The detailed single-component tests are in [product-components.csv](product-components.csv).
