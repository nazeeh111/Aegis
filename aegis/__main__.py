"""Local entry point. No network, build hooks or deployment privileges."""

import argparse
import json
import sys
from importlib.resources import files as package_files
from pathlib import Path

from . import __version__
from .engine import analyze
from .evidence import INFRA, LOCK, Invalid, read, require, unique
from .report import render
from .review import compare, describe, plan


def summary(result):
    print(f"{result['repository']} @ {result['head']}  |  {result['as_of']}")
    print(
        f"Freshness window {result['max_age_hours']} h  |  {len(result['reports'])} scanner records"
    )
    if result["first"]:
        top = result["groups"][0]
        names = ", ".join(r["asset"] for r in top["assets"] if r["repair"])
        print(f"First · {describe(top)} for {names} ({top['score']:g} points)")
    else:
        print("No confirmed actionable repair. Review any remaining evidence gaps.")
    if "comparison" in result:
        prior = result["comparison"]
        print(
            f"Since {prior['as_of']} · first {prior['first'] or 'none'} → {result['first'] or 'none'}"
        )
        for delta in prior["changes"]:
            before, after = delta["before"], delta["after"]
            changed = [
                f"{field} {before.get(field)} → {after.get(field)}"
                for field in ("state", "policy", "until", "points", "at", "digest")
                if before.get(field) != after.get(field)
            ]
            print(
                f"  {delta['id']} / {delta['asset']} · "
                + (", ".join(changed) or "evidence changed")
            )
    for group in result["groups"]:
        change = group["change"]
        rank = f"#{group['rank']}" if group["rank"] else "–"
        print(
            f"\n{rank} {group['id']}  {group['target']}  |  impact {group['impact']}  "
            f"score {group['score']:g}  |  {change['action']}"
        )
        print(
            f"  Head {group['head_value']}  proposal {change['proposal'] or 'none'}  "
            f"merge {change['merged'] or 'unverified'}"
        )
        for row in group["assets"]:
            latest = row["history"][-1] if row["history"] else {}
            revision = (latest.get("revision") or "unknown")[:10]
            digest = (latest.get("digest") or "unknown")[:19]
            policy = " " + row["policy"] if row["policy"] else ""
            marker = "*" if row["repair"] else " "
            print(
                f" {marker} {row['asset']:15} {row['state']}{policy}  "
                f"{revision} {digest}  observed {latest.get('observed') or '—'}"
            )
        for note in group["sensitivity"]:
            if note["rank"] != group["rank"]:
                print(
                    f"    {note['evidence']} on {note['asset']} "
                    f"→ score {note['score']:g}, rank {note['rank'] or 'off queue'}"
                )
    print(
        "\n* Needs action. Inspect the evidence, approve the change and verify the rollout per asset."
    )


def write_report(folder, result, tour=None):
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    (folder / "index.html").write_text(render(result, tour), encoding="utf-8")
    (folder / "plan.md").write_text(plan(result), encoding="utf-8")
    (folder / "evidence.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for group in result["groups"]:
        if "diff" in group["change"]:
            path = folder / (group["id"] + ".patch")
            with path.open("x", encoding="utf-8") as stream:
                stream.write(group["change"]["diff"])


def write_tour(folder):
    snapshots = [
        analyze(read(package_files("fixtures").joinpath(name + ".json")))
        for name in ("harbor", "relay")
    ]
    snapshots[1]["comparison"] = compare(*snapshots)
    write_report(folder, snapshots[0], "harbor")
    write_report(folder / "relay", snapshots[1], "relay")
    print(
        "Open index.html in the new report directory. Switch from Harbor to Relay to see the rollout."
    )
    print("Harbor · " + describe(snapshots[0]["groups"][0]))
    print("Relay · " + describe(snapshots[1]["groups"][0]))


def main():
    parser = argparse.ArgumentParser(
        description="Rank repairs from a sanitized local Aegis bundle.",
        epilog="Try --tour --out demo, then open demo/index.html.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("bundle", type=Path, nargs="?")
    source.add_argument(
        "--tour", action="store_true", help="export two linked snapshots and compare them"
    )
    parser.add_argument(
        "--since", type=Path, help="compare against an earlier bundle for the same repository"
    )
    source.add_argument(
        "--demo", choices=["harbor", "relay"], help="use a built-in sanitized example"
    )
    parser.add_argument(
        "--out", type=Path, help="create a new directory for HTML, JSON and patches"
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable evidence")
    parser.add_argument(
        "--check",
        nargs=2,
        metavar=("ADVISORY", "TREE"),
        help="verify the projected files after applying a patch",
    )
    if len(sys.argv) == 1:
        parser.print_help()
        return 0
    args = parser.parse_args()
    if args.tour and (not args.out or args.since or args.check or args.json):
        parser.error("use --tour with only --out DIR")
    if args.check and (args.since or args.out or args.json):
        parser.error("use --check with a bundle or demo only")
    try:
        if args.tour:
            write_tour(args.out)
            return 0
        data = read(
            package_files("fixtures").joinpath(args.demo + ".json") if args.demo else args.bundle
        )
        result = analyze(data)
        if args.since:
            result["comparison"] = compare(analyze(read(args.since)), result)
        if args.check:
            from .repairs import verify

            key, directory = args.check
            change = next((g["change"] for g in result["groups"] if g["id"] == key), {})
            require("diff" in change, "no reviewable patch for that advisory")
            files = {}
            for name in (LOCK, INFRA):
                path = Path(directory) / name
                require(
                    path.is_file() and not path.is_symlink() and path.stat().st_size <= 8_000_000,
                    "expected a regular projected file",
                )
                files[name] = json.loads(path.read_bytes(), object_pairs_hook=unique)
            verify(data, key, change["base"], files)
            print(f"{key} passed the source projection check. Deployment state is unchanged.")
            return 0
        if args.out:
            write_report(args.out, result)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            summary(result)
            if args.out:
                print(
                    "Open index.html in the new report directory. The repair checklist is in plan.md."
                )
        return 0
    except Invalid as error:
        print(f"Aegis rejected the evidence · {error}", file=sys.stderr)
    except FileExistsError:
        print("Output already exists. Choose a new directory.", file=sys.stderr)
    except (OSError, ValueError, RecursionError):
        print("Unable to read or write the requested files.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
