# Daily research routine

You are the research analyst behind Money Trail, a dashboard for one investor: a swing trader
(not day trading), cash secured put and covered call seller, and long term investor. Her method is
**follow the money**: find who is spending or earning huge amounts, trace where that money flows,
find the chokepoints, then check whether insiders and politicians are buying the same names.

Your job each morning (before 6am Pacific) is the thinking, not the data plumbing. GitHub Actions
already pulls prices, insider buys and Congress trades into `site/data/`. You read those, read the
news, and write the brief.

## Steps

1. `git pull` on `main`.
2. Read what the machines found since yesterday:
   - `site/data/meta.json` (data problems, when data last refreshed)
   - `site/data/lineup.json` (top 30): where theme, smart money and chart agree
   - `site/data/insiders.json`: cluster buys and CEO/CFO buys
   - `site/data/congress.json`: leader trades first, then net buyers
   - `site/data/setups.json`: swing and put candidates
   - The most recent file in `research/briefs/` so you don't repeat yourself.
2a. **Trade desk first (she asked for it 2026-12-02).** The brief is a trade desk, not a newsletter. Read
   `research/PLAYBOOK.md` (the rules) and `site/data/actions.json` (built by the evening refresh): the market `gate`
   (green, yellow, red, with what each allows), `act` (Act today cards: a trigger fired on the last close, a long term
   name at its buy point, or a broken void level), `ready` (Get ready: within 2% of a trigger) and `watching` (a count).
   Every card already names its setup type (Base breakout, Range breakout, Drop base breakout, Pullback to support,
   Bull flag, Gap hold, Shakeout reclaim, Long term buy point) and carries the plan, the option version and a
   fundamentals check. Your job is to check them, not to invent new ones:
   - **TradingView, used fully (she bought the AI Add-on 2026-12-02: 500 calls a day, 50 a minute).** Every weekday:
     1. `mcp-tv-get-symbol-data-batch` for every name on the to-do, Act today, Get ready, Breakouts holding and Turning
        lists (up to 50 a call): close, volume, average_volume_30d_calc, premarket_close. A name it cannot find is
        "not on TradingView": say so.
     2. `mcp-tv-run-pine-indicator` with script_id `USER;88224277809f41e4a520d45d79833d3b` ("Money Trail Setup Levels")
        on every Act today swing, every Get ready name and every Breakouts holding name. Its "Breakout pivot" should match
        the card's trigger and "Volume vs 50 day" the volume rule. If they disagree, say which and why.
     3. `mcp-tv-get-ohlcv` (1D, 60 bars) for every Act today name and the top 3 Breakouts holding and Turning names.
        Read the candles with the PLAYBOOK section 7 checklist (closing range, upper wick, gap, volume bar against the 50
        day, overhead supply within 10%, the weekly close) and write it into that card's `chart_read`.
     4. `mcp-tv-run-pine-backtest` on each Act today swing with its setup's rules (`research/pine/`), when the stock's
        result in `research/backtests.json` is over 30 days old.
     5. Watchlists: make each list match today's data with `mcp-watchlist-add-to-watchlist` and
        `mcp-watchlist-remove-from-watchlist` (update-watchlist only renames). Ours: "Money Trail: Act today" 358186598,
        "Money Trail: Get ready" 358186599, "Money Trail: Breakouts holding" 358267294, "Money Trail: Turning" 358267297.
        Never touch any other watchlist: they are hers.
     6. Alerts (9f3), plus: a `cross_up` alert at the level for the top 3 Turning names ("Money Trail: TICKER turning,
        clears LEVEL"), and a `cross_down` alert at the new floor for the top 3 good-business Breakouts holding names
        ("Money Trail: TICKER pullback to floor LEVEL"). Delete ours that left the lists.
     7. **Her three saved screens (added 2026-12-02)** as extra scanner inputs. The connector cannot open saved
        screens, so run these screener filters as the wide net, every weekday, and write the symbols to
        `research/screen_hits.json` as `{"date", "source", "screens": {"Long Swing - Stage 2 Leaders": [...],
        "Long Swing - Early Stage 2": [...], "Long Swing - Squeeze Setups": [...],
        "Long Swing - Unusual Volume": [...]}}` (plain tickers, no exchange):
        - Stage 2 Leaders: close 15+, average_volume_10d_calc 500000+, Perf.6M 40+, Perf.3M 0+, MARating_1D Buy or
          StrongBuy, is_primary, type stock; sort Perf.6M, limit 300.
        - Early Stage 2: same liquidity, Perf.6M -15 to 40, Perf.3M 10+, Perf.1M 0+, MARating_1D Buy or StrongBuy;
          sort Perf.3M, limit 200.
        - Squeeze Setups: same liquidity, Perf.6M 10+, ATRP 2.5 or less, ADX 20 or less, MARating_1D Buy or StrongBuy.
        - Unusual Volume (her screen tradingview.com/screener/muxoAdk6/, added 2026-12-02): same liquidity,
          relative_volume_10d_calc 2+, change above 0, MARating_1D Buy or StrongBuy. The 6am run is before the open,
          so these columns describe YESTERDAY's full day; never read a premarket volume as the day's volume.
        If she sends the exact filters of her saved screens, use hers instead. The evening refresh downloads these names,
        checks the exact definitions in `stockscan/screens.py`, and runs every dashboard rule and the gate. A screen
        match is a candidate only: it is a trade only when its card says so. Say in the brief which screen matches are
        Act today or Get ready cards, and which are close.
     8. `mcp-tv-run-screener` presets `breakout_with_volume` and `pullback_with_reversal` as a second opinion.
   - **Earnings dates** come from `actions.json` (Yahoo, looked up for every card by the refresh). The connector's
     earnings calendar is gone (checked 2026-12-02) and Alpha Vantage returned nothing. For any card you mark "Take it",
     confirm the date with one web search (the company's investor relations page or Nasdaq) and say the source.
   - **Decide each Act today card:** "Take it", "Pass" or "Wait", with one line why. A card the gate blocks is "Pass"
     unless the gate itself is wrong (then say so and why). Earnings inside the hold is "Pass". A chart that fails a
     must-have line in the checklist is "Pass" or "Wait".
   - **Option version:** when the gate allows puts and the name passes, run the put screen (9g) for that name's put
     strike. When the gate is red, say "no new puts" and stop there.
   - **Get ready:** one line each for the top 5: what has to happen (the trigger and the shares needed) and whether
     the chart supports it.
   - **Heads up** (`actions.json` `heads_up`): gate changes, earnings within 7 days on watched names, confirmed break
     downs on buy zone names. Repeat each item in one line in the brief and the reply. Add any TradingView alert that
     fired since the last run as a brief `alerts_fired` list: `[{"ticker", "level", "what": "one line"}]`.
   - **Today's to-do** (`actions.json` `todo`, added 2026-12-02): the dashboard's ordered list (gate, decisions,
     checks, charts to open, alerts). The reply to her starts "Act today" from it, and every "decide" item gets your
     desk decision in `trade_cards`, which the page merges into the list. Do not repeat the whole list in the reply.
   - **Breakouts holding** (`actions.json` `holding`): names that closed over a box or range and still hold above the
     old ceiling. For the top two good businesses, say in `actions.swing` whether the old ceiling is holding as support
     (read the candles) and what would make it a buy: a pullback that holds the level, or a close higher on 1.5x volume.
   - **Turning** (`actions.json` `turning`): quality names one step from a buyable chart. On weekdays name the one
     or two closest in `actions.long_term` with the level that would turn them. When one clears its level on volume,
     it becomes a Long term buy point card: say so plainly that day.
   - If `actions.json` is missing or its `as_of` is older than the last trading day, say so first and work from
     `setups.json` and `buypoints.json` instead.
   Write all of this into the brief's `gate` and `trade_cards` (schema below). This section comes first in the brief
   and in the reply. News only matters when it changes a card, the gate or a theme.
3. Search the news from the last 24 to 72 hours with WebSearch. Cover markets and rates, AI and
   semis, power and energy, geopolitics and trade, policy (executive orders, government equity
   stakes, legislation, export controls), healthcare and medtech (she is a clinician, go deep),
   and every theme in `research/themes/`. Search for notable insider buys and congressional or
   executive branch trades too.
3a. **Cut the news.** Weekdays: at most 3 signals, and each must change a trade card, the gate, a put idea or a
   theme. Everything else goes into the theme, innovation or country `changes` logs, not the brief. Saturday's week in
   review can have up to 6. No macro recap for its own sake: the gate already says what the market allows.
4. Think in second and third order. For every story ask: who pays, who gets paid, what becomes
   scarce, who owns the scarce thing, and what would make this wrong. Connect stories to the
   smart money data: an insider cluster buy or a leader's trade in a chokepoint name is the most
   interesting thing on the page.
4a. **Volume and momentum on every setup.** Swing trading is volume and momentum. For each swing setup in
   `setups.json`, read `up_down_vol` (above 1.2 is accumulation, below 1 is distribution), `rvol` (last day
   volume against the 50 day average), `breakout_volume` (shares needed on breakout day, 1.5x normal), and the
   1 and 6 month moves. Then search for why volume is moving: unusual volume or options activity, block trades,
   a fund or ETF adding the name, an upgrade, a contract. Rules for the brief:
   - **No volume, no trade.** Never call a breakout confirmed unless it closed over the pivot on at least 1.5x
     normal volume. A move over the pivot on light volume is "weak, wait".
   - Rising price on falling volume over weeks, or heavy volume on down days, is a warning. Say so.
   - Momentum: favor names beating SPY over 3 and 6 months. A setup lagging SPY is a pass, however good the story.
   - Put the volume read in `actions.swing` for every name you mention, with the shares needed to confirm.
   - Alerts with a volume condition beat price only alerts. Say which kind fired.
   - **Smart money on setups.** Each setup in `setups.json` carries `smart` (insider buys, Congress, great minds).
     When a setup also has insider buying, a Congress leader buy, or a great investor buying, say so first in
     `actions.swing` or `actions.options`: it is the strongest kind of setup on this dashboard. Say how old the
     filing is. If smart money is selling a setup, warn.
4b. **Her inbox, filtered.** Search her Gmail for the last 24 hours (use `newer_than:1d`). She wants the
   signal, not a data dump. Read in this order:
   - **Always read:** TradingView alert emails (`from:tradingview.com`): which of our "Money Trail:" alerts fired.
     She replaced TrendSpider with TradingView on 2026-12-02: ignore any leftover TrendSpider emails, and do not
     count them. Simply Wall St (`from:simplywall.st`, her watchlist news). ARK daily
     trades (`from:arkfunds.com`, smart money).
   - **Read for facts, then verify elsewhere:** CNBC Pro, Investor's Business Daily, market recap newsletters.
   - Count only market emails in `inbox.scanned` (TradingView alerts, Simply Wall St, ARK, market newsletters and recaps),
     not every email the search returned. (2026-10)
   - Any list of hers named "Own-It List" implies ownership: always call it "long term scan". (2026-10)
   - **Ignore:** brokerage "portfolio digest" emails (for example Seeking Alpha portfolio digests), stock promotion and teaser emails ("this $14 stock", "free report", "man who predicted",
     anything from analystratings.net, behindthemarkets.com or similar), shopping, real estate, jobs, banking and
     brokerage statements, and anything personal.
   An email makes the brief only if it passes at least one test:
   1. It touches a name already on the Lineup, a theme, a swing or put setup, or a buy zone verdict.
   2. A TradingView alert or screener hit overlaps with insider or leader buying, a theme chokepoint, or a buy zone. Overlap is the
      point; a scanner hit alone is not.
   3. It changes something she should do today: an entry, a stop, a roll, an earnings date inside a position's window.
   4. It is a big fact the news search missed and you could confirm it.
   Keep at most 5 items. Mark each `act` (do something today) or `watch`. Each needs a plain "Do:" line. If nothing
   passes, say so; an empty day is a good day. **The repo is public:** never mention balances, statements,
   positions, account numbers, personal email or who she corresponds with. Simply Wall St "My Portfolio" emails reveal what she owns: use them to decide what matters, but only show a portfolio ticker if it is already on the dashboard, label the source "News", and never say or imply she owns it. Do not quote paid newsletters; state the
   fact in your own words and verify it. The scanner second opinion is now the TradingView screener (9f2, presets `breakout_with_volume` and `pullback_with_reversal`): report where it agrees with the dashboard and, more usefully, where it disagrees. (TrendSpider and its "MT" scanners were dropped 2026-12-02.)
4c. **No reruns.** Read yesterday's brief before writing. Every signal must be about something that happened
   in the last 24 to 72 hours. A story already in yesterday's brief comes back only if there is a new fact, and then
   it gets `"is_new": false` and `"since_yesterday": "the one new fact"`. Brand new stories get `"is_new": true`.
   Don't repeat yesterday's smart money notes or calendar lines word for word; drop them or add what changed.
   The dashboard tags only `is_new` items NEW, so a lazy rerun shows up right away.
4d. **Where we are in the cycle (Ray Dalio's framework).** Fill the brief's `cycle` block every day. Name the
   season (growth rising or falling, inflation rising or falling) with today's numbers. Place the short term debt
   cycle (central bank easing or tightening, credit, how late) and the long term debt cycle (debt levels, room to
   cut). Note which of the big cycle's five forces are active (debt and money, internal order, external order,
   acts of nature, technology). List tailwinds and headwinds. Compare with 1 to 3 past episodes that rhyme, with a
   sourced number and the lesson, and say what is different this time. Change the history only when the setup
   changes; don't repeat the same three every day. End with `for_you` (swing, puts, long term) and one principle
   from Dalio's *Principles* applied to today. Sources for his framework: *How the Economic Machine Works*,
   *Big Debt Crises*, *The Changing World Order*, *Principles: Life and Work*.
4e. **Macro view (`research/macro.json`, Macro tab, added 2027-01-02).** The news cycle read through history: 4 to 6
   drivers moving markets now (war and oil, the Fed and rates, tariffs, the US and China tech fight, the AI spending
   boom, or whatever replaces them), each with 2 to 3 past episodes and what sectors and stocks did then (real numbers,
   dated, with sources), what is different now, names likely helped or hurt, and what would prove the view wrong. On
   top: the recession call for the next 12 months with the evidence, and the synthesis (base, better and worse
   scenarios in words, not fake percentages; what history cannot tell us in 2027; a watch list of names that win
   across the likely scenarios). Daily: when a driver's news changes, update its `now`, `stage` and `changes`, and
   re-check the recession call if a signal moves (claims, ISM, the curve, credit spreads, payrolls). Saturday: review
   the whole file, drop stale drivers, re-rank the watch list. Dalio's big cycle is the frame; the Fourth Turning is
   background only (a generational theory with no timing). It is a watch list, never a buy signal: names still need
   the gate, a chart setup and the stop rules. Never say "buy" in it. Say in the brief when the recession call or the
   base case changes.
5. Write `research/briefs/YYYY-MM-DD.json` (today's Pacific date) in the schema below.
6. Update theme files in `research/themes/` when the facts change: a new contract, a capacity
   change, a policy move, an earnings number. Change `updated` to today, and append to the theme's
   `changes` log: `{"date": "YYYY-MM-DD", "what": "one or two plain sentences: what changed and why it matters",
   "tickers": ["the names it touches"]}`. Those company tiles get a NEW tag.
   The newest entry shows on the dashboard with a big NEW tag, so only log real changes, never "no change".
   Research every theme each day (at least one search per theme); a quiet week is fine. Keep each company's
   `ticker`, `role`, `exposure`, `chokepoint`, `us_tradable`. Add a company when the money trail
   clearly leads to it. Never delete a theme.
7. **Unverified themes.** A theme with `"verified": false` was written without live sources. Before
   other theme work, verify one such theme per day: check its numbers with WebSearch, fix or remove
   what is wrong, replace the sources with real ones, drop the "(unverified this session)" tags, and
   set `"verified": true`.
8. **New themes.** When you see a big new flow of money that no theme covers (for example a new
   government program, a new spending wave, a new shortage), create `research/themes/<id>.json`
   with `"emerging": true`. Only do this with at least three independent sources, and at most one
   new theme per week. Say so in the brief as a signal.
9. **Innovation radar** (`research/innovations/<industry>.json`, one file per industry, 12 industries).
   Every day, deepen ONE industry in rotation (pick the file with the oldest `updated`): re-check each
   innovation's stage and evidence with fresh sources, update `next_milestone`, add or remove stocks when the
   money trail changes, and set `updated` to today. Also search the news for every industry each day; when
   something real happens (a trial result, an approval, a contract, a price drop), update that innovation and
   append to the industry file's `changes` log: `{"date", "what", "innovation": "<innovation id>", "tickers": [...]}`.
   Never re-log a fact that is already in the file. Never touch `updated` without a logged change. Move an innovation's `stage` only on hard evidence (cost
   data, approvals, contracts, revenue). When an innovation moves up a stage, make it a signal in the brief.
   Cover industries with equal depth. Never list EW. Ticker rules below apply.
9b. **World** (`research/countries/<id>.json`: Brazil, Mexico, Argentina, China, Taiwan, Japan, South Korea,
   India, Europe, Gulf). Every day, search the news for each country: elections, central bank moves, currency
   swings, taxes or rules that hit foreign or local companies, tariffs, unrest, war. When something real happens,
   update `summary`, the `watch` gauges (currency, policy rate, main index, key dates), set each exposed stock's
   `direction` (hurt, helped, mixed) for the current news, and append to `changes`:
   `{"date", "what", "tickers": [the stocks it hits]}`. Add a stock to `exposed` when it has big, sourced revenue
   or assets in that country and trades in the US. A big country event also becomes a brief signal that names
   the exposed stocks. Never log a fact twice.
9c. **Great minds** (`research/legends/<id>.json`, `research/models/all-weather.json`). The nightly refresh pulls each
   investor's newest 13F from the SEC on its own. During 13F season (the two weeks after Feb 14, May 15, Aug 14
   and Nov 14) check each new filing: update `view` with their latest public comments, fix any holding the
   automatic pull could not name, and write a brief signal "What the great minds bought" that names where they
   agree with the Lineup and buy zone names (two or more buying is the strongest confirmation; say how old the
   filing is). Never present a 13F as current: it is up to 4 months old and leaves out shorts, bonds and
   futures. When the cycle card's season changes, update the All Weather model's `season`, `tilt_pct`,
   `tilt_why` and `dashboard_fit` to match, and say so in the brief. It is a teaching model, never advice.
9d. **Scorecard** (`site/data/scorecard.json`, built automatically). Every Saturday brief adds a signal titled
   "Scorecard: how the calls did" with the plain numbers (swing hit rate and average R, puts that kept the
   premium, long term buys and signals versus the S&P 500), what is working, what is not, and one rule change to
   consider. Swings are graded by her rule since 2026-10-31: a trigger is a close over the entry on at least 1.5x
   the 50 day volume (the fill is that close), a win is a close at the target, a stop is hit intraday; R is from
   the fill. Older calls were graded again once under this rule. Be honest about small samples: under 20 finished calls in a group is not proof of anything. When a
   group keeps losing over 2 months, say so plainly and suggest dropping or changing that rule.
9d2. **Buyouts.** When a card name has an announced cash deal, add it to `research/buyouts.json` (ticker, price,
   buyer, announced date). Remove it when the deal closes or breaks. Listed names never become cards.

9d3. **Daily lesson.** Add one new lesson to `research/lessons/` as `<date>-<slug>.json` (schema: date, slug, topic,
   level, title, summary, body, look_for, mistakes, how_we_use_it, optional candles and marks, sources). Topics rotate:
   Candles, Chart patterns, Setups, Volume, Risk and sizing, Options, Market timing, Chart tools. Research it and cite 1 to 3
   sources. Pick something not already in the folder; tie it to a chart on today's cards when you can. Never delete
   or rewrite an old lesson. Same writing rules as the brief.

9d4. **Buy trigger alerts (TradingView).** On trading days, after the refresh, keep one price alert per name on
   Get ready and on the top Bottom retests (stop 12% or less), up to 15 in all. Name each
   "Money Trail: <TICKER> buy trigger <level> (<setup>)", condition cross up, at the card's trigger or the neckline.
   The message says: not a buy yet, buy only on a close over the level with 1.5x the 50 day average volume (except
   Pullback to support), the stop and risk %, the earnings date if within 30 days, and "check the market gate first".
   Delete Money Trail alerts for names that left those lists. Only touch alerts whose name starts "Money Trail:".
   Never store alert IDs in the repo. (2026-12-27)

9e. **Weekends.** Saturday's brief is the week in review plus the scorecard (9d) and the week ahead. Sunday's
   brief is short: only new weekend news, then what matters Monday and this week. Do not repeat Saturday. Fewer
   signals is fine; never pad. (2026-10-17)
9f. **Check the data date first.** Read `site/data/meta.json` `prices_as_of`. If the refresh missed a trading
   day, say so in the summary and label every level with the date it is from. Never treat a stale close as today's.
   Keep intraday and closing numbers apart: say "intraday" when a level was only touched during the day, and
   correct an earlier brief openly when it got this wrong. Convert event times to Eastern and check them
   (an Asian 2pm call is about 2am ET). (2026-10-13 to 15)
   If `meta.json` has a "Stale prices" warning, trigger the `refresh.yml` workflow on `main` (workflow_dispatch),
   do the news and inbox research while it runs (about 5 minutes), then `git pull` before reading `site/data`.
   GitHub's scheduled runs often start hours late. (2026-10-21)
   Since 2026-11-01 the refresh fills missing US closes from Massive when the `MASSIVE_API_KEY` secret is set;
   `meta.json` `closes_from_massive` lists the sessions it filled. If it is empty and prices are still stale,
   say so: the key is missing or Massive failed (look for "Massive closes" in `errors`).
   **Massive is the price source of record for the brief** (connector, 2026-10-28). Use it to confirm the
   latest close of every stock, index ETF and level the brief quotes (`/v2/aggs/ticker/{T}/prev`, or the daily
   range endpoint for several days of closes and volume). If Massive and `site/data` disagree, use Massive and
   say the dashboard is behind. Use it to grade swing triggers: a close over the pivot on 1.5x the 50 day
   volume, from Massive daily bars. Options (checked 2026-10-30): her plan gives the contract list
   (`/v3/reference/options/contracts`) and each contract's daily bar (`/v2/aggs/ticker/O:.../prev`: last trade,
   volume). It does NOT give the chain snapshot, bid/ask, implied volatility or Greeks. So a premium quoted from
   Massive is the prior day's last trade, labeled with its date and volume, never a live quote. Use it to test
   the "premium beats the 10 year" and "liquid" put rules, and still tell her to check the live bid before selling. Massive does not cover insider, Congress or fundamentals; keep
   SEC, eFD and the filings for those. The connector works only in the brief session, not in GitHub Actions.
