"""Render the allowlisted result into a self-contained offline workbench."""

from html import escape
from importlib.resources import files


def flag(value):
    return {True: "Yes", False: "No", None: "—"}[value]


def history(row):
    lines = []
    for event in row["history"]:
        lines.append(f"""<li><b>{event["at"]}</b> · {event["finding"]}
          <br>Revision <code>{event["revision"] or "unlinked"}</code>
          <br>Artifact <code>{event["digest"]}</code>
          <br>Resolved {event["resolved"] or "—"} · Observed {event["observed"] or "—"}
          · Present {flag(event["present"])} · Used {flag(event["used"])} · Exposed {flag(event["exposed"])}</li>""")
    return "<ol>" + "".join(lines) + "</ol>" if lines else "No observation available."


def asset_row(row):
    current = row["history"][-1] if row["history"] else {}
    policy = f" · {row['policy']} until {row['until']}" if row["policy"] else ""
    kind = "gap" if row["needs_evidence"] else "act" if row["repair"] else "settled"
    if row["policy"] == "accepted-risk":
        kind = "defer"
    flags = "".join(
        f"<td>{flag(current.get(k))}</td>" for k in ("matches", "present", "used", "exposed")
    )
    return f"""<tr class="{kind}"><td><details><summary>{row["asset"]}</summary>
    <div class="trace">{row["tier"]} · Relevance {row["relevance"]} · Confidence {row["confidence"]}
    {history(row)}</div></details></td>
    <td class="state">{row["state"]}{policy}</td><td><code>{(current.get("revision") or "—")[:8]}</code></td>
    {flags}<td>{row["points"]:g}</td></tr>"""


def review(group):
    change = group["change"]
    if "diff" not in change:
        return ""
    diff = "\n".join(
        f'<span class="{"plus" if line.startswith("+") else "minus" if line.startswith("-") else ""}">{escape(line)}</span>'
        for line in change["diff"].splitlines()
    )
    return f"""<details class="fold"><summary>Review patch and checks</summary>
      <p>{change["expected"]}</p><p>Base <code>{change["base"]}</code></p>
      <pre>{diff}</pre><p>{change["check"]}</p>
      <p>In-memory source check passed · <a href="./{group["id"]}.patch" download>Save patch</a></p>
      <code>python3 -m aegis BUNDLE --check {group["id"]} TREE</code></details>"""


def panel(group, result):
    key, change = group["id"], group["change"]
    target = group["target"].removeprefix("node_modules/")
    rows = "".join(asset_row(row) for row in group["assets"])
    notes = "".join(
        f"""<li>{n["evidence"]} on <b>{n["asset"]}</b> → {n["score"]:g} points,
                      {"rank " + str(n["rank"]) if n["rank"] else "off queue"}</li>"""
        for n in group["sensitivity"]
    )
    reports = "".join(
        f"""<li><b>{r["id"]} · {r["scanner"]} · {r["asset"]}</b> · {r["state"]} · {r["at"]}
        <br>{r["link"]} · {r["target"]} · {r["resolved"] or "—"}
        <br><code>{r["revision"]}<br>{r["digest"]}</code></li>"""
        for r in result["reports"]
        if r["advisory"] == key
    )
    rollout = ", ".join(r["asset"] for r in group["assets"] if r["repair"])
    return f"""<article id="repair-{key}">
      <div class="meta">{key} &nbsp; / &nbsp; Impact {group["impact"]} of 10 &nbsp; / &nbsp; {group["score"]:g} points</div>
      <h2>{target}</h2><p class="action">{change["action"]}{" · " + rollout if rollout else ""}</p>
      <p><code>{group["target"]}</code> &nbsp; {", ".join(group["affected_values"])} → {group["fixed"]}</p>
      <div class="steps"><div>Proposal<strong>{change["proposal"] or ("Local diff" if "diff" in change else "None")}</strong></div>
        <div>Merge<strong>{(change["merged"] or "Unverified")[:10]}</strong></div>
        <div>At head<strong>{group["head_value"] or "Unknown"}</strong></div>
        <div>Needs action<strong>{group["coverage"]} of {len(group["assets"])}</strong></div></div>
      <div class="heading"><h3>Deployment evidence</h3><label>Show <select aria-label="Filter assets for {key}">
        <option value="">All assets</option><option value="act">Needs action</option>
        <option value="gap">Visibility gaps</option><option value="settled">Verified clear</option>
        <option value="defer">Deferred</option></select></label></div>
      <div class="table"><table><thead><tr><th>Asset</th><th>Status</th><th>Revision</th><th>Match</th>
        <th>Present</th><th>Used</th><th>Exposed</th><th>Points</th></tr></thead><tbody>{rows}</tbody></table></div>
      <p class="empty" hidden>No assets in this view.</p>
      <p class="hint">Expand an asset for its artifact history. A dash means unknown. Stale rows show the last observation.</p>
      {review(group)}
      <details class="fold" open><summary>What could change the ranking?</summary>
        <ul>{notes or "<li>No pending evidence in this scope.</li>"}</ul>
        <p class="hint">Each scenario changes one asset and holds other repairs constant.</p></details>
      <details class="fold"><summary>Scanner evidence · {len(group["reports"])} matched source</summary>
      <ol>{reports or "<li>No scanner claims.</li>"}</ol></details>
    </article>"""


