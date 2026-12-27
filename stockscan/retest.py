"""Bottom retest: a stock that fell hard, bounced, came back to test the low, held it, and is turning up.

The rules, in numbers:
- The bottom: the lowest low of the last 160 sessions, at least 20% under the highest high of the year before it.
- The retest: the lowest low of the last 30 sessions (not counting the last 2), at least 10 sessions after the
  bottom, no more than 3% under the bottom and no more than 10% over it.
- The bounce between them: a high (the neckline) at least 8% over the bottom, with the retest at least 7% under it.
- Holding: no low since the retest under it.
Buy a close over the neckline on 1.5x the 50 day volume. Stop just under the retest low.
A close over the neckline is the classic double bottom confirmation; before that the stock is only "turning".

Pure functions, no network. Same point shape as the other setups.
"""
from __future__ import annotations

import pandas as pd

from .patterns import _point, _r, _status, _vol50

SETUP = "Bottom retest"
LOOKBACK = 160
DROP_MIN = 0.20
RETEST_WINDOW = 30
GAP_MIN_DAYS = 10
UNDERCUT_MAX = 0.03
OVER_MAX = 0.10
BOUNCE_MIN = 0.08
PULLBACK_MIN = 0.07


def bottom_retest(df: pd.DataFrame) -> dict | None:
    if len(df) < LOOKBACK + 60:  # the year before the bottom is whatever history is left, at least 60 sessions
        return None
    low, high, close, vol = df["Low"], df["High"], df["Close"], df["Volume"]
    n = len(df)
    w0 = n - LOOKBACK
    i1 = w0 + int(low.iloc[w0:].to_numpy().argmin())
    bottom = float(low.iloc[i1])
    prior_high = float(high.iloc[max(0, i1 - 252):i1].max()) if i1 > 0 else None
    if not prior_high or bottom > prior_high * (1 - DROP_MIN):
        return None
    r0, r1 = max(n - RETEST_WINDOW, i1 + GAP_MIN_DAYS), n - 2  # the retest comes at least 10 sessions after the bottom
    if r1 - r0 < 1:
        return None
    i2 = r0 + int(low.iloc[r0:r1].to_numpy().argmin())
    retest = float(low.iloc[i2])
    if i2 - i1 < GAP_MIN_DAYS:
        return None
    if not bottom * (1 - UNDERCUT_MAX) <= retest <= bottom * (1 + OVER_MAX):
        return None
    if float(low.iloc[i2 + 1:].min()) < retest:
        return None
    neck = float(high.iloc[i1 + 1:i2].max())
    if neck < bottom * (1 + BOUNCE_MIN) or retest > neck * (1 - PULLBACK_MIN):
        return None
    price = float(close.iloc[-1])
    if price <= retest:
        return None
    v50 = _vol50(df)
    rvol = float(vol.iloc[-1]) / v50 if v50 else None
    status, ready = _status(price, neck, rvol)
    held = round(100 * (retest / bottom - 1), 1)
    held_txt = f"{held}% over" if held >= 0 else f"{-held}% under"
    drop = round(100 * (1 - bottom / prior_high))
    return _point("Breakout", SETUP, neck, retest - 0.01, status, ready, price,
                  f"Fell {drop}% to {_r(bottom)} on {df.index[i1].date()}, bounced to {_r(neck)}, then retested at "
                  f"{_r(retest)} on {df.index[i2].date()} ({held_txt} the first low) and held.",
                  f"A close over the neckline {_r(neck)} on 1.5x volume.", "2 to 6 weeks",
                  bottom=_r(bottom), bottom_date=str(df.index[i1].date()), retest=_r(retest),
                  retest_date=str(df.index[i2].date()), drop_pct=drop, chart=_chart(df, i1, i2))


CHART_BEFORE = 15   # sessions shown before the first low
CHART_MAX = 180     # most sessions a dashboard chart shows


def _chart(df: pd.DataFrame, i1: int, i2: int) -> dict:
    """Daily bars from a little before the first low to today, for the dashboard's small chart. Only the top of the
    retest list carries it into actions.json; buypoints.json drops it to stay small."""
    n = len(df)
    s = max(0, i1 - CHART_BEFORE, n - CHART_MAX)
    part = df.iloc[s:]
    col = lambda c: [round(float(x), 2) for x in part[c]]
    return {"t": [str(d.date()) for d in part.index], "o": col("Open"), "h": col("High"), "l": col("Low"),
            "c": col("Close"), "bottom_i": i1 - s, "retest_i": i2 - s}
