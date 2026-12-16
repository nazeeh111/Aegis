"""Self-contained read-only report. All evidence is pre-rendered for offline use."""

from base64 import b64encode
from hashlib import sha256
from html import escape
from importlib.resources import files

from .evidence import timestamp
from .review import category, describe, guidance

ICONS = {
    "branch": "M6 3v12m0 0a3 3 0 1 0 0 6 3 3 0 1 0 0-6Zm0 0c0-6 12-1 12-9m0 0a2.5 2.5 0 1 0 0-5 2.5 2.5 0 1 0 0 5Z",
    "box": "M3 7l9-5 9 5v10l-9 5-9-5Zm0 0 9 5 9-5m-9 5v10M7.5 4.5l9 5",
    "server": "M3 3h18v7H3Zm0 11h18v7H3ZM7 6h1m-1 11h1",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
    "download": "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    "check": "m5 12 4 4L19 6",
    "chevron": "m9 5 7 7-7 7",
    "warn": "m12 3 10 17H2ZM12 9v4m0 3v.1",
    "diff": "M7 3v18M2 8h10m2 8h8",
    "adjust": "M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7Zm6 10h4v4h-4Z",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0Zm-9-5v5l4 2",
    "copy": "M9 9h11v12H9ZM4 15V3h11",
}


def icon(name):
    return f'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="{ICONS[name]}"/></svg>'


def date(value):
    return timestamp(value).strftime("%d %b %Y · %H:%M UTC")


def short(group):
    return group["target"].removeprefix("node_modules/")


def status(row):
    labels = {
        "missing observation": "Not observed",
        "inaccessible": "Inaccessible",
        "reopened": "Reopened",
    }
    state = row["state"]
    label = labels.get(state, state.capitalize())
    if row["policy"]:
        label += " · " + row["policy"]
    return f'<span class="status {category(row)}">{label}</span>'


def copy(value):
    return f'<code>{value}</code><button type="button" data-copy class="js copy" aria-label="Copy {value[:12]}">{icon("copy")}</button>'


def history(row):
    events = []
    for event in reversed(row["history"]):
        events.append(f"""<li><b>{date(event["at"])}</b> · {event["finding"]}
          <div>Resolved {event["resolved"] or "unknown"} · Observed {event["observed"] or "—"}
          · Present {flag(event["present"])} · Used {flag(event["used"])} · Exposed {flag(event["exposed"])}</div>
          <div>Revision {copy(event["revision"]) if event["revision"] else "unlinked"}</div>
          <div>Artifact {copy(event["digest"])}</div></li>""")
    treatment = f"<p>{row['policy']} until {date(row['until'])}</p>" if row["policy"] else ""
    return f"""<div class="trace"><strong>{guidance(row)}</strong>{treatment}
       <p>{row["tier"].capitalize()} · Relevance {row["relevance"]:g} · Confidence {row["confidence"]:g}</p>
       <ol>{"".join(events)}</ol></div>"""


def flag(value):
    return {True: "Yes", False: "No", None: "Unknown"}[value]


def fact(label, value):
    symbol = {True: icon("check"), False: "×", None: "–"}[value]
    return f'<span class="fact f{value}" title="{label} · {flag(value)}"><i>{label}</i><span class="sr">{flag(value)}</span>{symbol}</span>'


def asset_row(row):
    last = row["history"][-1] if row["history"] else {}
    flags = "".join(
        fact(label, last.get(key))
        for label, key in [
            ("Match", "matches"),
            ("Present", "present"),
            ("Used", "used"),
            ("Exposed", "exposed"),
        ]
    )
    return f"""<details class="asset" data-kind="{category(row)}" data-asset="{row["asset"]}">
    <summary class="grid"><b>{icon("chevron")}{row["asset"]}</b>{status(row)}
    <span class="rev"><code>{(last.get("revision") or "—")[:8]}</code>
    <small>{last.get("observed") or ("Absent" if last.get("present") is False else "Unknown")}</small></span>
    {flags}<strong>{row["points"]:g}</strong></summary>{history(row)}</details>"""


