"""Her three TradingView screens, coded exactly from daily bars so every match is checked the same way.

The 6am run uses TradingView's screener to cast a wide net (research/screen_hits.json). The online refresh downloads
those names and runs them through these definitions, then through every dashboard rule and the market gate. A screen
match is a candidate only: it becomes an Act today card only if a setup fires and the rules allow it.

- Long Swing - Stage 2 Leaders (Minervini trend template): price over the 150 and 200 day averages, the 150 over
  the 200, the 200 day rising for at least a month, the 50 day over both, price over the 50 day, at least 30% above
  the 52 week low, within 25% of the 52 week high, and beating the S&P 500 over 6 months.
- Long Swing - Early Stage 2 (Weinstein): the 150 day (30 week) average turned up within the last 30 sessions after
  falling or flat, price crossed over it within the last 40 sessions and holds above it, price over the 50 day.
- Long Swing - Squeeze Setups: in an uptrend (price over the 50 day, the 50 over the 200), and the Bollinger Bands
  (20, 2) sit inside the Keltner Channels (20, 1.5 ATR): volatility has contracted and a move is building.
- Long Swing - Unusual Volume: the last FULL day (the 6am run is before the open, so this is yesterday) traded 2x or
  more its 50 day average volume and closed up. Stage 2 names with such a day are followed for 50 sessions: stocks with
  unusually high volume have tended to outperform over the following weeks (the high volume return premium, Gervais,
  Kaniel and Mingelgrin, Journal of Finance 2001).
Pure functions, no network.
"""
from __future__ import annotations

import pandas as pd

from .indicators import atr, sma

SCREENS = ("Long Swing - Stage 2 Leaders", "Long Swing - Early Stage 2", "Long Swing - Squeeze Setups",
           "Long Swing - Unusual Volume")
EXCLUDE = {"EW"}  # house rule: EW is never an idea, a signal or a screen match
HIGH_VOLUME = 2.0     # the last full day's volume over its 50 day average
TRACK_DAYS = 50       # sessions to follow a high volume day (Gervais, Kaniel and Mingelgrin, 2001)


def stage2_leader(df: pd.DataFrame, spy: pd.DataFrame | None = None) -> str | None:
    if len(df) < 260:
        return None
    c = df["Close"]
    p = float(c.iloc[-1])
    s50, s150, s200 = (float(sma(c, n).iloc[-1]) for n in (50, 150, 200))
    s200_month = float(sma(c, 200).iloc[-22])
    hi, lo = float(df["High"].tail(252).max()), float(df["Low"].tail(252).min())
    ok = (p > s150 and p > s200 and s150 > s200 and s200 > s200_month and s50 > s150 and s50 > s200 and p > s50
          and p >= 1.3 * lo and p >= 0.75 * hi)
    if not ok:
        return None
    rs = None
    if spy is not None and len(spy) > 127:
        rs = (p / float(c.iloc[-127]) - 1) - (float(spy["Close"].iloc[-1]) / float(spy["Close"].iloc[-127]) - 1)
        if rs <= 0:
            return None
    return (f"Trend template passes: over the 50, 150 and 200 day, all stacked and rising, {round(100 * (p / lo - 1))}% "
            f"over the 52 week low, {round(100 * (1 - p / hi), 1)}% under the high"
            + (f", {round(100 * rs)}% ahead of the S&P 500 over 6 months." if rs is not None else "."))


def early_stage2(df: pd.DataFrame) -> str | None:
    if len(df) < 220:
        return None
    c = df["Close"]
    s150 = sma(c, 150)
    s50 = float(sma(c, 50).iloc[-1])
    p = float(c.iloc[-1])
    slope_now = float(s150.iloc[-1]) - float(s150.iloc[-6])
    slope_then = float(s150.iloc[-31]) - float(s150.iloc[-36])
    if not (slope_now > 0 and slope_then <= 0):
        return None
    above = (c > s150).tail(40)
    crossed = bool((~above).any()) and bool(above.iloc[-1])
    if not (crossed and p > s50):
        return None
    return (f"The 150 day (30 week) average turned up after falling or flat, and the price crossed over it in the last "
            f"40 sessions ({round(float(s150.iloc[-1]), 2)}). Early in a new uptrend: smaller size, the trend is young.")


