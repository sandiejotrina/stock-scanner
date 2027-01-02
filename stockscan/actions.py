"""Act today, Get ready, Watching: what needs her attention, front and center.

Inputs are the buy points (every setup on every chart, each with a named setup type), the market gate, the long term
verdicts, fundamentals, insider and Congress buying, and the TradingView alert list. Rules from research/PLAYBOOK.md:

- Act today: a swing whose trigger fired on the last close (close over the trigger, volume rule met), a long term
  name at its buy point with a "Buy zone now" verdict, or a void alert whose level the close broke (delete the
  trigger alert, the setup is dead).
- Get ready: a swing within 2% under its trigger. Set an alert and check when it fires.
- Watching: everything else. Counted, not listed.
- The gate decides whether a triggered swing can be taken. A blocked card still shows, marked with the reason, so
  she sees it and the default is to pass.
- A swing needs leadership (beating the S&P 500 over 3 months), a stop no wider than 8%, a price of $15 or more
  and 500,000+ shares a day (her swing rules). Earnings inside the
  setup's hold blocks it.

Each card carries the trade plan (trigger, stop, 2R and 3R targets), the option version (a put strike at support and
a covered call strike at the 2R target), and a fundamentals check. Pure functions; earnings dates come in as a dict.
"""
from __future__ import annotations

import re

import math
from datetime import date

ACT_SWINGS = 5
ACT_LONG = 3
READY_MAX = 10
READY_PCT = 2.0
MAX_STOP_PCT = 12.0        # hard ceiling (2026-12-02): risk based sizing replaced the 6% cap; past 12% skip it
WIDE_STOP_PCT = 6.0        # over this the card says the size is smaller, not no
NO_EDGE_PF = 1.1           # a setup whose backtest profit factor is under 1.1 has no edge worth the risk
MIN_PRICE = 15.0          # her swing rules (settings.json): no swings under $15
MIN_AVG_VOLUME = 500_000  # or under 500,000 shares a day (CHEOY traded about 10,000, Dec 2026)
SWING_EARNINGS_DAYS = 14
PUT_DTE = 45


def strike_step(price: float) -> float:
    return 0.5 if price < 25 else 1.0 if price < 100 else 2.5 if price < 250 else 5.0


def strike_at_or_below(level: float) -> float:
    step = strike_step(level)
    return round(math.floor(level / step) * step, 2)


def strike_at_or_above(level: float) -> float:
    step = strike_step(level)
    return round(math.ceil(level / step) * step, 2)


def _k(x: float) -> str:
    """A strike as a broker shows it: 105, 23.5, 187.5."""
    return f"{x:g}"


def _days(d, today: date) -> int | None:
    try:
        return (date.fromisoformat(str(d)[:10]) - today).days
    except (TypeError, ValueError):
        return None


def fundamentals_check(t: str, f: dict | None, v: dict | None, smart: list[str]) -> dict:
    """Swing checklist (PLAYBOOK 5.1) on the data we have. Unknown lines are shown as unknown, not as passes."""
    f = f or {}

    def line(name, val, ok):
        return {"name": name, "value": val, "ok": None if val is None else bool(ok)}

    eg, rg = f.get("earnings_growth"), f.get("revenue_growth")
    q = (v or {}).get("quality") or {}
    lines = [
        line("EPS growth 25%+ (latest quarter, year over year)", None if eg is None else f"{round(100 * eg)}%",
             eg is not None and eg >= 0.25),
        line("Revenue growth 20%+", None if rg is None else f"{round(100 * rg)}%", rg is not None and rg >= 0.20),
        line("Operating margin positive", None if f.get("operating_margin") is None else
             f"{round(100 * f['operating_margin'])}%", (f.get("operating_margin") or 0) > 0),
        line("Long term quality checks (4 of 5)", f"{q['passed']} of {q['known']}" if q.get("known") else None,
             q.get("passed", 0) >= 4),
        {"name": "Insider or Congress buying", "value": "; ".join(smart) if smart else "none", "ok": bool(smart)},
    ]
    known = [x for x in lines if x["ok"] is not None]
    passed = sum(1 for x in known if x["ok"])
    return {"passed": passed, "known": len(known), "lines": lines,
            "summary": f"{passed} of {len(known)} known checks pass" + (" (strong)" if passed >= 4 else "")}


def _smart(t: str, insiders: dict, congress: dict) -> list[str]:
    out = []
    if (i := insiders.get(t)) and i.get("insiders"):
        out.append(f"{i['insiders']} insider{'s' if i['insiders'] > 1 else ''} bought "
                   f"(last {i.get('last_trade')})")
    if (c := congress.get(t)) and (c.get("net_buyers") or 0) > 0:
        out.append(f"{c['net_buyers']} member{'s' if c['net_buyers'] > 1 else ''} of Congress bought")
    return out


