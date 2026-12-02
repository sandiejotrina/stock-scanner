"""Three more swing setups, each defined in numbers so a chart either fits or it does not.

- Bull flag: a pole up 15% or more in 15 sessions or less, then a flag of 5 to 20 sessions that gives back 12% or
  less on volume at least 15% lighter than the pole's. Buy a close over the flag's recent high (last 5 sessions) on 1.5x volume.
  Stop under the flag low.
- Gap hold: an open 4% or more over the prior day's high, a close in the upper half of the day, on 2x normal
  volume (usually earnings), in the last 40 sessions, and no close
  since under the gap day's low. Buy a close over the highest high since the gap on 1.5x volume. Stop under the gap
  day's low, so the setup is skipped once the trigger is more than 10% over that low.
- Shakeout reclaim: in an uptrend, the low of one of the last 3 sessions undercuts the lowest low of the 4 to 30
  sessions before by 1% to 8%, then a close back over that level on an up day, in the top 40% of the day's range,
  with normal or better volume. Buyers stepped in
  after the weak hands sold. Stop under the shakeout low.

Each returns the same shape as the buy points in buypoints.py, or None when the chart does not fit.
Pure functions, no network.
"""
from __future__ import annotations

import pandas as pd

from .indicators import sma

BREAK_VOLUME = 1.5
CHASE = 0.05


def _r(x) -> float:
    return round(float(x), 2)


def _pct(a, b) -> float:
    return round(100 * (a - b) / b, 1)


def _vol50(df: pd.DataFrame) -> float:
    return float(df["Volume"].iloc[-51:-1].mean())


def _status(price: float, trigger: float, raw_rvol: float | None) -> tuple[str, bool]:
    trigger = _r(trigger)
    rvol = round(raw_rvol, 2) if raw_rvol is not None else None
    if price > trigger * (1 + CHASE):
        return f"Extended: {_pct(price, trigger)}% over the trigger. Do not chase.", False
    if price > trigger and raw_rvol is not None and raw_rvol >= BREAK_VOLUME:
        return f"Closed over {trigger} on {rvol}x volume. This is the setup.", True
    if price > trigger:
        return f"Over {trigger} on light volume ({rvol}x). Wait for a close on 1.5x.", False
    return f"Waiting: {_pct(trigger, price)}% below the trigger at {trigger}.", False


def _point(kind, setup, trigger, stop, status, ready, price, why, confirm, hold, **extra) -> dict:
    risk = round(100 * (trigger - stop) / trigger, 1) if trigger > stop else None
    return {"kind": kind, "setup": setup, "level": _r(trigger), "zone_low": _r(trigger),
            "zone_high": _r(trigger * (1 + CHASE)), "stop": _r(stop), "risk_pct": risk, "status": status,
            "ready": ready and risk is not None, "distance_pct": max(_pct(trigger, price), 0.0) if price <= trigger * (1 + CHASE) else None,
            "why": why, "confirm": confirm, "hold": hold, **extra}


def bull_flag(df: pd.DataFrame) -> dict | None:
    if len(df) < 80:
        return None
    high, low, close, vol = df["High"], df["Low"], df["Close"], df["Volume"]
    n = len(df)
    price = float(close.iloc[-1])
    if price < float(sma(close, 50).iloc[-1]):
        return None
    # The pole top is the highest high 6 to 21 sessions ago (a flag of 5 to 20 sessions, today not counted).
    seg = high.iloc[n - 21:n - 5]
    p = n - 21 + int(seg.to_numpy().argmax())
    top = float(high.iloc[p])
    if float(high.iloc[p + 1:n - 1].max()) > top:  # a higher high after it: no flag yet
        return None
    start_i = p - 15 + int(close.iloc[p - 15:p + 1].to_numpy().argmin())
    base = float(close.iloc[start_i])
    pole_gain = top / base - 1
    if pole_gain < 0.15:
        return None
    flag = df.iloc[p + 1:n - 1]
    flag_low = float(flag["Low"].min())
    giveback = 1 - flag_low / top
    if giveback > 0.12 or len(flag) < 5:
        return None
    pole_vol = float(vol.iloc[start_i:p + 1].mean())
    flag_vol = float(flag["Volume"].mean())
    if flag_vol > 0.85 * pole_vol:  # the flag must be quiet: volume at least 15% under the pole's
        return None
    trigger = min(float(flag["High"].tail(5).max()), top)
    v50 = _vol50(df)
    rvol = float(vol.iloc[-1]) / v50 if v50 else None  # unrounded for the test, rounded only for display
    status, ready = _status(price, trigger, rvol)
    return _point("Bull flag", "Bull flag", trigger, flag_low - 0.01, status, ready, price,
                  f"Pole up {round(100 * pole_gain)}% in {p - start_i} sessions, then a {len(flag)} session flag that "
                  f"gave back {round(100 * giveback, 1)}% on {round(100 * (1 - flag_vol / pole_vol))}% lighter volume.",
                  f"A close over {_r(trigger)} on {int(round(BREAK_VOLUME * v50, -3)):,}+ shares (1.5x normal).",
                  "1 to 4 weeks", volume_needed=int(round(BREAK_VOLUME * v50, -3)))


