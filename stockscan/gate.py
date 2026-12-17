"""Market gate: what the market allows today. Green, yellow or red, from the S&P 500 (SPY) and the Nasdaq (QQQ).
The rules follow research/PLAYBOOK.md section 1. All on daily closes and volume:

- Distribution day: the index closes down 0.2% or more on higher volume than the day before. Count the last
  25 sessions. One drops off once the index closes 5% above that day's close.
- Correction: the index closed 8% or more under its highest close of the last 60 sessions. The correction low
  is the lowest close since that high.
- Rally attempt: day 1 is the first up close after the correction low. Follow through day: day 4 or later, the
  index closes up 1.2% or more on higher volume than the day before. It fails if the index closes under the day 1
  low within 15 sessions.
- Green: over the 21 day and the 50 day, the 50 day rising (vs 10 sessions ago), 4 or fewer distribution days,
  VIX under 25, and no failed follow through day.
- Red, any one: under the 50 day two closes in a row, 6 or more distribution days, VIX over 30, a correction with
  no follow through day, or a failed follow through day. One exception: a follow through day in the last 15
  sessions that has not failed lifts "under the 50 day" from red to yellow, since new uptrends start under it.
- Yellow: anything between.
The weaker of SPY and QQQ sets the gate. Pure functions, no network.
"""
from __future__ import annotations

import pandas as pd

from .indicators import swing_structure

DIST_DROP = -0.002
DIST_WINDOW = 25
DIST_EXPIRE = 0.05
DIST_GREEN_MAX = 4
DIST_RED = 6
CORRECTION = 0.08
PEAK_WINDOW = 60
FTD_GAIN = 0.012
FTD_MIN_DAY = 4
FTD_FAIL_WINDOW = 15
VIX_GREEN_MAX = 25
VIX_RED = 30

ALLOWS = {
    "green": {"swings": True, "puts": True, "size": "full", "setups": "all", "put_delta": "0.20 to 0.30",
              "max_swings": 6,
              "text": "Confirmed uptrend. New swings at full size (up to 6 open). New puts at delta 0.20 to 0.30."},
    "yellow": {"swings": True, "puts": True, "size": "half", "setups": ["Base breakout", "Gap hold"],
               "put_delta": "0.15 to 0.20", "max_swings": 3,
               "text": "Uptrend under pressure. Base breakouts and gap holds only, at half size (up to 3 open). "
                       "Puts at delta 0.15 to 0.20, half the usual count."},
    "red": {"swings": False, "puts": False, "size": "none", "setups": [], "put_delta": None, "max_swings": 0,
            "text": "Correction. No new swings and no new puts. Long term buys only in small pieces at buy points. "
                    "Tighten stops on open swings to the 21 day minus 1 ATR."},
}
RANK = {"green": 0, "yellow": 1, "red": 2}


def distribution_days(df: pd.DataFrame) -> list[str]:
    close, vol = df["Close"], df["Volume"]
    chg = close.pct_change()
    later_max = close[::-1].cummax()[::-1]  # highest close from each day on, today included
    out = []
    for ts in df.tail(DIST_WINDOW).index:
        i = df.index.get_loc(ts)
        if i == 0:
            continue
        if chg.iloc[i] <= DIST_DROP and vol.iloc[i] > vol.iloc[i - 1]:
            after = later_max.iloc[i + 1] if i + 1 < len(df) else close.iloc[i]
            if after < close.iloc[i] * (1 + DIST_EXPIRE):
                out.append(str(ts.date()))
    return out


