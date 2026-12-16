# Repair plan for example/harbor

At 2026-01-15T12:00:00Z · 48 h evidence window
Source revision `75df3912eb54867b3dfb0b00c26d1a874722aec4`

## 1. Roll out bay-codec 1.0.1 · C5

13 points · impact 5/10 · node_modules/bay-codec
Proposal change-11 · merge 75df3912eb54867b3dfb0b00c26d1a874722aec4

Reference only · `C5.patch` against `8dc6150b7c97ce322ac51a9b159810eac8095f78`
node_modules/bay-codec version becomes 1.0.1. Other projected settings stay unchanged. Verify each deployment separately.

- [ ] Confirm compatibility, intended configuration and rollout order.
- [ ] east (open, production) · Verify the new digest and fixed value or absence on this asset after rollout.
  Last observed 2026-01-15T10:00:00Z · 1.0.0 · `sha256:870a8f9819edac232b3c9afc24654e53c76a680dd4bb9403b61c85fa1c148d1c`
- [ ] south (open, production) · Verify the new digest and fixed value or absence on this asset after rollout.
  Last observed 2026-01-15T10:00:00Z · 1.0.0 · `sha256:870a8f9819edac232b3c9afc24654e53c76a680dd4bb9403b61c85fa1c148d1c`
- [ ] west (reopened, production) · Check the rollback before retrying. Verify the new digest and fixed value or absence on this asset after rollout.
  Last observed 2026-01-15T10:00:00Z · 1.0.0 · `sha256:870a8f9819edac232b3c9afc24654e53c76a680dd4bb9403b61c85fa1c148d1c`

## 2. Upgrade ink-render to 2.0.1 · R9

9 points · impact 9/10 · node_modules/ink-render
Proposal change-12 · merge unverified

Review before applying · `R9.patch` against `75df3912eb54867b3dfb0b00c26d1a874722aec4`
node_modules/ink-render version becomes 2.0.1. Other projected settings stay unchanged. Verify each deployment separately.

- [ ] Confirm compatibility, intended configuration and rollout order.
- [ ] east (open, production) · Verify the new digest and fixed value or absence on this asset after rollout.
  Last observed 2026-01-15T10:00:00Z · 2.0.0 · `sha256:870a8f9819edac232b3c9afc24654e53c76a680dd4bb9403b61c85fa1c148d1c`

## 3. Set bucket.archive access to limited · A7

3.5 points · impact 7/10 · bucket.archive
Proposal unrecorded · merge unverified

Review before applying · `A7.patch` against `75df3912eb54867b3dfb0b00c26d1a874722aec4`
bucket.archive access becomes limited. Other projected settings stay unchanged. Verify each deployment separately.

- [ ] Confirm compatibility, intended configuration and rollout order.
- [ ] warehouse (open, staging) · Verify the new digest and fixed value or absence on this asset after rollout.
  Last observed 2026-01-15T10:00:00Z · shared · `sha256:9c4f97751bf2b93fde98074af239f5c4714ee7c8db06b7030e4d2f72c0af7579`

## 4. Set bucket.mirror access to limited · M7

2.1 points · impact 7/10 · bucket.mirror
Proposal unrecorded · merge unverified

Review before applying · `M7.patch` against `75df3912eb54867b3dfb0b00c26d1a874722aec4`
bucket.mirror access becomes limited. Other projected settings stay unchanged. Verify each deployment separately.

- [ ] Confirm compatibility, intended configuration and rollout order.
- [ ] warehouse (open, staging) · Suppression leaves this repair actionable. Verify the new digest and fixed value or absence on this asset after rollout.
  Last observed 2026-01-15T10:00:00Z · shared · `sha256:9c4f97751bf2b93fde98074af239f5c4714ee7c8db06b7030e4d2f72c0af7579`

## Evidence requests and exceptions

- [ ] C5 / edge · stale · Refresh the deployment digest and target value within the evidence window.
- [ ] R9 / canary · missing observation · Collect the installed value or explicit absence on this deployment.
- [ ] R9 / island · open · Review the risk acceptance before expiry. The asset remains affected. accepted-risk until 2026-01-17T10:00:00Z
- [ ] R9 / vault · inaccessible · Request read-only deployment evidence from the asset owner.
- [ ] M7 / warehouse · open · Suppression leaves this repair actionable. Verify the new digest and fixed value or absence on this asset after rollout. suppressed until 2026-01-18T10:00:00Z
- [ ] D8 / east · missing observation · Collect the installed value or explicit absence on this deployment.

Reassess with fresh per-asset observations. Checking a box cannot close a finding.
