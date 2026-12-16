# Aegis

**Which repair matters most, and where is it still missing?** Aegis turns authorized, read-only evidence into a ranked repair queue, an offline HTML workbench and reviewable patches. Each deployment keeps its own history, even after a fix lands in Git.

In the Harbor example, the codec upgrade has already merged. Three deployments still run the old artifact. One rolled back after a successful rollout.

| Order | Repair | Impact | Actionable assets | Points |
| --- | --- | ---: | --- | ---: |
| 1 | Roll out bay-codec 1.0.1 | 5 | east, south, west | 13 |
| 2 | Review ink-render 2.0.1 | 9 | east | 9 |
| 3 | Limit archive bucket access | 7 | warehouse | 3.5 |
| 4 | Limit mirror bucket access | 7 | warehouse | 2.1 |

### Run the release

Download the [v0.1.0 source archive](https://github.com/nazeeh111/Aegis/archive/refs/tags/v0.1.0.zip) and open a terminal in the extracted directory. Use Python 3.10+ with its standard library. Both examples run offline without credentials.

```sh
python3 -m aegis --demo harbor --out harbor-report
python3 -m aegis --demo relay --out relay-report
```

Open `harbor-report/index.html` locally. Select a repair, filter its assets and expand a row for the exact revision, artifact digest and observation history. Review the diff and the evidence that could reorder the queue. Each output directory must be new. Keep the JSON and patches beside the HTML for downloads.

For a portable single-file build, run the following commands from that directory. The checksum covers the application and both bundled fixtures.

```sh
python3 package.py
shasum -a 256 -c SHA256SUMS
python3 build/aegis.pyz --demo harbor
```

### Reproduce from a clean checkout

```sh
git clone https://github.com/nazeeh111/Aegis.git
cd Aegis
python3 -m unittest discover -v
python3 -m benchmark.score
python3 -m aegis fixtures/harbor.json --out build/harbor
python3 fixtures/generate.py build/replay
git -C build/replay/source log --oneline
git -C build/replay/source diff HEAD~1 HEAD
python3 -m aegis fixtures/harbor.json --check C5 build/replay/source
```

The generator uses Git with SHA-1 object support and creates a separate fictional repository under a new directory. Its commits are distinct from Aegis release commits. Inspect the source check alongside the deployment rows.

| Evidence at the Harbor cutoff | What Aegis can conclude |
| --- | --- |
| Head `75df391` resolves 1.0.1 | Source check passes for change-11 |
| east and south still report 1.0.0 from `8dc6150` | Open on the earlier artifact |
| west moved to 1.0.1 and back to 1.0.0 | Reopened |
| north confirms 1.0.1 after 1.0.0 | Closed on north only |
| edge last reported 1.0.1 six days earlier | Stale under the 48-hour window |
| lab explicitly confirms absence | Unaffected despite the lockfile match |

To review the pending renderer fix on that isolated fixture tree, apply the exported patch and check the exact projected files.

```sh
git -C build/replay/source apply --check ../../harbor/R9.patch
git -C build/replay/source apply ../../harbor/R9.patch
python3 -m aegis fixtures/harbor.json --check R9 build/replay/source
python3 -m aegis fixtures/harbor.json --json
```

The source check passes. The unchanged evidence bundle still marks east affected. The tests perform this check for every exported patch and reject the unpatched bases.

### Why the order changes

Each repair scores **impact × sum of confidence × deployment relevance** across distinct actionable assets. Exposure gets 1, observed use 0.8 and confirmed presence 0.6. Production gets 1 and staging 0.5. These weights express prioritization choices. They have no probability calibration. Duplicate scanner rows earn no extra points.

Harbor gives C5 a score of 5 × (1 + 0.8 + 0.8) = 13. R9 earns 9 × 1 = 9. A fresh exposure confirmation on canary alone would bring R9 to 18. The Relay fixture includes that observation, two verified codec rollouts and evidence that edge regressed. R9 leads 18 to 7.

### What remains with a maintainer

- Decide whether the weights, advisory applicability and asset scope match local priorities. Resolve inaccessible vault, missing canary evidence and stale edge records before assuming coverage.
- Validate compatibility, build provenance, configuration intent and rollout order. The source checks establish a single projected change. They cannot establish application behavior or a successful deployment.
- Review the expiry of island's accepted risk and warehouse's suppression. Neither closes a finding. Collect fresh per-asset observations after rollout and rerun with an updated cutoff.

### Evidence and limits

Version 0.1.0 accepts **sanitized, normalized JSON snapshots**. It supports projected npm lockfile v3 entries, bucket access definitions, exact advisory values, scanner dispositions and read-only observations of content-addressed example artifacts. It has no live connectors, credential handling, active scanning or automatic remediation. All examples, advisory identifiers and deployments are fictional.

See the [input contract](docs/evidence.md) for trust boundaries and [labeled comparison](benchmark/README.md) for per-method results and limitations. On the two related snapshots, Aegis and one fresh same-model review both matched the labels. This small replay does not measure production accuracy.