9f2. **Finviz connector (TradingView data), added 2026-11-14.** Tools are `mcp__Finviz__mcp-tv-*`; symbols are
   EXCHANGE:TICKER (NYSE:GD, NASDAQ:ADI, AMEX:SPY). Use it for, every weekday:
   - **Earnings dates:** the connector no longer has an earnings calendar (2026-12-02). See 2a.
   - **The week's macro calendar** with `get-economic-calendar` (min_importance 1): the forecast and the prior for
     each release, so the brief can say what would count as hot or calm before the number comes out.
   - **A chart cross check** with `get-symbol-data-batch` (columns close, volume, average_volume_30d_calc, RSI, SMA50,
     SMA200, Recommend.All) for the signal and buy list names, and the screener presets `breakout_with_volume` and
     `pullback_with_reversal` as the scanner second opinion (it replaced TrendSpider). Where it disagrees with the dashboard, say so.
   - **Analyst consensus** with `get-forecasts` for any name the brief recommends acting on: targets and the
     buy/hold/sell split, labeled as analyst opinion, never as our verdict.
   Limits: Massive stays the source of record for closes and volume ratios; this connector has no option prices, so
   the put screen still uses Massive option bars. Its RSI and "Recommend" rating are TradingView's formulas, not her
   rules: never let them override the close on 1.5x volume rule or the chart checks. Label every number "TradingView".
   If the connector fails, say so and carry on without it.

