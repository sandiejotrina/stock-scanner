"""Offline tests for the dashboard pipeline: insiders, Congress, lineup scoring and the full build."""

import json
from datetime import date, timedelta

import pandas as pd

from stockscan import congress, insiders, site_data
from test_scanner import FakeSource, breakout_stock, downtrend_stock, spy

OPENINSIDER_HTML = """
<table class="tinytable"><thead><tr>
<th>X</th><th>Filing Date</th><th>Trade Date</th><th>Ticker</th><th>Company Name</th><th>Insider Name</th>
<th>Title</th><th>Trade Type</th><th>Price</th><th>Qty</th><th>Owned</th><th>ΔOwn</th><th>Value</th></tr></thead>
<tbody>
<tr><td></td><td>2026-10-01 16:05:01</td><td>2026-09-29</td><td>VRT</td><td>Vertiv</td><td>Doe Jane</td><td>CEO</td><td>P - Purchase</td><td>$120.50</td><td>+10,000</td><td>50,000</td><td>+25%</td><td>+$1,205,000</td></tr>
<tr><td></td><td>2026-10-02 16:05:01</td><td>2026-09-30</td><td>VRT</td><td>Vertiv</td><td>Roe Rick</td><td>Dir</td><td>P - Purchase</td><td>$121.00</td><td>+1,000</td><td>9,000</td><td>+12%</td><td>+$121,000</td></tr>
<tr><td></td><td>2026-10-02 16:05:01</td><td>2026-09-30</td><td>XYZ</td><td>Xyz Corp</td><td>Lee Al</td><td>Dir</td><td>S - Sale</td><td>$10.00</td><td>-1,000</td><td>0</td><td>-100%</td><td>-$10,000</td></tr>
</tbody></table>"""

PTR_TEXT = """ID Owner Asset Transaction Type Date Notification Date Amount Cap. Gains > $200?
SP Vertiv Holdings Co (VRT) [ST] P 09/02/2026 09/20/2026 $15,001 - $50,000
FILING STATUS: New
Apple Inc. (AAPL) [ST] S (partial) 08/28/2026 09/20/2026 $1,001 - $15,000
US Treasury Bill [GS] P 08/28/2026 09/20/2026 $50,001 - $100,000"""


def test_openinsider_keeps_only_purchases_and_finds_cluster():
    rows = insiders.parse_openinsider(OPENINSIDER_HTML)
    assert set(rows["ticker"]) == {"VRT"}
    summary = insiders.summarize(rows)
    assert summary[0]["ticker"] == "VRT" and summary[0]["cluster"] and summary[0]["insiders"] == 2
    assert summary[0]["total_value"] == 1326000 and summary[0]["top_role"] == "CEO"


def test_house_ptr_parsing_reads_stock_lines_only():
    filing = {"First": "Jane", "Last": "Smith", "Year": "2026", "DocID": "20031234", "filed": "2026-09-21"}
    rows = congress.parse_house_ptr(PTR_TEXT, filing)
    assert [(r["ticker"], r["type"]) for r in rows] == [("VRT", "buy"), ("AAPL", "sell")]
    assert rows[0]["owner"] == "SP" and rows[0]["lag_days"] == 19 and rows[0]["amount_low"] == 15001


def test_leader_matching_avoids_common_names():
    assert congress.leader_role("Mike Johnson") == "Speaker of the House"
    assert congress.leader_role("Hank Johnson") is None
    assert congress.leader_role("Chuck Schumer") == "Senate Minority Leader"


def test_lineup_rewards_alignment_and_punishes_downtrend():
    places = [{"theme_name": "AI power", "layer": "Cooling", "name": "Vertiv", "exposure": "pure play", "chokepoint": True}]
    good = site_data.lineup_score(
        "VRT", places, {"VRT": {"trend": "uptrend", "vs_spy_3m": 5, "breakout_setup": True}},
        {"VRT": {"cluster": True, "insiders": 2, "top_role": "CEO"}},
        {"VRT": {"leaders": ["Mike Johnson (Speaker of the House)"], "net_buyers": 1, "buyers": ["Mike Johnson"]}}, set(),
    )
    bad = site_data.lineup_score("VRT", places, {"VRT": {"trend": "downtrend", "vs_spy_3m": -5, "breakout_setup": False}}, {}, {}, set())
    assert good["score"] > 15 > bad["score"]
    assert "Downtrend" in [r["text"] for r in bad["reasons"]]


