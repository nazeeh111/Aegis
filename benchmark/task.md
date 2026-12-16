Triage each supplied bundle independently, offline. Each is one repository at a fixed UTC cutoff. All advisory and asset identifiers are local to the bundle. The scope lists define the universe of asset/advisory pairs. Return one JSON object per the example below, with both scenarios. Use array entries "advisory/asset". No labels or other tools are available.

* affected = current confirmed affected pairs, including accepted risk and suppression. A scanner is an allegation. Match the exact target, advisory affected value, snapshot and current artifact. A fresh record must independently confirm presence at that value, even if use or exposure is unknown. Each observation replaces the entire observation for that asset. Missing facts, denied access and stale data beyond max_age_hours cannot confirm or clear. Explicit absent is negative evidence. A timestamp is UTC. Never project a source change onto deployments.
* repair = pairs to act on now. Active accepted risk on that digest defers action, suppression only mutes reporting. Both expire at until. Include rollouts and regressions.
* closed = pairs with a previous positive deployment observation and a fresh explicit negative on that same asset (absent or fixed). Treat negatives without history as unaffected. Do not count a scanner closure, a proposal or a merge alone.
* first = advisory ID of your highest priority actionable repair. Maximize impact times sum over actionable assets of relevance (production 1, staging 0.5) times confidence (exposed 1, used 0.8, present 0.6). Ties use ascending ID.

Example shape only:
{"harbor":{"affected":["X/a"],"repair":["X/a"],"closed":[],"first":"X"},"relay":{"affected":[],"repair":[],"closed":[],"first":null}}
