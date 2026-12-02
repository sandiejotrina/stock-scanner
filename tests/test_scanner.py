import pytest
"""Offline tests on synthetic prices. Run with: python -m pytest tests"""

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from stockscan.runner import (
    load_settings, load_universe, run_covered_calls, run_csp, run_long_term,
    run_swing, write_report,
)
from stockscan.scans import support_level

TODAY = date(2026, 10, 5)
CFG = load_settings()


def frame(closes, volumes, spread=0.01):
    closes = np.asarray(closes, dtype=float)
    idx = pd.bdate_range(end=TODAY, periods=len(closes))
    return pd.DataFrame({
        "Open": closes, "High": closes * (1 + spread), "Low": closes * (1 - spread),
        "Close": closes, "Volume": np.asarray(volumes, dtype=float),
    }, index=idx)


def breakout_stock():
    """Steady climb, then a tight 25 day flag just under the high on light volume."""
    rng = np.random.default_rng(1)
    trend = np.linspace(50, 100, 375) * (1 + rng.normal(0, 0.01, 375))
    flag = 100 + rng.normal(0, 0.4, 25)
    vol = np.r_[np.full(375, 3e6), np.full(25, 1.5e6)]
    return frame(np.r_[trend, flag], vol, spread=0.005)


def downtrend_stock():
    rng = np.random.default_rng(2)
    return frame(np.linspace(120, 60, 400) * (1 + rng.normal(0, 0.01, 400)), np.full(400, 3e6))


def spy():
    return frame(np.linspace(400, 440, 400), np.full(400, 5e7))


class FakeSource:
    def __init__(self, earnings_days=60):
        self.earnings_days = earnings_days

    def company_events(self, ticker):
        return {"earnings": TODAY + timedelta(days=self.earnings_days),
                "ex_dividend": None, "market_cap": 5e11}

    def option_chain(self, ticker, min_dte, max_dte, today):
        strikes = np.arange(60, 141, 5.0)
        def side(kind):
            otm = (100 - strikes) if kind == "put" else (strikes - 100)
            mid = np.clip(4 - 0.15 * otm, 0.2, None)
            return pd.DataFrame({"strike": strikes, "bid": mid * 0.97, "ask": mid * 1.03,
                                 "openInterest": 500, "impliedVolatility": 0.45})
        return {"expiration": (today + timedelta(days=35)).isoformat(), "dte": 35,
                "puts": side("put"), "calls": side("call")}

    def fundamentals(self, ticker):
        return {"name": ticker, "market_cap": 1e12, "revenue_growth": 0.3, "earnings_growth": 0.4,
                "gross_margin": 0.7, "operating_margin": 0.4, "fcf": 5e10,
                "debt_to_equity": 40, "forward_pe": 30, "peg": 1.2}


PRICES = {"BRK": breakout_stock(), "DOWN": downtrend_stock()}


def test_universe_parses_multiple_tickers_per_line():
    tickers = load_universe()
    assert len(tickers) > 200 and "NVDA" in tickers and "#" not in "".join(tickers)


def test_swing_finds_breakout_and_skips_downtrend():
    df = run_swing(PRICES, spy(), CFG, FakeSource(), TODAY)
    assert list(df["ticker"]) == ["BRK"]
    row = df.iloc[0]
    assert row["entry"] > row["price"] > row["stop"]
    assert row["risk_pct"] <= 100 * CFG["swing"]["max_risk_pct"]
    assert row["target_2r"] - row["entry"] == pytest.approx(2 * (row["entry"] - row["stop"]), abs=0.02)
    # A stop out should lose about 1% of the account, never more.
    assert row["max_loss_$"] <= CFG["account"]["size"] * CFG["account"]["risk_per_trade_pct"]


def test_swing_drops_names_with_earnings_too_close():
    df = run_swing(PRICES, spy(), CFG, FakeSource(earnings_days=5), TODAY)
    assert df.empty


def test_csp_strike_sits_at_or_below_support():
    df = run_csp(PRICES, CFG, FakeSource(), TODAY)
    assert list(df["ticker"]) == ["BRK"]
    row = df.iloc[0]
    assert row["strike"] <= row["support"] < row["price"]
    assert row["breakeven"] < row["strike"]
    assert row["annualized_pct"] > 0


def test_csp_skips_when_earnings_land_before_expiration():
    assert run_csp(PRICES, CFG, FakeSource(earnings_days=20), TODAY).empty


def test_support_level_ignores_levels_above_price():
    s = {"price": 100, "low20": 96, "sma50": 102, "sma200": 85}
    assert support_level(s) == 96


def test_covered_call_strike_not_below_cost_basis():
    cfg = {**CFG, "holdings": [{"ticker": "BRK", "shares": 200, "cost_basis": 110}]}
    df = run_covered_calls(PRICES, cfg, FakeSource(), TODAY)
    assert df.iloc[0]["strike"] >= 110 and df.iloc[0]["contracts"] == 2


