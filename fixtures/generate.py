"""Rebuild two fictional input bundles and their tiny offline Git repository."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def generate(directory):
    directory.mkdir(parents=True, exist_ok=False)
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    }

    def git(*args):
        return subprocess.check_output(["git", *args], env=env, cwd=directory, text=True).strip()

    git("init", "-q", "--object-format=sha1", "-b", "main")
    codec, render, manual, stable = [
        "node_modules/" + s for s in ("bay-codec", "ink-render", "manual-kit", "rope-lib")
    ]
    archive, mirror = "bucket.archive", "bucket.mirror"
    snapshots, artifacts = {}, {}

    def commit(version):
        versions = {codec: version, render: "2.0.0", manual: "3.1.0", stable: "4.0.2"}
        files = {
            "package-lock.json": {
                "name": "harbor",
                "lockfileVersion": 3,
                "packages": {k: {"version": v} for k, v in versions.items()},
            },
            "infrastructure.json": {
                "resources": {k: {"access": "shared"} for k in (archive, mirror)}
            },
        }
        for name, data in files.items():
            (directory / name).write_bytes(canonical(data))
        git("add", *files)
        git("commit", "-q", "-m", "Resolve bay-codec " + version)
        revision = git("rev-parse", "HEAD")
        snapshots[revision] = files
        digest = (
            "sha256:"
            + hashlib.sha256(canonical({"revision": revision, "files": files})).hexdigest()
        )
        artifacts[digest] = revision
        return revision, digest

    base, old = commit("1.0.0")
    head, new = commit("1.0.1")
    rules = {
        "C5": (codec, 5, "1.0.0", "1.0.1"),
        "R9": (render, 9, "2.0.0", "2.0.1"),
        "D8": (manual, 8, "3.1.0", "3.1.1"),
        "L10": (stable, 10, "4.0.0", "4.0.2"),
        "A7": (archive, 7, "shared", "limited"),
        "M7": (mirror, 7, "shared", "limited"),
    }

    def at(day, hour=10):
        return f"2026-01-{day:02}T{hour:02}:00:00Z"

    def scenario(second):
        assets, reports, observations, decisions = {}, [], [], []
        data = {
            "schema": 1,
            "repository": "example/harbor",
            "head": head,
            "snapshots": snapshots,
            "artifacts": artifacts,
            "as_of": at(15, 12),
            "max_age_hours": 48,
            "advisories": {
                i: {"target": t, "impact": n, "affected": [v], "fixed": f}
                for i, (t, n, v, f) in rules.items()
            },
            "proposals": {
                "C5": {"id": "change-11", "base": base, "merged": head},
                "R9": {"id": "change-12", "base": head},
            },
            "assets": assets,
            "reports": reports,
            "observations": observations,
            "decisions": decisions,
        }

        def asset(name, scope, tier="production", access="readable"):
            assets[name] = {"scope": scope.split(), "tier": tier, "access": access}

        def observe(name, day, digest, **facts):
            fields = {}
            for key, level in facts.items():
                target, _, before, fix = rules[key]
                value = fix if (key == "C5" and digest == new) or key == "L10" else before
                fields[target] = {"value": value}
                if level == "absent":
                    fields[target] = {"absent": True}
                elif level in ("used", "exposed"):
                    fields[target].update(used=True, exposed=level == "exposed")
            observations.append({"asset": name, "digest": digest, "at": at(day), "facts": fields})

        def scan(name, key, day=14, state="open", scanner="tide", digest=old):
            reports.append(
                {
                    "id": f"s{len(reports) + 1:02}",
                    "scanner": scanner,
                    "asset": name,
                    "advisory": key,
                    "target": rules[key][0],
                    "revision": artifacts[digest],
                    "digest": digest,
                    "at": at(day, 9),
                    "state": state,
                }
            )

        asset("east", "C5 R9 D8 L10")
        asset("west", "C5")
        asset("south", "C5")
        asset("north", "C5")
        asset("warehouse", "A7 M7", "staging")
        asset("vault", "R9", access="denied")
        asset("edge", "C5")
        asset("lab", "C5 D8", "staging")
        asset("island", "R9")
        asset("canary", "R9")
        observe("east", 15, old, C5="exposed", R9="exposed", L10="present")
        observe("west", 10, old, C5="used")
        observe("west", 13, new, C5="used")
        observe("west", 15, old, C5="used")
        observe("south", 15, old, C5="used")
        observe("north", 11, old, C5="used")
        observe("north", 14, new, C5="used")
        observe("warehouse", 15, new, A7="exposed", M7="present")
        observe("edge", 7, old, C5="used")
        observe("edge", 9, new, C5="used")
        observe("lab", 14, old, C5="absent", D8="absent")
        observe("island", 14, new, R9="used")
        observe("canary", 11, old, R9="used")
        observe("canary", 15, new)
        decisions.extend(
            [
                {
                    "asset": "warehouse",
                    "advisory": "M7",
                    "digest": new,
                    "kind": "suppressed",
                    "until": at(18),
                },
                {
                    "asset": "island",
                    "advisory": "R9",
                    "digest": new,
                    "kind": "accepted-risk",
                    "until": at(17),
                },
            ]
        )
        scan("east", "C5")
        scan("east", "C5", scanner="shoal")
        scan("east", "R9")
        scan("east", "R9", 15, "closed", "shoal")
        scan("east", "D8")
        scan("east", "L10")
        scan("west", "C5", 13, "closed", digest=new)
        scan("north", "C5", 11)
        scan("warehouse", "A7", digest=new)
        scan("warehouse", "M7", digest=new)
        scan("vault", "R9")
        scan("edge", "C5", 9, "closed", digest=new)
        scan("lab", "C5")
        scan("lab", "D8")
        scan("island", "R9", digest=new)
        scan("canary", "R9", 14, "closed", digest=new)
        if second:
            data["as_of"] = at(16, 8)
            observe("east", 15, new, C5="used", R9="exposed", L10="present", D8="absent")
            observations[-1]["at"] = at(15, 18)
            observe("south", 15, new, C5="used")
            observations[-1]["at"] = at(15, 19)
            observe("canary", 15, new, R9="exposed")
            observations[-1]["at"] = at(15, 20)
            observe("edge", 15, old, C5="present")
            observations[-1]["at"] = at(15, 21)
            scan("south", "C5", 15)
            scan("west", "C5", 15, "open", "shoal")
        return data

    return {"harbor": scenario(False), "relay": scenario(True)}


if __name__ == "__main__":
    output = Path(sys.argv[1])
    for name, bundle in generate(output / "source").items():
        (output / (name + ".json")).write_bytes(canonical(bundle))