def deployments(group):
    order = {"act": 0, "gap": 1, "defer": 2, "clear": 3}
    rows = sorted(
        group["assets"],
        key=lambda r: (order[category(r)], r["state"] != "reopened", -r["points"], r["asset"]),
    )
    options = "".join(
        f'<option value="{k}">{label}</option>'
        for k, label in [
            ("", "All deployments"),
            ("act", "Needs action"),
            ("gap", "Visibility gaps"),
            ("clear", "Verified clear"),
            ("defer", "Deferred"),
        ]
    )
    return f"""<div data-view="deployments">
      <div class="between controls"><h3>Deployment evidence <small>{len(rows)}</small></h3>
      <select class="js" aria-label="Filter assets for {group["id"]}">{options}</select></div>
      <div class="ledger"><div class="grid labels"><span>Deployment</span><span>Status</span>
      <span>Revision</span><span>Match</span><span>Present</span><span>Used</span><span>Exposed</span><span>Points</span></div>
      {"".join(asset_row(r) for r in rows)}</div>
      <p class="empty" {"hidden" if rows else ""}>No deployments in this view.</p>
      <p class="legend">Expand a deployment to trace its artifacts. Match compares the resolved source value to the advisory.
      ✓ Yes &nbsp; × No &nbsp; – Unknown. Stale rows show historical evidence.</p></div>"""


def patch(group):
    change = group["change"]
    if "diff" not in change:
        return ""
    code = "\n".join(
        f'<span class="{"plus" if line.startswith("+") else "minus" if line.startswith("-") else ""}">{escape(line)}</span>'
        for line in change["diff"].splitlines()
    )
    merged = change["action"] == "Roll out fixed source"
    note = (
        "Reference only. The source already contains this fix. Verify the built artifact and roll it out to the remaining deployments."
        if merged
        else "Check compatibility and configuration intent before approving this change."
    )
    return f"""<section data-view="patch"><div class="between controls"><h3>Review patch</h3>
      <a class="button" href="./{group["id"]}.patch" download>{icon("download")} Save diff</a></div>
      <p>{note}</p><p>{change["expected"]}</p><p>Base {copy(change["base"])}</p>
      <pre>{code}</pre><h3>Check the projected files</h3>
      <p>The in-memory check passed. Use a tree with this isolated change applied at the base above.
      Replace BUNDLE and TREE with your evidence file and the projected directory.</p>
      <div class="command">{copy(f"python3 -m aegis BUNDLE --check {group['id']} TREE")}</div>
      <p>Run your application checks separately. This check never closes a deployment finding.</p></section>"""


def scanner(group, result):
    items = []
    for r in result["reports"]:
        if r["advisory"] == group["id"]:
            items.append(f"""<details class="claim"><summary>{icon("chevron")} <b>{r["id"]} · {r["scanner"]}</b>
                {r["asset"]} · {r["state"]} · {r["link"]}</summary>
                <p>{date(r["at"])} · {r["target"]} · {r["resolved"] or "unresolved"}</p>
                <div>Revision {copy(r["revision"])}</div><div>Artifact {copy(r["digest"])}</div></details>""")
    return f"""<section data-view="scanners"><h3>Scanner evidence</h3>
        <p>{len(group["reports"])} of {len(items)} reports match this cause in source. Duplicates contribute no extra points.
        Only fresh deployment evidence can clear an earlier finding.</p>{"".join(items)}</section>"""


def pipeline(group):
    change = group["change"]
    rows = group["assets"]
    counts = {k: sum(category(r) == k for r in rows) for k in ("act", "clear", "gap", "defer")}
    segments = "".join(
        f'<span class="{k}" style="flex:{n}"></span>' for k, n in counts.items() if n
    )
    labels = " · ".join(
        f"{counts[k]} {txt}"
        for k, txt in [
            ("act", "to fix"),
            ("clear", "clear"),
            ("gap", "unknown"),
            ("defer", "deferred"),
        ]
        if counts[k]
    )
    proposal = change["proposal"] or ("Local diff" if "diff" in change else "None")
    merge = change["merged"]
    return f"""<div class="pipeline">
       <div>{icon("diff")}<div>Proposal<strong>{proposal}</strong></div></div>
       <div>{icon("branch")}<div>Merge<strong title="{merge or "No recorded merge"}">{merge[:8] if merge else "Unverified"}</strong></div></div>
       <div>{icon("box")}<div>At head<strong>{group["head_value"] or "Unknown"}</strong></div></div>
       <div class="distribution"><span>Deployments</span><div class="segments">{segments}</div>
       <span>{labels or "No deployments in scope"}</span></div></div>"""