def test_report_writes_all_sections(tmp_path: Path):
    src = FakeSource()
    swing = run_swing(PRICES, spy(), CFG, src, TODAY)
    csp = run_csp(PRICES, CFG, src, TODAY)
    lt = run_long_term({"AI": ["NVDA"]}, src)
    path = write_report(TODAY, swing, csp, pd.DataFrame(), lt, tmp_path)
    text = path.read_text()
    for heading in ("Swing breakouts", "Cash secured puts", "Covered calls", "Long term"):
        assert heading in text
    assert "BRK" in text and "NVDA" in text


def test_loose_setups_are_skipped():
    cfg = {**CFG, "swing": {**CFG["swing"], "max_risk_pct": 0.001}}
    assert run_swing(PRICES, spy(), cfg, FakeSource(), TODAY).empty


def test_stop_sits_2_to_3_atr_under_the_entry():
    # Her rule since 2026-12-02: start from the base low, keep the stop between 2 and 3 ATR under the entry.
    from stockscan.scans import swing_plan
    acct = CFG["account"]
    entry = round(100 * 1.002 + 0.01, 2)
    assert swing_plan({"high50": 100, "base_low": 90, "atr14": 2}, acct)["stop"] == round(entry - 6, 2)  # too far: 3 ATR
    assert swing_plan({"high50": 100, "base_low": 97, "atr14": 2}, acct)["stop"] == round(entry - 4, 2)  # too close: 2 ATR
    assert swing_plan({"high50": 100, "base_low": 95.5, "atr14": 2}, acct)["stop"] == 95.49  # inside the band: base


def test_swing_rows_carry_volume_and_momentum():
    df = run_swing(PRICES, spy(), CFG, FakeSource(), TODAY)
    row = df.iloc[0]
    for k in ("rvol", "up_down_vol", "breakout_volume", "volume_note", "chg_1m", "chg_6m"):
        assert k in df.columns
    assert row["breakout_volume"] > 0


def test_volume_read_wants_heavy_volume_on_the_breakout():
    from stockscan.scans import volume_read
    base = {"vol50": 1_000_000, "up_down_vol": 1.3, "price": 101.0}
    assert "heavy volume" in volume_read({**base, "vol1": 2_000_000}, 100.0)["volume_note"]
    assert "light volume" in volume_read({**base, "vol1": 800_000}, 100.0)["volume_note"]
    waiting = volume_read({**base, "price": 98.0, "vol1": 900_000}, 100.0)
    assert waiting["breakout_volume"] == 1_500_000 and "1.5M" in waiting["volume_note"]


def test_up_down_volume_spots_accumulation():
    import numpy as np
    from stockscan.indicators import up_down_volume
    n = 60
    close = pd.Series(np.arange(n, dtype=float) % 2 + np.arange(n) * 0.1 + 50)  # zigzag up
    vol = pd.Series(np.where(np.arange(n) % 2 == 1, 2_000_000, 1_000_000))  # up days heavier
    df = pd.DataFrame({"Close": close, "Volume": vol})
    assert up_down_volume(df) > 1.5


def test_unknown_earnings_date_fails_closed():
    class NoDates(FakeSource):
        def company_events(self, ticker):
            ev = super().company_events(ticker)
            return {**ev, "earnings": None}
    swing = run_swing(PRICES, spy(), CFG, NoDates(), TODAY)
    assert swing.empty and swing.attrs["unknown_earnings"]
    csp = run_csp(PRICES, CFG, NoDates(), TODAY)
    assert csp.empty and csp.attrs["unknown_earnings"]


def test_breakout_day_does_not_raise_its_own_entry():
    from stockscan.indicators import snapshot
    from stockscan.scans import swing_plan
    closes = [100 + 0.05 * i for i in range(260)]
    df = frame(closes, [1_000_000] * 260, spread=0.5)
    prior_high = float(df["High"].max())
    df.loc[df.index[-1], ["Close", "High"]] = [prior_high + 2, prior_high + 3]  # today breaks out
    df.loc[df.index[-1], "Volume"] = 2_000_000
    s = snapshot(df)
    assert s["pivot50"] == pytest.approx(float(df["High"].iloc[-51:-1].max()))
    plan = swing_plan(s, {"size": 50000, "risk_per_trade_pct": 0.01, "max_position_pct": 0.2}, {"atr_mult": 2})
    assert plan["entry"] < s["price"]  # the entry stays at the old pivot, so today reads as a breakout
    assert plan["entry"] == round(s["pivot50"] * 1.002 + 0.01, 2)


def test_yahoo_symbol_keeps_exchange_suffixes():
    from stockscan.site_data import yahoo_symbol
    assert yahoo_symbol("BRK.B") == "BRK-B" and yahoo_symbol("MOG.A") == "MOG-A"
    assert yahoo_symbol("BA.L") == "BA.L" and yahoo_symbol("3110.T") == "3110.T" and yahoo_symbol("MDA.TO") == "MDA.TO"
