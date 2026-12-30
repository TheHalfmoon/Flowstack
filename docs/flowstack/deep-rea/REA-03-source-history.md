# REA-03 · OpenCreative revision history

[A, S020–023] The public remote reported HEAD and main at 651aa480c751cf9e58d8ada0b46e4fae1a3a450e, with no tags. A full clone passed Git object verification. The GitHub releases list was empty at capture. Plugin version 1.0.0 comes from its manifest. All three commits name the upstream maintainer and carry a Claude co-author trailer. Times below retain the original UTC−05 offset on 29 December 2026.

| Commit | Local time | Change | Engineering consequence |
|---|---|---|---|
| [4b9e2ac](https://github.com/akibhabad/opencreative/commit/4b9e2acd191fc566971ba250d319ce78ce0d86e0) | 21:00:03 | 16 paths, including evaluator, votes, all prompts and a 133,745-byte PNG. | First visible revision already has the complete evaluation loop. |
| [184e739](https://github.com/akibhabad/opencreative/commit/184e7399e79cd4aa802ba3029571a6efaa747517) | 21:39:31 | Removes the PNG and replaces the inline illustration with the text example link. | The removed card shows the first thermal proof brief and timed script. The written example survives. |
| [651aa48](https://github.com/akibhabad/opencreative/commit/651aa480c751cf9e58d8ada0b46e4fae1a3a450e) | 21:39:41 | Splits the linked example description into two sentences. | Clarifies the fictional brand and real references without changing the example. |

The 39 minute 38 second history contains no diff to research instructions, model options, CLI dependencies, plugin version or rubric after the initial commit. No dependency lock or model snapshot is supplied. [F, S022] Pre-release prompt tuning, history outside the visible branch and hosted changes are unknown. [E] Test future upgrades against the pinned rules and score fixtures, with explicit changes to model configuration reviewed separately.