def render(result):
    groups = result["groups"]
    maximum = max([1] + [g["score"] for g in groups])
    links = "".join(
        f"""<a href="#repair-{g["id"]}"><span>{g["rank"] or "–"}</span><div>
      <b>{g["target"].removeprefix("node_modules/")}</b><small>{g["id"]} · {g["coverage"]} to act on</small>
      <i style="width:{100 * g["score"] / maximum:.1f}%"></i></div><strong>{g["score"]:g}</strong></a>"""
        for g in groups
    )
    gaps = [
        f"{r['asset']} · {g['id']} ({r['state']})"
        for g in groups
        for r in g["assets"]
        if r["needs_evidence"]
    ]
    body = "".join(panel(g, result) for g in groups)
    style = files("aegis").joinpath("report.css").read_text(encoding="utf-8")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
    <title>Aegis · {result["repository"]}</title><style>{style}</style>
    <header><b>Aegis</b><span>{result["repository"]} &nbsp; / &nbsp; {result["head"][:10]}</span>
    <time>{result["as_of"]} · {result["max_age_hours"]}h window</time></header>
    <main><aside><h1>Repair order</h1><nav>{links}</nav>
    <details class="fold"><summary>How scores work</summary>
    <p>Impact × sum of confidence × relevance across actionable deployments.
    Exposed 1, used 0.8, present 0.6. Production 1, staging 0.5.</p>
    <p>Accepted risk defers action. Suppression leaves priority intact. Gaps contribute zero.</p></details>
    <h3>Visibility gaps · {len(gaps)}</h3><ul>{"".join("<li>" + g + "</li>" for g in gaps)}</ul>
    <h3>Maintainer decisions</h3><p>Approve compatibility and configuration changes. Choose rollout order.
    Refresh missing records and review exceptions before expiry.</p>
    <a href="./evidence.json" download>Save evidence JSON</a></aside>
    <section>{body or "<p>No advisory evidence in scope.</p>"}</section></main>
    <script>
    const articles = [...document.querySelectorAll('article')];
    function selectRepair() {{
      const chosen = articles.find(a => '#' + a.id === location.hash) || articles[0];
      for (const item of articles) item.hidden = item !== chosen;
      document.querySelectorAll('nav a').forEach(link => {{
        link.setAttribute('aria-current', String(link.hash === '#' + chosen.id));
      }});
    }}
    window.addEventListener('hashchange', selectRepair);
    selectRepair();
    document.querySelectorAll('select').forEach(menu => menu.onchange = () => {{
      const panel = menu.closest('article');
      const rows = [...panel.querySelectorAll('tbody tr')];
      rows.forEach(row => row.hidden = !!menu.value && !row.classList.contains(menu.value));
      panel.querySelector('.empty').hidden = rows.some(row => !row.hidden);
    }});
    </script></html>"""