def squeeze(df: pd.DataFrame) -> str | None:
    if len(df) < 220:
        return None
    c = df["Close"]
    p = float(c.iloc[-1])
    s50, s200 = float(sma(c, 50).iloc[-1]), float(sma(c, 200).iloc[-1])
    if not (p > s50 > s200):
        return None
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std()
    a = atr(df, 20)
    bb_up, bb_lo = mid + 2 * sd, mid - 2 * sd
    kc_up, kc_lo = mid + 1.5 * a, mid - 1.5 * a
    on = (bb_up < kc_up) & (bb_lo > kc_lo)
    if not bool(on.iloc[-1]):
        return None
    days = 0
    for v in reversed(on.tolist()):
        if not v:
            break
        days += 1
    return (f"Squeeze on for {days} session{'s' if days != 1 else ''}: the Bollinger Bands sit inside the Keltner "
            "Channels in an uptrend. Volatility has contracted; the move usually comes on a volume break of the range.")


def volume_ratio(df: pd.DataFrame) -> float | None:
    """The last full day's volume over the 50 days before it."""
    if len(df) < 52 or "Volume" not in df:
        return None
    avg = float(df["Volume"].iloc[-51:-1].mean())
    return float(df["Volume"].iloc[-1]) / avg if avg else None


def unusual_volume(df: pd.DataFrame) -> str | None:
    r = volume_ratio(df)
    if r is None or r < HIGH_VOLUME or len(df) < 2:
        return None
    chg = float(df["Close"].iloc[-1]) / float(df["Close"].iloc[-2]) - 1
    if chg <= 0:
        return None
    return (f"Traded {round(r, 1)}x its 50 day average volume on {df.index[-1].date()} and closed up "
            f"{round(100 * chg, 1)}%. Big buyers showed up.")


def run(prices: dict[str, pd.DataFrame], spy: pd.DataFrame | None, hits: dict[str, list[str]] | None = None) -> dict:
    """Which names pass each screen. `hits` are the TradingView screener matches (the wide net); every priced name
    is checked, so a name can pass a screen whether or not TradingView listed it."""
    out = {name: [] for name in SCREENS}
    tv = {name: {t.split(":")[-1].upper() for t in (hits or {}).get(name, [])} for name in SCREENS}
    checks = {SCREENS[0]: lambda d: stage2_leader(d, spy), SCREENS[1]: early_stage2, SCREENS[2]: squeeze,
              SCREENS[3]: unusual_volume}
    for t, df in prices.items():
        if t in EXCLUDE:
            continue
        for name, f in checks.items():
            try:
                why = f(df)
            except (IndexError, KeyError, ValueError, ZeroDivisionError):
                why = None
            if why:
                out[name].append({"ticker": t, "why": why, "tradingview": t in tv[name]})
    return out


def track_volume_events(events: list[dict], prices: dict[str, pd.DataFrame], spy: pd.DataFrame | None,
                        stage2: set[str]) -> list[dict]:
    """Log every Stage 2 name whose last full day was a 2x+ volume up day, then follow each for 50 sessions against
    the S&P 500. One open event per stock. Nothing is ever deleted, so the record shows whether the premium works."""
    def ret(df, since):
        later = df[df.index > pd.Timestamp(since)]
        start = df[df.index <= pd.Timestamp(since)]["Close"]
        if not len(start):
            return None, 0
        return float(df["Close"].iloc[-1]) / float(start.iloc[-1]) - 1, len(later)
    open_ = {e["ticker"] for e in events if e.get("status") == "open"}
    for t in sorted(stage2):
        df = prices.get(t)
        if df is None or t in open_ or not unusual_volume(df):
            continue
        day = str(df.index[-1].date())
        if any(e["ticker"] == t and e["date"] == day for e in events):
            continue
        events.append({"ticker": t, "date": day, "close": round(float(df["Close"].iloc[-1]), 2),
                       "volume_ratio": round(volume_ratio(df), 1), "status": "open"})
    for e in events:
        if e.get("status") != "open" or e["ticker"] not in prices:
            continue
        r, n = ret(prices[e["ticker"]], e["date"])
        s, _ = ret(spy, e["date"]) if spy is not None else (None, 0)
        if r is None:
            continue
        e.update(sessions=n, return_pct=round(100 * r, 1),
                 vs_spy_pct=round(100 * (r - s), 1) if s is not None else None)
        if n >= TRACK_DAYS:
            e["status"] = "done"
    return events


def volume_summary(events: list[dict]) -> dict:
    done = [e for e in events if e.get("status") == "done" and e.get("vs_spy_pct") is not None]
    xs = [e["vs_spy_pct"] for e in done]
    return {"open": sum(e.get("status") == "open" for e in events), "done": len(done),
            "beat_spy": sum(x > 0 for x in xs), "avg_vs_spy_pct": round(sum(xs) / len(xs), 1) if xs else None}