def _gate_block(setup: str, gate: dict) -> str | None:
    if not gate.get("swings"):
        return f"Market gate is {gate.get('color', 'red')}: no new swings."
    allowed = gate.get("setups")
    if isinstance(allowed, list) and setup not in allowed:
        return f"Market gate is {gate['color']}: only {' and '.join(allowed).lower()}s are allowed."
    return None


ATR_MIN, ATR_MAX = 2.0, 3.0  # her stop rule (2026-12-02): 2 to 3 ATR(14) under the entry; size by risk


def atr_stop(trigger: float, structure_stop: float, a: float | None) -> tuple[float, float | None, str]:
    """Put the stop 2 to 3 ATR(14) under the entry. Start from the setup's structure stop (under the base, flag or
    gap low): if it is closer than 2 ATR, move it down to 2 ATR (a normal day's noise would hit it); if it is further
    than 3 ATR, move it up to 3 ATR. Returns the stop, its distance in ATRs, and a plain note."""
    if not a or a != a or a <= 0:
        return structure_stop, None, "Structure stop (no ATR available)."
    lo, hi = trigger - ATR_MAX * a, trigger - ATR_MIN * a
    if structure_stop > hi:
        stop, note = hi, f"Moved down to 2 ATR: the structure stop ({round(structure_stop, 2)}) was inside normal daily noise."
    elif structure_stop < lo:
        stop, note = lo, f"Moved up to 3 ATR: the structure stop ({round(structure_stop, 2)}) was too far."
    else:
        stop, note = structure_stop, "Structure stop, already 2 to 3 ATR under the entry."
    return round(stop, 2), round((trigger - stop) / a, 1), note


def plan_levels(p: dict, price: float, a: float | None = None) -> tuple[float, float, float | None, float | None]:
    """Trigger, stop (in the 2 to 3 ATR band when ATR is known), stop width in % and distance under the trigger in %
    (None when at or over it). A pullback's trigger is the prior day's high, not the zone top."""
    trigger = p.get("trigger") or p["level"]
    stop = atr_stop(trigger, p["stop"], a)[0] if a else p["stop"]
    risk_pct = round(100 * (trigger - stop) / trigger, 1) if trigger > stop else None
    dist = round(100 * (trigger - price) / price, 1) if price < trigger else None
    return trigger, stop, risk_pct, dist


def backtest_label(ctx: dict) -> str:
    """'Backtest 2023 to 2026' from the file's own dates. The download is 5 years, but the first year only warms up
    the averages, so calling it a 5 year backtest overstated it."""
    since, until = str(ctx.get("backtest_since") or ""), str(ctx.get("backtest_until") or "")
    return f"Backtest {since[:4]} to {until[:4]}" if since[:4] and until[:4] else "Backtest"


def history_line(setup: str, ctx: dict) -> str | None:
    """The setup's backtest in one plain line: overall, and in markets with today's gate color."""
    h = (ctx.get("backtests") or {}).get(setup)
    if not h or not h.get("all"):
        return None
    a, color = h["all"], ctx["gate"].get("color")
    g = h.get(color) or {}
    line = (f"{backtest_label(ctx)}: {a['trades']} trades, {round(100 * a['win_rate'])}% made money, average {a['avg_r']}R, "
            f"profit factor {a.get('profit_factor')}.")
    if g.get("trades"):
        line += f" In {color} markets: {g['trades']} trades, average {g['avg_r']}R."
    if not a.get("enough"):
        line += " Under 20 trades: not proof of anything."
    return line


_CEILING_NOTE = re.compile(r"\s*The stop is [\d.]+% away, past the 12% ceiling\.")


def _status_for_stop(status: str, risk_pct: float | None) -> str:
    """buypoints.py judges the structure stop. The card uses the 2 to 3 ATR stop, which can pull it back inside the
    12% cap (EOG, 2026-12-29: structure 12.2%, card 6.8%). Drop the ceiling sentence then, so the text matches."""
    if risk_pct is not None and risk_pct <= MAX_STOP_PCT:
        return _CEILING_NOTE.sub("", status)
    return status


