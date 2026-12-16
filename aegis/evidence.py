"""Read a narrow, typed projection of authorized evidence. Never echo raw inputs."""

import hashlib
import json
import re
from datetime import datetime, timezone

LOCK = "package-lock.json"
INFRA = "infrastructure.json"
ID = r"[A-Za-z][A-Za-z0-9.-]{0,39}"
PACKAGE = rf"(?:node_modules/(?:@{ID}/)?{ID}/)*node_modules/(?:@{ID}/)?{ID}"
RESOURCE = rf"bucket\.{ID}"
SHA = r"[a-f0-9]{40}"
DIGEST = r"sha256:[a-f0-9]{64}"
SECRET = re.compile(
    r"(?i)(?:gh[pousr]_|github_pat_|sk-|AKIA|ASIA|xox[baprs]-|bearer|password|secret|token|private.key)"
)


class Invalid(ValueError):
    """Only static diagnostics may cross the CLI boundary."""


def require(condition, reason="unexpected evidence shape"):
    if not condition:
        raise Invalid(reason)


def matches(pattern, value):
    require(isinstance(value, str) and re.fullmatch(pattern, value), "invalid identifier or value")
    if pattern not in (DIGEST, SHA):
        require(not SECRET.search(value), "sensitive identifier rejected")


def exact(obj, fields):
    require(isinstance(obj, dict) and set(obj) == set(fields.split()), "unexpected fields")


def timestamp(value):
    matches(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value)
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def canonical(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def artifact(revision, files):
    envelope = canonical({"revision": revision, "files": files})
    return "sha256:" + hashlib.sha256(envelope).hexdigest()


def unique(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, "duplicate JSON key")
        obj[key] = value
    return obj


def read(path):
    try:
        with path.open("rb") as stream:
            content = stream.read(8_000_001)
        require(len(content) <= 8_000_000, "input exceeds 8 MB")
        data = json.loads(content, object_pairs_hook=unique)
        validate(data)
        return data
    except Invalid:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
        raise Invalid("malformed bundle or missing reference") from None


def location(target):
    if target.startswith("node_modules/"):
        return LOCK, "packages", "version"
    return INFRA, "resources", "access"


def value_of(snapshot, target):
    name, group, field = location(target)
    return snapshot[name][group].get(target, {}).get(field)


def check_value(target, value):
    if target.startswith("node_modules/"):
        matches(r"[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}", value)
    else:
        require(value in ("shared", "limited", "blocked"), "invalid access value")


def check_files(files):
    # Only these canonical records can ever become part of a generated diff.
    exact(files, f"{LOCK} {INFRA}")
    exact(files[LOCK], "name lockfileVersion packages")
    matches(ID, files[LOCK]["name"])
    require(files[LOCK]["lockfileVersion"] == 3)
    exact(files[INFRA], "resources")
    for filename, group, field, pattern in [
        (LOCK, "packages", "version", PACKAGE),
        (INFRA, "resources", "access", RESOURCE),
    ]:
        for target, obj in files[filename][group].items():
            matches(pattern, target)
            exact(obj, field)
            check_value(target, obj[field])


def validate(data):
    require(type(data["schema"]) is int and data["schema"] == 1, "unsupported schema")
    matches(f"{ID}/{ID}", data["repository"])
    cutoff = timestamp(data["as_of"])
    require(type(data["max_age_hours"]) is int and 1 <= data["max_age_hours"] <= 8760)
    snapshots, artifacts = data["snapshots"], data["artifacts"]
    require(data["head"] in snapshots)
    for rev, files in snapshots.items():
        matches(SHA, rev)
        check_files(files)
    for digest, rev in artifacts.items():
        matches(DIGEST, digest)
        require(artifact(rev, snapshots[rev]) == digest, "artifact and snapshot do not agree")

    rules, assets = data["advisories"], data["assets"]
    require(len({key.casefold() for key in rules}) == len(rules), "ambiguous advisory IDs")
    for key, rule in rules.items():
        matches(ID, key)
        target = rule["target"]
        matches(PACKAGE if target.startswith("node_modules/") else RESOURCE, target)
        require(type(rule["impact"]) is int and 1 <= rule["impact"] <= 10)
        require(isinstance(rule["affected"], list) and rule["affected"])
        require(rule["fixed"] not in rule["affected"])
        for value in [rule["fixed"], *rule["affected"]]:
            check_value(target, value)
    for name, asset in assets.items():
        matches(ID, name)
        require(asset["tier"] in ("production", "staging"))
        require(asset["access"] in ("readable", "denied"))
        scope = asset["scope"]
        require(
            isinstance(scope, list)
            and scope
            and set(scope) <= rules.keys()
            and len(scope) == len(set(scope))
        )
    for key, proposal in data["proposals"].items():
        matches(ID, proposal["id"])
        rule = rules[key]
        require(
            value_of(snapshots[proposal["base"]], rule["target"]) in rule["affected"],
            "proposal base does not show an affected value",
        )
        if "merged" in proposal:
            require(
                value_of(snapshots[proposal["merged"]], rule["target"]) == rule["fixed"],
                "claimed merge lacks the fix",
            )

    seen = set()
    for group in ("observations", "reports", "decisions"):
        require(isinstance(data[group], list))
        for record in data[group]:
            name = record["asset"]
            asset = assets[name]
            matches(DIGEST, record["digest"])
            if group != "decisions":
                require(timestamp(record["at"]) <= cutoff, "future observation or report")
            if group == "observations":
                identity = (group, name, record["at"])
                for target, fact in record["facts"].items():
                    require(target in {rules[k]["target"] for k in asset["scope"]})
                    if "absent" in fact:
                        exact(fact, "absent")
                        require(fact["absent"] is True)
                    else:
                        check_value(target, fact["value"])
                        for field in ("used", "exposed"):
                            if field in fact:
                                require(type(fact[field]) is bool)
            else:
                key = record["advisory"]
                require(key in asset["scope"], "out-of-scope claim")
                if group == "reports":
                    matches(ID, record["id"])
                    matches(ID, record["scanner"])
                    matches(SHA, record["revision"])
                    matches(
                        PACKAGE if record["target"].startswith("node_modules/") else RESOURCE,
                        record["target"],
                    )
                    require(record["state"] in ("open", "closed"))
                    identity = (group, record["id"])
                else:
                    require(record["kind"] in ("suppressed", "accepted-risk"))
                    timestamp(record["until"])
                    identity = (group, name, key, record["digest"])
            require(identity not in seen, "ambiguous or duplicate record")
            seen.add(identity)
