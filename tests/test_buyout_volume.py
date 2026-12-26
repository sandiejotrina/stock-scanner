"""Possible buyout flags, the Unusual Volume screen and the 50 session high volume tracker."""
import numpy as np
import pandas as pd

from stockscan import screens
from stockscan.buyout import buyout_flag


def frame(closes, opens=None, vols=None, start="2026-01-01"):
    i = pd.bdate_range(start, periods=len(closes))
    c = np.array(closes, float)
    o = np.array(opens if opens is not None else closes, float)
    v = np.array(vols if vols is not None else [1e6] * len(c), float)
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) + 0.1, "Low": np.minimum(o, c) - 0.1, "Close": c, "Volume": v}, index=i)


def test_pinned_stock_is_flagged_and_a_normal_one_is_not():
    pinned = [100 + 0.05 * np.sin(k) for k in range(80)]
    assert "weekly moves have been tiny" in buyout_flag(frame(pinned))
    normal = [100 + 4 * np.sin(k / 3) + 0.2 * k for k in range(80)]
    assert buyout_flag(frame(normal)) is None


def test_big_gap_then_flat_is_flagged():
    closes = [50 + 3 * np.sin(k / 2) for k in range(60)] + [70.0, 70.2, 70.1, 70.3, 70.2, 70.1]
    opens = closes[:60] + [69.5] + closes[61:]
    assert "gapped up" in buyout_flag(frame(closes, opens))
    moving = closes[:60] + [70.0, 72.5, 75.0, 73.0, 77.0, 79.0]
    assert buyout_flag(frame(moving, closes[:60] + [69.5] + moving[61:])) is None


def test_unusual_volume_needs_2x_on_an_up_close():
    base = [100 + 0.1 * k for k in range(60)]
    assert screens.unusual_volume(frame(base + [108], vols=[1e6] * 60 + [2.5e6]))
    assert screens.unusual_volume(frame(base + [100], vols=[1e6] * 60 + [2.5e6])) is None  # down close
    assert screens.unusual_volume(frame(base + [108], vols=[1e6] * 60 + [1.5e6])) is None  # not 2x


def test_volume_events_are_followed_50_sessions_against_spy():
    df = frame([100 + 0.1 * k for k in range(60)] + [108], vols=[1e6] * 60 + [3e6])
    spy = frame([400.0] * 61)
    ev = screens.track_volume_events([], {"AAA": df}, spy, {"AAA"})
    assert ev[0]["status"] == "open" and ev[0]["volume_ratio"] == 3.0
    later = frame([100 + 0.1 * k for k in range(60)] + [108] + [110] * 50, vols=[1e6] * 60 + [3e6] + [1e6] * 50)
    ev = screens.track_volume_events(ev, {"AAA": later}, frame([400.0] * 111), {"AAA"})
    assert ev[0]["status"] == "done" and ev[0]["sessions"] == 50 and ev[0]["vs_spy_pct"] == 1.9
    assert screens.volume_summary(ev) == {"open": 0, "done": 1, "beat_spy": 1, "avg_vs_spy_pct": 1.9}


def test_small_premium_deal_pinned_in_a_tight_band_is_flagged():
    # A deal with an 8% premium: too small for the gap rule, then 20+ days pinned (BILL, Dec 2026).
    closes = [57 + 2 * np.sin(k / 3) for k in range(60)] + [61.7 + 0.1 * np.sin(k) for k in range(22)]
    opens = closes[:60] + [61.6] + closes[61:]
    assert "within" in buyout_flag(frame(closes, opens))
    # A calm stock that still moves a few percent over a month is not flagged.
    calm = [100 + 2 * np.sin(k / 3) + 0.05 * k for k in range(82)]
    assert buyout_flag(frame(calm)) is None


def test_known_deal_never_reaches_any_list():
    from datetime import date
    from stockscan import actions as act
    from stockscan.buyout import apply_known_deals
    pt = {"kind": "Breakout", "level": 61.91, "stop": 61.3, "status": "Waiting", "ready": False, "distance_pct": 0.2,
          "why": "Bull flag: tight flag", "trigger": 61.91, "risk_pct": 1.0, "volume_needed": 1}
    bp = {"by_ticker": {"BILL": {"price": 61.7, "avg_volume": 3e6, "atr14": 0.2, "points": [pt]}}}
    assert apply_known_deals(bp, [{"ticker": "bill", "price": 63.25, "buyer": "TPG"}]) == ["BILL"]
    assert bp["by_ticker"]["BILL"]["buyout_flag"].startswith("Agreed buyout at $63.25")
    gate = {"color": "green", "swings": True, "puts": True, "setups": [], "max_swings": 5}
    out = act.build(bp, gate, {}, {}, {}, [], [], [], {}, date(2026, 12, 26))
    names = [c["ticker"] for k in ("act", "ready") for c in out[k]] + [c["ticker"] for c in out.get("check_news", [])]
    assert "BILL" not in names
