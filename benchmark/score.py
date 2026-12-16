"""Score a pinned human-readable assessment, raw scanner queues and Aegis."""

import argparse
import hashlib
import json
from pathlib import Path

from aegis.engine import analyze
from aegis.evidence import read, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def raw(data):
    """Keep each scanner's latest disposition, even when other scanners disagree."""
    latest = {}
    for report in sorted(data["reports"], key=lambda r: (r["at"], r["id"])):
        latest[report["scanner"], report["asset"], report["advisory"]] = report
    opened, closed = set(), set()
    for report in latest.values():
        pair = report["advisory"] + "/" + report["asset"]
        (opened if report["state"] == "open" else closed).add(pair)
    keys = {s.split("/")[0] for s in opened}
    first = min(keys, key=lambda k: (-data["advisories"][k]["impact"], k), default=None)
    return {"affected": opened, "repair": opened, "closed": closed, "first": first}


def aegis(data):
    result = analyze(data)
    output = {
        "affected": set(),
        "repair": set(),
        "closed": set(),
        "unknown": set(),
        "unaffected": set(),
        "first": result["first"],
    }
    for group in result["groups"]:
        for row in group["assets"]:
            pair = group["id"] + "/" + row["asset"]
            if row["affected"]:
                output["affected"].add(pair)
            elif row["needs_evidence"]:
                output["unknown"].add(pair)
            else:
                output[row["state"]].add(pair)
            if row["repair"]:
                output["repair"].add(pair)
    return output


def score(truth, guess):
    affected, repair, closed = (set(guess[k]) for k in ("affected", "repair", "closed"))
    target = set(truth["repair"])
    return {
        "missed": sorted(set(truth["affected"]) - affected),
        "missed_repairs": sorted(target - repair),
        "unnecessary": sorted(repair - target),
        "false_closures": sorted(closed - set(truth["closed"])),
        "missed_closures": sorted(set(truth["closed"]) - closed),
        "first": guess["first"],
        "correct_first": truth["first"] == guess["first"],
    }


def run():
    manifest = json.loads((HERE / "inputs.json").read_text())
    for path, expected in manifest.items():
        require(
            hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected,
            "review inputs changed, collect a new independent review",
        )
    response = (HERE / "reviewer.md").read_text()
    reviewer = json.loads(response.split("```json")[1].split("```")[0])
    labels = json.loads((HERE / "labels.json").read_text())
    results = {}
    for name, truth in labels.items():
        data = read(ROOT / "fixtures" / (name + ".json"))
        universe = {k + "/" + a for a, meta in data["assets"].items() for k in meta["scope"]}
        partition = [p for k in ("affected", "closed", "unaffected", "unknown") for p in truth[k]]
        require(set(partition) == universe and len(partition) == len(universe))
        require(set(truth["repair"]) <= set(truth["affected"]))
        guesses = {"raw": raw(data), "reviewer": reviewer[name], "aegis": aegis(data)}
        results[name] = {method: score(truth, prediction) for method, prediction in guesses.items()}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    results = run()
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print("Fixture   Method     Missed   Unnecessary   False closures   First")
        for name, entries in results.items():
            for method, r in entries.items():
                print(
                    f"{name:9} {method:10} {len(r['missed']):6} {len(r['unnecessary']):13}"
                    f" {len(r['false_closures']):16}   {r['first']}"
                )
