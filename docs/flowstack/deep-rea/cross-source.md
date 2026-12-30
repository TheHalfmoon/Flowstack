# Cross-review · Source and language teams checking MCP and product evidence

Review date 2026-12-30 UTC. Compared the independent MCP inventory and product ledger with the released Git objects at 651aa48. This is a source and consistency review. No hosted traffic or service parity testing was required.

| Check | Decision | Basis |
|---|---|---|
| Public method names and inputs | Confirmed [A] | M011, S010 and research-sources.md lines 19–23 agree on get_whats_working(niche, platform), get_working_formats(niche, query), get_brand_snapshot(brand) and get_hook_examples(niche, type). The inventory preserves all four. |
| Calls and filters | Confirmed with scope [A/F] | M012 and S005 show limit=8 and a client header for the first two only. No intent argument is demonstrated, despite the recommendation in M007. Keep required fields, exact wire types, errors and pagination unknown. |
| Missing niche vocabulary | Raised and resolved [A/F] | SKILL.md line 43 enumerates 19 choices for the client. Team E added M018 following review. Server enforcement remains unknown. |
| Historical tool count | Keep separate [B/F] | U017–018 include older claims of over 70 tools and production workflows. The inventory reviewed has 14 named account actions and 4 public entries. M005 and U013 distinguish earlier features. The larger count cannot establish a current list or imply that every omitted tool was removed. |
| Authorization | Confirmed consistency [A/B] | U001 and M001 identify commercial-use restrictions. S001 licenses the Git release. Optional examples in the skill do not expand that grant. Use licensed inputs and local tests. |
| Arabic parity | Open [F] | S017 contains a language-learning app, but its English request is no Arabic evaluation. No Arabic fluency or dialect performance can be inferred. |

The review covers correspondence with supplied records. Provider entitlements, responses and performance remain unobserved. A separate human review of regional copy and timing is needed before claiming native-language quality.