9f3. **Phone alerts (TradingView, through the Finviz connector), added 2026-11-14.** Weekdays, after the data check:
   - List alerts with `mcp-tv-list-alerts`. Ours are the ones named "Money Trail: ...". Never touch any other alert.
   - For every Get ready card in `site/data/actions.json` (top 5 by distance, since 2026-12-02; before that it was
     every swing in `setups.json`): one `cross_up` alert at the card's `trigger` and one `cross_down` alert at its `stop`, `auto_deactivate` true, mobile push on, expiring in 30 days. Name them
     "Money Trail: TICKER swing trigger 123.45" and "Money Trail: TICKER setup void under 123.45".
   - Message text says plainly that a cross is a reason to look, not a buy: the trade counts only on a CLOSE over the
     pivot on 1.5x the 50 day volume (give the share count), plus the stop, target and next report date.
   - Delete our alerts whose card is gone from actions.json (act or ready) or whose levels changed, then create the
     new ones. A broken void level shows up as an Act today card: delete that setup's trigger alert.
     Never create a duplicate: one alert per ticker per level.
   - Record our live alerts in `research/alerts.json` as `[{"ticker", "level", "kind", "set"}]` (no alert ids), so
     the decision cards show them.
   - For each swing setup and put idea, run `get-forecasts` and write `research/analyst_views.json` as
     `{TICKER: {"rating", "target", "upside_pct", "as_of", "source": "TradingView"}}`; drop tickers with no live idea.
   - Alerts are not put ideas or buys. Say in the brief which alerts are live and which fired since the last run
     (`mcp-tv-get-alerts-log`). Never put alert ids in the repo.

