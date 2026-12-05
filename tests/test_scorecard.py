from datetime import date

import pandas as pd

from stockscan.scorecard import SWING_RULE, grade, log_calls, summary


def bars(rows, start="2026-10-01"):
    idx = pd.bdate_range(start, periods=len(rows))
    return pd.DataFrame(rows, columns=["High", "Low", "Close"], index=idx)


def swing_bars(rows, base_days=55):
    """base_days of quiet trading at 100 on 1M shares a day, then rows of (open, high, low, close, volume)."""
    quiet = [(99.5, 100, 99, 99.5, 1e6)] * base_days
    idx = pd.bdate_range("2026-07-01", periods=base_days + len(rows))
    return pd.DataFrame(quiet + rows, columns=["Open", "High", "Low", "Close", "Volume"], index=idx)


def swing_call(df):
    return {"type": "swing", "ticker": "X", "date": str(df.index[54].date()), "entry": 101, "stop": 98, "target_2r": 107}


def test_swing_needs_a_close_over_entry_on_heavy_volume_and_a_close_at_target():
    df = swing_bars([(100, 103, 99, 100.5, 3e6),   # intraday over entry, closed under it: no trigger
                     (100, 102, 99, 101.5, 1.2e6),  # closed over entry on light volume: no trigger
                     (101, 103, 100, 102, 1.6e6),  # closed over entry on 1.6x volume: triggers, fill 102
                     (102, 108, 101, 105, 1e6),    # touched the target intraday only: still open
                     (105, 108, 104, 107.5, 1e6)])  # closed over the target: win
    g = grade(log_calls([], [swing_call(df)]), {"X": df}, None, date(2026, 10, 7))[0]
    assert g["status"] == "win" and g["fill"] == 102 and g["result_r"] == 1.38  # (107.5 - 102) / (102 - 98)
    assert g["triggered"] == str(df.index[57].date())


def test_swing_stop_never_triggered_and_late_confirmation():
    stop = swing_bars([(100, 102, 99, 101.5, 2e6), (100, 100, 97, 97.5, 1e6)])
    g = grade(log_calls([], [swing_call(stop)]), {"X": stop}, None, date(2026, 10, 3))[0]
    assert g["status"] == "loss" and g["result_r"] == -1.0
    intraday_only = swing_bars([(100, 103, 99, 100, 3e6)] * 25)
    g = grade(log_calls([], [swing_call(intraday_only)]), {"X": intraday_only}, None, date(2026, 11, 10))[0]
    assert g["status"] == "never_triggered"
    late = swing_bars([(104, 109, 103, 108, 2e6)])  # first heavy close over entry is already past the target
    g = grade(log_calls([], [swing_call(late)]), {"X": late}, None, date(2026, 10, 3))[0]
    assert g["status"] == "never_triggered" and "past the target" in g["note"]


def test_swing_setup_void_when_it_closes_under_the_stop_before_triggering():
    df = swing_bars([(99, 99.5, 97, 97.5, 1e6),     # closed under the 98 stop before any trigger: void
                     (100, 103, 99, 102, 3e6)])     # a later heavy close over entry must not revive it
    g = grade(log_calls([], [swing_call(df)]), {"X": df}, None, date(2026, 10, 3))[0]
    assert g["status"] == "never_triggered" and "under the stop" in g["note"]
    assert g["closed"] == str(df.index[55].date())
    dip = swing_bars([(99, 99.5, 97, 98.5, 1e6)])  # only an intraday dip under the stop: still waiting
    assert grade(log_calls([], [swing_call(dip)]), {"X": dip}, None, date(2026, 10, 3))[0]["status"] == "waiting"


def test_old_intraday_win_is_graded_again_under_her_rule():
    df = swing_bars([(100, 108, 99, 100, 3e6)])  # the old rule called this a win on the intraday high
    old = {**swing_call(df), "status": "win", "result_r": 2.0, "closed": str(df.index[55].date())}
    g = grade([old], {"X": df}, None, date(2026, 10, 3))[0]
    assert g["status"] == "waiting" and g["rule"] == SWING_RULE and "result_r" not in g