def follow_through(df: pd.DataFrame) -> dict:
    """Correction status, the rally attempt since the correction low, and the follow through day if any."""
    close, vol = df["Close"], df["Volume"]
    win = close.tail(PEAK_WINDOW)
    peak_ts = win.idxmax()
    after_peak = close.loc[peak_ts:]
    low_ts = after_peak.idxmin()
    low = float(after_peak.loc[low_ts])
    peak = float(win.loc[peak_ts])
    out = {"peak": round(peak, 2), "low": round(low, 2), "low_date": str(low_ts.date()),
           "drawdown_pct": round(100 * (1 - low / peak), 1), "correction": low <= peak * (1 - CORRECTION),
           "attempt_day": 0, "ftd": None, "failed": False}
    i_low = df.index.get_loc(low_ts)
    day1 = None
    for i in range(i_low + 1, len(df)):
        if day1 is None:
            if close.iloc[i] > close.iloc[i - 1]:
                day1 = i
            continue
        n = i - day1 + 1
        gain = close.iloc[i] / close.iloc[i - 1] - 1
        if out["ftd"] is None and n >= FTD_MIN_DAY and gain >= FTD_GAIN and vol.iloc[i] > vol.iloc[i - 1]:
            out["ftd"] = {"date": str(df.index[i].date()), "gain_pct": round(100 * gain, 2), "day": n, "i": i}
    if day1 is not None:
        out["attempt_day"] = len(df) - day1
        d1_low = float(df["Low"].iloc[day1])
        if out["ftd"]:
            fi = out["ftd"].pop("i")
            later = close.iloc[fi + 1:fi + 1 + FTD_FAIL_WINDOW]
            out["failed"] = bool(len(later) and later.min() < d1_low)
            out["ftd"]["sessions_ago"] = len(df) - 1 - fi
    return out


def index_gate(df: pd.DataFrame, name: str, vix: float | None = None) -> dict:
    close = df["Close"]
    price = float(close.iloc[-1])
    s50 = close.rolling(50).mean()
    e21 = float(close.ewm(span=21, adjust=False).mean().iloc[-1])
    dist = distribution_days(df)
    ft = follow_through(df)
    above50 = price > float(s50.iloc[-1])
    under50_twice = close.iloc[-1] < s50.iloc[-1] and close.iloc[-2] < s50.iloc[-2]
    slope_up = float(s50.iloc[-1]) > float(s50.iloc[-11])
    fresh_ftd = bool(ft["ftd"] and not ft["failed"] and ft["ftd"]["sessions_ago"] < FTD_FAIL_WINDOW)
    red, yellow = [], []
    if under50_twice:
        (yellow if fresh_ftd else red).append(
            f"under its 50 day ({round(float(s50.iloc[-1]), 2)})" + (" but a follow through day came on "
                                                                     f"{ft['ftd']['date']}" if fresh_ftd else ""))
    if len(dist) >= DIST_RED:
        red.append(f"{len(dist)} distribution days in 25 sessions")
    if ft["correction"] and not ft["ftd"]:
        red.append(f"in a {ft['drawdown_pct']}% correction with no follow through day (rally day {ft['attempt_day']})")
    if ft["failed"]:
        red.append(f"the follow through day of {ft['ftd']['date']} failed")
    if vix is not None and vix > VIX_RED:
        red.append(f"VIX at {vix}")
    if not red:
        if price <= e21:
            yellow.append(f"under its 21 day ({round(e21, 2)})")
        if not above50 and not under50_twice:
            yellow.append("closed under its 50 day")
        if not slope_up:
            yellow.append("50 day not rising")
        if len(dist) > DIST_GREEN_MAX:
            yellow.append(f"{len(dist)} distribution days")
        if vix is not None and vix >= VIX_GREEN_MAX:
            yellow.append(f"VIX at {vix}")
    color = "red" if red else "yellow" if yellow else "green"
    s200 = float(close.rolling(200).mean().iloc[-1])
    s200_up = float(close.rolling(200).mean().iloc[-1]) > float(close.rolling(200).mean().iloc[-21])
    st = swing_structure(df) or {}
    hi52 = float(df["High"].tail(252).max())
    trend = ("Downtrend: lower highs and lower lows" if st.get("lower_highs_lows") else
             "Uptrend" if price > s50.iloc[-1] > s200 and slope_up else
             "Below its 200 day" if price < s200 else "Mixed: between its moving averages")
    watch = [f"Support: the 200 day at {round(s200, 2)} ({'rising' if s200_up else 'falling'})" if price > s200 else
             f"Resistance: the 200 day at {round(s200, 2)} ({'rising' if s200_up else 'falling'})",
             f"Resistance: the 50 day at {round(float(s50.iloc[-1]), 2)}" if not above50 else
             f"Support: the 50 day at {round(float(s50.iloc[-1]), 2)}",
             f"Correction low to hold: {ft['low']} ({ft['low_date']})" if ft["correction"] else None,
             f"Last swing high to clear for a higher high: {st['high_last']}" if st.get("high_last") else None]
    reasons = red or yellow
    if red and fresh_ftd:
        # A fresh follow through day is the biggest change in a correction. Say so even while other reasons keep
        # the index red, so the dashboard does not hide it.
        reasons = red + [f"a follow through day came on {ft['ftd']['date']} (rally day {ft['ftd']['day']}, "
                         f"up {ft['ftd']['gain_pct']}%), not enough alone to lift it"]
    why = (f"{name}: " + "; ".join(reasons) + "." if reasons else
           f"{name}: over its 21 and 50 day, 50 day rising, {len(dist)} distribution days.")
    return {"index": name, "color": color, "why": why, "price": round(price, 2),
            "sma50": round(float(s50.iloc[-1]), 2), "ema21": round(e21, 2), "distribution_days": dist,
            "rally": ft, "as_of": str(df.index[-1].date()), "sma200": round(s200, 2), "trend": trend,
            "from_high_pct": round(100 * (price / hi52 - 1), 1), "watch": [w for w in watch if w]}


