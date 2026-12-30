# REA-25 · MCP functional contracts

## Scope and decision

**B · M002–M006** The public inventory separates **four keyless read operations** from **14 named account operations**. The account reference is dated 10 December 2026. It explicitly mentions extra tools held by older accounts. A count of 18 is the union of the two named sets in the references reviewed. It cannot establish the total server inventory, the number of tools in any one session, or the removal of an older function. See REA-05 for historical accounts.

**B · M001, E · M015** Volume’s December terms restrict use in developing competing products. The comparison records the public descriptions and MIT client examples. There was no Volume MCP call, installation, login, trial, data import or service benchmark. The local contracts address the founder’s research tasks and operate on separately supplied inputs. The upstream inventory is a research record and must remain outside the runtime dependency graph.

| Artifact | Reading guide |
| --- | --- |
| [MCP_PARITY_MATRIX.csv](MCP_PARITY_MATRIX.csv) | One row per named operation with evidence, differences, and proposed equivalents. Asterisk marks unconditional local requirements, dagger conditional requirements. |
| [upstream-tool-inventory.json](upstream-tool-inventory.json) | Reference observations. A null value means unknown. An empty example list means the reviewed source did not show field names. |
| [mcp-contracts.json](mcp-contracts.json) | Independent tool descriptions and JSON Schema input and output constraints. Local names and requirements are design decisions. |
| [mcp-evidence.json](mcp-evidence.json) | URL or local artifact, section locator, evidence class and finding for each M identifier. |

## What the material establishes

| Evidence | Group | Contract boundary |
| --- | --- | --- |
| A · M011–M012, B · M002 | Public | OpenCreative shows niche and platform for post discovery, niche and query for formats, brand for a snapshot, and niche and type for openings. Two GET examples include a limit of 8. No default, maximum, page progression or required-field rule follows. |
| B · M003, M007–M008 | Research | The playbook gives search examples for entity, platform, topic, visual setup and minimum ad days. A quoted example is evidence for that spelling. It does not establish every legal value. The per-item operations describe what can be examined. Their wire identifiers remain unknown. |
| B · M004, M006 | Comparison | Up to five companies may be compared. Account, company, market and watched comment surfaces have different scopes. No cross-network identity rule is published in this material. |
| B · M005, M007–M010 | Continuity | Briefings, watch scope, memory, status, alert feed and provider feedback have different effects. The memory examples show read and save actions. Script drafting belongs to the agent workflow. No dedicated script tool is named in these 18. |
| F · M014 | Unspecified | Required fields, return field names and types, pagination, tool error representations, filtering precedence, quotas consumed per operation, legacy contracts and the scope of shared state between clients. |

One instruction merits special treatment. The published playbook asks for an intent string on every call. The two released GET examples omit it [B M007, A M012]. The requirement at the server boundary remains unknown. The local reason field is optional [E M015]. The machine-readable reference lists the playbook examples separately from any assumption of enforcement.

The page groups Meta and Google ads with four social networks in some descriptions while the per-operation lists omit Google [B M006–M007]. Model the paid source independently of social network and do not infer filter support from a marketing count [E M015].

The OpenCreative source suggests 19 niche labels [A M018]. The product inventory counts 20 niches on a separate public page [B U007]. Treat the 19 as client guidance only. No server-side enumeration is established [F M014].

## Reading the local design

**E · M015** The proposed success object carries object rows in `items`, a nonempty `as_of` string and string references in `evidence`. A string constraint alone cannot guarantee an accurate timestamp. Validate the clock and reference resolution in integration tests. Row fields are intentionally open until individual data adapters have fixture-backed schemas. An empty row set is a successful observation of no matches only if the query executed over a known corpus. A failure must never be counted as a zero-result measurement.

- The comparison selector is an array of one to five strings. A collector must preserve distinct IDs when two companies share a label.
- The research row cap is an integer from one to 100. This limits one response and provides no evidence of upstream pagination. Ad age must be nonnegative.
- Watch edits require a brand, while listing does not. Saving memory requires both key and value. The server must enforce conditional requirements even if a client drops JSON Schema conditionals.
- The local changes operation reads records. It does not register an alert. The local feedback operation records a note with no external destination.

## End-to-end acceptance chain

**E · M015–M016** Use two fictional brands, one deliberately missing topic, an outlier with preceding observations, an unmatched opening, and a second workspace. Preserve stable record IDs. This is a test specification. Use the execution report to determine which cases passed.

1. Read `memory`, call `companies`, then `compare`. Assert that only imported candidates appear and that six requested names fail validation.
2. Call `research`, then `post`, `hook` and `format` using values from the selected observation. The chosen record must be resolvable from every supporting claim. Missing visual evidence cannot justify a visual claim.
3. Pass the references to the independent creative engine. Require original wording, a product bridge and a testable recommendation. If no valid evidence remains, label a concept as a hypothesis. Draft generation is an application step.
4. Add the selected brand via `watch`, repeat the edit, then list and verify one logical entry. Record an `outcome` and verify its intended influence separately.
5. Read `changes` and `briefing`. Reconcile every reported delta to dated records. Replace the topic with the absent one and verify no stale picks leak through. Repeat with the second workspace and require isolation.

**Acceptance decision** · The 18 documentary mappings are reviewable. A passing local exercise establishes only the exercised behavior. Remote compatibility, commercial entitlements and historical account parity remain unverified [F M014].