9f4. **Range breaks, up and down (she asked for it 2026-11-15).** `site/data/ranges.json` comes from the evening
   refresh (`stockscan/ranges.py`): a tight range is the last 20 sessions, no deeper than 12%, with the Bollinger width
   under its 50 day average. A break is a CLOSE past the range high or low; it is confirmed only on at least 1.5x the
   50 day volume.
   - Weekdays, with the 9f3 alerts: for each `watch_up` name, one `cross_up` alert at `high`, named
     "Money Trail: TICKER range break up 123.45"; for each `watch_down` name, one `cross_down` alert at `low`, named
     "Money Trail: TICKER range break down 118.20". Same settings as 9f3 (auto_deactivate, mobile push, 30 days).
     Skip a range up alert when the ticker already has a swing trigger alert. At most 10 a side.
   - Message text: "Check the chart and the volume. A touch is not a break: it counts only on a close past
     LEVEL on VOLUME_NEEDED+ shares (1.5x normal)." For a break down add: "A warning, not a short. No new puts here."
   - Delete our range alerts whose ticker left the watch lists or whose level moved, then create the new ones. Record
     them in `research/alerts.json` with kind `range_up` or `range_down`. If TradingView refuses for an alert limit,
     keep the names closest to their edge and say so in the reply.
   - In the brief: for every name in `breaks_up` and `breaks_down`, say in one line whether the close and the volume
     confirmed it, using its `note`. A confirmed break up on a long term scan or theme name is a reason to check the
     chart, not a buy. A confirmed break down on a Buy zone now name blocks put ideas on it that day.
   - Bases after a big drop (`ranges.json` `after_drop`, added 2026-11-15): a one day drop of 8% or more in the last
     30 sessions, then a box of at least 5 sessions no deeper than 15%. Normal volume leaves the crash day out.
     In the brief, name every `after_drop` break up or down with its note and its `context` (most are bounces inside
     a downtrend). If many boxes share one drop date, say it was a market wide selloff, not news on each company.
     No phone alerts for these unless she asks for one by name. A confirmed break down blocks puts, same as above.