BREADTH_WEAK = 40.0    # % of stocks over their 50 day: under this a green gate is only yellow
BREADTH_STRONG = 60.0


def breadth(prices: dict[str, pd.DataFrame], ranges: dict | None = None) -> dict | None:
    """Market breadth: the share of stocks over their 50 day average, new 52 week highs against new lows, and
    confirmed range breaks up against down. Breadth usually turns before the indexes do."""
    above = total = highs = lows = 0
    for df in prices.values():
        if df is None or len(df) < 253:
            continue
        c = df["Close"]
        total += 1
        above += float(c.iloc[-1]) > float(c.tail(50).mean())
        prior_hi, prior_lo = float(df["High"].iloc[-253:-1].max()), float(df["Low"].iloc[-253:-1].min())
        highs += float(df["High"].iloc[-1]) >= prior_hi
        lows += float(df["Low"].iloc[-1]) <= prior_lo
    if not total:
        return None
    ups = sum(1 for b in (ranges or {}).get("breaks_up", []) if b.get("confirmed"))
    downs = sum(1 for b in (ranges or {}).get("breaks_down", []) if b.get("confirmed"))
    return {"pct_above_50": round(100 * above / total, 1), "new_highs": highs, "new_lows": lows,
            "breaks_up": ups, "breaks_down": downs, "stocks": total}


def market_gate(spy: pd.DataFrame, qqq: pd.DataFrame | None = None, vix: float | None = None,
                breadth_now: dict | None = None) -> dict:
    parts = [index_gate(spy, "S&P 500 (SPY)", vix)]
    if qqq is not None and len(qqq) > PEAK_WINDOW:
        parts.append(index_gate(qqq, "Nasdaq 100 (QQQ)", vix))
    color = max(parts, key=lambda p: RANK[p["color"]])["color"]
    why = [p["why"] for p in parts]
    b = breadth_now
    if b:
        line = (f"Breadth: {b['pct_above_50']}% of stocks over their 50 day, {b['new_highs']} new highs against "
                f"{b['new_lows']} new lows, {b['breaks_up']} confirmed breakouts against {b['breaks_down']} breakdowns.")
        if color == "green" and b["pct_above_50"] < BREADTH_WEAK:
            color = "yellow"
            line += f" Under {int(BREADTH_WEAK)}% is weak: the indexes look better than most stocks, so only yellow."
        elif color != "green" and b["pct_above_50"] >= BREADTH_STRONG and b["new_highs"] > b["new_lows"]:
            line += " Breadth is improving under the surface: watch for a follow through day."
        why.append(line)
    return {"color": color, **ALLOWS[color], "why": why, "indexes": parts, "vix": vix, "breadth": b,
            "as_of": parts[0]["as_of"]}
