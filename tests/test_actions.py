"""Act today, Get ready, Watching."""
from datetime import date

from stockscan import actions

GREEN = {"color": "green", "swings": True, "puts": True, "setups": "all", "put_delta": "0.20 to 0.30"}
RED = {"color": "red", "swings": False, "puts": False, "setups": [], "put_delta": None}
YELLOW = {"color": "yellow", "swings": True, "puts": True, "setups": ["Base breakout", "Gap hold"],
          "put_delta": "0.15 to 0.20"}


def pt(setup, level, stop, ready=False, kind="Breakout", status="Waiting", **kw):
    return {"kind": kind, "setup": setup, "level": level, "stop": stop, "ready": ready, "status": status,
            "why": "test", "confirm": "A close over it on 1.5x volume.", "hold": "2 to 8 weeks", **kw}


def run(points_by_ticker, gate=GREEN, rs=10, verdicts=None, alerts=None, earnings=None):
    bp = {"by_ticker": {t: {"price": price, "points": pts, "avg_volume": 2_000_000} for t, (price, pts) in points_by_ticker.items()}}
    market = {t: {"vs_spy_3m": rs} for t in points_by_ticker}
    return actions.build(bp, gate, verdicts or {}, market, {}, [], [], alerts or [], earnings or {},
                         date(2026, 12, 2), "2026-12-01")


def test_triggered_swing_is_act_today_with_full_plan():
    a = run({"AAA": (101, [pt("Base breakout", 100, 95, ready=True)])})
    c = a["act"][0]
    assert c["ticker"] == "AAA" and not c["blocked"] and c["target_2r"] == 110 and c["target_3r"] == 115
    assert c["option"]["put_strike"] == 95 and c["option"]["cc_strike"] == 110
    assert "Triggered" in c["action"] and a["summary"].startswith("1 to act on today.")


def test_red_gate_still_shows_the_card_but_blocks_it():
    c = run({"AAA": (101, [pt("Base breakout", 100, 95, ready=True)])}, gate=RED)["act"][0]
    assert c["blocked"] and "no new swings" in c["blocked"][0]


def test_yellow_gate_blocks_setups_it_does_not_allow():
    a = run({"AAA": (101, [pt("Bull flag", 100, 95, ready=True)]),
             "BBB": (101, [pt("Base breakout", 100, 95, ready=True)])}, gate=YELLOW)
    by = {c["ticker"]: c for c in a["act"]}
    assert by["AAA"]["blocked"] and not by["BBB"]["blocked"]


def test_get_ready_within_2_percent_and_watching_beyond():
    a = run({"NEAR": (99, [pt("Base breakout", 100, 95)]), "FAR": (90, [pt("Base breakout", 100, 95)])})
    assert [c["ticker"] for c in a["ready"]] == ["NEAR"] and a["watching"] == 1 and not a["act"]


def test_laggards_and_wide_stops_stay_off_the_list():
    assert not run({"AAA": (101, [pt("Base breakout", 100, 95, ready=True)])}, rs=-5)["act"]
    assert not run({"AAA": (101, [pt("Base breakout", 100, 85, ready=True)])})["act"]  # 15% stop: past the 12% ceiling
    assert run({"AAA": (101, [pt("Base breakout", 100, 90, ready=True)])})["act"]  # 10%: allowed, sized smaller


def test_earnings_inside_the_hold_blocks_a_swing():
    c = run({"AAA": (101, [pt("Base breakout", 100, 95, ready=True)])}, earnings={"AAA": "2026-12-10"})["act"][0]
    assert any("Earnings in 8 days" in b for b in c["blocked"])


def test_pullback_trigger_is_the_prior_day_high_and_needs_the_zone():
    p = pt("Pullback to support", 105, 95, kind="Pullback", status="In the zone. Buy on a close over 100.5.",
           trigger=100.5)
    a = run({"AAA": (99.8, [p])})
    assert a["ready"] and a["ready"][0]["trigger"] == 100.5
    p2 = {**p, "status": "Waiting for a pullback: 3% over the top of the zone."}
    assert not run({"AAA": (99.8, [p2])})["ready"]