def panel(group, result):
    key = group["id"]
    count = sum(r["advisory"] == key for r in result["reports"])
    names = [r["asset"] for r in group["assets"] if r["repair"]]
    targets = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")
    action = group["change"]["action"]
    if not names and any(r["needs_evidence"] for r in group["assets"]):
        action = "Resolve missing evidence before deciding"
    if names:
        action = (
            ("Still affected" if action == "Roll out fixed source" else "Needs action")
            + " · "
            + targets
        )
    tabs = [("deployments", "Deployments"), ("scanners", f"Scanners ({count})")]
    if "diff" in group["change"]:
        tabs.insert(1, ("patch", "Patch & checks"))
    buttons = "".join(f'<button data-mode="{value}">{label}</button>' for value, label in tabs)
    rank = f"Priority {group['rank']}" if group["rank"] else "Unranked"
    return f"""<article id="repair-{key}" data-repair="{key}">
      <div class="meta"><span>{rank}</span> {key} <i></i> Impact {group["impact"]}/10 <i></i> {group["score"]:g} points</div>
      <h2>{describe(group)}</h2><p class="lead">{action}</p>
      <p class="target"><code>{group["target"]}</code> &nbsp; {", ".join(group["affected_values"])} → {group["fixed"]}</p>
      {pipeline(group)}
      <div class="modes js">{buttons}<button data-mode="priority">{icon("adjust")} Test ranking</button></div>
      {deployments(group)}{patch(group)}{scanner(group, result)}
      </article>"""


def queue(groups):
    maximum = max([1] + [g["score"] for g in groups])
    items = []
    for group in groups:
        key = group["id"]
        names = " ".join(r["asset"] for r in group["assets"])
        detail = f"{group['coverage']} to fix" if group["rank"] else "No action"
        items.append(f"""<a href="#repair-{key}" data-find="{key} {group["target"]} {names}">
        <span>{group["rank"] or "–"}</span><div><b>{short(group)}</b><small>{key} · {detail}</small>
        <i style="width:{100 * group["score"] / maximum:.2f}%"></i></div><strong>{group["score"]:g}</strong></a>""")
    return "".join(items)


def simulation(groups):
    chart, choices = [], []
    for g in groups:
        key = g["id"]
        chart.append(f"""<div data-base="{g["score"]}" data-key="{key}">
            <b>{short(g)}</b><span><i></i></span><output>{g["score"]:g}</output></div>""")
        for n in g["sensitivity"]:
            delta = round(n["score"] - g["score"], 2)
            choices.append(f"""<label><input type="checkbox" data-target="{key}" data-for="{n["asset"]}" data-delta="{delta}">
               <span><b>{key} · {n["asset"]}</b> {n["evidence"]}</span><strong>{delta:+g}</strong></label>""")
    return f"""<section class="simulation" id="priority">
      <div class="between"><h2>Test the ranking</h2><button class="button js" data-reset>Reset</button></div>
      <p>Impact × the sum of confidence × relevance for each actionable deployment.
         Exposure counts as 1, use as 0.8 and presence as 0.6. Staging counts half as much as production.</p>
      <p>Select one or more assumptions. Only one can apply per repair and deployment. The evidence, exports and repair queue stay unchanged.</p>
      <div class="chart">{"".join(chart)}</div><strong role="status"></strong>
      <h3>What evidence would change the order?</h3>
      <div class="choices">{"".join(choices) or "No pending scenarios."}</div></section>"""


def attention(groups, gaps):
    title = "Visibility gaps" if gaps else "Risk & suppression"
    key = "gaps" if gaps else "exceptions"
    rows = []
    for g in groups:
        for r in g["assets"]:
            if not (r["needs_evidence"] if gaps else r["policy"]):
                continue
            treatment = f"Until {date(r['until'])}" if r["policy"] else ""
            rows.append(f"""<div class="attention"><div class="between"><a href="#repair-{g["id"]}" data-jump="{r["asset"]}">
              {g["id"]} · {short(g)} / {r["asset"]} {icon("chevron")}</a>{status(r)}</div>
              <p>{guidance(r)} {treatment}</p></div>""")
    link = f'<a href="#{key}">{icon("warn" if gaps else "clock")}{title} <strong>{len(rows)}</strong></a>'
    return (
        link,
        f'<section id="{key}"><h2>{title}</h2>{"".join(rows) or "No pending items."}</section>',
    )