def swing_card(t: str, p: dict, price: float, ctx: dict, a: float | None = None) -> dict:
    trigger, stop, risk_pct, dist = plan_levels(p, price, a)
    _, stop_atr, stop_note = atr_stop(trigger, p["stop"], a)
    p = {**p, "risk_pct": risk_pct}
    risk = trigger - stop
    e_days = _days(ctx["earnings"].get(t), ctx["today"])
    blocks = []
    if g := _gate_block(p["setup"], ctx["gate"]):
        blocks.append(g)
    if e_days is not None and 0 <= e_days <= SWING_EARNINGS_DAYS:
        blocks.append(f"Earnings in {e_days} days, inside the hold.")
    if p["ready"] and (price >= trigger + 2 * (trigger - stop) or price > trigger * 1.05):
        blocks.append("Already too far over the trigger (past 5% or the 2R target): do not chase.")
    hist = (ctx.get("backtests") or {}).get(p["setup"]) or {}
    allh = hist.get("all") or {}
    if allh.get("enough") and ((allh.get("avg_r") or 0) <= 0 or (allh.get("profit_factor") or 0) < NO_EDGE_PF):
        blocks.append(f"This setup has no real edge in the {backtest_label(ctx).lower()} ({allh['trades']} trades, average "
                      f"{allh['avg_r']}R, profit factor {allh.get('profit_factor')}). Watch it, do not trade it.")
    if (p.get("risk_pct") or 99) > MAX_STOP_PCT:
        blocks.append(f"Stop is {p['risk_pct']}% away, past the 12% ceiling: too volatile to swing.")
    smart = _smart(t, ctx["insiders"], ctx["congress"])
    v = ctx["verdicts"].get(t)
    put_strike = strike_at_or_below(stop + 0.01)
    cc_strike = strike_at_or_above(trigger + 2 * risk)
    action = (f"Triggered: closed over {trigger}. Buy range up to {round(trigger * 1.05, 2)}." if p["ready"]
              else f"Set an alert at {trigger}. Buy only on {p.get('confirm', 'a close over it').rstrip('.').lower()}.")
    return {
        "ticker": t, "setup": p["setup"], "kind": "swing", "price": round(price, 2), "action": action,
        "status": _status_for_stop(p["status"], risk_pct), "evidence": p.get("why"), "confirm": p.get("confirm"),
        "hold": p.get("hold"),
        "trigger": trigger, "stop": stop, "risk_pct": p.get("risk_pct"), "stop_atr": stop_atr, "stop_note": stop_note,
        "structure_stop": p["stop"],
        "target_2r": round(trigger + 2 * risk, 2), "target_3r": round(trigger + 3 * risk, 2),
        "distance_pct": dist, "ready": bool(p["ready"]),
        "blocked": blocks, "rs_3m": ctx["market"].get(t, {}).get("vs_spy_3m"),
        "earnings": ctx["earnings"].get(t), "earnings_days": e_days,
        "option": {"put_strike": put_strike, "cc_strike": cc_strike,
                   "put": (f"Sell the {_k(put_strike)} put (at support), 30 to 45 days, delta {ctx['gate']['put_delta']}, "
                           "credit 1% of the strike or more, no earnings before expiry." if ctx["gate"].get("puts") else
                           f"No new puts while the gate is {ctx['gate'].get('color', 'red')}. When it opens: the {_k(put_strike)} put, at support."),
                   "cc": f"Covered call: the {_k(cc_strike)} call (the 2R target), 30 to 45 days, not across earnings."},
        "fundamentals": fundamentals_check(t, ctx["fundamentals"].get(t), v, smart),
        "verdict": (v or {}).get("verdict"),
        "history": history_line(p["setup"], ctx),
    }


def long_quality(v: dict, smart: list[str]) -> dict:
    """Long term cards use the verdict's 5 quality checks (a business to own for years), not the swing checklist."""
    q = v.get("quality") or {}
    lines = [{"name": k, "value": "yes" if ok else "no" if ok is False else None, "ok": ok}
             for k, ok in (q.get("checks") or {}).items()]
    lines.append({"name": "Insider or Congress buying", "value": "; ".join(smart) if smart else "none", "ok": bool(smart)})
    known = [x for x in lines[:-1] if x["ok"] is not None]
    passed = sum(1 for x in known if x["ok"])
    out = {"passed": passed, "known": len(known), "lines": lines,
           "summary": f"{passed} of {len(known)} long term quality checks pass" + (" (strong)" if passed == len(known) and passed >= 4 else "")}
    fair, px = (v.get("fair") or {}).get("mid"), v.get("price")
    if fair and px and fair > 2 * px:
        out["warning"] = (f"Fair value ({fair}) is more than twice the price ({px}). That usually means the earnings "
                          "estimate behind it is unreliable, not that the stock is a bargain. Check the numbers.")
        out["summary"] += ". Valuation looks unreliable"
    return out


