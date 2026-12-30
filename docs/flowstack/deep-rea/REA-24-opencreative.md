# REA-24 · OpenCreative at 651aa48

The [file review](opencreative-files.csv) covers every path and records content digests. Read the [unaltered tree](../../../third_party/opencreative/README.md) as research material. Running the supplied evaluator would invoke other providers and enable network tools.

## The actual prompt stack [A, S005–017]

The agent skill covers intake, research, source constraints, creative standards and output. The evaluator concatenates it with all five reference documents in sorted order. The plain arm receives the same user prompt and tool allowances without the appended material. The judge sees a persona, request, shared rubric and anonymous answers. These are separate instruction contexts.

- **Source choices.** The main prompt emphasizes 1–3-star reviews, with App Store discovery for software and Trustpilot or forums otherwise. The voice guide favors 2–3 stars. Other leads include FAQs, pricing, ad comments, sales calls, tickets, surveys, search, ads, social examples and trend timing. Two optional GET examples send a niche, limit eight and client identifier. A reference lists four public methods. Their ranking semantics are absent.
- **Concept construction.** Show a mechanism, a switching frustration, an emotional gain and a trust barrier. Use distinct actions, cover multiple services, vary tone and allow at most one static talking head. Avoid fabricated experience, unsupported comparisons, unconfirmed offers or promises of approval. The script should identify brand and relevant town. A paid call to action describes the destination, while organic copy can invite a comment or profile lookup.
- **Opening.** Motion in the first 15 frames, at most ten spoken words in three seconds, and a separate 3–6-word overlay. The eight strategies concern price evidence, explanation, skeptical comments, contrarian views, a familiar moment, visible proof, firsthand testing and honest limitations. A blacklist rejects generic urgency, implausible surprise and formulaic transformations.
- **Formats.** The ten patterns are founder walk-through, receipt response, live demonstration, side-by-side, personal account, rapid visual interruption, carousel, insider list, annotated static ad and current-event response. Each has stage, production effort and beats. The carousel uses tension, three proof slides, product and action. This is creative direction only.
- **Pacing.** One primary and two alternate openings per brief. Aim for 55–68 spoken words in 30 seconds, 4–6 seconds of continuous product proof, short confirmation or review notes outside dialogue, under 900 words overall and five lines of testing guidance. Keep ten spare minutes on a one-hour shoot. Schedule perishable or irreversible shots first.

## Test logic and tradeoffs [A, S008, S014, S019]

For high order values of at least $500 the reference progresses from attention and hold to outbound clicks, configuration, checkout and purchase over 7–14 days. Its illustrative early stop at $150–250 per ad requires **both** attention below 18% and click rate below 0.6%. For sub-$100 or local sales it proposes $50–100 daily cells. Strong opening with weak hold calls for earlier proof, strong hold with weak clicks for a clearer offer, and strong clicks with weak sales for a landing-page check. Four organic pilots can feed a three-per-week series when views reach 3× the 30-day median or the save-plus-share rate reaches 2%. These are authored heuristics. No causal distribution or financial performance was measured.

The main skill emphasizes relative account performance and budget fit. Its mug example spends $100 on a control and $37.50 each on four new ads, checks joint weakness on day four and cost per sale on day seven. Two ideas use one review page, one uses a TikTok example and one is original. The 13–23 second proof shot spans ten seconds. [E] Treat the example as an illustration, retain the budget ceiling over the suggested minimum, and warn about timing deviations instead of declaring all examples perfect.

## What the evaluation actually supports [A, S015–018]

The Python harness defaults to Sonnet for generation and a single Claude judge. It creates temporary working directories, permits web tools on both arms, appends the skill on one arm and caches answer files by scenario and arm. It uses four generation workers, six judging workers, two attempts and a 420-second command timeout. Ordering is seeded by scenario plus judge. The Claude judge uses Opus, other judge CLIs accept overrides. The saved result names claude, codex and agy. Exact dated model versions are absent.

| Test case | Skill wins | Review signal from the stored critiques |
|---|---:|---|
| Plant care app | 2/3 | Evidence helped a solo founder. Sales language and repeated screen holds hurt naturalness. |
| Travel mug | 2/3 | Filmability and cited reviews helped. Some hooks lagged and sourcing was concentrated. |
| Local bike shop | 3/3 | The time budget worked. Old, geographically weak forum evidence and a directions-tap objective drew criticism. |
| Cleaning software | 3/3 | Practical scripting helped. A title-only source and unresolved tracking concerns weakened trust. |

Recomputing all 12 votes reproduced the reported means. Plain → skill scores were **7.6 → 7.8** for filming, **7.2 → 7.6** for hooks, **3.3 → 7.4** for grounding, **8.2 → 8.4** for fit, **8.2 → 7.2** for ease and **7.1 → 8.0** overall. Skill won 4/6 when presented first and 6/6 when second. That split cannot establish an order effect with this sample. See the [recalculation](opencreative-vote-audit.json) and [all 17 scenarios](opencreative-scenarios.csv), including the thirteen practice prompts for recipe, lunchbox, pottery, teaching, language, coffee, grooming, salon, sleep, supplement, exchange, clinic and golf businesses.

[F, S025] Raw pairs are absent. The saved travel-mug judge text references props and sources absent from the example. Using that example as the scored answer would be misleading. [E] Repeat future comparisons with fresh held-out businesses, multiple generations per business, swapped order, frozen evidence, full provider and prompt identifiers, and human creator review. Use business-level paired analysis. Never translate judgment wins into sales lift.
