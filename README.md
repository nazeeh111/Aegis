# Aegis

**Which repair matters most, and where is it still missing?** Aegis turns authorized, read-only evidence into a ranked repair queue, an offline HTML workbench and reviewable patches. Each deployment keeps its own history, even after a fix lands in Git.

**[Open the interactive demo](https://nazeeh111.github.io/Aegis/)** · [Download v0.1.0](https://github.com/nazeeh111/Aegis/releases/tag/v0.1.0) · [Evidence format](docs/evidence.md) · [Benchmark](benchmark/README.md)

[![Aegis workbench showing the recommended codec rollout, ranked repairs and deployment evidence](docs/workbench.jpg)](https://nazeeh111.github.io/Aegis/)

### Follow one repair

1. In **Harbor**, expand **west**. The codec was fixed there and then rolled back. The source merge did not protect the older artifact.
2. Open **Test ranking**. Select **R9 · canary** to preview a new exposure. The renderer moves from 9 to 18 points and overtakes the codec. Reset to return to the recorded scores.
3. Switch to **Relay → Snapshot changes** for the later evidence. Inspect the two codec closures and the regression on edge.
4. Open **Visibility gaps** to see which records are missing. Use **Export** for a Markdown repair checklist or auditable JSON.

### Run the current workbench offline

Use Git and Python 3.10+ with its standard library. No accounts, API keys or runtime dependencies are required.

```sh
git clone https://github.com/nazeeh111/Aegis.git
cd Aegis
python3 -m aegis --tour --out build/tour
```

Open `build/tour/index.html`. Keep the directory together for the linked snapshots, patches and exports. Press `/` to find an advisory, package or deployment, Enter to select the first match and Escape to clear the search.

For your own authorized, sanitized evidence, supply a [schema 1 bundle](docs/evidence.md). Use a new output directory for each assessment.

```sh
python3 -m aegis fixtures/harbor.json --out build/first
python3 -m aegis fixtures/relay.json --since fixtures/harbor.json --out build/later
```

### Use a single file

| Version | How to run |
| --- | --- |
| Published v0.1.0 | Download [aegis.pyz](https://github.com/nazeeh111/Aegis/releases/download/v0.1.0/aegis.pyz) and [SHA256SUMS](https://github.com/nazeeh111/Aegis/releases/download/v0.1.0/SHA256SUMS) into a new folder. Run `shasum -a 256 -c SHA256SUMS`, then `python3 aegis.pyz --demo harbor --out report`. |
| Current main | From a clean source checkout run `python3 package.py`, `shasum -a 256 -c SHA256SUMS` and `python3 build/aegis.pyz --tour --out build/portable`. |

The [demo](https://nazeeh111.github.io/Aegis/) shows the newer workbench from main. The original release includes the first report UI, both demos and patch checks. Its [verified build](https://github.com/nazeeh111/Aegis/actions/runs/49823771834) remains pinned to the v0.1.0 tag. Use each archive with its own checksum file.

### The repair queue

In the Harbor example, the codec upgrade has already merged. Three deployments still run the old artifact. One rolled back after a successful rollout.

| Order | Repair | Impact | Actionable assets | Points |
| --- | --- | ---: | --- | ---: |
| 1 | Roll out bay-codec 1.0.1 | 5 | east, south, west | 13 |
| 2 | Review ink-render 2.0.1 | 9 | east | 9 |
| 3 | Limit archive bucket access | 7 | warehouse | 3.5 |
| 4 | Limit mirror bucket access | 7 | warehouse | 2.1 |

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

Aegis accepts **sanitized, normalized JSON snapshots**. It supports projected npm lockfile v3 entries, bucket access definitions, exact advisory values, scanner dispositions and read-only observations of content-addressed example artifacts. It has no live connectors, credential handling, active scanning or automatic remediation. All examples, advisory identifiers and deployments are fictional.

See the [input contract](docs/evidence.md) for trust boundaries and [labeled comparison](benchmark/README.md) for per-method results and limitations. On the two related snapshots, Aegis and one fresh same-model review both matched the labels. This small replay does not measure production accuracy.
