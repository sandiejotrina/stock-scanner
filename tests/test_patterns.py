"""Bull flag, gap hold and shakeout reclaim on synthetic charts."""
import numpy as np
import pandas as pd

from stockscan.buypoints import buy_points, setup_name
from stockscan.patterns import bull_flag, gap_hold, shakeout_reclaim


def frame(closes, vols=None, opens=None, spread=0.3):
    i = pd.bdate_range("2024-01-01", periods=len(closes))
    c = np.array(closes, float)
    o = np.array(opens, float) if opens is not None else c
    v = np.array(vols if vols is not None else [1e6] * len(c), float)
    return pd.DataFrame({"Open": o, "High": np.maximum(c, o) + spread, "Low": np.minimum(c, o) - spread,
                         "Close": c, "Volume": v}, index=i)


def flag_chart(last_close, last_vol, flag_vol=5e5):
    base = [50 + 0.05 * k for k in range(200)]
    pole = [base[-1] * (1.015 ** k) for k in range(1, 13)]  # about 20% in 12 sessions
    top = pole[-1]
    flag = [top * (1 - 0.006 * k) for k in range(1, 9)]  # 8 sessions, about 5% give back
    closes = base + pole + flag + [last_close(flag, top)]
    vols = [1e6] * 200 + [2e6] * 12 + [flag_vol] * 8 + [last_vol]
    return frame(closes, vols)


def test_bull_flag_waits_then_triggers_on_volume():
    wait = bull_flag(flag_chart(lambda f, t: f[-1], 5e5))
    assert wait and wait["setup"] == "Bull flag" and not wait["ready"] and wait["stop"] < wait["level"]
    go = bull_flag(flag_chart(lambda f, t: t * 0.995, 3e6))
    assert go and go["ready"] and "This is the setup" in go["status"]


def test_bull_flag_needs_quiet_flag_volume():
    assert bull_flag(flag_chart(lambda f, t: f[-1], 5e5, flag_vol=2e6)) is None


def gap_chart(after_low):
    closes = [100 + 0.02 * k for k in range(150)]
    opens = list(closes)
    vols = [1e6] * 150
    closes.append(110); opens.append(108); vols.append(3e6)  # gap day: opens 4%+ over the prior close
    for k in range(10):
        closes.append(after_low if k == 5 else 110.5); opens.append(closes[-1]); vols.append(8e5)
    return frame(closes, vols, opens)


def test_gap_hold_found_while_the_gap_holds():
    p = gap_hold(gap_chart(109))
    assert p and p["setup"] == "Gap hold" and p["stop"] < 108 and p["level"] >= 110


def test_gap_hold_fails_after_a_close_under_the_gap_low():
    assert gap_hold(gap_chart(105)) is None


def shake_chart(last_close, last_vol):
    closes = [50 + 0.1 * k for k in range(241)]
    lowest = min(closes[-30:-3]) - 0.05  # the prior low (bar lows sit 0.05 under the closes)
    closes[-3] = lowest * 0.97  # undercut the prior low by 3%
    closes[-2] = lowest * 0.98
    closes[-1] = last_close(lowest)
    vols = [1e6] * (len(closes) - 1) + [last_vol]
    opens = closes[:-1] + [closes[-1] - 0.5]  # the last day opens low and closes near its high
    return frame(closes, vols, opens, spread=0.05)


def test_shakeout_reclaim_ready_on_an_up_close_back_over_the_low():
    p = shakeout_reclaim(shake_chart(lambda lo: lo * 1.01, 1.3e6))
    assert p and p["ready"] and p["setup"] == "Shakeout reclaim"


def test_shakeout_not_ready_while_still_under_the_low():
    p = shakeout_reclaim(shake_chart(lambda lo: lo * 0.99, 1.3e6))
    assert p and not p["ready"]


def test_every_buy_point_names_its_setup():
    bp = buy_points(flag_chart(lambda f, t: f[-1], 5e5))
    assert bp["points"] and all(p.get("setup") and p.get("hold") for p in bp["points"])
    assert setup_name({"kind": "Breakout", "why": "Buy point at the top of a tight base near the high."}) == "Base breakout"
