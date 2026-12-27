"""Backtest every swing setup type the trade cards use, the way the cards would have shown them.

For each stock and each trading day, run the same buy point code on the chart as it stood that day (no look ahead).
When a card would have said "Act today" (a ready trigger, the stock beating the S&P 500 over 3 months, a stop
no wider than MAX_STOP_PCT, 12%), take the trade:
- fill at that day's close;
- a loss when a later low touches the stop (a gap under it fills at the open);
- a win when a later close reaches the 2R target (2 x the trigger minus the stop, over the trigger);
- otherwise out at the close after 40 sessions (the playbook's hard time stop).
R is measured from the fill. One trade per stock per setup at a time. Each trade records the market gate color that
day, so the results show whether the gate keeps you out of losers.

Limits, said plainly: the stock list is today's, so names that went bust are missing (survivorship bias makes
results look better). Earnings dates are not known historically, so the earnings rule is not applied. Slippage and
commissions are ignored.

    python -m stockscan.setup_backtest            download 5 years and write research/setup_backtests.json
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .actions import MAX_STOP_PCT, plan_levels
from .buypoints import buy_points
from .gate import market_gate
from .retest import bottom_retest

ROOT = Path(__file__).resolve().parent.parent
WINDOW = 260
TIME_STOP = 40
MIN_TRADES = 20


def simulate(df: pd.DataFrame, i: int, fill: float, stop: float, target: float) -> dict:
    risk = fill - stop
    o, h, l, c = (df[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    end = min(len(df) - 1, i + TIME_STOP)
    for j in range(i + 1, end + 1):
        if l[j] <= stop:
            out = min(o[j], stop)
            return {"result": "loss", "r": round((out - fill) / risk, 2), "days": j - i}
        if c[j] >= target:
            return {"result": "win", "r": round((c[j] - fill) / risk, 2), "days": j - i}
    if end == len(df) - 1 and end - i < TIME_STOP:
        return {"result": "open", "r": round((c[end] - fill) / risk, 2), "days": end - i}
    return {"result": "time", "r": round((c[end] - fill) / risk, 2), "days": end - i}


def points_on(window: pd.DataFrame, only_retest: bool = False) -> tuple[list[dict], float | None]:
    """The swing points a card would see on this chart: the buy point setups plus the bottom retest."""
    if only_retest:
        from .indicators import atr
        a = float(atr(window).iloc[-1])
        rt = bottom_retest(window)
        return ([rt] if rt else []), (a if a == a else None)
    bp = buy_points(window)
    rt = bottom_retest(window)
    return bp["points"] + ([rt] if rt else []), bp.get("atr14")


def trades_for(args) -> list[dict]:
    t, df, spy_ret63, gates, *rest = args
    only_retest = bool(rest and rest[0])
    close = df["Close"]
    ret63 = close / close.shift(63) - 1
    busy_until: dict[str, int] = {}
    out = []
    for i in range(WINDOW, len(df) - 1):
        d = df.index[i]
        rs = ret63.iloc[i] - spy_ret63.get(d, np.nan)
        if not rs > 0:
            continue
        try:
            points, a = points_on(df.iloc[i - WINDOW:i + 1], only_retest)
        except Exception:
            continue
        for p in points:
            if p["kind"] == "Long term" or not p.get("ready"):
                continue
            setup = p["setup"]
            if busy_until.get(setup, -1) >= i:
                continue
            price = float(close.iloc[i])
            trigger, stop, risk_pct, _ = plan_levels(p, price, a)
            if risk_pct is None or risk_pct > MAX_STOP_PCT or price <= stop:
                continue
            target = trigger + 2 * (trigger - stop)
            if price >= target or price > trigger * 1.05:
                continue  # past the target or more than 5% over the trigger: the card says do not chase
            sim = simulate(df, i, price, stop, target)
            busy_until[setup] = i + sim["days"]
            out.append({"ticker": t, "date": str(d.date()), "setup": setup, "gate": gates.get(d, "unknown"),
                        "risk_pct": risk_pct, "trigger": round(trigger, 2), "stop": round(stop, 2),
                        "target": round(target, 2), "fill": round(price, 2), "why": p.get("why"), **sim})
    return out


def gate_series(spy: pd.DataFrame, qqq: pd.DataFrame, vix: pd.Series | None) -> dict:
    out = {}
    for i in range(WINDOW, len(spy)):
        d = spy.index[i]
        v = float(vix.get(d)) if vix is not None and d in vix.index else None
        q = qqq.loc[:d] if qqq is not None else None
        out[d] = market_gate(spy.iloc[:i + 1], q, v)["color"]
    return out


def stats(trades: list[dict]) -> dict | None:
    done = [x for x in trades if x["result"] != "open"]
    if not done:
        return None
    r = np.array([x["r"] for x in done])
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    return {"trades": len(done), "win_rate": round(float((r > 0).mean()), 3),
            "hit_target": round(sum(x["result"] == "win" for x in done) / len(done), 3),
            "avg_r": round(float(r.mean()), 2), "median_r": round(float(np.median(r)), 2),
            "profit_factor": round(float(gains / losses), 2) if losses > 0 else None,
            "avg_days": round(float(np.mean([x["days"] for x in done])), 1),
            "enough": len(done) >= MIN_TRADES}


def example(trade: dict, df: pd.DataFrame, before: int = 60, after: int = 10) -> dict:
    """One trade with the chart around it, small enough to draw on the Learn page."""
    i = df.index.get_loc(pd.Timestamp(trade["date"]))
    seg = df.iloc[max(0, i - before):min(len(df), i + trade["days"] + after + 1)]
    r2 = lambda xs: [round(float(x), 2) for x in xs]
    return {**{k: trade[k] for k in ("ticker", "date", "setup", "result", "r", "days", "trigger", "stop", "target",
                                      "fill", "gate", "why")},
            "bars": {"t": [str(x.date()) for x in seg.index], "o": r2(seg["Open"]), "h": r2(seg["High"]),
                     "l": r2(seg["Low"]), "c": r2(seg["Close"]), "v": [int(x) for x in seg["Volume"]]}}


def pick_examples(trades: list[dict], prices: dict) -> dict:
    """The most recent clean winner (hit the target) and loser (stopped out) for each setup type."""
    out = {}
    for s in sorted({x["setup"] for x in trades}):
        ts = sorted((x for x in trades if x["setup"] == s), key=lambda x: x["date"], reverse=True)
        picks = []
        for result in ("win", "loss"):
            hit = next((x for x in ts if x["result"] == result and x["ticker"] in prices), None)
            if hit:
                picks.append(example(hit, prices[hit["ticker"]]))
        out[s] = picks
    return out


def summarize(trades: list[dict], since: str, until: str, universe: int) -> dict:
    setups = sorted({x["setup"] for x in trades})
    by = {}
    for s in setups:
        ts = [x for x in trades if x["setup"] == s]
        by[s] = {"all": stats(ts), **{g: stats([x for x in ts if x["gate"] == g]) for g in ("green", "yellow", "red")},
                 "gate_allowed": stats([x for x in ts if x["gate"] == "green" or
                                        (x["gate"] == "yellow" and s in ("Base breakout", "Gap hold"))])}
    return {"as_of": date.today().isoformat(), "since": since, "until": until, "universe": universe,
            "rules": "Fill at the trigger close; stop on a low through it; win on a close at 2R; out after 40 sessions. "
                     f"Stocks beating the S&P 500 over 3 months, stops {MAX_STOP_PCT:g}% or less.",
            "caveats": "Today's stock list (survivorship bias flatters results). No earnings filter. No costs.",
            "by_setup": by, "overall": {"all": stats(trades), **{g: stats([x for x in trades if x["gate"] == g])
                                                                 for g in ("green", "yellow", "red")}}}


def run(prices: dict[str, pd.DataFrame], spy: pd.DataFrame, qqq: pd.DataFrame | None, vix: pd.Series | None,
        workers: int = 4, only_retest: bool = False) -> dict:
    gates = gate_series(spy, qqq, vix)
    spy_ret63 = (spy["Close"] / spy["Close"].shift(63) - 1).to_dict()
    jobs = [(t, df, spy_ret63, gates, only_retest) for t, df in prices.items() if len(df) > WINDOW + 50]
    trades = []
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(trades_for, jobs, chunksize=4):
            trades.extend(res)
    result = summarize(trades, str(spy.index[WINDOW].date()), str(spy.index[-1].date()), len(jobs))
    result["examples"] = pick_examples(trades, prices)
    return result, trades


def main() -> None:
    import yfinance as yf
    from .runner import load_universe
    from .site_data import load_themes, theme_index, tradable
    idx = theme_index(load_themes())
    us = sorted(set(load_universe()) | {t for t, pl in idx.items() if tradable(t, pl)})
    prices = {}
    for k in range(0, len(us), 100):
        batch = us[k:k + 100]
        raw = yf.download(batch, period="5y", interval="1d", group_by="ticker", auto_adjust=True, threads=True,
                          progress=False)
        for t in batch:
            try:
                df = raw[t].dropna(subset=["Close"])[["Open", "High", "Low", "Close", "Volume"]]
                if len(df) > WINDOW + 50:
                    prices[t] = df
            except KeyError:
                continue
    ix = yf.download(["SPY", "QQQ", "^VIX"], period="5y", interval="1d", group_by="ticker", auto_adjust=True,
                     progress=False)
    spy, qqq = (ix[s].dropna(subset=["Close"]) for s in ("SPY", "QQQ"))
    vix = ix["^VIX"]["Close"].dropna()
    result, _ = run(prices, spy, qqq, vix)
    (ROOT / "research" / "setup_backtests.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result["overall"], indent=1))


if __name__ == "__main__":
    main()
