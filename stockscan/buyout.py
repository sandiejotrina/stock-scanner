"""Possible buyouts, flagged from the chart alone so they never become trade cards by accident.

A stock with an agreed buyout trades pinned just under the deal price: its chart looks calm and can pass every check,
but there is almost no upside left. Two signs:
- Weekly volatility under 0.8%: the standard deviation of the last 8 weekly (5 session) returns.
- A gap of 15% or more (open over the prior close) in the last 60 sessions, followed by flat trading: at least
  5 sessions since, all closes within 3% of each other.
- A tight band: the last 20 closes all within 1.5% of each other. This catches deals whose premium was too small
  for the gap rule (BILL, Dec 2026).
A flag means "Check news", not "this is a buyout". Pure functions, no network.

Known deals live in research/buyouts.json. apply_known_deals marks those names as agreed buyouts, so they never
become cards even when the chart rules miss them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WEEKLY_VOL_MAX = 0.008
GAP_MIN = 0.15
GAP_LOOKBACK = 60
FLAT_BAND = 0.03
FLAT_MIN_DAYS = 5
TIGHT_DAYS = 20
TIGHT_BAND = 0.015
AGREED = "Agreed buyout"


def weekly_vol(df: pd.DataFrame, weeks: int = 8) -> float | None:
    c = df["Close"]
    if len(c) < 5 * weeks + 1:
        return None
    wk = c.iloc[::-1].iloc[::5].iloc[::-1].tail(weeks + 1)  # one close every 5 sessions, ending today
    r = wk.pct_change().dropna()
    return float(np.std(r, ddof=1)) if len(r) >= 3 else None


def buyout_flag(df: pd.DataFrame) -> str | None:
    if len(df) < 60:
        return None
    v = weekly_vol(df)
    if v is not None and v < WEEKLY_VOL_MAX:
        return (f"Possible buyout: weekly moves have been tiny for 2 months ({round(100 * v, 2)}% volatility). "
                "A stock pinned like this often has an agreed deal. Check news before any trade.")
    o, c = df["Open"].to_numpy(), df["Close"].to_numpy()
    n = len(df)
    for i in range(n - 1, max(1, n - GAP_LOOKBACK) - 1, -1):
        gap = o[i] / c[i - 1] - 1
        if gap >= GAP_MIN:
            after = c[i:]
            if len(after) >= FLAT_MIN_DAYS and (after.max() / after.min() - 1) <= FLAT_BAND:
                return (f"Possible buyout: gapped up {round(100 * gap)}% on {df.index[i].date()} and has traded flat "
                        f"since (all closes within {round(100 * (after.max() / after.min() - 1), 1)}%). Check news.")
            break  # only the most recent big gap matters
    last = df["Close"].tail(TIGHT_DAYS)
    band = float(last.max() / last.min() - 1)
    if band <= TIGHT_BAND:
        return (f"Possible buyout: the last {TIGHT_DAYS} closes all sit within {round(100 * band, 1)}% of each other. "
                "A stock pinned like this often has an agreed deal. Check news before any trade.")
    return None


def apply_known_deals(buypoints: dict, deals: list[dict]) -> list[str]:
    """Mark names with an announced deal as agreed buyouts, in place. Returns the tickers marked."""
    rows, marked = buypoints.get("by_ticker") or {}, []
    for d in deals or []:
        t = (d.get("ticker") or "").upper()
        if t in rows:
            terms = f" at ${d['price']} a share" if d.get("price") else ""
            buyer = f" by {d['buyer']}" if d.get("buyer") else ""
            rows[t]["buyout_flag"] = (f"{AGREED}{terms}{buyer}. The deal price caps the upside, so this is not a setup.")
            marked.append(t)
    return marked