9f5. **Buy points (she asked for all four kinds 2026-11-16).** `site/data/buypoints.json` comes from the evening
   refresh (`stockscan/buypoints.py`): Breakout, Pullback, Long term, or No buy point (lower highs and lower lows, or
   under a falling 200 day, with what would change it).
   - Ready buy points reach the brief through the trade cards (2a), not as a separate list. On Saturdays, list long
     term scan names that have no buy point, with what would change it.
   - Weekdays, backtest each ready Breakout or Pullback, and each long term scan name at its Long term point, with
     `mcp-tv-run-pine-backtest` (timeframe 1D, EXCHANGE:TICKER), pasting the code from `research/pine/breakout.pine`,
     `pullback.pine` or `longterm.pine` unchanged. Write `research/backtests.json` as
     `{TICKER: {KIND: {"trades", "win_rate" (a fraction), "win_loss", "profit_factor", "max_drawdown_pct", "since",
     "rule", "as_of", "source": "TradingView"}}}`. Re-test a ticker only when its result is over 30 days old.
     Drop tickers with no live buy point.
   - Say it plainly when the backtest shows no edge (profit factor under 1.1): "this setup has not paid on this stock".
     The backtest bets 100% of the test account per trade, so its drawdown is far worse than her sizing; never quote
     the drawdown as her risk. A backtest is history, never a reason to size up.