def long_card(t: str, p: dict, price: float, ctx: dict) -> dict:
    v = ctx["verdicts"].get(t) or {}
    smart = _smart(t, ctx["insiders"], ctx["congress"])
    strike = strike_at_or_below(p["level"])
    e_days = _days(ctx["earnings"].get(t), ctx["today"])
    return {
        "ticker": t, "setup": "Long term buy point", "kind": "long", "price": round(price, 2),
        "action": f"Buy a first piece near {p['level']}. Add more only at the zone bottom ({p['zone_low']}).",
        "status": p["status"], "evidence": p.get("why"), "confirm": p.get("confirm"), "hold": p.get("hold"),
        "trigger": p["level"], "zone_low": p["zone_low"], "zone_high": p["zone_high"], "stop": p["stop"],
        "ready": True, "blocked": [], "verdict": v.get("verdict"), "verdict_reasons": v.get("reasons", []),
        "thesis_broken_if": v.get("thesis_broken_if"), "earnings": ctx["earnings"].get(t), "earnings_days": e_days,
        "option": {"put_strike": strike,
                   "put": f"Or get paid to wait: sell the {_k(strike)} put, 30 to 45 days"
                          + (f", delta {ctx['gate']['put_delta']}" if ctx["gate"].get("put_delta") else
                             " (gate is red: only if the S&P 500 is over its 200 day and VIX is over 30, delta 0.15 or less)")
                          + (". Earnings land before expiry: skip the put." if e_days is not None and 0 <= e_days <= PUT_DTE else ".")},
        "fundamentals": long_quality(v, smart),
        "rs_3m": ctx["market"].get(t, {}).get("vs_spy_3m"),
    }


def void_hits(alerts: list, last_close: dict) -> list[dict]:
    out = []
    for a in alerts or []:
        t, lvl, kind = str(a.get("ticker", "")).upper(), a.get("level"), str(a.get("kind", ""))
        c = last_close.get(t)
        if c is None or lvl is None:
            continue
        if "cross down" in kind and c < lvl:
            out.append({"ticker": t, "kind": "alert", "setup": "Void level broken", "price": round(c, 2),
                        "action": f"Closed at {round(c, 2)}, under the {lvl} void level: the setup is dead. "
                                  f"Delete its trigger alert. If you hold it, the stop rules apply.",
                        "trigger": lvl, "blocked": [], "ready": True})
    return out


RETEST_MAX = 25
RETEST_CHARTS = 12  # charts on the dashboard for the top 12


def retests(buypoints: dict, verdicts: dict, market: dict) -> list[dict]:
    """Bottom retests: fell 20%+, bounced, retested the low, held and turning up. A watch list until the backtest
    proves the setup; the trigger is a close over the neckline on 1.5x volume, the stop under the retest low."""
    out = []
    for t, row in (buypoints.get("by_ticker") or {}).items():
        p, price = row.get("retest"), row.get("price")
        if not p or not price or row.get("buyout_flag"):
            continue
        if price < MIN_PRICE or (row.get("avg_volume") or 0) < MIN_AVG_VOLUME:
            continue
        v = verdicts.get(t) or {}
        if v.get("verdict") in ("Avoid", "Buyout pending"):
            continue
        q = v.get("quality") or {}
        risk = round(100 * (price - p["stop"]) / price, 1)
        state = ("Confirmed" if p.get("ready") else "Extended" if price > p["level"] * 1.05
                 else "Over the neckline, light volume" if price > p["level"] else "Turning")
        out.append({"ticker": t, "price": price, "state": state, "neckline": p["level"], "stop": p["stop"],
                    "bottom": p["bottom"], "bottom_date": p["bottom_date"], "retest": p["retest"],
                    "retest_date": p["retest_date"], "drop_pct": p["drop_pct"], "risk_pct": risk,
                    "to_neckline_pct": round(100 * (p["level"] / price - 1), 1), "status": p["status"],
                    "quality": f"{q.get('passed')} of {q.get('known')}" if q.get("known") else "",
                    "verdict": v.get("verdict", ""), "rs": (market.get(t) or {}).get("vs_spy_3m")})
    order = {"Confirmed": 0, "Turning": 1, "Over the neckline, light volume": 2, "Extended": 3}
    out.sort(key=lambda r: (order[r["state"]], abs(r["to_neckline_pct"]), r["risk_pct"]))
    for r in out:
        r["too_wide"] = r["risk_pct"] > MAX_STOP_PCT  # the stop under the retest low breaks the 12% cap
    out.sort(key=lambda r: r["too_wide"])  # stable: names a stop can protect come first
    out = out[:RETEST_MAX]
    for r in [r for r in out if not r["too_wide"]][:RETEST_CHARTS]:  # a small chart: first low, retest, neckline
        if ch := ((buypoints["by_ticker"][r["ticker"]].get("retest") or {}).get("chart")):
            r["chart"] = ch
    return out


TURNING_PCT = 5.0
TURNING_MAX = 12
HEADS_UP_EARNINGS_DAYS = 7


