"""Reconcile independent observation histories before scoring any repair."""

from collections import defaultdict
from datetime import timedelta

from .evidence import timestamp, value_of
from .repairs import change


def applicability(rule, value):
    if value in rule["affected"]:
        return True
    if value == rule["fixed"]:
        return False
    return None


def observation(data, rule, record):
    digest = record["digest"]
    rev = data["artifacts"].get(digest)
    target = rule["target"]
    source = value_of(data["snapshots"][rev], target) if rev else None
    fact = record["facts"].get(target, {})
    actual = fact.get("value")
    present = True if actual is not None else False if fact.get("absent") else None
    if not rev:
        finding = "unlinked artifact"
    elif source is None:
        finding = "missing target"
    elif present is None:
        finding = "missing observation"
    elif not present:
        finding = "absent"
    elif actual != source:
        finding = "conflicting values"
    elif actual in rule["affected"]:
        finding = "affected"
    elif actual == rule["fixed"]:
        finding = "fixed"
    else:
        finding = "unknown applicability"
    return {
        "at": record["at"],
        "digest": digest,
        "revision": rev,
        "resolved": source,
        "matches": applicability(rule, source),
        "observed": actual,
        "present": present,
        "used": fact.get("used"),
        "exposed": fact.get("exposed"),
        "finding": finding,
    }


def reconcile(data, key, name, records, decisions):
    asset = data["assets"][name]
    rule = data["advisories"][key]
    history = [observation(data, rule, record) for record in records]
    current = history[-1] if history else {}
    stale = bool(
        history
        and timestamp(data["as_of"]) - timestamp(current["at"])
        > timedelta(hours=data["max_age_hours"])
    )
    positive = cleared = reopened = False
    for item in history:
        if item["finding"] == "affected":
            reopened |= cleared
            positive = True
        elif item["finding"] in ("fixed", "absent") and positive:
            cleared = True
    if asset["access"] == "denied":
        state = "inaccessible"
    elif stale:
        state = "stale"
    elif current.get("finding") == "affected":
        state = "reopened" if reopened else "open"
    elif current.get("finding") in ("fixed", "absent"):
        state = "closed" if positive else "unaffected"
    else:
        state = current.get("finding", "no record")

    decision = decisions.get((name, key, current.get("digest")))
    policy = None
    if decision and decision["until"] > data["as_of"] and state in ("open", "reopened"):
        policy = decision["kind"]
    affected = state in ("open", "reopened")
    eligible = affected and policy != "accepted-risk"
    relevance = 1 if asset["tier"] == "production" else 0.5
    confidence = 0
    if affected:
        confidence = 1 if current["exposed"] else 0.8 if current["used"] else 0.6
    points = round(rule["impact"] * confidence * relevance, 2) if eligible else 0
    needs_evidence = not affected and state not in ("unaffected", "closed")
    return {
        "asset": name,
        "tier": asset["tier"],
        "state": state,
        "affected": affected,
        "repair": eligible,
        "policy": policy,
        "until": decision["until"] if decision else None,
        "treatment": decision["kind"] if decision else None,
        "history": history,
        "confidence": confidence,
        "relevance": relevance,
        "points": points,
        "needs_evidence": needs_evidence,
    }


def audit_report(data, raw):
    """Keep unsupported scanner claims visible but outside a shared cause."""
    rev, digest, key = raw["revision"], raw["digest"], raw["advisory"]
    rule = data["advisories"][key]
    target = raw["target"]
    source = value_of(data["snapshots"].get(rev, {}), target) if rev in data["snapshots"] else None
    if data["artifacts"].get(digest) != rev:
        reason = "unlinked artifact"
    elif target != rule["target"]:
        reason = "different target"
    elif source is None:
        reason = "missing target"
    elif applicability(rule, source) is None:
        reason = "unknown applicability"
    elif source == rule["fixed"]:
        reason = "no advisory match"
    else:
        reason = "matched source"
    report = {
        k: raw[k]
        for k in (
            "id",
            "scanner",
            "advisory",
            "asset",
            "target",
            "revision",
            "digest",
            "at",
            "state",
        )
    }
    return dict(report, resolved=source, link=reason)


def sensitivity(group, groups, cutoff):
    """One-variable counterfactuals. Never count hypothetical points in current rank."""
    notes = []
    for row in group["assets"]:
        options = []
        maximum = group["impact"] * row["relevance"]
        accepted = row["treatment"] == "accepted-risk" and row["until"] > cutoff
        if accepted and (row["needs_evidence"] or row["affected"]):
            options.append(("Revisit risk acceptance and confirm fresh exposure", maximum))
        elif row["needs_evidence"]:
            options.append(("Confirm the affected value and exposure", maximum))
        elif row["repair"] and row["confidence"] < 1:
            options.append(("Confirm exposure", maximum))
        if row["repair"]:
            options.append(("Verify a fixed rollout", 0))
        for reason, potential in options:
            score = round(group["score"] + potential - row["points"], 2)
            rank = (
                None
                if not score
                else 1
                + sum(
                    (-other["score"], other["id"]) < (-score, group["id"])
                    for other in groups
                    if other is not group
                )
            )
            notes.append({"asset": row["asset"], "evidence": reason, "score": score, "rank": rank})
    return notes


def analyze(data):
    by_asset = defaultdict(list)
    for record in sorted(data["observations"], key=lambda item: item["at"]):
        by_asset[record["asset"]].append(record)
    decisions = {(r["asset"], r["advisory"], r["digest"]): r for r in data["decisions"]}
    reports = [audit_report(data, r) for r in data["reports"]]
    groups = []
    for key, rule in sorted(data["advisories"].items()):
        rows = [
            reconcile(data, key, name, by_asset[name], decisions)
            for name, asset in sorted(data["assets"].items())
            if key in asset["scope"]
        ]
        linked = [
            r["id"] for r in reports if r["advisory"] == key and r["link"] == "matched source"
        ]
        target = rule["target"]
        groups.append(
            {
                "id": key,
                "target": target,
                "impact": rule["impact"],
                "affected_values": rule["affected"],
                "fixed": rule["fixed"],
                "head_value": value_of(data["snapshots"][data["head"]], target),
                "reports": linked,
                "assets": rows,
                "score": round(sum(r["points"] for r in rows), 2),
                "coverage": sum(r["repair"] for r in rows),
            }
        )
    groups.sort(key=lambda g: (-g["score"], g["id"]))
    for idx, group in enumerate(groups, 1):
        group["rank"] = idx if group["score"] else None
        group["sensitivity"] = sensitivity(group, groups, data["as_of"])
        group["change"] = change(data, group)
    return {
        "repository": data["repository"],
        "head": data["head"],
        "as_of": data["as_of"],
        "max_age_hours": data["max_age_hours"],
        "reports": reports,
        "groups": groups,
        "first": next((g["id"] for g in groups if g["rank"]), None),
    }