def test_full_build_offline_with_fake_sources(tmp_path, monkeypatch):
    research = tmp_path / "research"
    (research / "themes").mkdir(parents=True)
    (research / "briefs").mkdir()
    theme = {"id": "t1", "name": "Test theme", "thesis": "x", "layers": [{"name": "L1", "why": "", "bottleneck": "high",
             "companies": [{"ticker": "BRK", "name": "Breakout Co", "role": "r", "exposure": "pure play", "chokepoint": True, "us_tradable": True},
                           {"ticker": "3110.T", "name": "Foreign Co", "role": "r", "exposure": "major", "chokepoint": True, "us_tradable": False}]}]}
    (research / "themes" / "t1.json").write_text(json.dumps(theme))
    (research / "briefs" / "2026-10-05.json").write_text(json.dumps({"date": "2026-10-05", "signals": []}))
    out = tmp_path / "data"
    monkeypatch.setattr(site_data, "RESEARCH", research)
    monkeypatch.setattr(site_data, "OUT", out)

    from stockscan import data as yahoo, runner
    fake = FakeSource()
    frames = {"BRK": breakout_stock(), "DOWN": downtrend_stock(), "SPY": spy(), "3110.T": breakout_stock()}
    monkeypatch.setattr(yahoo, "load_prices", lambda syms: {s: frames[s] for s in syms if s in frames})
    monkeypatch.setattr(yahoo, "company_events", fake.company_events)
    monkeypatch.setattr(yahoo, "option_chain", fake.option_chain)
    monkeypatch.setattr(yahoo, "valuation_inputs", lambda t: {})  # keep the test off the network
    monkeypatch.setattr(yahoo, "fundamentals", lambda t: {})
    monkeypatch.setattr(runner, "load_universe", lambda: ["DOWN"])
    monkeypatch.setattr(insiders, "fetch", lambda **k: insiders.summarize(insiders.parse_openinsider(OPENINSIDER_HTML)))
    monkeypatch.setattr(congress, "fetch", lambda **k: {"sources": ["fake"], "errors": [], "trades": [], "by_ticker": []})

    from datetime import datetime, timezone
    monkeypatch.setattr(site_data, "_now", lambda: datetime(2026, 10, 5, 22, 0, tzinfo=timezone.utc))
    meta = site_data.build()
    assert meta["errors"] == [] and meta["briefs"] == ["2026-10-05"]
    assert meta["prices_as_of"] == "2026-10-05"  # the newest close, not the run date
    market = json.loads((out / "market.json").read_text())
    assert {"BRK", "DOWN", "3110.T"} <= set(market)
    setups = json.loads((out / "setups.json").read_text())
    assert [r["ticker"] for r in setups["swing"]] == ["BRK"]  # foreign names never become trade ideas
    lineup = json.loads((out / "lineup.json").read_text())
    assert lineup[0]["ticker"] in {"BRK", "3110.T"} and lineup[0]["chokepoint"]
    assert json.loads((out / "themes.json").read_text())[0]["pct_uptrend"] == 100


SENATE_PTR = """<table class="table"><thead><tr><th>#</th><th>Transaction Date</th><th>Owner</th><th>Ticker</th>
<th>Asset Name</th><th>Asset Type</th><th>Type</th><th>Amount</th><th>Comment</th></tr></thead><tbody>
<tr><td>1</td><td>09/10/2026</td><td>Spouse</td><td><a href="#">VRT</a></td><td>Vertiv Holdings</td><td>Stock</td>
<td>Purchase</td><td>$15,001 - $50,000</td><td>--</td></tr>
<tr><td>2</td><td>09/11/2026</td><td>Self</td><td>--</td><td>US Treasury Note</td><td>Other Securities</td>
<td>Purchase</td><td>$50,001 - $100,000</td><td>--</td></tr>
<tr><td>4</td><td>09/11/2026</td><td>Self</td><td>--</td><td>Some Fund</td><td>Stock</td>
<td>Sale (Full)</td><td>$1,001 - $15,000</td><td>--</td></tr>
<tr><td>3</td><td>09/12/2026</td><td>Self</td><td>AAPL</td><td>Apple Inc.</td><td>Stock</td>
<td>Sale (Partial)</td><td>$1,001 - $15,000</td><td>--</td></tr></tbody></table>"""