def turning(buypoints: dict, verdicts: dict) -> list[dict]:
    """Quality names one step from a buyable chart: the chart is blocked (lower highs and lower lows, or under a
    falling 200 day) but the price is within 5% of the level that would repair it, or the price is right and only
    one chart check fails. This is where long term buys at good prices come from: the day the chart repairs."""
    out = []
    for t, row in (buypoints.get("by_ticker") or {}).items():
        v = verdicts.get(t) or {}
        q = v.get("quality") or {}
        if v.get("verdict") in ("Avoid", "Buyout pending") or q.get("known", 0) < 4 or q.get("passed", 0) < 4:
            continue
        if row.get("buyout_flag"):
            continue
        price, none = row.get("price"), row.get("none")
        failed = (v.get("chart") or {}).get("failed") or []
        if none and none.get("level") and price and price < none["level"]:
            dist = round(100 * (none["level"] - price) / price, 1)
            if dist <= TURNING_PCT:
                out.append({"ticker": t, "price": price, "level": none["level"], "dist_pct": dist,
                            "blocked_by": none["why"], "needs": none["change"], "verdict": v.get("verdict"),
                            "quality": f"{q['passed']} of {q['known']}", "zone": v.get("zone")})
        elif v.get("verdict") == "Buy zone, wait for the chart" and len(failed) == 1:
            out.append({"ticker": t, "price": price, "level": None, "dist_pct": 0.0,
                        "blocked_by": f"One chart check fails: {failed[0]}.",
                        "needs": "That one check to pass. The price is already in the buy zone.",
                        "verdict": v.get("verdict"), "quality": f"{q['passed']} of {q['known']}", "zone": v.get("zone")})
    return sorted(out, key=lambda r: r["dist_pct"])[:TURNING_MAX]


def heads_up(gate: dict, prev_gate: dict | None, earnings: dict, watch: dict[str, str], ranges: dict | None,
             verdicts: dict, today: date, check_news: list | None = None) -> list[dict]:
    """What to be aware of today, in one list: the gate changing, earnings within a week on names she is watching,
    and buy zone names that broke down on volume."""
    out = []
    if prev_gate and prev_gate.get("color") and prev_gate["color"] != gate.get("color"):
        out.append({"kind": "gate", "tone": "up" if gate["color"] == "green" else "down" if gate["color"] == "red" else "warn",
                    "text": f"The market gate changed from {prev_gate['color']} to {gate['color']}. {gate.get('text', '')}",
                    "tickers": []})
    soon = []
    for t, where in watch.items():
        d = _days(earnings.get(t), today)
        if d is not None and 0 <= d <= HEADS_UP_EARNINGS_DAYS:
            soon.append((d, t, where))
    for d, t, where in sorted(soon):
        out.append({"kind": "earnings", "tone": "warn", "tickers": [t],
                    "text": f"{t} reports earnings in {d} day{'s' if d != 1 else ''} ({earnings[t]}). It is on {where}. "
                            "No new swing entries before it, and no put that expires after it."})
    downs = (ranges or {}).get("breaks_down", []) + ((ranges or {}).get("after_drop") or {}).get("breaks_down", [])
    for x in check_news or []:
        out.append({"kind": "news", "tone": "warn", "tickers": [x["ticker"]],
                     "text": f"Check news on {x['ticker']}: {x['why']} It is kept off Act today until you confirm."})
    for b in downs:
        v = verdicts.get(b.get("ticker")) or {}
        # holding False means it already closed back inside the range: a failed break, not a warning (COO and
        # ACIW were flagged on 2026-12-04 while ranges.json called both failed breaks).
        if (b.get("confirmed") and b.get("holding") is not False
                and v.get("verdict") in ("Buy zone now", "Buy zone, wait for the chart")):
            out.append({"kind": "breakdown", "tone": "down", "tickers": [b["ticker"]],
                        "text": f"{b['ticker']} closed under its range ({b.get('level')}) on {b.get('rvol')}x volume. "
                                "A confirmed break down on a buy zone name: no new puts or buys until it closes back in the range."})
    return out


HOLD_MAX_ABOVE = 10.0   # % over the old ceiling: past this it ran away, the level is too far to be support
HOLD_MAX = 10
TODO_CHARTS = 5


