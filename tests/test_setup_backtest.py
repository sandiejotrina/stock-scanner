"""The setup backtest's trade grading."""
import pandas as pd

from stockscan.setup_backtest import simulate, stats


def bars(rows):
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"], index=pd.bdate_range("2026-01-01", periods=len(rows)))


def test_win_on_a_close_at_target_and_loss_on_a_low_through_the_stop():
    win = bars([(100, 101, 99, 100), (100, 104, 99.5, 103), (103, 107, 102, 106.5)])
    assert simulate(win, 0, 100, 97, 106) == {"result": "win", "r": 2.17, "days": 2}
    gap = bars([(100, 101, 99, 100), (95, 96, 94, 95)])  # gaps under the stop: fills at the open
    assert simulate(gap, 0, 100, 97, 106)["r"] == -1.67


def test_stats_need_20_trades_to_count():
    s = stats([{"result": "win", "r": 2, "days": 5}] * 5 + [{"result": "loss", "r": -1, "days": 3}] * 5)
    assert s["trades"] == 10 and s["avg_r"] == 0.5 and s["profit_factor"] == 2.0 and not s["enough"]
