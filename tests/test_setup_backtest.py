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


def test_examples_pick_a_recent_winner_and_loser_with_their_chart():
    from stockscan.setup_backtest import pick_examples
    idx = pd.bdate_range("2026-01-01", periods=120)
    df = pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.0, "Volume": 1e6}, index=idx)
    base = {"setup": "Base breakout", "ticker": "X", "trigger": 100, "stop": 97, "target": 106, "fill": 100.5,
            "gate": "green", "why": "test", "days": 5}
    trades = [{**base, "date": str(idx[70].date()), "result": "win", "r": 1.9},
              {**base, "date": str(idx[90].date()), "result": "loss", "r": -1.0},
              {**base, "date": str(idx[40].date()), "result": "win", "r": 2.1}]
    ex = pick_examples(trades, {"X": df})["Base breakout"]
    assert [e["result"] for e in ex] == ["win", "loss"] and ex[0]["date"] == str(idx[70].date())
    assert len(ex[0]["bars"]["t"]) == 76 and ex[0]["bars"]["t"][60] == ex[0]["date"]