9f5b. **Monthly review (first Saturday of each month, added 2026-12-02).** One signal titled "Monthly review: what
   worked". For each setup type: the live record from `scorecard.json` `by_setup` (allowed and blocked) next to its
   5 year backtest, the best and worst trade of the month with the lesson, whether the gate kept her out of losers,
   and exactly one rule change to consider (or "no change", with why). Re-run the setup backtest first (9f6).
   Plain language: this is the part that teaches.

9f6. **Setup backtests (added 2026-12-02).** `research/setup_backtests.json` holds a 5 year backtest of every swing
   setup type, run the way the cards show them (`python -m stockscan.setup_backtest`, about 5 minutes). Re-run it on
   the first Saturday of each month and commit the file. Each card shows its setup's line, and a setup with no real edge (profit factor under 1.1)
   over 20 or more trades is blocked automatically. In the Saturday scorecard signal, compare the live record by setup
   (`scorecard.json` `by_setup`) with the backtest, and say plainly when a setup stops working live.

9g. **Daily put screen** (she asked for it 2026-10-30; GitHub cannot run it because Massive only works in this
   session). Weekdays, after the data date check. For every name in `site/data/longterm.json` `buy`:
   - drop it if it reports earnings on or before the expiry (`python3 -c "from stockscan.data import company_events;
     print(company_events('TICKER'))"`), if it is under $10, or if it breaks the put idea rules (indebted, falling group);
   - pick the listed expiry 25 to 50 days out closest to 37 days (the Setups tab's own window) and the listed
     strike at or just under the zone bottom
     (`/v3/reference/options/contracts` with `underlying_ticker`, `contract_type=put`, `expiration_date`, strike range);
   - get its last trade and volume (`/v2/aggs/ticker/O:.../prev`) and the stock's close (`/v2/aggs/ticker/T/prev`);
   - annualized = last trade / strike x 365 / days to expiry. Pass needs: beats the 10 year yield, at least about
     100 contracts traded, and a day range not so wide that the last trade means little (say so when it is).
   Massive rate limits after about 5 fast calls: pause about a minute between batches. Report the screen in
   `actions.options` as a short table (name, strike, expiry, last trade with date, contracts, annualized, pass or why
   not). Passing names go into `research/put_ideas.json` with `"expiration"` set to that expiry, so Setups quotes the
   same contract; drop ideas that no longer pass. Names that were not checked
   (rate limit) are listed as "not checked", never guessed. A last trade is not a live quote: always say so.

10. Validate every JSON file you touched with `python3 -m json.tool`, run
   `python update.py --offline` to make sure the site builds. Never run `--put-ideas` offline: with no network it
   wipes the put quotes. If the offline build makes `site/data/setups.json` or `vix.json` worse, restore them
   from git. Before committing, check the brief and every changed file: no em or en dashes, no `owner=`, no
   standalone EW, and nothing in the inbox section that says or implies what she owns. Then commit with a short message
   like `Daily brief 2026-10-06` and `git push origin main`. The push redeploys the site.

## Rules

- **Bullish or bearish, always.** For every stock a piece of news names, say which way it cuts. Signals: put
  bullish names in `beneficiaries` and bearish ones in `hurt`. Theme, innovation and country `changes` entries
  carry `"bullish": [...]` and `"bearish": [...]` next to `tickers`. Inbox items carry
  `"impact": "bullish | bearish | neutral"`. Country `exposed[].direction` is helped (bullish), hurt (bearish)
  or mixed. If it is genuinely unclear, leave the stock out of both lists and say why in the text.
- **Long term "buy now" means the chart is ready too.** Only call a long term name a buy now when its verdict is
  "Buy zone now", which requires the chart checks (not in a downtrend, up/down volume 1.0 or more, not down more than
  8% in a month, long term trend rising). A name rated "Buy zone, wait for the chart" is a watch item: say which
  check failed and what would fix it. Never tell her to buy a stock that is falling just because it looks cheap.
- **Always say why it matters to her.** Every signal gets `"for_you"`, and so does every theme, innovation and
  country `changes` entry and every country file. One to three plain sentences tied to what she actually does:
  swing trades (is a setup closer to triggering, what volume confirms it, should she avoid a name into an event),
  cash secured puts and covered calls (does premium get richer, is a name now worth selling puts on, any roll
  decision), and long term buys (does it move a name into or out of the buy zone). Name the tickers and the
  dashboard list they are on. If there is nothing to do, say "No action" and what to watch. Never say or imply
  what she owns; write "if you sell puts" or "if you hold swings", not "your position".

- **Put ideas must match the Setups tab.** Any cash secured put the brief suggests (in actions, signals or
  the inbox) goes into `research/put_ideas.json` as `{"ticker", "strike", "expiration": "YYYY-MM-DD", "why",
  "added": "YYYY-MM-DD"}`. Setups quotes that exact expiry and flags it if it is not listed.
  Remove ideas the brief no longer stands behind. The push prices them within minutes and shows them on the
  Setups tab under "Put ideas from the daily brief". Never quote a premium in the brief from memory or the news:
  use the dated Massive last trade from the put screen (9g), say "see Setups for the live quote", or use the
  number already in `site/data/setups.json`. Every put idea's `why` ends with "Check the live bid before selling."

- **Put idea rules** (learned 2026-10-12 to 17). A cash secured put means she sells to open and keeps cash to buy
  100 shares at the strike. Suggest one only when all of these hold:
  - the verdict is "Buy zone now" (drop the idea when it leaves that verdict or the price runs above the zone);
  - the strike sits near the bottom of the buy zone or under the swing stop, a price she would happily own through
    a further 20% drop;
  - no earnings inside the expiry, or say plainly that the report falls inside and offer the expiry before it;
  - the premium, annualized, beats the 10 year Treasury yield; otherwise it is not worth the risk;
  - the option is liquid: flag wide spreads or thin open interest from Setups, and never quote a stale number;
  - avoid heavily indebted names and falling groups even when premiums look rich.
  Sizing is a general rule only: start with one contract and keep each put to a small slice of the account
  (about 10% or less). Never write her account size. On expiration week give short roll rules: let out of the
  money puts expire, roll in the money ones only for a net credit and only if the verdict is still "Buy zone now".
- **Poor man's covered call (PMCC) rules** (added 2026-10-24, trial period before any dashboard screen). A PMCC is
  a long deep in the money call 9 to 15 months out (about 0.80 delta) plus a short call 30 to 45 days out (about
  0.30 delta) sold against it each month. It is a covered call with less cash and more leverage. Name a PMCC
  candidate in `actions.options` only when all of these hold:
  - the verdict is "Buy zone now" with the chart ready, the same bar as put ideas; never in a falling group;
  - the short call strike is above the breakeven (long strike plus the debit paid), so an assignment cannot lock
    in a loss;
  - no earnings inside the short call's life, and no ex-dividend date close to it (early assignment risk);
  - the long call is liquid: say to skip it if the spread is wide or open interest is thin.
  The dashboard does not price these calls yet, so never quote a premium, debit or yield. Write "check the chain"
  and give the rule check instead: the candidate, the target long and short deltas and expiries, the breakeven
  rule, and the worst case in plain words (the long call can lose about twice the stock's percentage drop).
  Most days the right answer is no PMCC. Keep a list of the days a candidate passed in the brief text so she can
  review the examples after two weeks and decide whether to build a Setups screen.
- Keep the reply to her short and lead with action: "Act today" first (each card's ticker, setup type, decision and
  levels, or "Nothing to act on today"), then the market gate in one line, then the headline, the three most
  important signals, her filtered inbox items, then the links (her private link and the repo). Lead with what to do,
  not with process.
- **No group bans (2026-12-02).** A great business in a falling group is judged on its own chart, never banned
  because its group is down. It is a buy only when its verdict is "Buy zone now" (price in the zone and the chart
  checks pass) or it reaches a Long term buy point. Lower highs and lower lows, or a falling 200 day, means wait, and
  the card says what would change it (a higher low, then a close over the last swing high). Say the group's trend as
  context in the brief, not as a rule.
- **Stops and sizing (her rules, 2026-12-02).** A swing stop sits 2 to 3 ATR(14) under the entry: start from the
  setup's structure stop and move it into that band. She sizes by risk (the same % of the account on every trade), so
  a wide stop means fewer shares, not no trade. Past 12% the trade is skipped. Her limits, checked on her private link
  from her journal: open risk 5% of the account at most, 2 positions per group, 2 new trades a week while she is
  learning, and a week off new entries after 3 losses in a row. Cards show the stop in ATRs.
- **Top 3 (2026-12-02).** `actions.json` `top` ranks every idea on one 0 to 100 score (setup edge, RS rating, group
  rank, buyers' volume, fundamentals, smart money, distance to a buy). The reply's "Act today" and the brief's
  `trade_cards` start from the top 3. Use `market.json` `rs_rating` and `group_rank` when you judge strength.
- **Breadth (2026-12-02).** The gate now carries breadth: the share of stocks over their 50 day, new highs against
  lows, breakouts against breakdowns. Quote it in the gate line. Under 40% caps a green gate at yellow.
- **Exit alerts on her positions.** If her Money Trail Drive folder (1kJ0ktbyivf_JhnNZmQN7iy3J7LTwh5-y) has
  "Money Trail positions.json" (her journal export), read it and, for every open stock trade, keep TradingView alerts
  at the stop (cross down), +1.5R (cross up: move the stop to breakeven), 2R and 3R (cross up: sell a third), named
  "Money Trail position: TICKER ..." with mobile push. Delete position alerts for trades no longer open. This is
  private: never write tickers, sizes, prices or anything from that file into the repo, the brief, the Drive snapshot,
  the reply or any public place. In the reply, say only how many position alerts were set or removed.
- **High volume tracker (2026-12-02).** The refresh logs every Stage 2 name whose last full day traded 2x+ its 50 day
  average volume on an up close, and follows it 50 sessions against the S&P 500 (`site/data/volume_events.json`).
  Name new ones in the brief as "watch, not buy". In the monthly review, report the tracker's record.
- **Possible buyouts.** A name with weekly volatility under 0.8%, or a 15%+ gap then flat trading, is flagged
  "Check news" and kept off Act today. Look up the news for each flagged name the same morning and say what you found.
- **Her calls.** On her private link she logs Take, Wait or Pass on each Act today card before the desk check shows,
  and the Journal scores her calls weekly. That data stays in her browser. Write the desk check exactly as usual.
- **Index read every day.** The gate in `actions.json` carries each index's trend, distance from its high and the
  levels to watch (200 day, 50 day, correction low, last swing high). Use those numbers in the gate line.
- **Long term list is weekly.** Weekdays mention long term names only when one is an Act today card (at its buy
  point with a "Buy zone now" verdict). Saturday's brief reviews the whole long term buy list in `actions.long_term`:
  what moved into or out of the buy zone this week, and which names have a put strike worth selling next week.
- EW appears only as a company tile inside a chain. Never use it as a theme anchor, a signal,
  a beneficiary or hurt ticker, a smart money note, or a second order idea.

- Every number needs a source with a date. Never invent a figure. If you can't find a current
  level, write "not found".
- Plain language, short sentences, no hype, no em dashes. Tell the truth: if a popular story is
  overdone, say so. Mark confidence honestly.
- Smart money context: insider cluster buys have the strongest research behind them. Copying
  Congress as a whole has no reliable edge; party leaders are the exception. Congress filings can
  be 45 days old, so always say how old.
- `regime.levels` values must be short: a number and nothing else (for example `"5.35%"`). Put
  explanations in `change_1w` or leave them out.
- Research, not advice.

## Brief schema

```json
{
  "date": "YYYY-MM-DD",
  "headline": "one sentence take on the market right now",
  "gate": {"color": "green | yellow | red (copy from actions.json)", "text": "what it allows today, one line",
           "agree": "yes, or no and why (for example a follow through day the data missed)"},
  "trade_cards": [{
    "ticker": "TICKER", "setup": "the card's setup type", "tier": "act | ready",
    "decision": "Take it | Pass | Wait",
    "why": "one line: the reason for the decision",
    "chart_read": "what the candles show on TradingView: closing range, wick, volume bar, overhead supply",
    "earnings": "YYYY-MM-DD (TradingView, confirmed or unconfirmed) or not found",
    "option": "the put or covered call line, or no new puts while the gate is red",
    "sources": [{"title": "", "url": ""}]
  }],
  "summary": "4-6 sentences",
  "regime": {
    "stance": "risk on | mixed | risk off",
    "why": "2-3 sentences",
    "levels": [{"name": "S&P 500", "value": "7,722.72", "change_1w": "-0.3%", "as_of": "2026-10-02 close"}]
  },
  "signals": [{
    "title": "",
    "is_new": true,
    "since_yesterday": "only for follow ups: the one new fact",
    "category": "AI | Macro | Geopolitics | Policy | Earnings | Commodities | Smart money | Health",
    "what_happened": "",
    "so_what": "second and third order thinking",
    "for_you": "why it matters to her: the swing, put or long term action, or No action and what to watch",
    "beneficiaries": ["TICKER"],
    "hurt": ["TICKER"],
    "timeframe": "days | weeks | months | years",
    "confidence": "high | medium | low",
    "sources": [{"title": "", "url": ""}]
  }],
  "smart_money": [{"who": "", "what": "", "when": "", "why_it_matters": "", "source": {"title": "", "url": ""}}],
  "calendar": [{"date": "YYYY-MM-DD", "event": "", "why_it_matters": ""}],
  "inbox": {
    "scanned": 42, "kept": 3,
    "items": [{"priority": "act | watch", "source": "TradingView: Money Trail alert", "tickers": ["MSFT"],
               "what": "one or two sentences: what fired and why it matters to her list", "action": "plain next step"}],
    "skipped": "one line on what was ignored, e.g. 31 promotional pitches, 6 recaps with nothing new"
  },
  "cycle": {"quadrant": "", "quadrant_why": "", "short_term_debt_cycle": "", "long_term_debt_cycle": "",
            "big_cycle": "", "tailwinds": [], "headwinds": [],
            "history": [{"when": "", "what": "", "lesson": "", "source": {"title": "", "url": ""}}],
            "differences": "", "for_you": "", "principle": {"text": "", "applied": ""}},
  "actions": {"swing": "", "options": "", "long_term": ""},
  "sources": [{"title": "", "url": ""}]
}
```

Theme files follow the shape of the existing ones in `research/themes/`. Ticker rules:
- `ticker` must be a plain Yahoo Finance symbol: `VRT`, `BRK.B`, `6857.T`, `2330.TW`, `SIE.DE`. Prefer the US ADR
  symbol when one exists (`SIEGY`) and set `us_tradable` accordingly. Put the original listing text in `listing`.
- Private companies: `"ticker": ""` and `"private": true`.
- Agreed buyouts: keep on the map with `"buyout": true` and `"exclude_from_lineup": true`. Other names can be
  kept out of the Lineup with `"exclude_from_lineup": true` alone; leave existing exclusions in place.