def test_senate_ptr_parsing_keeps_stock_trades():
    filing = {"first": "John", "last": "Thune", "filed": "2026-09-30", "url": "https://efdsearch.senate.gov/x"}
    rows = congress.parse_senate_ptr(SENATE_PTR, filing)
    assert [(r["ticker"], r["type"], r["owner"]) for r in rows] == [("VRT", "buy", "SP"), ("AAPL", "sell", "")]
    assert rows[0]["chamber"] == "Senate" and rows[0]["lag_days"] == 20
    assert rows[0]["leader"] == "Senate Majority Leader"


def test_fetch_combines_house_and_senate_when_quiver_fails(monkeypatch):
    def boom(days):
        raise RuntimeError("401")
    monkeypatch.setattr(congress, "fetch_quiver", boom)
    monkeypatch.setattr(congress, "fetch_house", lambda d: [congress._row("House Clerk", "A B", "House", "", "VRT", "P", "2026-09-01", "2026-09-20", "$1,001 - $15,000")])
    monkeypatch.setattr(congress, "fetch_senate", lambda d: [congress._row("Senate eFD", "C D", "Senate", "", "VRT", "Purchase", "2026-09-02", "2026-09-21", "$1,001 - $15,000")])
    out = congress.fetch(60)
    assert len(out["trades"]) == 2 and out["by_ticker"][0]["buyers"] == ["A B", "C D"]
    assert out["sources"] == ["House Clerk (1 trades)", "Senate eFD (1 trades)"]


def test_put_ideas_are_quoted_with_reasons_not_dropped():
    from datetime import date as _d
    import numpy as np
    import pandas as pd
    from stockscan.runner import load_settings, quote_put_ideas

    idx = pd.bdate_range(end="2026-10-07", periods=260)
    close = pd.Series(np.linspace(100, 140, len(idx)), index=idx)
    df = pd.DataFrame({"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": 2e6})

    class Src:
        def option_chain(self, t, lo, hi, today):
            puts = pd.DataFrame({"strike": [120.0, 125.0, 130.0], "bid": [1.0, 1.5, 2.0], "ask": [1.05, 1.6, 2.1],
                                 "openInterest": [500, 500, 500], "impliedVolatility": [0.3, 0.3, 0.3]})
            return {"expiration": "2026-11-20", "dte": 43, "puts": puts, "calls": puts}

        def company_events(self, t):
            return {"earnings": _d(2026, 10, 30), "ex_dividend": None, "market_cap": 1e11}

    rows = quote_put_ideas([{"ticker": "gild", "strike": 126, "added": "2026-10-08"}, {"ticker": "NOPE"}],
                           {"GILD": df}, load_settings(), Src(), _d(2026, 10, 8))
    g, n = rows
    assert g["ticker"] == "GILD" and g["strike"] == 125.0 and g["premium"] == 1.55
    assert "earnings before expiry" in g["status"]
    assert n["status"].startswith("No price data")


def test_vix_status_zones_and_percentile():
    from datetime import date as _d
    import numpy as np
    import pandas as pd
    from stockscan.site_data import vix_status

    idx = pd.bdate_range(end="2026-10-07", periods=300)
    calm = vix_status(pd.DataFrame({"Close": np.r_[np.full(299, 20.0), 13.0]}, index=idx), _d(2026, 10, 8))
    assert calm["zone"] == "Calm" and calm["pct_1y"] == 0 and "thin" in calm["puts"]
    fear = vix_status(pd.DataFrame({"Close": np.r_[np.linspace(12, 25, 299), 35.0]}, index=idx), _d(2026, 10, 8))
    assert fear["zone"] == "Fear" and fear["pct_1y"] == 100 and len(fear["history"]) == 60