def gap_hold(df: pd.DataFrame) -> dict | None:
    if len(df) < 100:
        return None
    o, h, l, c, v = (df[k].to_numpy() for k in ("Open", "High", "Low", "Close", "Volume"))
    n = len(df)
    avg = df["Volume"].rolling(50).mean().shift(1).to_numpy()
    g = None
    for i in range(n - 2, n - 41, -1):  # most recent gap first; today cannot be its own gap day
        upper_half = h[i] > l[i] and (c[i] - l[i]) / (h[i] - l[i]) >= 0.5
        if o[i] >= h[i - 1] * 1.04 and upper_half and avg[i] == avg[i] and v[i] >= 2 * avg[i]:
            g = i
            break
    if g is None:
        return None
    gap_low = float(l[g])
    if float(c[g + 1:].min()) < gap_low:
        return None  # a close under the gap day's low: the gap failed
    trigger = float(h[g:n - 1].max())
    if (trigger - gap_low) / trigger > 0.10:
        return None  # ran too far from the gap: the gap day low is no longer a usable stop
    price = float(c[-1])
    v50 = _vol50(df)
    rvol = float(v[-1]) / v50 if v50 else None
    status, ready = _status(price, trigger, rvol)
    gap_pct = round(100 * (o[g] / h[g - 1] - 1), 1)
    day = str(df.index[g].date())
    return _point("Gap hold", "Gap hold", trigger, gap_low - 0.01, status, ready, price,
                  f"Gapped up {gap_pct}% on {round(v[g] / avg[g], 1)}x volume on {day} and has not closed under that "
                  f"day's low ({_r(gap_low)}) since.",
                  f"A close over {_r(trigger)} on {int(round(BREAK_VOLUME * v50, -3)):,}+ shares (1.5x normal).",
                  "2 to 8 weeks", gap_date=day, volume_needed=int(round(BREAK_VOLUME * v50, -3)))


def shakeout_reclaim(df: pd.DataFrame) -> dict | None:
    if len(df) < 220:
        return None
    close, low, vol = df["Close"], df["Low"], df["Volume"]
    s50, s200 = sma(close, 50), sma(close, 200)
    if not (s50.iloc[-1] > s200.iloc[-1] and s50.iloc[-1] > s50.iloc[-21]):
        return None
    level = float(low.iloc[-30:-3].min())
    shake = float(low.iloc[-3:].min())
    if not level * 0.92 <= shake < level * 0.99:  # under 1% is noise; over 8% is a breakdown, not a shakeout
        return None
    price = float(close.iloc[-1])
    v50 = _vol50(df)
    rvol = float(vol.iloc[-1]) / v50 if v50 else None  # unrounded for the test, rounded only for display
    up_day = price > float(close.iloc[-2])
    depth = round(100 * (1 - shake / level), 1)
    last = df.iloc[-1]
    rng = float(last["High"] - last["Low"])
    strong_close = rng <= 0 or (price - float(last["Low"])) / rng >= 0.6  # top 40% of the day's range
    if price > level and up_day and strong_close and rvol is not None and rvol >= 1.0:
        status, ready = f"Undercut {_r(level)} by {depth}% and closed back over it on {round(rvol, 2)}x volume. This is the setup.", True
    elif price > level:
        status, ready = f"Back over {_r(level)}, but on a down day or light volume ({round(rvol, 2) if rvol is not None else 'n/a'}x). Wait for an up close on normal volume.", False
    elif price >= level * 0.98:
        status, ready = f"Undercut {_r(level)} and sits {_pct(level, price)}% under it. Buy a close back over it.", False
    else:
        return None
    return _point("Shakeout", "Shakeout reclaim", level, shake - 0.01, status, ready, price,
                  f"In an uptrend, the price dipped {depth}% under the prior low of {_r(level)} and buyers stepped in.",
                  f"An up close over {_r(level)} on normal or better volume.", "1 to 3 weeks")


def extra_points(df: pd.DataFrame) -> list[dict]:
    out = []
    for f in (bull_flag, gap_hold, shakeout_reclaim):
        try:
            if p := f(df):
                out.append(p)
        except (IndexError, ValueError, ZeroDivisionError):
            continue
    return out
