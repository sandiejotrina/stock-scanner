"""Market gate: what the market allows today. Green, yellow or red, from the S&P 500 (SPY) and the Nasdaq (QQQ).

Rules, all on daily closes and volume:
- Distribution day: the index closes down 0.2% or more on higher volume than the day before. Count the last
  25 sessions. A distribution day drops off once the index closes 5% above that day's close.
- Correction: the index closes under its 50 day average. The correction low is the lowest close of the
  last 60 sessions.
- Rally attempt: day 1 is the first up close after the correction low. It fails if the index closes under the low.
- Follow through day: day 4 or later of the rally attempt, the index closes up 1.25% or more on higher volume
  than the day before. It confirms a new uptrend.
- Green, confirmed uptrend: over the 50 day with fewer than 5 distribution days, or a follow through day since
  the correction low with the low still holding.
- Yellow, uptrend under pressure: over the 50 day but 5 or more distribution days, or under the 21 day average.
- Red, correction: under the 50 day with no follow through day.
- VIX at 30 or over turns green into yellow: swings get whipsawed in a panic.
The weaker of SPY and QQQ sets the gate. Pure functions, no network.
"""
from __future__ import annotations

import pandas as pd

DIST_DROP = -0.002
DIST_WINDOW = 25
DIST_EXPIRE = 0.05
DIST_LIMIT = 5
FTD_GAIN = 0.0125
FTD_MIN_DAY = 4
LOW_WINDOW = 60
VIX_PANIC = 30

ALLOWS = {
    "green": {"swings": True, "puts": True, "size": "full",
              "text": "Confirmed uptrend. New swings at full size and new cash secured puts are allowed."},
    "yellow": {"swings": True, "puts": True, "size": "half",
               "text": "Uptrend under pressure. Only the best swing setups, at half size. Puts only on buy zone names."},
    "red": {"swings": False, "puts": False, "size": "none",
            "text": "Correction. No new swings. No new puts, except on long term buy zone names at the bottom of the "
                    "zone. Long term buys only in small pieces at buy points."},
}
RANK = {"green": 0, "yellow": 1, "red": 2}


def distribution_days(df: pd.DataFrame) -> list[str]:
    close, vol = df["Close"], df["Volume"]
    chg = close.pct_change()
    out = []
    recent = df.tail(DIST_WINDOW)
    later_max = close[::-1].cummax()[::-1]  # highest close from each day on, today included
    for ts in recent.index:
        i = df.index.get_loc(ts)
        if i == 0:
            continue
        if chg.iloc[i] <= DIST_DROP and vol.iloc[i] > vol.iloc[i - 1]:
            after = later_max.iloc[i + 1] if i + 1 < len(df) else close.iloc[i]
            if after < close.iloc[i] * (1 + DIST_EXPIRE):
                out.append(str(ts.date()))
    return out


def follow_through(df: pd.DataFrame) -> dict:
    """The rally attempt since the correction low, and the follow through day if there was one."""
    close, vol = df["Close"], df["Volume"]
    window = close.tail(LOW_WINDOW)
    low_ts = window.idxmin()
    low = float(window.loc[low_ts])
    i_low = df.index.get_loc(low_ts)
    out = {"low": round(low, 2), "low_date": str(low_ts.date()), "attempt_day": 0, "ftd": None}
    day1 = None
    for i in range(i_low + 1, len(df)):
        if close.iloc[i] < low:  # undercut: the attempt failed (this cannot happen with the window minimum,
            return out           # but keeps the rule honest if the window changes)
        if day1 is None:
            if close.iloc[i] > close.iloc[i - 1]:
                day1 = i
            continue
        n = i - day1 + 1
        gain = close.iloc[i] / close.iloc[i - 1] - 1
        if n >= FTD_MIN_DAY and gain >= FTD_GAIN and vol.iloc[i] > vol.iloc[i - 1] and out["ftd"] is None:
            out["ftd"] = {"date": str(df.index[i].date()), "gain_pct": round(100 * gain, 2), "day": n}
    if day1 is not None:
        out["attempt_day"] = len(df) - day1
    return out


def index_gate(df: pd.DataFrame, name: str) -> dict:
    close = df["Close"]
    price = float(close.iloc[-1])
    s50 = float(close.rolling(50).mean().iloc[-1])
    e21 = float(close.ewm(span=21, adjust=False).mean().iloc[-1])
    dist = distribution_days(df)
    ft = follow_through(df)
    above50, above21 = price > s50, price > e21
    if not above50 and not ft["ftd"]:
        color, why = "red", f"{name} closed under its 50 day ({round(s50, 2)}) with no follow through day."
    elif not above50:
        color, why = "green", f"{name} had a follow through day on {ft['ftd']['date']} (up {ft['ftd']['gain_pct']}%)."
    elif len(dist) >= DIST_LIMIT:
        color, why = "yellow", f"{name} is over its 50 day but has {len(dist)} distribution days in 25 sessions."
    elif not above21:
        color, why = "yellow", f"{name} is over its 50 day but under its 21 day ({round(e21, 2)})."
    else:
        color, why = "green", f"{name} is over its 50 day and 21 day with {len(dist)} distribution days."
    return {"index": name, "color": color, "why": why, "price": round(price, 2), "sma50": round(s50, 2),
            "ema21": round(e21, 2), "distribution_days": dist, "rally": ft, "as_of": str(df.index[-1].date())}


def market_gate(spy: pd.DataFrame, qqq: pd.DataFrame | None = None, vix: float | None = None) -> dict:
    parts = [index_gate(spy, "S&P 500 (SPY)")]
    if qqq is not None and len(qqq) > 60:
        parts.append(index_gate(qqq, "Nasdaq 100 (QQQ)"))
    worst = max(parts, key=lambda p: RANK[p["color"]])
    color, why = worst["color"], [p["why"] for p in parts]
    if vix is not None and vix >= VIX_PANIC and color == "green":
        color = "yellow"
        why.append(f"VIX is {vix}, at or over {VIX_PANIC}: panic swings, so half size.")
    return {"color": color, **ALLOWS[color], "why": why, "indexes": parts, "vix": vix,
            "as_of": parts[0]["as_of"]}
