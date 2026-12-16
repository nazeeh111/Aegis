"""Construct only single-field source proposals. No build or deployment side effects."""

from copy import deepcopy
from difflib import unified_diff

from .evidence import canonical, location, require, value_of


def candidate(data, key, base):
    rule = data["advisories"][key]
    target = rule["target"]
    name, section, field = location(target)
    before = data["snapshots"][base]
    require(value_of(before, target) in rule["affected"], "base is not affected")
    after = deepcopy(before)
    after[name][section][target][field] = rule["fixed"]
    return after


def verify(data, key, base, files):
    """Benign regression check against the canonical project projection."""
    expected = candidate(data, key, base)
    require(canonical(files) == canonical(expected), "wrong target value or collateral change")
    rule = data["advisories"][key]
    value = value_of(files, rule["target"])
    require(value == rule["fixed"] and value not in rule["affected"], "advisory still matches")


def change(data, group):
    key, target, head = group["id"], group["target"], data["head"]
    proposal = data["proposals"].get(key, {})
    merged = proposal.get("merged")
    status = {"proposal": proposal.get("id"), "merged": merged}
    if not group["coverage"]:
        return dict(status, action="No immediate repair")
    if group["head_value"] in group["affected_values"]:
        base = head
        action = "Review source fix" if not merged else "Repair source regression"
    elif group["head_value"] == group["fixed"]:
        action = "Roll out fixed source"
        base = proposal.get("base") or next(
            row["history"][-1]["revision"] for row in group["assets"] if row["repair"]
        )
    else:
        return dict(status, action="Reconcile source before proposing a fix")
    name, _, field = location(target)
    before = data["snapshots"][base]
    after = candidate(data, key, base)
    verify(data, key, base, after)
    diff = "".join(
        unified_diff(
            canonical(before[name]).decode().splitlines(True),
            canonical(after[name]).decode().splitlines(True),
            "a/" + name,
            "b/" + name,
        )
    )
    expected = (
        f"{target} {field} becomes {group['fixed']}. "
        "Other projected settings stay unchanged. Verify each deployment separately."
    )
    return dict(
        status,
        action=action,
        base=base,
        file=name,
        diff=diff,
        expected=expected,
        check="Apply the patch at the base revision and run the single-field check. "
        "Confirm the built artifact and refresh each affected asset.",
        source_check="passed",
    )