def holding_breakouts(ranges: dict | None, buypoints: dict, verdicts: dict, market: dict) -> list[dict]:
    """Stocks that closed over a box or range and still hold above that old ceiling, which is now the floor.
    Many break out on light volume, so they never become Act today cards. The buy idea is a pullback that holds the
    old ceiling, or a close higher on 1.5x volume. Liquid, $15+ names only."""
    rows = list((ranges or {}).get("breaks_up", [])) + [
        {**r, "after_drop": True} for r in ((ranges or {}).get("after_drop") or {}).get("breaks_up", [])]
    seen, out = set(), []
    for r in rows:
        t = r.get("ticker")
        row = (buypoints.get("by_ticker") or {}).get(t) or {}
        price, level = row.get("price") or r.get("price"), r.get("level")
        if not t or t in seen or not price or not level or not r.get("holding"):
            continue
        if price < MIN_PRICE or (row.get("avg_volume") or 0) < MIN_AVG_VOLUME or row.get("buyout_flag"):
            continue
        above = round(100 * (price / level - 1), 1)
        if not 0 <= above <= HOLD_MAX_ABOVE:
            continue
        seen.add(t)
        v = verdicts.get(t) or {}
        q = v.get("quality") or {}
        stop = round(max(r.get("range_low") or 0, level * 0.97), 2)
        box = f"{r.get('range_low')} to {level}"
        out.append({
            "ticker": t, "price": price, "level": level, "above_pct": above, "range_low": r.get("range_low"),
            "broke_on": r.get("date"), "rvol": r.get("rvol"), "confirmed": bool(r.get("confirmed")),
            "after_drop": bool(r.get("after_drop")), "stop": stop,
            "setup": "Drop base breakout" if r.get("after_drop") else "Range breakout",
            "what": (f"Closed over its {box} {'box after a big drop' if r.get('after_drop') else 'range'} on "
                     f"{r.get('date')} on {r.get('rvol')}x volume ({'confirmed' if r.get('confirmed') else 'light, not confirmed'}). "
                     f"Now {above}% above the old ceiling at {level}."),
            "plan": (f"The old ceiling ({level}) should now act as the floor. Buy idea: a pullback that holds {level} "
                     f"and turns up, or a close higher on 1.5x volume. Stop under {stop}. Out if it closes back inside the box."),
            "quality": f"{q['passed']} of {q['known']}" if q.get("known") else None,
            "quality_ok": q.get("known", 0) >= 4 and q.get("passed", 0) >= 4,
            "verdict": v.get("verdict"), "rs_3m": (market.get(t) or {}).get("vs_spy_3m"),
        })
    # Confirmed breakouts first, then good businesses, then the ones sitting closest to their new floor.
    return sorted(out, key=lambda x: (not x["confirmed"], not x["quality_ok"], x["verdict"] == "Avoid",
                                      x["above_pct"]))[:HOLD_MAX]


def screen_status(found: dict, out: dict, buypoints: dict) -> dict:
    """Her screens' matches, each with where it stands on the dashboard. A match is a candidate only: it is an Act
    today card only when a setup fired and the rules and the gate allow it."""
    where = {}
    for tier, label in (("act", "Act today"), ("ready", "Get ready"), ("holding", "Breakout holding"), ("turning", "Turning")):
        for c in out.get(tier, []):
            where.setdefault(c["ticker"], {"tier": label, "blocked": c.get("blocked") or []})
    res = {}
    for name, rows in found.items():
        lst = []
        for r in rows:
            t = r["ticker"]
            row = (buypoints.get("by_ticker") or {}).get(t) or {}
            w = where.get(t)
            pts = row.get("points") or []
            if w:
                status = w["tier"] + (f" (blocked: {w['blocked'][0]})" if w["blocked"] else "")
            elif pts:
                p = min(pts, key=lambda x: x.get("distance_pct") if x.get("distance_pct") is not None else 99)
                status = f"{p.get('setup', p['kind'])}: {p['status']}"
            else:
                status = (row.get("none") or {}).get("why") or "No setup yet."
            liquid = (row.get("price") or 0) >= MIN_PRICE and (row.get("avg_volume") or 0) >= MIN_AVG_VOLUME
            lst.append({**r, "price": row.get("price"), "status": status, "tier": (w or {}).get("tier"),
                        "liquid": liquid})
        res[name] = sorted(lst, key=lambda x: (x["tier"] is None, not x["liquid"], x["ticker"]))
    return res


SCORE_WEIGHTS = {"edge": 0.20, "strength": 0.25, "group": 0.15, "volume": 0.10, "fundamentals": 0.10,
                 "smart_money": 0.10, "distance": 0.10}
TOP_N = 3


def _clamp(x: float) -> float:
    return max(0.0, min(100.0, x))


def idea_score(t: str, setup: str | None, distance: float, ctx: dict) -> tuple[int, dict]:
    """One score from 0 to 100 that ranks every idea the same way. Parts, each 0 to 100:
    setup edge (its backtest), strength (RS rating), group rank, buyers' volume, fundamentals, smart money,
    and how close it is to a buy (100 = triggered)."""
    m = ctx["market"].get(t) or {}
    bt = ((ctx.get("backtests") or {}).get(setup) or {}).get("all") or {}
    edge = _clamp((bt["avg_r"] + 0.05) / 0.35 * 100) if bt.get("avg_r") is not None else 50.0
    q = (ctx["verdicts"].get(t) or {}).get("quality") or {}
    fund = 100.0 * q["passed"] / q["known"] if q.get("known") else 50.0
    ins = ctx["insiders"].get(t) or {}
    con = ctx["congress"].get(t) or {}
    smart = 100.0 if ins.get("cluster") or "CEO" in str(ins.get("top_role", "")) else 70.0 if ins else \
        60.0 if (con.get("net_buyers") or 0) > 0 else 0.0
    udv = m.get("up_down_vol")
    vol = _clamp((udv - 0.8) / 0.8 * 100) if udv is not None else 50.0
    parts = {"edge": round(edge), "strength": m.get("rs_rating") or 50, "group": m.get("group_pct") or 50,
             "volume": round(vol), "fundamentals": round(fund), "smart_money": round(smart), "distance": round(_clamp(distance))}
    return round(sum(SCORE_WEIGHTS[k] * v for k, v in parts.items())), parts


