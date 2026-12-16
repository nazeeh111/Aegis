# Labeled replay

Run `python3 -m benchmark.score` from the project root. Add `--json` to see the exact disagreements, missed repairs and missed closures. Each snapshot has 15 scoped advisory/asset pairs, seven confirmed positives and six immediate repair decisions. Harbor has one justified closure and Relay has three.

| Snapshot | Method | Missed findings | Unnecessary actions | False closures | First |
| --- | --- | ---: | ---: | ---: | --- |
| Harbor | Raw queues | 2 | 7 | 4 | L10 |
| Harbor | Same-model reviewer | 0 | 0 | 0 | C5 |
| Harbor | Aegis | 0 | 0 | 0 | C5 |
| Relay | Raw queues | 2 | 9 | 4 | L10 |
| Relay | Same-model reviewer | 0 | 0 | 0 | R9 |
| Relay | Aegis | 0 | 0 | 0 | R9 |

## Protocol

- **Evidence.** Both [Harbor](../fixtures/harbor.json) and [Relay](../fixtures/relay.json) are fixed sanitized exports of one fictional project. Aegis and the reviewer had the same bundles and scoring policy. The two snapshots share history. Totals count decisions at each cutoff and can count the same underlying issue twice.
- **Labels.** The fixture author recorded [the expected partition](labels.json) separately from the engine. Each pair is affected, closed, unaffected or unknown. The repair set excludes accepted risk. Tests check every partition and priority. The labels are authored judgments for these examples.
- **Raw queues.** Take the latest row per scanner, asset and advisory, breaking timestamp ties by report ID. Use open as affected and actionable, closed as a closure claim, and sort open advisories by descending impact then ID. De-duplicate each prediction set by pair. Preserve conflicting scanner claims across sets. This baseline uses scanner outputs and advisory impact only. It shows the cost of acting on those dispositions without reconciling deployment history.
- **Independent reviewer.** One same-model Codex reviewer, fresh context with no inherited conversation, was given the [task](task.md) and both pinned bundles. The reviewer read only those packet members, without labels, engine output or a solving script. The [original response](reviewer.md) is frozen. Stack+ review packet `75d3de4d3b54297cdef06abb850c2df7c8a03bd75b6549d0f92fdc909e4ed661` was verified against the inputs. [Input digests](inputs.json) guard replay against drift. The evaluator scores that one recorded answer, without calling a model. The host inherited the lead model. Provider build identifiers and sampling settings were unavailable.
- **Aegis.** Run the regular engine independently on each bundle, then extract pair states, actionable repairs and the first-ranked ID.

Missed findings count labeled affected pairs absent from the prediction. Unnecessary actions count predicted repair pairs outside the immediate repair set, including unknown and deferred cases. That metric measures unsupported work at the cutoff. It cannot prove that every unknown asset is safe. False closures count explicit closure claims without a justified closure in the labels. Silence counts as a miss on an affected asset, never as a closure.

## Cases to inspect

| Case | Discriminating evidence |
| --- | --- |
| Duplicate claims | s01 and s02 name C5 on east and carry one artifact. East contributes five points once. |
| No applicable dependency | L10 names 4.0.0. East resolves and reports 4.0.2. D8 matches the lockfile but lacks presence evidence on east in Harbor. |
| Missing report | Harbor's south has fresh positive deployment evidence for C5 without a scanner row. |
| Unapplied change | change-12 remains proposed. s04 reports closure while R9 on east is still present and exposed. |
| Stale or incomplete | edge's apparent fix has aged out in Harbor. The newest canary record lacks a renderer observation. Vault denies access. |
| Reintroduced | west moves from old to fixed and back. Relay also records a rollback on edge. |
| Distinct causes | A7 and M7 have the same setting and fix but address separate bucket resources. |
| Treatment | island's active acceptance defers R9. M7 suppression leaves the warehouse action visible. |

Aegis tied the reviewer. Two related synthetic snapshots and one review cannot establish a performance advantage, independent generalization or reliability in a real estate of deployments.