def test_put_idea_without_live_quotes_uses_last_trade_and_says_so():
    from datetime import date as _d
    import numpy as np
    import pandas as pd
    from stockscan.runner import load_settings, quote_put_ideas

    idx = pd.bdate_range(end="2026-10-07", periods=260)
    close = pd.Series(np.linspace(100, 140, len(idx)), index=idx)
    df = pd.DataFrame({"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": 2e6})

    class Src:
        def option_chain(self, t, lo, hi, today):
            puts = pd.DataFrame({"strike": [120.0, 125.0], "bid": [0.0, 0.0], "ask": [0.0, 0.0], "lastPrice": [1.1, 1.6],
                                 "openInterest": [900, np.nan], "impliedVolatility": [0.3, 0.3]})
            return {"expiration": "2026-11-20", "dte": 43, "puts": puts, "calls": puts}

        def company_events(self, t):
            return {"earnings": _d(2026, 12, 1), "ex_dividend": None, "market_cap": 1e11}

    (g,) = quote_put_ideas([{"ticker": "GILD", "strike": 126}], {"GILD": df}, load_settings(), Src(), _d(2026, 10, 8))
    assert g["strike"] == 125.0 and g["premium"] == 1.6 and "last trade" in g["status"]


def test_stale_prices_are_flagged_with_the_close_date():
    from datetime import datetime, timezone
    # Refresh at 00:44 UTC Tuesday Oct 20 (Monday evening in the US) that only got Friday's bars.
    tue_early = datetime(2026, 10, 20, 0, 44, tzinfo=timezone.utc)
    assert site_data.expected_session(tue_early) == date(2026, 10, 19)
    note = site_data.stale_prices_note(date(2026, 10, 16), tue_early)
    assert note and "2026-10-16" in note and "2026-10-19" in note
    assert site_data.stale_prices_note(date(2026, 10, 19), tue_early) is None
    assert "backfill" not in note  # offline, the backfill state is unknown, so say nothing about it
    off = site_data.stale_prices_note(date(2026, 10, 16), tue_early, backfill_on=False)
    assert off.startswith("Stale prices") and "MASSIVE_API_KEY" in off  # the rerun rule still reads "Stale prices"
    assert "MASSIVE_API_KEY" not in site_data.stale_prices_note(date(2026, 10, 16), tue_early, backfill_on=True)
    # Saturday morning only expects Friday; Monday before the close still expects Friday.
    assert site_data.expected_session(datetime(2026, 10, 17, 12, 15, tzinfo=timezone.utc)) == date(2026, 10, 16)
    assert site_data.expected_session(datetime(2026, 10, 19, 13, 0, tzinfo=timezone.utc)) == date(2026, 10, 16)
    # After the close on a weekday, that day's bar is expected.
    assert site_data.expected_session(datetime(2026, 10, 19, 21, 45, tzinfo=timezone.utc)) == date(2026, 10, 19)


def test_price_batches_never_mix_exchanges():
    from stockscan.data import exchange_batches, exchange_of
    assert exchange_of("SPY") == exchange_of("BRK-B") == exchange_of("^VIX") == "US"
    assert exchange_of("6857.T") == "T" and exchange_of("2330.TW") == "TW" and exchange_of("BANB.SW") == "SW"
    batches = exchange_batches(["6857.T", "AAPL", "2330.TW", "SPY", "^VIX", "3110.T", "MSFT"], chunk=2)
    for b in batches:
        assert len({exchange_of(t) for t in b}) == 1 and len(b) <= 2
    assert sorted(t for b in batches for t in b) == sorted(["6857.T", "AAPL", "2330.TW", "SPY", "^VIX", "3110.T", "MSFT"])


def test_midday_bar_is_dropped_until_the_market_closes():
    from datetime import datetime, timezone

    from stockscan.data import drop_unfinished_bar
    df = pd.DataFrame({"Close": [1.0, 2.0]}, index=pd.to_datetime(["2026-10-29", "2026-10-30"]))
    midday = datetime(2026, 10, 30, 15, 52, tzinfo=timezone.utc)   # 11:52am in New York, the Oct 30 run
    evening = datetime(2026, 10, 30, 21, 0, tzinfo=timezone.utc)   # 5pm in New York
    assert list(drop_unfinished_bar(df, "PWR", midday)["Close"]) == [1.0]
    assert list(drop_unfinished_bar(df, "PWR", evening)["Close"]) == [1.0, 2.0]
    assert list(drop_unfinished_bar(df, "6857.T", midday)["Close"]) == [1.0, 2.0]  # Tokyo closed hours before
    assert list(drop_unfinished_bar(df, "SIE.DE", datetime(2026, 10, 30, 13, 0, tzinfo=timezone.utc))["Close"]) == [1.0]


