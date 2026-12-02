"""Her three screens on synthetic charts."""
import numpy as np
import pandas as pd

from stockscan import screens


def frame(closes, spread=0.5):
    i = pd.bdate_range("2024-01-01", periods=len(closes))
    c = np.array(closes, float)
    return pd.DataFrame({"Open": c, "High": c + spread, "Low": c - spread, "Close": c, "Volume": 1e6}, index=i)


def test_stage2_leader_needs_stacked_rising_averages_near_highs_and_leadership():
    up = frame([50 * 1.004 ** k for k in range(300)])
    flat_spy = frame([100.0] * 300)
    assert screens.stage2_leader(up, flat_spy)
    down = frame([100 * 0.997 ** k for k in range(300)])
    assert screens.stage2_leader(down, flat_spy) is None
    assert screens.stage2_leader(up, frame([50 * 1.006 ** k for k in range(300)])) is None  # lags the S&P 500


def test_early_stage2_catches_a_fresh_turn_up():
    closes = [100 - 0.1 * k for k in range(200)] + [80 + 0.6 * k for k in range(40)]  # turned up recently
    assert screens.early_stage2(frame(closes))
    assert screens.early_stage2(frame([50 * 1.004 ** k for k in range(300)])) is None  # long established uptrend


def test_squeeze_needs_tight_bands_in_an_uptrend():
    base = [50 + 0.2 * k for k in range(240)]
    tight = base + [base[-1] + 0.01 * (k % 2) for k in range(25)]
    assert screens.squeeze(frame(tight, spread=1.0))
    assert screens.squeeze(frame([50 + 0.2 * k + 3 * np.sin(k) for k in range(265)], spread=0.2)) is None


def test_run_marks_tradingview_hits_with_or_without_exchange_prefix():
    up = frame([50 * 1.004 ** k for k in range(300)])
    res = screens.run({"AAA": up}, frame([100.0] * 300), {screens.SCREENS[0]: ["NASDAQ:AAA"]})
    assert res[screens.SCREENS[0]] == [{**res[screens.SCREENS[0]][0], "tradingview": True}]