def test_long_term_buy_point_needs_buy_zone_now():
    p = pt("Long term buy point", 50, 45, ready=True, kind="Long term", status="At the buy point.",
           zone_low=48, zone_high=55)
    assert run({"AAA": (50.5, [p])}, verdicts={"AAA": {"verdict": "Buy zone now"}})["act"][0]["kind"] == "long"
    assert not run({"AAA": (50.5, [p])}, verdicts={"AAA": {"verdict": "Wait"}})["act"]


def test_broken_void_level_is_act_today():
    a = run({"AAA": (94, [])}, alerts=[{"ticker": "AAA", "level": 95, "kind": "void, cross down"}])
    assert a["act"][0]["setup"] == "Void level broken"


def test_one_card_per_name():
    a = run({"AAA": (99, [pt("Base breakout", 100, 95), pt("Bull flag", 99.5, 95)])})
    assert len(a["ready"]) == 1 and a["ready"][0]["also_fits"]


def test_strikes_round_to_listed_increments():
    assert actions.strike_at_or_below(23.7) == 23.5 and actions.strike_at_or_below(187.3) == 185
    assert actions.strike_at_or_above(412.1) == 415


def test_summary_counts_only_unblocked_as_actionable():
    a = run({"AAA": (101, [pt("Base breakout", 100, 95, ready=True)])}, gate=RED)
    assert a["summary"].startswith("Nothing to act on today. 1 more triggered but blocked")


def test_do_not_chase_a_card_already_far_over_its_trigger():
    c = run({"AAA": (106, [pt("Shakeout reclaim", 100, 98, ready=True)])})["act"][0]
    assert any("do not chase" in b for b in c["blocked"])


def test_setup_that_lost_money_in_the_backtest_is_blocked_and_history_shown():
    bt = {"by_setup": {"Bull flag": {"all": {"trades": 89, "win_rate": 0.43, "avg_r": -0.07, "profit_factor": 0.89, "enough": True},
                                     "green": {"trades": 45, "avg_r": 0.05}},
                       "Base breakout": {"all": {"trades": 1147, "win_rate": 0.51, "avg_r": 0.16, "profit_factor": 1.32, "enough": True}}}}
    bp = {"by_ticker": {"AAA": {"price": 101, "points": [pt("Bull flag", 100, 95, ready=True)], "avg_volume": 2e6},
                        "BBB": {"price": 101, "points": [pt("Base breakout", 100, 95, ready=True)], "avg_volume": 2e6}}}
    a = actions.build(bp, GREEN, {}, {"AAA": {"vs_spy_3m": 5}, "BBB": {"vs_spy_3m": 5}}, {}, [], [], [], {},
                      date(2026, 12, 2), "2026-12-01", bt)
    by = {c["ticker"]: c for c in a["act"]}
    assert any("no real edge" in b for b in by["AAA"]["blocked"]) and not by["BBB"]["blocked"]
    assert "1147 trades" in by["BBB"]["history"] and "In green markets: 45 trades" in by["AAA"]["history"]


def test_thin_or_cheap_stocks_never_become_swing_cards():
    bp = {"by_ticker": {"THIN": {"price": 49.5, "avg_volume": 10_000, "points": [pt("Shakeout reclaim", 48.6, 47.4, ready=True)]},
                        "CHEAP": {"price": 14.6, "avg_volume": 900_000, "points": [pt("Pullback to support", 14.5, 13.6, ready=True)]}}}
    a = actions.build(bp, GREEN, {}, {"THIN": {"vs_spy_3m": 5}, "CHEAP": {"vs_spy_3m": 5}}, {}, [], [], [], {},
                      date(2026, 12, 2), "2026-12-01")
    assert not a["act"] and a["watching"] == 2


def test_turning_lists_quality_names_one_step_from_a_ready_chart():
    bp = {"by_ticker": {
        "NEAR": {"price": 100, "points": [], "none": {"why": "Lower highs and lower lows.", "change": "A close over 102.", "level": 102}},
        "FAR": {"price": 100, "points": [], "none": {"why": "x", "change": "y", "level": 120}},
        "WEAK": {"price": 100, "points": [], "none": {"why": "x", "change": "y", "level": 101}},
        "ONE": {"price": 50, "points": []}}}
    good = {"quality": {"passed": 5, "known": 5}, "verdict": "Wait"}
    verdicts = {"NEAR": good, "FAR": good, "WEAK": {**good, "quality": {"passed": 2, "known": 5}},
                "ONE": {"quality": {"passed": 4, "known": 5}, "verdict": "Buy zone, wait for the chart",
                        "chart": {"failed": ["Not sliding"]}}}
    t = actions.turning(bp, verdicts)
    assert [r["ticker"] for r in t] == ["ONE", "NEAR"] and t[1]["dist_pct"] == 2.0