def test_put_idea_is_quoted_at_the_expiry_the_brief_picked():
    from datetime import date as _d
    import numpy as np
    import pandas as pd
    from stockscan.runner import load_settings, quote_put_ideas

    idx = pd.bdate_range(end="2026-10-29", periods=260)
    close = pd.Series(np.linspace(300, 340, len(idx)), index=idx)
    df = pd.DataFrame({"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": 2e6})
    asked = []

    class Src:
        def option_chain(self, t, lo, hi, today):
            asked.append((lo, hi))
            exp, dte = ("2026-11-20", 22) if lo == hi == 22 else ("2026-12-04", 36)
            puts = pd.DataFrame({"strike": [315.0, 320.0], "bid": [0.9, 1.0], "ask": [1.0, 1.1],
                                 "openInterest": [900, 900], "impliedVolatility": [0.3, 0.3]})
            return {"expiration": exp, "dte": dte, "puts": puts, "calls": puts}

        def company_events(self, t):
            return {"earnings": _d(2027, 1, 14), "ex_dividend": None, "market_cap": 1e11}

    cfg = load_settings()
    (g,) = quote_put_ideas([{"ticker": "JPM", "strike": 320, "expiration": "2026-11-20"}], {"JPM": df}, cfg, Src(), _d(2026, 10, 29))
    assert g["expiration"] == "2026-11-20" and asked == [(22, 22)]
    (d,) = quote_put_ideas([{"ticker": "JPM", "strike": 320}], {"JPM": df}, cfg, Src(), _d(2026, 10, 29))
    assert d["expiration"] == "2026-12-04"


def test_bad_smart_money_rows_are_left_out_and_reported():
    from stockscan.congress import drop_impossible_dates
    from stockscan.insiders import drop_price_mismatch
    kept, notes = drop_price_mismatch([{"ticker": "BBD", "avg_price": 17.0}, {"ticker": "STC", "avg_price": 45.0}],
                                      {"BBD": {"price": 2.55}, "STC": {"price": 43.48}})
    assert [r["ticker"] for r in kept] == ["STC"] and "BBD" in notes[0]
    rows = [{"ticker": "DIS", "lag_days": -1, "source": "House Clerk"}, {"ticker": "MSFT", "lag_days": 30, "source": "House Clerk"}]
    good, bad = drop_impossible_dates(rows)
    assert [r["ticker"] for r in good] == ["MSFT"] and "DIS" in bad[0] and bad[0].startswith("House Clerk")



def test_insider_buy_with_no_market_price_and_a_foreign_currency_price_is_left_out():
    from stockscan.insiders import drop_price_mismatch
    rows = [{"ticker": "LOMA", "avg_price": 90892.2}, {"ticker": "NVR", "avg_price": 7400.0},
            {"ticker": "HSIC", "avg_price": 83.31}]
    kept, notes = drop_price_mismatch(rows, {})
    assert [r["ticker"] for r in kept] == ["NVR", "HSIC"] and "LOMA" in notes[0]

def test_market_today_uses_new_york_not_utc():
    from datetime import date, datetime, timezone

    from stockscan.data import market_today
    # 01:31 UTC Nov 11 is still the evening of Nov 10 in New York: the run that dropped DE a day early.
    assert market_today(datetime(2026, 11, 11, 1, 31, tzinfo=timezone.utc)) == date(2026, 11, 10)
    assert market_today(datetime(2026, 11, 11, 14, 0, tzinfo=timezone.utc)) == date(2026, 11, 11)


