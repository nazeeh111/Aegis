# Evidence contract · schema 1

Start with [harbor.json](../fixtures/harbor.json). Run `python3 -m aegis PATH --json` for the complete result, or add `--out DIR` to export a report and patches. Inputs are local. Use only authorized, sanitized projections. Never pass credentials, raw logs, environment files or an unfiltered repository. Keep private work under an ignored local directory.

## Records

| Field | Contract |
| --- | --- |
| `repository`, `head` | One pseudonymous owner/name and a full lowercase 40-hex Git revision. |
| `as_of`, `max_age_hours` | Explicit UTC replay cutoff in `YYYY-MM-DDTHH:MM:SSZ` and inclusive freshness window of 1–8760 hours. Advance the cutoff for a new assessment. |
| `snapshots` | Map of revision to the two sanitized files below. The exporter is responsible for their binding to Git. |
| `artifacts` | Map of `sha256:` digest to revision. Aegis recomputes each digest over the example artifact format below. |
| `advisories` | Map of ID to exact target, integer impact 1–10, list of affected values and one distinct known fixed value. Resolve ranges upstream. Unlisted values stay unknown. |
| `assets` | Map of asset to in-scope advisory IDs, tier (production or staging) and access (readable or denied). Include denied assets even without observations. |
| `reports` | Existing scanner rows with unique ID, scanner, asset, advisory, target, revision, digest, UTC time `at` and open/closed state. Unlinked reports remain in the audit output. |
| `observations` | Per-asset, timestamped, read-only deployment snapshots. Each has asset, digest, `at` and a `facts` map by exact target. Identical asset/time pairs and future dates are rejected. |
| `proposals` | Map by advisory to change ID, base revision and optional merged revision. The base must resolve an affected value and the merge must resolve the fixed value. The merge claim comes from the exporter. |
| `decisions` | One treatment per asset, advisory and digest with `kind` of accepted-risk or suppressed, active until the exclusive UTC `until`. Supply current decisions for the cutoff. |

IDs use an ASCII letter followed by up to 39 letters, digits, dots or hyphens. Use non-sensitive aliases. Exact package paths include each `node_modules/` segment, optionally with an npm scope. Example resource targets use `bucket.NAME` and refer to the access field.

## Snapshot and artifact format

The projected `package-lock.json` contains only name, lockfileVersion 3 and packages. Each packages entry holds a numeric three-part version. The projected `infrastructure.json` has only resources, each with access of shared, limited or blocked. No arbitrary file paths or shell commands enter the patch writer. Preserve canonical file formatting to apply patches. Adapt a reviewed change through the real package manager or infrastructure workflow before deployment.

The example deployable is a JSON envelope with `revision` and `files` (the snapshot). Encode with Python `json.dumps(envelope, sort_keys=True, indent=2)`, append one LF and hash the UTF-8 bytes with SHA-256. The fixture generator builds a real two-commit Git history. Its deployment records are synthetic. These digests identify the envelopes only. They cannot substitute for OCI image digests or signed build attestations. The exporter must authenticate its sources and verify provenance separately.

A fact carries `value` plus optional booleans `used` and `exposed`, or solely `{"absent": true}`. Omitted fields stay unknown. An absent target differs from an unobserved target. An asset's newest observation replaces its entire prior observation. No fact carries forward across deployments. Keep the complete observation history to preserve regressions and closure history between invocations.

## Decision rules

1. Join reports within the repository only on a supported advisory, exact target, linked artifact, revision and affected resolved value. No title matching or voting. Separate resources stay separate even with identical values. Claims on other revisions remain attributable to those revisions.
2. Resolve the newest artifact for each scoped asset. Require an independent fresh, present value matching the snapshot and advisory to count an affected deployment. Evidence of use and exposure remains separate. A missing, conflicting or unmapped observation creates a visibility gap. Denied access overrides prior evidence.
3. Require a prior confirmed positive on that asset and a current fresh explicit absence or verified fixed value to close. A verified negative without a prior positive is unaffected. A later confirmed positive after clearance reopens the finding. Stale evidence loses closure credit. Replaying the history reconstructs this state without a database.
4. Accepted risk defers scoring on that artifact until expiry. Suppression mutes a scanner notification and leaves the underlying repair in the queue. Neither counts as verification. Ties break by advisory ID. An empty actionable set has no winner. Each JSON sensitivity entry changes one asset while holding other groups constant. The workbench can combine entries across distinct advisory/asset pairs. Selecting an alternative for the same pair replaces the prior assumption. The preview never edits a decision or changes exported scores.
5. Emit an isolated patch for each actionable supported source change. An already-fixed head gets a reference patch against an affected base and a rollout recommendation. A missing or unrecognized source value needs reconciliation. The generated patch represents one proposed field change, even if the recorded merge also contains unrelated edits.

## Handling sensitive input

The output is built from typed fields. Free-text messages, URLs, notes and arbitrary metadata are discarded. Unexpected snapshot fields, malformed IDs, common credential markers and duplicate JSON keys fail closed. Errors avoid echoing evidence. Files larger than 8 MB are rejected. Pseudonyms and hashes are visible for audit. A valid-looking identifier can still hold sensitive information, so upstream sanitization and a release review remain necessary.

The application reads a supplied file and writes only when requesting a new report directory. The check command reads two projected files from a nominated tree. It never executes project code. Returned scores only describe the supplied scope and cutoff. An omitted asset cannot be inferred from silence.

## Comparing two assessments

Run `python3 -m aegis NEW.json --since OLD.json --out report`. Each bundle must independently contain its history and pass validation. The repository must match, the second cutoff must be later, and each retained advisory ID must keep its exact target. Compare like-for-like advisory definitions, impact and freshness policies to isolate the effects of a rollout.

The comparison records the earlier winner and scores, per-asset changes in evidence, timestamps, disposition, exception deadlines, tier and points. A pair entering or leaving the supplied inventory is labeled out of scope on the missing side. A missing pair cannot supply a new verification. The comparison never imports old evidence to fill missing records.

In the workbench, change the evidence assumptions under **Test ranking**. Checking an exposure scenario assumes the target and exposure are both established. Where applicable, it also assumes a maintainer revisited a risk decision. A fixed rollout scenario assumes a fresh confirmed negative on that asset. Scenarios are local, temporary calculations. Use **Reset** to discard them.

The Markdown export in `plan.md` records the real queue, reference and proposed patches, affected artifact digests, unresolved evidence and decisions. Treat all generated files as sensitive when using non-demo evidence. The public demo contains only the two repository fixtures.