def test_heads_up_flags_gate_change_earnings_and_breakdowns():
    h = actions.heads_up(GREEN, {"color": "red"}, {"AAA": "2026-12-05", "BBB": "2027-01-30"},
                         {"AAA": "Get ready", "BBB": "Act today"},
                         {"breaks_down": [{"ticker": "CCC", "confirmed": True, "level": 50, "rvol": 2.1}]},
                         {"CCC": {"verdict": "Buy zone now"}}, date(2026, 12, 2))
    kinds = [x["kind"] for x in h]
    assert kinds == ["gate", "earnings", "breakdown"] and "in 3 days" in h[1]["text"]


def test_long_term_card_uses_quality_checks_and_flags_odd_fair_value():
    p = pt("Long term buy point", 23, 20, ready=True, kind="Long term", status="At the buy point.", zone_low=21, zone_high=23.6)
    v = {"verdict": "Buy zone now", "price": 23.3, "fair": {"mid": 63.7},
         "quality": {"passed": 5, "known": 5, "checks": {"Revenue growing": True, "Healthy margins": True,
                     "Free cash flow positive": True, "Debt manageable": True, "Earnings growing": True}}}
    c = run({"RELY": (23.3, [p])}, verdicts={"RELY": v})["act"][0]
    assert c["fundamentals"]["summary"].startswith("5 of 5 long term quality checks pass")
    assert "unreliable" in c["fundamentals"]["warning"]


def test_holding_breakouts_keep_liquid_names_still_above_the_old_ceiling():
    ranges = {"breaks_up": [{"ticker": "OK", "level": 100, "range_low": 90, "date": "2026-11-30", "rvol": 1.3, "confirmed": False, "holding": True},
                            {"ticker": "RAN", "level": 100, "range_low": 90, "date": "2026-11-30", "rvol": 2, "confirmed": True, "holding": True},
                            {"ticker": "FELL", "level": 100, "range_low": 90, "date": "2026-11-30", "rvol": 2, "confirmed": True, "holding": False}],
              "after_drop": {"breaks_up": [{"ticker": "THIN", "level": 50, "range_low": 45, "date": "2026-11-30", "rvol": 2, "confirmed": True, "holding": True}]}}
    bp = {"by_ticker": {"OK": {"price": 103, "avg_volume": 2e6}, "RAN": {"price": 125, "avg_volume": 2e6},
                        "FELL": {"price": 99, "avg_volume": 2e6}, "THIN": {"price": 51, "avg_volume": 10_000}}}
    h = actions.holding_breakouts(ranges, bp, {"OK": {"quality": {"passed": 5, "known": 5}}}, {})
    assert [x["ticker"] for x in h] == ["OK"]
    assert h[0]["above_pct"] == 3.0 and h[0]["stop"] == 97.0 and "should now act as the floor" in h[0]["plan"]


def test_todo_list_orders_market_decisions_checks_charts_alerts():
    out = {"act": [{"ticker": "AAA", "kind": "long", "setup": "Long term buy point", "action": "Buy a first piece near 50.", "blocked": []},
                   {"ticker": "BBB", "kind": "swing", "setup": "Base breakout", "action": "x", "blocked": ["Market gate is red: no new swings."]}],
           "heads_up": [{"kind": "earnings", "tickers": ["CCC"], "text": "CCC reports earnings in 3 days."}],
           "holding": [{"ticker": "DDD", "above_pct": 2.0, "level": 40, "plan": "Buy idea.", "quality_ok": True, "verdict": "Wait"}],
           "turning": [{"ticker": "EEE", "level": 60, "quality": "5 of 5", "needs": "A close over 60."}],
           "ready": [{"ticker": "FFF", "trigger": 70, "setup": "Base breakout", "distance_pct": 1.0, "blocked": []}]}
    t = actions.todo_list(out, {"color": "green", "text": "Confirmed uptrend.", "indexes": []})
    assert [x["kind"] for x in t] == ["market", "decide", "check", "chart", "chart", "alert"]
    assert [x["ticker"] for x in t[1:]] == ["AAA", "CCC", "DDD", "EEE", "FFF"]  # BBB is blocked: no decision today