def difference(result):
    prior = result.get("comparison")
    if not prior:
        return "", ""
    changes = []
    scores = [
        f"<span><b>{g['id']}</b> {prior['scores'][g['id']]:g} → {g['score']:g} pts</span>"
        for g in result["groups"]
        if g["id"] in prior["scores"] and g["score"] != prior["scores"][g["id"]]
    ]
    for row in prior["changes"]:
        before, after = row["before"], row["after"]
        a, b = before["state"], after["state"]
        detail = f"{a} → {b}"
        if a == b:
            detail = f"{b} · evidence changed"
            if before.get("until") != after.get("until"):
                detail = f"{b} · exception deadline changed"
        fields = []
        labels = {"at": "Observed at", "until": "Exception deadline"}
        for key in (
            "at",
            "until",
            "policy",
            "treatment",
            "tier",
            "matches",
            "observed",
            "present",
            "used",
            "exposed",
            "digest",
            "points",
        ):
            x, y = before.get(key), after.get(key)
            if x != y:
                fields.append(
                    f"<p>{labels.get(key, key.capitalize())} · <code>{x if x is not None else '—'}</code> → <code>{y if y is not None else '—'}</code></p>"
                )
        changes.append(f"""<details class="claim"><summary>{icon("chevron")} <b>{row["id"]} · {row["asset"]}</b>
                        {detail}</summary>{"".join(fields)}</details>""")
    link = f'<a href="#changes">{icon("diff")} Snapshot changes <strong>{len(changes)}</strong></a>'
    return (
        link,
        f"""<section id="changes"><h2>Snapshot changes</h2>
    <p>{date(prior["as_of"])} → {date(result["as_of"])}</p>
    <h3>First repair · {prior["first"] or "none"} → {result["first"] or "none"}</h3>
    <div class="score-changes">{"".join(scores)}</div>
    <p>Each snapshot is scored separately. Leaving scope never counts as a closure.</p>
    {"".join(changes) or "No deployment evidence changed."}</section>""",
    )


def render(result, tour=None):
    groups = result["groups"]
    controls = ""
    if tour:
        controls = f"""<div class="switch"><span>Demo</span>
        <a href="{"../index.html" if tour == "relay" else "./index.html"}" aria-current="{str(tour == "harbor").lower()}">Harbor</a>
        <a href="{"./index.html" if tour == "relay" else "./relay/index.html"}" aria-current="{str(tour == "relay").lower()}">Relay</a></div>"""
    extras = [difference(result), attention(groups, True), attention(groups, False)]
    style = files("aegis").joinpath("report.css").read_text(encoding="utf-8")
    script = files("aegis").joinpath("report.js").read_text(encoding="utf-8")
    digest = b64encode(sha256(script.encode()).digest()).decode()
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'">
    <title>Aegis · {result["repository"]}</title><style>{style}</style>
    <header><div class="brand"><svg viewBox="0 0 32 36" aria-hidden="true"><path fill="currentColor" d="M16 1 31 7v10c0 8-9 15-15 18C10 32 1 25 1 17V7Z"/>
    <path fill="#fff" d="M16 6 26 24h-5l-5-10-5 10H6z"/><circle fill="#83e4bd" cx="16" cy="24" r="2.5"/></svg>Aegis</div>
    <div class="repo">{icon("branch")}{result["repository"]} <code>{result["head"][:8]}</code></div>
    {controls}<details class="exports"><summary>{icon("download")} Export</summary>
       <div><a href="./plan.md" download>Repair plan · Markdown</a>
       <a href="./evidence.json" download>Evidence · JSON</a></div></details></header>
    <main><aside><details class="queue" open><summary><h1>Repair queue</h1>{icon("chevron")}</summary>
    <label class="search js">{icon("search")}<input type="search" placeholder="Find repair or asset" aria-label="Search repairs and assets"><kbd>/</kbd></label>
    <nav>{queue(groups)}</nav><p class="nohits" hidden>No matching repairs</p></details>
    <div class="tools">{"".join(x[0] for x in extras)}<a href="#priority">{icon("adjust")} Test ranking</a></div>
    <div class="cutoff"><span>Evidence cutoff</span> <time>{date(result["as_of"])}</time> <span>{result["max_age_hours"]} h window</span></div></aside>
    <div class="content">{"".join(panel(g, result) for g in groups) or "<p>No advisories in scope.</p>"}
    {"".join(x[1] for x in extras)}{simulation(groups)}</div></main>
    <div class="toast" role="status" hidden></div><script>{script}</script></html>"""