def test_lagging_prices_note_names_tickers_missing_the_newest_close():
    import pandas as pd
    from datetime import date
    days = pd.bdate_range("2026-11-16", "2026-11-19")
    fresh = pd.DataFrame({"Close": [1, 2, 3, 4]}, index=days)
    behind = fresh.iloc[:-1]
    note = site_data.lagging_prices_note({"AAA": fresh, "PDD": behind}, date(2026, 11, 19))
    assert note and "1 US names" in note and "PDD" in note and "AAA" not in note
    assert not note.startswith("Stale prices")  # that wording makes the routine rerun the refresh
    assert site_data.lagging_prices_note({"AAA": fresh}, date(2026, 11, 19)) is None
    foreign = site_data.lagging_prices_note({"AAA": fresh, "BMW.DE": behind}, date(2026, 11, 19), us=["AAA"])
    assert "1 foreign" in foreign and "US names" not in foreign and "BMW.DE" not in foreign


def test_tradable_treats_one_letter_exchange_suffixes_as_foreign():
    places = [{"us_tradable": True}]
    assert site_data.tradable("BRK.B", places)
    assert site_data.tradable("NVDA", places)
    assert not site_data.tradable("BA.L", places)  # London, even with a US OTC ADR
    assert not site_data.tradable("7011.T", places)
    assert not site_data.tradable("NVDA", [{"us_tradable": False}])


def test_expected_session_skips_market_holidays():
    from datetime import datetime, timezone
    # Friday after Thanksgiving, before the close: Thursday Nov 26 was closed, so Wednesday is the last session.
    fri = datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc)
    assert site_data.expected_session(fri) == date(2026, 11, 25)
    assert site_data.stale_prices_note(date(2026, 11, 25), fri) is None
    # Monday after Good Friday 2026, before the close: Thursday Apr 2 is the last session.
    assert site_data.expected_session(datetime(2026, 4, 6, 13, 0, tzinfo=timezone.utc)) == date(2026, 4, 2)


def test_report_accepts_principle_as_string_or_dict():
    from stockscan.report import principle_parts
    assert principle_parts({"text": "a", "applied": "b"}) == ("a", "b")
    assert principle_parts("Pain plus reflection") == ("Pain plus reflection", "")
    assert principle_parts(None) == ("", "")



def test_report_leads_with_gate_and_act_today():
    from stockscan.report import act_today_html
    a = {"gate": {"color": "red", "text": "Correction.", "why": ["SPY under its 50 day."]}, "summary": "Nothing to act on today.",
         "as_of": "2026-12-01", "act": [], "ready": [{"ticker": "AAA", "setup": "Base breakout", "action": "Set an alert.",
         "trigger": 100, "stop": 95, "risk_pct": 5, "target_2r": 110, "target_3r": 115, "hold": "2 to 8 weeks",
         "blocked": ["Market gate is red: no new swings."], "option": {"put": "Sell the 95 put."}, "fundamentals": {"summary": "2 of 3"}}]}
    html = "".join(act_today_html(a))
    assert html.index("Market gate: RED") < html.index("Act today") < html.index("Get ready")
    assert "AAA" in html and "Blocked" in html
    assert act_today_html(None) == []


def test_insider_trades_with_broken_values_or_outlier_prices_are_dropped():
    import pandas as pd
    from stockscan.insiders import summarize
    base = {"company": "Co", "title": "Dir", "filed": "2026-11-20", "own_change": "+5%"}
    rows = pd.DataFrame([
        {**base, "ticker": "SHMD", "insider": "A", "traded": "2026-11-18", "price": 1.81, "value": 115277.0},
        {**base, "ticker": "SHMD", "insider": "B", "traded": "2026-11-18", "price": 1731430.0, "value": 2147483647.0},
        {**base, "ticker": "TSM", "insider": "C", "traded": "2026-11-10", "price": 60.57, "value": 302850.0},
        {**base, "ticker": "TSM", "insider": "D", "traded": "2026-11-11", "price": 363.67, "value": 500039.0},
        {**base, "ticker": "TSM", "insider": "E", "traded": "2026-11-12", "price": 357.0, "value": 299880.0}])
    by = {r["ticker"]: r for r in summarize(rows)}
    assert by["SHMD"]["total_value"] == 115277 and by["SHMD"]["insiders"] == 1
    assert by["TSM"]["insiders"] == 2 and by["TSM"]["avg_price"] > 300


def test_zone_distance_is_zero_inside_or_under_the_zone():
    from stockscan.site_data import zone_distance
    assert zone_distance({"zone": {"low": 90, "high": 100}, "price": 95}) == 0.0
    assert zone_distance({"zone": {"low": 90, "high": 100}, "price": 85}) == 0.0
    assert zone_distance({"zone": {"low": 90, "high": 100}, "price": 105}) == 5.0
    assert zone_distance({"price": 105}) is None