def test_put_kept_or_assigned_at_expiry():
    df = bars([(30, 28, 29)] * 10)
    c = {"type": "put", "ticker": "P", "date": "2026-10-01", "strike": 27, "expiration": "2026-10-09", "premium": 0.5, "status": "open"}
    assert grade([c], {"P": df}, None, date(2026, 10, 20))[0]["status"] == "win"
    low = bars([(26, 24, 25)] * 10)
    a = grade([c], {"P": low}, None, date(2026, 10, 20))[0]
    assert a["status"] == "assigned" and a["result_pct"] < 0


def test_long_vs_spy_and_no_double_logging():
    up = bars([(0, 0, 100 + i) for i in range(30)])
    spy = bars([(0, 0, 100)] * 30)
    log = log_calls([], [{"type": "long", "ticker": "L", "date": "2026-10-01"}])
    log = log_calls(log, [{"type": "long", "ticker": "L", "date": "2026-10-02"}])
    assert len(log) == 1
    g = grade(log, {"L": up}, spy, date(2026, 11, 20))[0]
    assert g["ret_5d"] == 5.0 and g["vs_spy_5d"] == 5.0 and g["status"] == "open"  # 60 day horizon not reached
    assert summary([g])["long"]["beat_spy_5d"] == {"right": 1, "of": 1}


def test_act_today_card_is_filled_on_its_log_day_and_recorded_by_setup():
    from stockscan.scorecard import by_setup, calls_from_actions
    df = swing_bars([(100, 102, 99, 101.5, 2e6),   # day 56: the card's trigger close (logged this day)
                     (101, 104, 100, 103, 1e6),
                     (103, 110, 102, 109, 1e6)])  # closes over the 2R target: win
    day = str(df.index[55].date())
    actions = {"as_of": day, "gate": {"color": "green"}, "act": [
        {"ticker": "X", "kind": "swing", "setup": "Bull flag", "trigger": 101, "stop": 98, "target_2r": 107,
         "price": 101.5, "blocked": []}], "ready": [
        {"ticker": "Y", "kind": "swing", "setup": "Base breakout", "trigger": 50, "stop": 47, "target_2r": 56,
         "price": 49.5, "blocked": ["Market gate is red: no new swings."]}]}
    log = log_calls([], calls_from_actions(actions, []))
    assert [c["status"] for c in log] == ["open", "waiting"]
    assert calls_from_actions(actions, log) == []  # the same close is never logged twice
    g = grade(log, {"X": df}, None, date(2026, 10, 7))
    x = next(c for c in g if c["ticker"] == "X")
    assert x["status"] == "win" and x["fill"] == 101.5
    rows = {(r["setup"], r["allowed"]): r for r in by_setup(g)}
    assert rows[("Bull flag", True)]["wins"] == 1 and rows[("Base breakout", False)]["calls"] == 1


def test_card_filled_on_the_newest_close_grades_as_open_without_crashing():
    df = swing_bars([(100, 102, 99, 101.5, 2e6)])
    c = {"type": "card", "ticker": "X", "side": "Base breakout", "date": str(df.index[-1].date()), "entry": 101,
         "stop": 98, "target_2r": 107, "entry_fill": 101.5}
    g = grade(log_calls([], [c]), {"X": df}, None, date(2026, 10, 7))[0]
    assert g["status"] == "open" and g["fill"] == 101.5 and "grade_error" not in g


def test_swing_confirmed_more_than_5pct_over_entry_is_skipped_not_traded():
    # Close 106.5 on heavy volume is 5.4% over the 101 entry: the cards say do not chase, so no trade is graded.
    df = swing_bars([(104, 107, 103, 106.5, 3e6), (106, 106.5, 97, 97.5, 1e6)])
    g = grade(log_calls([], [swing_call(df)]), {"X": df}, None, date(2026, 10, 3))[0]
    assert g["status"] == "never_triggered" and "extended" in g["note"] and g["result_r"] == 0.0
    ok = swing_bars([(101, 104, 100, 104, 3e6), (104, 104.5, 97, 97.5, 1e6)])  # 3% over: a real trade, stopped
    g = grade(log_calls([], [swing_call(ok)]), {"X": ok}, None, date(2026, 10, 3))[0]
    assert g["status"] == "loss" and g["fill"] == 104
