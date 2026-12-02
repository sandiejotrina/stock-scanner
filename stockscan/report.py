"""Daily snapshot of the dashboard as one HTML document, for archiving (Google Drive converts it to a Doc).

    python -m stockscan.report            writes output/snapshot-<date>.html and prints the path
"""

import html
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
SITE_URL = "https://sandiejotrina.github.io/stock-scanner/"


def _read(name, default):
    try:
        return json.loads((DATA / name).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def e(x) -> str:
    return html.escape("" if x is None else str(x))


HL = "#FFF59D"  # Google Docs keeps this as a yellow highlight
NEW = f'<span style="background-color:{HL}"><b>NEW</b></span> '


def _previous(path: str, day: str, root: Path = ROOT):
    """The file as it was in the last daily brief before `day` (what the previous snapshot showed), or None."""
    try:
        sha = subprocess.run(["git", "log", "-1", "--format=%H", "--grep=^Daily brief ", f"--before={day} 00:00 -0700"],
                             cwd=root, capture_output=True, text=True, timeout=20).stdout.strip()
        if not sha:
            return None
        out = subprocess.run(["git", "show", f"{sha}:site/data/{path}"], cwd=root, capture_output=True, text=True, timeout=20)
        return json.loads(out.stdout) if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None


def table(cols: list[tuple[str, str]], rows: list[dict]) -> str:
    """Rows with a truthy "_new" get a yellow background and a NEW tag (plus "_note") on the ticker."""
    if not rows:
        return "<p><i>Nothing on the last run.</i></p>"
    head = "".join(f"<th>{e(label)}</th>" for _, label in cols)
    body = ""
    for r in rows:
        cells = [e(r.get(k)) for k, _ in cols]
        style = ""
        if r.get("_new"):
            style = f' style="background-color:{HL}"'
            at = next((i for i, (k, _) in enumerate(cols) if k == "ticker"), 0)
            cells[at] = NEW + cells[at] + (f" <i>({e(r['_note'])})</i>" if r.get("_note") else "")
        body += f"<tr{style}>" + "".join(f"<td{style}>{c}</td>" for c in cells) + "</tr>"
    return f'<table border="1" cellpadding="4" cellspacing="0"><tr>{head}</tr>{body}</table>'


def principle_parts(p) -> tuple[str, str]:
    """A brief's principle is {"text", "applied"}; some briefs write it as one string. Accept both."""
    if isinstance(p, dict):
        return p.get("text") or "", p.get("applied") or ""
    return str(p or ""), ""


def act_today_html(a: dict | None, brief: dict | None = None) -> list[str]:
    """The market gate, then Act today and Get ready, before anything else, with the brief's desk check."""
    if not a:
        return []
    notes = {n.get("ticker"): n for n in (brief or {}).get("trade_cards") or []}
    g = a.get("gate") or {}
    out = []
    if a.get("todo"):
        def todo_line(i):
            n = notes.get(i.get("ticker")) if i.get("kind") == "decide" else None
            text = f"{i['ticker']}: the desk check says {n.get('decision')}. {n.get('why')}" if n else i["text"]
            return f"<li>{e(text)}</li>"
        out += ["<h2>Today's to-do</h2>", "<ol>" + "".join(todo_line(i) for i in a["todo"]) + "</ol>"]
    out += [f"<h2>Market gate: {e(str(g.get('color', 'n/a')).upper())}</h2>", f"<p><b>{e(g.get('text'))}</b> "
           f"{e(' '.join(g.get('why') or []))}</p>", f"<h2>Act today</h2><p>{e(a.get('summary'))} "
           f"Data as of the {e(a.get('as_of'))} close.</p>"]
    def card(c):
        if c.get("kind") == "alert":
            return f"<li><b>{e(c['ticker'])}</b> ({e(c['setup'])}): {e(c['action'])}</li>"
        plan = (f"buy point {e(c.get('trigger'))}, zone {e(c.get('zone_low'))} to {e(c.get('zone_high'))}"
                if c.get("kind") == "long" else
                f"trigger {e(c.get('trigger'))}, stop {e(c.get('stop'))} ({e(c.get('risk_pct'))}%), "
                f"targets {e(c.get('target_2r'))} and {e(c.get('target_3r'))}, hold {e(c.get('hold'))}")
        blocked = f" <b>Blocked:</b> {e(' '.join(c['blocked']))}" if c.get("blocked") else ""
        if n := notes.get(c["ticker"]):
            blocked += (f" <b>Desk check: {e(n.get('decision'))}.</b> {e(n.get('why'))}"
                        + (f" Chart (TradingView): {e(n.get('chart_read'))}" if n.get("chart_read") else ""))
        return (f"<li><b>{e(c['ticker'])}</b>, {e(c['setup'])}: {e(c['action'])}{blocked}<br>"
                f"Why: {e(c.get('evidence'))} Plan: {plan}. Option: {e((c.get('option') or {}).get('put'))} "
                f"Fundamentals: {e((c.get('fundamentals') or {}).get('summary'))}. "
                f"Earnings: {e(c.get('earnings') or 'no date found')}.</li>")
    out.append("<ul>" + "".join(card(c) for c in a.get("act") or []) + "</ul>" if a.get("act") else
               "<p>Nothing to act on today.</p>")
    if a.get("holding"):
        out += ["<h3>Breakouts holding above the old ceiling</h3>", "<ul>" + "".join(
            f"<li><b>{e(h['ticker'])}</b>: {e(h['what'])} {e(h['plan'])} Fundamentals {e(h.get('quality') or 'n/a')}.</li>"
            for h in a["holding"]) + "</ul>"]
    if a.get("ready"):
        out += ["<h3>Get ready (within 2% of a trigger)</h3>",
                "<ul>" + "".join(card(c) for c in a["ready"]) + "</ul>"]
    return out


def build(day: str | None = None, previous=_previous) -> str:
    """previous(path, day) returns that data file as of the last snapshot, for the NEW highlights."""
    meta = _read("meta.json", {})
    briefs = meta.get("briefs", [])
    day = day or (briefs[0] if briefs else date.today().isoformat())
    old = {name: previous(name, day) for name in
           ("lineup.json", "insiders.json", "congress.json", "verdicts.json", "setups.json")}
    have_old = any(v is not None for v in old.values())

    def seen(name, rows, key="ticker"):
        return {r.get(key) for r in rows} if old[name] is not None else None

    def mark(rows, before):
        # Before is None when there is no earlier snapshot: then nothing is marked new.
        return [{**r, "_new": before is not None and r.get("ticker") not in before} for r in rows]
    b = _read(f"briefs/{day}.json", None) or {}
    lineup = _read("lineup.json", [])[:15]
    market = _read("market.json", {})
    insiders = _read("insiders.json", {}).get("by_ticker", [])
    congress = _read("congress.json", {})
    setups = _read("setups.json", {})

    out = [f"<h1>Money Trail daily snapshot, {e(day)}</h1>",
           f'<p>Dashboard: <a href="{SITE_URL}">{SITE_URL}</a>. Data refreshed {e(meta.get("generated"))} UTC.</p>',
           "<p><b>Research, not advice.</b> AI assisted research. Free data can be late or wrong.</p>"]
    whats_new_at = len(out)  # filled in at the end, once every section knows what changed
    news = []
    out += act_today_html(_read("actions.json", None), b)

    if b:
        out += [f"<h2>Brief: {e(b.get('headline'))}</h2>",
                f"<p><b>Market:</b> {e(b.get('regime', {}).get('stance'))}. {e(b.get('summary'))}</p>"]
        vix = _read("vix.json", {})
        if vix.get("level") is not None:
            out.append(f"<p><b>VIX {e(vix['level'])} ({e(vix['zone'])}).</b> Higher than {e(vix['pct_1y'])}% of the past year, "
                       f"{e(vix.get('chg_1w'))}% in a week. <b>Puts:</b> {e(vix['puts'])} <b>Swing:</b> {e(vix['swing'])}</p>")
        cy = b.get("cycle")
        if cy:
            out += [f"<h3>Where we are in the cycle (Ray Dalio's framework)</h3>",
                    f"<p><b>Season:</b> {e(cy.get('quadrant'))}. {e(cy.get('quadrant_why'))}</p>",
                    f"<p><b>Short term debt cycle:</b> {e(cy.get('short_term_debt_cycle'))} <b>Long term:</b> {e(cy.get('long_term_debt_cycle'))} <b>Big cycle:</b> {e(cy.get('big_cycle'))}</p>",
                    f"<p><b style=\"color:#1a7f4b\">Tailwinds:</b> {e(' '.join(cy.get('tailwinds', [])))} <b style=\"color:#b42318\">Headwinds:</b> {e(' '.join(cy.get('headwinds', [])))}</p>"]
            out += [f"<p><b>{e(h.get('when'))}:</b> {e(h.get('what'))} Lesson: {e(h.get('lesson'))}</p>" for h in cy.get("history", [])]
            if cy.get("for_you"):
                out.append(f"<p style=\"background-color:#E3F3EA\"><b>Why it matters to you:</b> {e(cy['for_you'])}</p>")
            if cy.get("principle"):
                text, applied = principle_parts(cy["principle"])
                out.append(f"<p><b>Principle of the day:</b> \"{e(text)}\" {e(applied)}</p>")
        levels = b.get("regime", {}).get("levels", [])
        out.append(table([("name", "Level"), ("value", "Value"), ("change_1w", "1 week")], levels))
        inbox = b.get("inbox")
        if inbox:
            out.append(f"<h3>Your alerts, filtered ({e(inbox.get('kept', len(inbox.get('items', []))))} of "
                       f"{e(inbox.get('scanned', '?'))} market emails mattered)</h3>")
            items = [{**i, "priority": "Act" if i.get("priority") == "act" else "Watch",
                      "tickers": ", ".join(i.get("tickers", []))} for i in inbox.get("items", [])]
            out.append(table([("priority", "Priority"), ("tickers", "Tickers"), ("source", "Source"),
                              ("what", "What"), ("action", "Do")], items))
        acts = b.get("actions", {})
        out += ["<h3>What it means</h3>",
                f"<p><b>Swing:</b> {e(acts.get('swing'))}</p>",
                f"<p><b>Puts and covered calls:</b> {e(acts.get('options'))}</p>",
                f"<p><b>Long term:</b> {e(acts.get('long_term'))}</p>",
                "<h3>Signals</h3>"]
        for s in b.get("signals", []):
            out += [f"<h4>{e(s.get('title'))} ({e(s.get('category'))}, confidence {e(s.get('confidence'))})</h4>",
                    f"<p>{e(s.get('what_happened'))}</p>",
                    f"<p><b>So what:</b> {e(s.get('so_what'))}</p>",
                    *([f"<p style=\"background-color:#E3F3EA\"><b>Why it matters to you:</b> {e(s['for_you'])}</p>"] if s.get("for_you") else []),
                    f"<p><b style=\"color:#1a7f4b\">Bullish for:</b> {e(', '.join(s.get('beneficiaries', [])) or 'none named')}. "
                    f"<b style=\"color:#b42318\">Bearish for:</b> {e(', '.join(s.get('hurt', [])) or 'none named')}.</p>"]
        out += ["<h3>Calendar</h3>", table([("date", "Date"), ("event", "Event"), ("why_it_matters", "Why")], b.get("calendar", []))]

    rows = [{**r, "reasons": ", ".join(x["text"] for x in r["reasons"]),
             "themes": ", ".join(r["themes"]) if len(r["themes"]) <= 3 else f"{len(r['themes'])} themes",
             "chg_3m": (market.get(r["ticker"]) or {}).get("chg_3m")} for r in lineup]
    rows = mark(rows, seen("lineup.json", (old["lineup.json"] or [])[:15]))
    if new := [r["ticker"] for r in rows if r["_new"]]:
        news.append(f"New on the Lineup top 15: {', '.join(new)}")
    out += ["<h2>Lineup: top 15</h2>",
            table([("score", "Score"), ("ticker", "Ticker"), ("name", "Company"), ("reasons", "Why"),
                   ("chg_3m", "3 mo %"), ("themes", "Themes")], rows)]

    clusters = [r for r in insiders if r.get("cluster") or r.get("themes")][:10]
    clusters = mark(clusters, seen("insiders.json", (old["insiders.json"] or {}).get("by_ticker", [])))
    if new := [r["ticker"] for r in clusters if r["_new"]]:
        news.append(f"New insider buying: {', '.join(new)}")
    out += ["<h2>Insider buying: clusters and theme names</h2>",
            table([("ticker", "Ticker"), ("company", "Company"), ("insiders", "Insiders"), ("top_role", "Most senior"),
                   ("total_value", "Total $"), ("last_trade", "Last trade")], clusters)]

    con = [{**r, "buyers": ", ".join(r["buyers"]), "leaders": ", ".join(r["leaders"])}
           for r in congress.get("by_ticker", []) if r.get("leaders") or r.get("net_buyers", 0) > 0][:10]
    con = mark(con, seen("congress.json", (old["congress.json"] or {}).get("by_ticker", [])))
    if new := [r["ticker"] for r in con if r["_new"]]:
        news.append(f"New Congress buying: {', '.join(new)}")
    out += [f"<h2>Congress: net buying (source: {e(', '.join(congress.get('sources', [])) or 'none')})</h2>",
            table([("ticker", "Ticker"), ("buyers", "Bought"), ("leaders", "Leader"), ("buy_amount_min", "At least $"),
                   ("last_filed", "Filed")], con)]

    verdicts = _read("verdicts.json", {})
    old_v = old["verdicts.json"]
    names = {t: places[0].get("name", "") for t, places in _read("tickers.json", {}).items() if places}
    def vrows(kind):
        rows = []
        for t, v in sorted(verdicts.items()):
            if v.get("verdict") == kind and v.get("zone"):
                was = (old_v.get(t) or {}).get("verdict") if old_v is not None else kind
                rows.append({"ticker": t, "name": names.get(t, ""), "price": v.get("price"),
                             "zone": f"{v['zone']['low']} to {v['zone']['high']}",
                             "fair": f"{v['fair']['low']} to {v['fair']['high']}", "put": v.get("put_strike_idea"),
                             "_new": was != kind, "_note": f"was {was}" if was and was != kind else ""})
        rows.sort(key=lambda r: not r["_new"])  # changes first, so the cap never hides them silently
        return rows
    vcols = [("ticker", "Ticker"), ("name", "Company"), ("price", "Price"), ("zone", "Buy zone"),
             ("fair", "Fair value"), ("put", "Put strike idea")]
    buy_now = vrows("Buy zone now")
    if new := [r["ticker"] for r in buy_now if r["_new"]]:
        news.append(f"Moved into the buy zone: {', '.join(new)}")
    def vsection(title, rows, cap=10):
        """At most `cap` rows so the Drive copy stays readable; changed names that do not fit are listed by name."""
        shown, rest = rows[:cap], rows[cap:]
        extra = [r["ticker"] for r in rest if r["_new"]]
        html_ = [f"<h2>{e(title)}</h2>", table(vcols, shown)]
        if extra:
            html_.append(f'<p><span style="background-color:{HL}">Also new here: {e(", ".join(extra))}</span></p>')
        if rest:
            html_.append(f"<p><i>{len(rest)} more on the dashboard.</i></p>")
        return html_
    out += vsection("Long term verdicts: in the buy zone now", buy_now)
    out += vsection("Long term verdicts: accumulate on pullback", vrows("Accumulate on pullback"))
    out += vsection("Long term verdicts: right price, wait for the chart", vrows("Buy zone, wait for the chart"))

    old_setups = old["setups.json"] or {}
    swing = mark(setups.get("swing", []), seen("setups.json", old_setups.get("swing", [])))
    swing = [{**r, "smart_txt": "; ".join(("Buying: " if x["tone"] == "up" else "Selling: ") + x["text"] for x in r.get("smart", [])) or "none found"} for r in swing]
    csp = mark(setups.get("csp", []), seen("setups.json", old_setups.get("csp", [])))
    if new := [r["ticker"] for r in swing if r["_new"]]:
        news.append(f"New swing setups: {', '.join(new)}")
    if old["setups.json"] is not None:
        gone = sorted({r["ticker"] for r in old_setups.get("swing", [])} - {r["ticker"] for r in swing})
        if gone:
            news.append(f"Dropped off the swing list: {', '.join(gone)}")
    if new := [r["ticker"] for r in csp if r["_new"]]:
        news.append(f"New put setups from the scanner: {', '.join(new)}")
    ideas = mark(setups.get("csp_ideas", []), seen("setups.json", old_setups.get("csp_ideas", [])))
    if new := [r["ticker"] for r in ideas if r["_new"]]:
        news.append(f"New puts suggested by the brief: {', '.join(new)}")

    out += ["<h2>Swing setups</h2>",
            table([("ticker", "Ticker"), ("price", "Price"), ("entry", "Entry"), ("stop", "Stop"), ("risk_pct", "Risk %"),
                   ("target_2r", "Target 2R"), ("up_down_vol", "Up/down vol"), ("breakout_volume", "Breakout needs"),
                   ("volume_note", "Volume check"), ("smart_txt", "Smart money"), ("earnings", "Earnings")], swing),
            "<h2>Cash secured puts</h2>",
            table([("ticker", "Ticker"), ("expiration", "Expiry"), ("strike", "Strike"), ("premium", "Premium"),
                   ("annualized_pct", "Annualized %"), ("breakeven", "Breakeven"), ("earnings", "Earnings")], csp),
            "<h2>Put ideas from the brief</h2>",
            table([("ticker", "Ticker"), ("status", "Status"), ("expiration", "Expiry"), ("strike", "Strike"),
                   ("premium", "Premium"), ("annualized_pct", "Annualized %"), ("breakeven", "Breakeven"),
                   ("earnings", "Earnings"), ("why", "Why")], ideas)]

    theme_news = [t for t in _read("themes.json", []) if t.get("new")]
    for c in [c for c in _read("countries.json", []) if c.get("new")]:
        theme_news.append({"name": f"World, {c['country']}", "latest_change": c.get("latest_change")})
    for t in theme_news:
        what = (t.get("latest_change") or {}).get("what", "New theme")
        news.append(f"Theme update, {t['name']}: {what}")

    if not have_old and not theme_news:
        box = "<p><i>No earlier snapshot to compare with, so nothing is marked new today.</i></p>"
    elif news:
        box = ("<ul>" + "".join(f'<li><span style="background-color:{HL}">{e(n)}</span></li>' for n in news) + "</ul>"
               f"<p><i>Rows marked {NEW}in the tables below are new since the last snapshot.</i></p>")
    else:
        box = "<p>No changes to the lists since the last snapshot.</p>"
    out[whats_new_at:whats_new_at] = [f'<h2><span style="background-color:{HL}">What\'s new today</span></h2>', box]

    return "<html><body>" + "\n".join(out) + "</body></html>"


if __name__ == "__main__":
    day = sys.argv[1] if len(sys.argv) > 1 else None
    doc = build(day)
    path = ROOT / "output" / f"snapshot-{day or 'latest'}.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(doc)
    print(path)
