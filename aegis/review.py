"""Decision aids derived from the same scoped rows as the CLI and workbench."""

from .evidence import require

REQUESTS = {
    "inaccessible": "Request read-only deployment evidence from the asset owner.",
    "no record": "Collect the current deployment digest and a target observation.",
    "stale": "Refresh the deployment digest and target value within the evidence window.",
    "unlinked artifact": "Link the observed digest to an authorized source snapshot.",
    "missing target": "Supply the target's exact resolution in this snapshot.",
    "missing observation": "Collect the installed value or explicit absence on this deployment.",
    "conflicting values": "Reconcile the running value with the artifact manifest.",
    "unknown applicability": "Confirm advisory coverage for the observed value.",
}


def category(row):
    if row["needs_evidence"]:
        return "gap"
    if row["repair"]:
        return "act"
    return "defer" if row["affected"] else "clear"


def guidance(row):
    state = row["state"]
    if row["needs_evidence"]:
        return REQUESTS[state]
    if row["affected"] and row["policy"] == "accepted-risk":
        return "Review the risk acceptance before expiry. The asset remains affected."
    if row["repair"]:
        prefix = "Check the rollback before retrying. " if state == "reopened" else ""
        if row["policy"] == "suppressed":
            prefix += "Suppression leaves this repair actionable. "
        return (
            prefix + "Verify the new digest and fixed value or absence on this asset after rollout."
        )
    if state == "closed":
        return "Fresh evidence clears the earlier positive on this asset only."
    return "The latest record confirms a fixed value or explicit absence."


def describe(group):
    target = group["target"].removeprefix("node_modules/")
    fixed = group["fixed"]
    action = group["change"]["action"]
    if action == "Roll out fixed source":
        return f"Roll out {target} {fixed}"
    if action.startswith("Reconcile"):
        return f"Reconcile {target}"
    if group["coverage"]:
        if target != group["target"]:
            return f"Upgrade {target} to {fixed}"
        return f"Set {target} access to {fixed}"
    return f"Review {target}"


def compare(previous, current):
    """Compare independently adjudicated snapshots. Disappearance never implies clearance."""
    require(
        previous["repository"] == current["repository"], "comparison requires the same repository"
    )
    require(previous["as_of"] < current["as_of"], "comparison needs an earlier cutoff")
    old = {g["id"]: g for g in previous["groups"]}
    new = {g["id"]: g for g in current["groups"]}
    changes = []
    for key in sorted(old.keys() | new.keys()):
        before = old.get(key, {})
        after = new.get(key, {})
        if before and after:
            require(
                before["target"] == after["target"], "advisory target changed between snapshots"
            )
        first = {r["asset"]: r for r in before.get("assets", [])}
        last = {r["asset"]: r for r in after.get("assets", [])}
        for name in sorted(first.keys() | last.keys()):
            left, right = first.get(name), last.get(name)
            if left and right and signature(left) == signature(right):
                continue
            changes.append(
                {"id": key, "asset": name, "before": signature(left), "after": signature(right)}
            )
    return {
        "as_of": previous["as_of"],
        "head": previous["head"],
        "first": previous["first"],
        "scores": {key: g["score"] for key, g in old.items()},
        "changes": changes,
    }


def signature(row):
    if not row:
        return {"state": "out of scope", "points": None}
    event = row["history"][-1] if row["history"] else {}
    return {
        "state": row["state"],
        "policy": row["policy"],
        "points": row["points"],
        "tier": row["tier"],
        "treatment": row["treatment"],
        "until": row["until"],
        "at": event.get("at"),
        "matches": event.get("matches"),
        "digest": event.get("digest"),
        "observed": event.get("observed"),
        "present": event.get("present"),
        "used": event.get("used"),
        "exposed": event.get("exposed"),
    }


def plan(result):
    lines = [
        f"# Repair plan for {result['repository']}",
        "",
        f"At {result['as_of']} · {result['max_age_hours']} h evidence window",
        f"Source revision `{result['head']}`",
        "",
    ]
    if not result["first"]:
        lines += [
            "No actionable repair confirmed. Check visibility before clearing any findings.",
            "",
        ]
    for group in result["groups"]:
        if not group["rank"]:
            continue
        change = group["change"]
        key = group["id"]
        lines += [
            f"## {group['rank']}. {describe(group)} · {key}",
            "",
            f"{group['score']:g} points · impact {group['impact']}/10 · {group['target']}",
            f"Proposal {change['proposal'] or 'unrecorded'} · merge {change['merged'] or 'unverified'}",
            "",
        ]
        if "diff" in change:
            label = (
                "Reference only"
                if change["action"] == "Roll out fixed source"
                else "Review before applying"
            )
            lines += [f"{label} · `{key}.patch` against `{change['base']}`", change["expected"], ""]
        lines.append("- [ ] Confirm compatibility, intended configuration and rollout order.")
        for row in group["assets"]:
            if row["repair"]:
                event = row["history"][-1]
                lines += [
                    f"- [ ] {row['asset']} ({row['state']}, {row['tier']}) · {guidance(row)}",
                    f"  Last observed {event['at']} · {event['observed']} · `{event['digest']}`",
                ]
        lines.append("")
    lines += ["## Evidence requests and exceptions", ""]
    requests = [
        f"- [ ] {g['id']} / {r['asset']} · {r['state']} · {guidance(r)}"
        + (f" {r['policy']} until {r['until']}" if r["policy"] else "")
        for g in result["groups"]
        for r in g["assets"]
        if r["needs_evidence"] or r["policy"]
    ]
    lines += requests or ["None in scope."]
    lines += [
        "",
        "Reassess with fresh per-asset observations. Checking a box cannot close a finding.",
        "",
    ]
    return "\n".join(lines)