def top_ideas(out: dict, ctx: dict) -> dict:
    """Every candidate on one ranked list: Act today, Get ready, Breakouts holding, Turning and screen matches.
    Actionable today and allowed come first, then the score. The page shows the top 3 and folds the rest."""
    ideas, seen = [], set()

    def add(t, label, setup, dist, card=None, extra=None, actionable=False):
        if t in seen or t == "EW":  # house rule: EW is never an idea
            return
        seen.add(t)
        score, parts = idea_score(t, setup, dist, ctx)
        m = ctx["market"].get(t) or {}
        blocked = (card or {}).get("blocked") or (extra or {}).get("blocked") or []
        ideas.append({"ticker": t, "label": label, "setup": setup, "score": score, "parts": parts,
                      "rs_rating": m.get("rs_rating"), "group": m.get("group"), "group_rank": m.get("group_rank"),
                      "actionable": actionable and not blocked, "blocked": blocked, "card": card, **(extra or {})})

    for c in out.get("act", []):
        if c.get("kind") != "alert":
            add(c["ticker"], "Act today", c["setup"], 100, c, actionable=True)
    for c in out.get("ready", []):
        add(c["ticker"], "Get ready", c["setup"], 100 - 25 * (c.get("distance_pct") or 0), c)
    gate_block = _gate_block("Range breakout", ctx["gate"])
    for h in out.get("holding", []):
        add(h["ticker"], "Breakout holding", h["setup"], 100 - 8 * h["above_pct"],
            extra={"plan": h["plan"], "what": h["what"], "level": h["level"], "stop": h["stop"],
                   "blocked": [gate_block] if gate_block else []})
    for r in out.get("turning", []):
        add(r["ticker"], "Turning", "Long term buy point", 100 - 15 * r["dist_pct"],
            extra={"plan": r["needs"], "what": r["blocked_by"], "level": r.get("level")})
    for name, rows in (out.get("screens") or {}).items():
        for r in rows:
            if r.get("liquid"):
                add(r["ticker"], f"Screen: {name.replace('Long Swing - ', '')}", None, 40,
                    extra={"plan": r["status"], "what": r["why"]})
    ideas.sort(key=lambda i: (not i["actionable"], bool(i["blocked"]), -i["score"]))
    return {"top": ideas[:TOP_N], "more": ideas[TOP_N:TOP_N + 15], "weights": SCORE_WEIGHTS}


def todo_list(out: dict, gate: dict) -> list[dict]:
    """Today's to-do list, in order. Each item is one concrete step: decide, check, open a chart, set an alert.
    The dashboard adds her journal's items on top (those live only in her browser)."""
    items = []
    color = gate.get("color")
    items.append({"kind": "market", "ticker": None,
                  "text": f"Market gate is {color}: {gate.get('text', '')}" + (
                      " " + "; ".join(w for ix in gate.get("indexes", [])[:1] for w in ix.get("watch", [])[:2]) + "."
                      if gate.get("indexes") else "")})
    for c in out.get("act", []):
        if c.get("kind") == "alert":
            items.append({"kind": "decide", "ticker": c["ticker"], "text": c["action"]})
        elif not c.get("blocked"):
            items.append({"kind": "decide", "ticker": c["ticker"],
                          "text": f"Decide on {c['ticker']} ({c['setup']}): {c['action']} Open the chart and check the last "
                                  f"candle closed strong before you place the order."})
    for h in out.get("heads_up", []):
        if h["kind"] != "gate":
            items.append({"kind": "check", "ticker": (h.get("tickers") or [None])[0], "text": h["text"]})
    charts = []
    for b in [b for b in out.get("holding", []) if b.get("quality_ok") and b.get("verdict") != "Avoid"][:3]:
        charts.append({"kind": "chart", "ticker": b["ticker"],
                       "text": f"Open {b['ticker']}: broke out of its box and is holding {b['above_pct']}% above the old "
                               f"ceiling ({b['level']}). Is that level holding as support? {b['plan']}"})
    for r in [r for r in out.get("turning", []) if r.get("level")][:2]:
        lvl = f"clear {r['level']}" if r.get("level") else "pass its last chart check"
        charts.append({"kind": "chart", "ticker": r["ticker"],
                       "text": f"Open {r['ticker']}: quality business ({r['quality']}) one step from a buyable chart. "
                               f"It needs to {lvl}. {r['needs']}"})
    items += charts[:TODO_CHARTS]
    alerts = [c for c in out.get("ready", []) if not any("no real edge" in b for b in c.get("blocked", []))][:3]
    for c in alerts:
        items.append({"kind": "alert", "ticker": c["ticker"],
                      "text": f"Alert: set one at {c['trigger']} on {c['ticker']} ({c['setup']}, {c.get('distance_pct')}% away)"
                              + (" for when the gate opens." if c.get("blocked") else ". It is a buy only on a close over it on 1.5x volume.")})
    return items