def test_card_stop_moves_into_the_2_to_3_atr_band_and_shows_it():
    stop, n, note = actions.atr_stop(100, 99.5, 1.0)
    assert stop == 98.0 and n == 2.0 and "Moved down to 2 ATR" in note
    stop, n, note = actions.atr_stop(100, 90, 1.0)
    assert stop == 97.0 and n == 3.0 and "Moved up to 3 ATR" in note
    assert actions.atr_stop(100, 97.5, 1.0)[:2] == (97.5, 2.5)
    bp = {"by_ticker": {"AAA": {"price": 101, "avg_volume": 2e6, "atr14": 1.0,
                                "points": [pt("Shakeout reclaim", 100, 99.5, ready=True)]}}}
    c = actions.build(bp, GREEN, {}, {"AAA": {"vs_spy_3m": 5}}, {}, [], [], [], {}, date(2026, 12, 2), "2026-12-01")["act"][0]
    assert c["stop"] == 98.0 and c["stop_atr"] == 2.0 and c["structure_stop"] == 99.5 and c["target_2r"] == 104.0


def test_setup_with_a_tiny_edge_is_blocked_too():
    bt = {"by_setup": {"Bull flag": {"all": {"trades": 78, "win_rate": 0.45, "avg_r": 0.01, "profit_factor": 1.01, "enough": True}}}}
    bp = {"by_ticker": {"AAA": {"price": 101, "points": [pt("Bull flag", 100, 95, ready=True)], "avg_volume": 2e6}}}
    c = actions.build(bp, GREEN, {}, {"AAA": {"vs_spy_3m": 5}}, {}, [], [], [], {}, date(2026, 12, 2), "2026-12-01", bt)["act"][0]
    assert any("no real edge" in b for b in c["blocked"])


def test_possible_buyout_never_reaches_act_today():
    bp = {"by_ticker": {"AAA": {"price": 101, "avg_volume": 2e6, "buyout_flag": "Possible buyout: pinned.",
                                "points": [pt("Base breakout", 100, 98, ready=True)]}}}
    a = actions.build(bp, GREEN, {}, {"AAA": {"vs_spy_3m": 5}}, {}, [], [], [], {}, date(2026, 12, 2), "2026-12-01")
    assert not a["act"] and a["check_news"][0]["ticker"] == "AAA"


def test_heads_up_skips_a_break_down_that_closed_back_inside_the_range():
    downs = {"breaks_down": [{"ticker": "BACK", "confirmed": True, "holding": False, "level": 58.12, "rvol": 1.75},
                             {"ticker": "STILL", "confirmed": True, "holding": True, "level": 40, "rvol": 2.0}]}
    v = {"BACK": {"verdict": "Buy zone now"}, "STILL": {"verdict": "Buy zone now"}}
    h = actions.heads_up(GREEN, {"color": "green"}, {}, {}, downs, v, date(2026, 12, 4))
    assert [x["tickers"] for x in h if x["kind"] == "breakdown"] == [["STILL"]]


def test_card_text_drops_the_ceiling_note_when_the_atr_stop_is_inside_the_cap():
    from stockscan.actions import _status_for_stop
    s = "In the zone. This is the setup. The stop is 12.2% away, past the 12% ceiling."
    assert _status_for_stop(s, 6.8) == "In the zone. This is the setup."  # EOG 2026-12-29: 3 ATR stop pulled it in
    assert _status_for_stop(s, 12.5) == s  # still past the cap: keep the warning
    assert _status_for_stop(s, None) == s


def test_backtest_line_names_the_real_window_not_5_years():
    from stockscan.actions import backtest_label, history_line
    ctx = {"gate": {"color": "red"}, "backtest_since": "2023-01-17", "backtest_until": "2026-12-31",
           "backtests": {"Bull flag": {"all": {"trades": 52, "win_rate": 0.4, "avg_r": 0.1, "profit_factor": 1.15, "enough": True}}}}
    assert backtest_label(ctx) == "Backtest 2023 to 2026"
    line = history_line("Bull flag", ctx)
    assert line.startswith("Backtest 2023 to 2026: 52 trades") and "5 year" not in line
    assert backtest_label({}) == "Backtest"