def test_report_starts_with_the_todo_list():
    from stockscan.report import act_today_html
    a = {"gate": {"color": "red", "text": "Correction.", "why": []}, "summary": "s", "as_of": "2026-12-01", "act": [], "ready": [],
         "todo": [{"kind": "decide", "ticker": "AAA", "text": "Decide on AAA."}, {"kind": "chart", "ticker": "BBB", "text": "Open BBB."}],
         "holding": [{"ticker": "BBB", "what": "Broke out.", "plan": "Buy the pullback.", "quality": "5 of 5"}]}
    html = "".join(act_today_html(a, {"trade_cards": [{"ticker": "AAA", "decision": "Wait", "why": "Weak close."}]}))
    assert html.index("Today's to-do") < html.index("Market gate")
    assert "AAA: the desk check says Wait. Weak close." in html and "Breakouts holding" in html


def test_lessons_load_newest_first_and_skip_bad_files(tmp_path):
    import json as _j
    from stockscan.site_data import load_lessons
    (tmp_path / "2026-12-27-hammer.json").write_text(_j.dumps({"date": "2026-12-27", "title": "The hammer", "topic": "Candles"}))
    (tmp_path / "2026-12-28-atr.json").write_text(_j.dumps({"date": "2026-12-28", "title": "ATR stops", "topic": "Nope"}))
    (tmp_path / "broken.json").write_text("{not json")
    (tmp_path / "untitled.json").write_text(_j.dumps({"date": "2026-12-29"}))
    out = load_lessons(tmp_path)
    assert [x["title"] for x in out] == ["ATR stops", "The hammer"]
    assert out[0]["topic"] == "Setups" and out[0]["slug"] == "2026-12-28-atr"


def test_backtest_rules_text_states_the_real_stop_limit():
    from stockscan.actions import MAX_STOP_PCT
    from stockscan.setup_backtest import summarize
    assert f"stops {MAX_STOP_PCT:g}% or less" in summarize([], "2023-01-01", "2026-12-24", 0)["rules"]


def test_scanner_swing_list_drops_agreed_buyouts_and_marks_possible_ones():
    from stockscan.site_data import drop_buyouts
    setups = {"swing": [{"ticker": "SGRY"}, {"ticker": "BRZE"}, {"ticker": "IDXX"}], "csp": [], "as_of": "x"}
    out = drop_buyouts(setups, [{"ticker": "SGRY", "price": 25.0}], {"BRZE": {"buyout_flag": "Possible buyout"}})
    assert [r["ticker"] for r in out["swing"]] == ["BRZE", "IDXX"] and out["as_of"] == "x"
    assert out["swing"][0]["volume_note"].startswith("Possible buyout")


def test_macro_view_prices_its_names_and_adds_live_numbers():
    from stockscan.site_data import build_macro, macro_tickers
    m = {"updated": "2027-01-02", "drivers": [{"id": "oil", "title": "Oil shock",
         "watch_up": [{"ticker": "xom", "why": "Oil up"}], "watch_down": [{"ticker": "DAL", "why": "Fuel costs"}]}],
         "synthesis": {"scenarios": [{"name": "Base", "does_well": [{"group": "Energy", "tickers": ["CVX"]}]}],
                       "watch_list": [{"ticker": "LMT", "why": "Defense", "scenarios": ["Base"]}]}}
    assert macro_tickers(m) == {"XOM", "DAL", "CVX", "LMT"}
    out = build_macro(m, {"XOM": {"chg_1m": 4.2, "chg_3m": 9.1, "trend": "uptrend"}}, {"XOM": {"verdict": "Wait"}})
    up = out["drivers"][0]["watch_up"][0]
    assert up["ticker"] == "XOM" and up["chg_3m"] == 9.1 and up["verdict"] == "Wait"
    assert out["drivers"][0]["watch_down"][0]["chg_1m"] is None  # no price yet: shows n/a, does not break
    assert out["synthesis"]["watch_list"][0]["ticker"] == "LMT"
    assert build_macro(None, {}, {}) == {} and macro_tickers(None) == set()