def summary_line(act: list, ready: list) -> str:
    free = sum(1 for c in act if not c.get("blocked"))
    blocked = len(act) - free
    out = f"{free} to act on today." if free else "Nothing to act on today."
    if blocked:
        out += f" {blocked} more triggered but blocked by the gate or a rule."
    return out + f" {len(ready)} getting close."


def build(buypoints: dict, gate: dict, verdicts: dict, market: dict, fundamentals: dict, insiders: list,
          congress: list, alerts: list, earnings: dict, today: date, as_of: str | None = None,
          backtests: dict | None = None) -> dict:
    ctx = {"gate": gate, "backtests": (backtests or {}).get("by_setup", {}),
           "backtest_since": (backtests or {}).get("since"), "backtest_until": (backtests or {}).get("until"), "verdicts": verdicts, "market": market, "fundamentals": fundamentals, "today": today,
           "earnings": earnings or {}, "insiders": {r["ticker"]: r for r in insiders or []},
           "congress": {r["ticker"]: r for r in congress or []}}
    act_sw, ready, act_lt = [], [], []
    watching = 0
    last_close = {}
    check_news = []
    for t, row in (buypoints.get("by_ticker") or {}).items():
        price = row.get("price")
        if price is None:
            continue
        last_close[t] = price
        if row.get("buyout_flag"):  # a possible buyout never becomes a trade card: check the news first
            if not row["buyout_flag"].startswith("Agreed buyout") and any(p.get("ready") or p["kind"] == "Long term" for p in row.get("points") or []):
                check_news.append({"ticker": t, "price": price, "why": row["buyout_flag"]})
            watching += len(row.get("points") or [])
            continue
        rs = market.get(t, {}).get("vs_spy_3m")
        for p in row.get("points") or []:
            if p["kind"] == "Long term":
                v = verdicts.get(t) or {}
                if p.get("ready") and p["status"].startswith("At the buy point") and v.get("verdict") == "Buy zone now":
                    act_lt.append(long_card(t, p, price, ctx))
                else:
                    watching += 1
                continue
            _, _, risk_pct, dist = plan_levels(p, price, row.get("atr14"))
            liquid = price >= MIN_PRICE and (row.get("avg_volume") or 0) >= MIN_AVG_VOLUME
            if not liquid:
                watching += 1
                continue
            leader = rs is not None and rs > 0
            stop_ok = risk_pct is not None and risk_pct <= MAX_STOP_PCT
            if not (leader and stop_ok):
                watching += 1
                continue
            in_play = p["kind"] != "Pullback" or p["status"].startswith("In the zone")
            if p.get("ready"):
                act_sw.append(swing_card(t, p, price, ctx, row.get("atr14")))
            elif in_play and dist is not None and dist <= READY_PCT:
                ready.append(swing_card(t, p, price, ctx, row.get("atr14")))
            else:
                watching += 1
    key = lambda c: (bool(c["blocked"]), -(c.get("rs_3m") or 0))
    act_sw.sort(key=key)
    ready.sort(key=lambda c: (bool(c["blocked"]), c.get("distance_pct") or 99))
    act_lt.sort(key=lambda c: -(c.get("rs_3m") or 0))
    def one_per_name(cards):
        seen, out = set(), []
        for c in cards:
            if c["ticker"] not in seen:
                seen.add(c["ticker"])
                c["also_fits"] = [x["setup"] for x in cards if x["ticker"] == c["ticker"] and x is not c]
                out.append(c)
        return out

    act_sw, ready, act_lt = one_per_name(act_sw), one_per_name(ready), one_per_name(act_lt)
    acting = {c["ticker"] for c in act_sw}
    ready = [c for c in ready if c["ticker"] not in acting]
    voids = void_hits(alerts, last_close)
    act = voids + act_sw[:ACT_SWINGS] + act_lt[:ACT_LONG]
    return {
        "as_of": as_of, "gate": gate, "act": act, "ready": ready[:READY_MAX],
        "more_triggered": [c["ticker"] for c in act_sw[ACT_SWINGS:]] + [c["ticker"] for c in act_lt[ACT_LONG:]],
        "more_ready": [c["ticker"] for c in ready[READY_MAX:]],
        "check_news": check_news,
        "watching": watching,
        "summary": summary_line(act, ready),
    }
