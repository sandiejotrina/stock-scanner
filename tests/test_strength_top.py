"""RS rating, group rank and the Top 3 score."""
from datetime import date

import numpy as np
import pandas as pd

from stockscan import actions
from stockscan.strength import group_ranks, rs_ratings


def frame(rate, n=300):
    c = np.array([100 * (1 + rate) ** k for k in range(n)])
    return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1e6},
                        index=pd.bdate_range("2025-01-01", periods=n))


def test_rs_rating_ranks_the_strongest_highest():
    r = rs_ratings({"FAST": frame(0.004), "MID": frame(0.001), "SLOW": frame(-0.002)})
    assert r["FAST"] == 99 and r["FAST"] > r["MID"] > r["SLOW"] >= 1


def test_group_rank_uses_the_median_and_needs_3_members():
    ratings = {"A": 90, "B": 80, "C": 70, "D": 20, "E": 30, "F": 40, "G": 99}
    rows, best = group_ranks(ratings, {"A": ["Hot"], "B": ["Hot"], "C": ["Hot"], "D": ["Cold"], "E": ["Cold"],
                                       "F": ["Cold"], "G": ["Tiny", "Cold"]})
    assert [r["group"] for r in rows] == ["Hot", "Cold"] and rows[0]["rs"] == 80
    assert best["G"]["group"] == "Cold" and best["A"]["group_rank"] == 1
    _, best = group_ranks(ratings, {"A": ["Hot"], "B": ["Hot"], "C": ["Hot"], "D": ["Cold"], "E": ["Cold"],
                                    "F": ["Cold", "Hot", "Cold"]})
    assert best["F"]["group"] == "Cold"  # its main group, not the stronger one it also touches


def test_top_ideas_put_actionable_allowed_and_strong_first():
    GREEN = {"color": "green", "swings": True, "puts": True, "setups": "all", "put_delta": "0.20 to 0.30"}
    ctx = {"market": {"AAA": {"rs_rating": 95, "group_pct": 90, "up_down_vol": 1.5},
                      "BBB": {"rs_rating": 40, "group_pct": 20, "up_down_vol": 0.9},
                      "CCC": {"rs_rating": 99, "group_pct": 99, "up_down_vol": 2.0}},
           "verdicts": {}, "gate": GREEN, "backtests": {"Base breakout": {"all": {"avg_r": 0.16}}},
           "insiders": {}, "congress": {}}
    out = {"act": [{"ticker": "BBB", "kind": "swing", "setup": "Base breakout", "blocked": []},
                   {"ticker": "AAA", "kind": "swing", "setup": "Base breakout", "blocked": []}],
           "ready": [{"ticker": "CCC", "kind": "swing", "setup": "Base breakout", "distance_pct": 1.0, "blocked": []}],
           "holding": [], "turning": [], "screens": {}}
    t = actions.top_ideas(out, ctx)
    assert [i["ticker"] for i in t["top"]] == ["AAA", "BBB", "CCC"]  # triggered and allowed beat a stronger name not yet triggered
    assert t["top"][0]["score"] > t["top"][1]["score"] and set(t["top"][0]["parts"]) == set(actions.SCORE_WEIGHTS)


def test_ew_is_never_an_idea_or_a_screen_match():
    from stockscan import screens
    ctx = {"market": {}, "verdicts": {}, "gate": {"color": "green", "swings": True, "setups": "all"}, "backtests": {},
           "insiders": {}, "congress": {}}
    out = {"act": [], "ready": [], "holding": [], "turning": [],
           "screens": {"Long Swing - Stage 2 Leaders": [{"ticker": "EW", "liquid": True, "status": "x", "why": "y"}]}}
    assert actions.top_ideas(out, ctx)["top"] == []
    assert screens.run({"EW": frame(0.004)}, frame(0.0))[screens.SCREENS[0]] == []
