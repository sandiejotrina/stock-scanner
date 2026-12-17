"""Market gate on synthetic index data."""
import numpy as np
import pandas as pd

from stockscan.gate import distribution_days, follow_through, market_gate


def idx(closes, vols=None):
    i = pd.bdate_range("2025-01-01", periods=len(closes))
    c = np.array(closes, float)
    v = np.array(vols if vols is not None else [100.0] * len(c), float)
    return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": v}, index=i)


def steady_up(n=200):
    return [100 * 1.002 ** k for k in range(n)]


def test_steady_uptrend_is_green():
    g = market_gate(idx(steady_up()))
    assert g["color"] == "green" and g["swings"] and g["puts"]


def test_distribution_day_needs_drop_and_higher_volume():
    closes = steady_up(60) + [steady_up(60)[-1] * 0.99]
    assert distribution_days(idx(closes, [100.0] * 60 + [150.0])) == [str(idx(closes).index[-1].date())]
    assert distribution_days(idx(closes, [100.0] * 60 + [90.0])) == []  # lighter volume: not distribution


def test_five_distribution_days_make_yellow():
    closes = steady_up(200)
    vols = [100.0] * 200
    for k in (180, 184, 188, 192, 196):  # five drops of 0.5% on rising volume, still over the 50 day
        closes[k] = closes[k - 1] * 0.995
        vols[k] = 200.0
        for j in range(k + 1, 200):
            closes[j] = closes[j - 1] * 1.002
    g = market_gate(idx(closes, vols))
    assert len(g["indexes"][0]["distribution_days"]) == 5 and g["color"] == "yellow"


def correction(ftd_gain):
    up = steady_up(150)
    down = [up[-1] * 0.99 ** k for k in range(1, 26)]  # 25 days down, well under the 50 day
    rally = [down[-1] * 1.003 ** k for k in range(1, 4)]  # day 1 to day 3
    last = rally[-1] * (1 + ftd_gain)  # day 4
    closes = up + down + rally + [last]
    vols = [100.0] * (len(closes) - 1) + [130.0]
    return idx(closes, vols)


def test_correction_without_follow_through_is_red():
    g = market_gate(correction(0.005))
    assert g["color"] == "red" and not g["swings"]


def test_follow_through_day_under_the_50_day_lifts_red_to_yellow():
    df = correction(0.02)
    ft = follow_through(df)
    assert ft["correction"] and ft["ftd"] and ft["ftd"]["day"] == 4 and not ft["failed"]
    assert market_gate(df)["color"] == "yellow"


def test_small_day_four_gain_is_not_a_follow_through():
    assert follow_through(correction(0.011))["ftd"] is None


def test_vix_over_30_is_red_and_25_to_30_is_yellow():
    assert market_gate(idx(steady_up()), vix=35)["color"] == "red"
    assert market_gate(idx(steady_up()), vix=27)["color"] == "yellow"


def test_six_distribution_days_are_red():
    closes = steady_up(200)
    vols = [100.0] * 200
    for k in (176, 180, 184, 188, 192, 196):
        closes[k] = closes[k - 1] * 0.995
        vols[k] = 200.0
        for j in range(k + 1, 200):
            closes[j] = closes[j - 1] * 1.002
    assert market_gate(idx(closes, vols))["color"] == "red"


def test_weaker_index_sets_the_gate():
    assert market_gate(idx(steady_up()), correction(0.005))["color"] == "red"


def test_gate_names_the_levels_to_watch():
    ix = market_gate(correction(0.005))["indexes"][0]
    assert ix["trend"] and any("Correction low to hold" in w for w in ix["watch"])
    assert any("50 day" in w for w in ix["watch"]) and ix["from_high_pct"] < 0


def test_weak_breadth_turns_a_green_index_gate_yellow():
    b = {"pct_above_50": 35.0, "new_highs": 5, "new_lows": 30, "breaks_up": 1, "breaks_down": 4, "stocks": 400}
    g = market_gate(idx(steady_up()), breadth_now=b)
    assert g["color"] == "yellow" and "Breadth: 35.0%" in g["why"][-1]
    assert market_gate(idx(steady_up()), breadth_now={**b, "pct_above_50": 55.0})["color"] == "green"


def test_breadth_counts_stocks_over_the_50_day_and_new_highs():
    from stockscan.gate import breadth
    up, down = idx(steady_up(300)), idx([100 * 0.998 ** k for k in range(300)])
    b = breadth({"UP": up, "DOWN": down})
    assert b["pct_above_50"] == 50.0 and b["new_highs"] == 1 and b["new_lows"] == 1


def test_fresh_follow_through_is_named_even_when_distribution_keeps_it_red():
    df = correction(0.02)
    vols = df["Volume"].copy()
    for k in range(len(df) - 24, len(df) - 5, 3):  # distribution days inside the last 25 sessions
        vols.iloc[k] = 300.0
    df["Volume"] = vols
    g = market_gate(df)
    ix = g["indexes"][0]
    assert ix["color"] == "red" and ix["rally"]["ftd"]
    assert "follow through day came on" in ix["why"]
