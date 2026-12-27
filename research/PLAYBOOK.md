# Trading Playbook

For swing trades (1 to 8 weeks), cash secured puts, covered calls and long term buys.
Every rule is written so it can be coded from daily OHLCV bars plus a few outside fields (earnings date, IV rank, fundamentals).

How to read this file:
- "Basis" gives the source the rule comes from.
- "House rule" means the number is our own choice, made to turn a loose published idea into code. It is not a published threshold. Change it after testing.
- Published hit rates come from Bulkowski. They are for chart patterns in general, not for this exact screen. Treat them as a rough guide, not a promise.

Shared definitions used below:
- `C, O, H, L, V` = close, open, high, low, volume of a daily bar.
- `SMA(n)` = simple moving average of close. `EMA(n)` = exponential moving average of close.
- `AvgVol50` = 50 day simple average of volume, excluding today.
- `ATR14` = 14 day average true range.
- `CloseRange` = (C minus L) / (H minus L). 1.0 = closed on the high. 0.0 = closed on the low. If H equals L, set it to 0.5.
- `R` = entry price minus stop price, per share. 2R means a gain of twice that amount.
- Index = S&P 500 and Nasdaq Composite. Use the index ETF volume (SPY, QQQ) when index volume is not available, and say so on the dashboard.

---

## 1. Market gate

The gate decides what new risk is allowed. It never forces a sale of an open position. Open positions follow their own stops.

### 1.1 Inputs

**Follow through day (FTD)**
- A correction starts when the index closes 8% or more below its highest close of the last 60 sessions. (House rule. IBD does not give one fixed number.)
- Day 1 of a rally attempt is the first day the index closes higher than the prior close after a new correction low. It also counts if the index closes in the upper half of its range on a down day (`CloseRange >= 0.5`).
- The rally attempt resets if the index closes below the Day 1 low.
- FTD = on Day 4 or later, the index closes up at least 1.2% versus the prior close, on volume higher than the prior day.
- Most strong FTDs happen on Day 4 to Day 7. An FTD after Day 10 is weaker. Flag it.
- An FTD fails if the index closes below the Day 1 low within 15 sessions. (House rule for the window.)
- Basis: IBD says Day 4 or later, a close "sufficiently above 1%", on higher volume than the prior day. https://education.investors.com/financial-dictionary/ibd-terms/follow--through-day-concept . IBD has used about 1.2% in recent years; older books used 1.7% to 2%.

**Distribution days (DD)**
- A DD = index closes down 0.2% or more versus the prior close, on volume higher than the prior day. A drop of 0.19% does not count.
- Count DDs in the last 25 sessions, per index. Use the higher of the two counts.
- A DD expires after 25 sessions, or earlier when the index closes 5% or more above its close on the DD day.
- Basis: https://www.investors.com/how-to-invest/investors-corner/stock-market-distribution-days-nasdaq-sp500-institutional-selling/ and https://customercenter.investors.com/help/article?topic=Product%20Information&subtopic=Investor%20Education&title=What%20exactly%20is%20a%20distribution%20day%20in%20a%20market%20index%3F&mod=mh_faq_topic

**Moving averages on the index**
- `above21` = index C > EMA(21).
- `above50` = index C > SMA(50).
- `slope50Up` = SMA(50) today > SMA(50) 10 sessions ago.
- `above200` = index C > SMA(200).

**VIX (close)**
- Calm: VIX < 20. Elevated: 20 to 30. Stress: > 30.
- House rule. VIX is the 30 day implied volatility of S&P 500 options. https://www.cboe.com/tradable_products/vix/

### 1.2 Green, yellow, red

| State | Rule (all must be true) |
|---|---|
| GREEN | `above21` and `above50` and `slope50Up`, DD count <= 4, VIX < 25, and the last FTD has not failed (or the index never entered a correction). |
| YELLOW | Not green and not red. Typical cases: index below EMA(21) but above SMA(50); DD count is 5; VIX 25 to 30; FTD is fewer than 5 sessions old. |
| RED | Any one: index below SMA(50) for 2 closes in a row; DD count >= 6; VIX > 30; in a correction with no FTD yet; FTD has failed. |

### 1.3 What each state allows

| Action | GREEN | YELLOW | RED |
|---|---|---|---|
| New swing buys | Yes, full size. Up to 6 open swings. | Half size. Up to 3 open swings. Only setups (a) and (d). | No. |
| New cash secured puts | Yes. Delta 0.20 to 0.30. | Delta 0.15 to 0.20 only. Half the usual count. | No new puts. Exception: index above SMA(200) and VIX > 30: delta <= 0.15 on quality long term names only. |
| Covered calls | Normal rules. | Normal rules. | Normal rules. Consider delta 0.30 to 0.40 for more cover. |
| Long term buys | Normal plan. | Normal plan. | Allowed in small tranches (see 6.6). |
| Open swing stops | Normal. | Normal. | Tighten: move stop to the higher of the current stop or the 21 EMA minus 1 ATR. |

---

## 2. Swing setups

Pre-screen for every setup (the trend template). Pass all 8:
1. C > SMA(150) and C > SMA(200).
2. SMA(150) > SMA(200).
3. SMA(200) today > SMA(200) 21 sessions ago.
4. SMA(50) > SMA(150) and SMA(50) > SMA(200).
5. C > SMA(50).
6. C >= 1.30 x 52 week low.
7. C >= 0.75 x 52 week high.
8. Relative strength: 6 month return ranks in the top 30% of the scanned list (IBD uses RS Rating 70 or more).
- Basis: Minervini trend template. https://www.chartmill.com/trading-ideas/645-Mark-Minervinis-Trend-Template-TTP
- Academic basis for buying recent winners: stocks with high 3 to 12 month past returns kept outperforming over the next 3 to 12 months, then gave back part of it after about 12 months. Jegadeesh and Titman (1993). https://www.bauer.uh.edu/rsusmel/phd/jegadeesh-titman93.pdf

Liquidity filter for all setups: C >= 10 and 50 day average dollar volume (C x V) >= 20 million. (House rule.)

Earnings filter for all setups except (d): no earnings report in the next 10 sessions. If earnings fall inside the planned hold, either skip, or sell at least half before the report. (House rule.)

### 2(a) Base breakout

Three base types. Code each one; a stock can match more than one.

**Flat base**
- Length: at least 25 sessions (5 weeks).
- Depth: (highest H in the base minus lowest L in the base) / highest H between 5% and 15%.
- Prior uptrend: stock up at least 20% in the 60 sessions before the base started. (IBD often asks for a flat base to form after a prior base breakout or a 20%+ gain.)
- Pivot (buy point) = highest H in the base plus 0.10.
- Basis: https://education.investors.com/financial-dictionary/ibd-terms/flat-base and https://www.investors.com/how-to-invest/investors-corner/when-to-buy-the-basics-of-a-flat-base-a-super-growth-stock-pattern/

**Cup with handle**
- Cup length: 35 to 325 sessions (7 to 65 weeks).
- Cup depth: 12% to 33% from the left side high to the cup low. Up to 40% to 50% allowed only when the index fell 20%+ in the same window.
- Right side of the cup rises back to within 15% of the left side high.
- Handle: at least 5 sessions. Handle low is in the upper half of the cup: handle low > cup low + 0.5 x (left high minus cup low). Handle depth <= 12% (up to 15% in a weak market).
- Handle drifts down or sideways. Average V in the handle < AvgVol50.
- Pivot = highest H in the handle plus 0.10.
- Basis: IBD. https://www.investors.com/how-to-invest/investors-corner/cup-with-handle-base-harbors-many-winners-before-big-price-runs/ and https://customercenter.investors.com/help/article?topic=Product%20Information&subtopic=Investor%20Education&title=How%20do%20I%20identify%20a%20cup-with-handle%20chart%20pattern%3F&mod=mh_faq_topic
- Published stats (Bulkowski, bull market, upward breakout): break even failure rate 5%, average rise 54%, price target met 61%, throwback after breakout 62% of the time. Cup length 7 to 65 weeks. https://thepatternsite.com/cup.html

**VCP (volatility contraction pattern)**
- Find swing highs and lows with a 5 bar pivot (a high higher than the 5 bars on each side).
- 2 to 4 contractions. Each contraction depth (swing high to next swing low, in %) is smaller than the one before.
- Last contraction depth <= 10% and <= half of the first contraction.
- Average V during the last contraction < average V during the first contraction, and < AvgVol50.
- At least 2 of the last 10 bars have V < 0.5 x AvgVol50 (dry up).
- Pivot = high of the last contraction plus 0.10.
- Basis: Minervini VCP, as coded by ChartMill and The Right Trader. https://www.chartmill.com/documentation/technical-analysis/chart-patterns/531-Volatility-Contraction-Pattern-VCP-How-to-Spot-and-Trade-It and https://therighttrader.com/learn/trading-strategies/volatility-contraction-pattern
- Published hit rate: none reliable. The Right Trader states no reliable published win rate exists.

**Trigger (all base types)**
- Buy when price trades above the pivot. Confirm at the close: C > pivot and `CloseRange >= 0.5`.
- Do not buy if price is more than 5% above the pivot (extended). Basis: IBD buy zone of pivot to pivot + 5%.

**Volume rule**
- Breakout day V >= 1.4 x AvgVol50 (IBD asks for at least 40% to 50% above average). Better: >= 2.0 x.
- If V is below 1.4 x at the close, keep the trade only if the next session also closes above the pivot with V >= AvgVol50. Otherwise exit at the next close.

**Stop**
- Initial stop = the lower of: entry x 0.93, or the low of the last contraction / handle low minus 0.5%. Never wider than 12% below entry. If the structural stop needs more than 12%, skip the trade.
- Basis: O'Neil cuts losses at 7% to 8% below the buy point. https://en.wikipedia.org/wiki/CAN_SLIM

**Targets**
- Sell 1/3 at +2R. Sell another 1/3 at +3R or +20%, whichever comes first. (O'Neil takes most gains at 20% to 25%.)
- Hold the last 1/3 with a trailing stop: exit on the first close below EMA(21) by more than 1%, or on 2 closes in a row below EMA(21).
- 8 week hold rule (O'Neil): if the stock gains 20% or more within 15 sessions of the breakout, hold at least 40 sessions unless the stop is hit.

**Expected hold**: 10 to 40 sessions.

**Invalidation before entry**
- A close below the base low (or handle low, or last contraction low).
- Base depth grows past the limit (15% flat, 33% cup, 10% last VCP contraction).
- 3 or more down days in the base with V >= 1.5 x AvgVol50 in the last 15 sessions.
- The stock fails the trend template.
- Earnings inside 10 sessions.

**Known failure modes**
- Breakout on light volume that drifts back into the base.
- Late stage base (the 4th or later base since the last 25%+ correction) fails more often. Count bases.
- Wide and loose base (daily ranges > 2 x the index ATR %) fails more.
- Breakouts in a YELLOW or RED market.
- Throwback: Bulkowski finds price returns to the breakout level 62% of the time after a cup breakout. A throwback is not by itself a failure. Use the stop, not the throwback.

### 2(b) Pullback to the 21 EMA or 50 day

**Definition**
- Passes the trend template.
- In the last 40 sessions the stock made a new 52 week high, or broke out of a base from 2(a).
- Stock had a gain of at least 15% from its last base pivot or last swing low before this pullback.
- The pullback: 3 to 15 sessions long, from a swing high. Pullback depth 5% to 15% from the swing high.
- Touch: today L <= EMA(21) x 1.01 (21 EMA pullback), or L <= SMA(50) x 1.01 (50 day pullback).
- Hold: C >= EMA(21) x 0.99 (or C >= SMA(50) x 0.99).
- EMA(21) is rising: EMA(21) today > EMA(21) 5 sessions ago. For the 50 day version, `SMA(50)` rising over 10 sessions.

**Volume rule**
- Average V over the pullback days < AvgVol50. At least 1 pullback day with V < 0.7 x AvgVol50.
- No down day in the pullback with V > 1.5 x AvgVol50.

**Trigger**
- Buy above the high of the touch bar (or the next bar), if that bar closes with `CloseRange >= 0.5`.
- Better: the trigger bar has V >= AvgVol50.

**Stop**: low of the touch bar minus 0.5%, or SMA(50) x 0.98 for 50 day pullbacks. Max 7% from entry.

**Targets**: sell 1/2 at the prior swing high or +2R, whichever is higher. Trail the rest with the 21 EMA rule from 2(a).

**Expected hold**: 5 to 25 sessions.

**Invalidation before entry**: a close more than 2% below SMA(50); a high volume down day (V > 1.5 x AvgVol50 and C < prior C by 2% or more) in the pullback; the 3rd or later test of the 50 day since the breakout. IBD treats the first 1 or 2 pullbacks to the 50 day after a breakout as the best ones; later tests fail more.

**Known failure modes**: buying a 4th test of the line; buying when the index is in RED; a pullback that slices through the 21 EMA on rising volume is distribution, not a pullback.

**Basis**: IBD treats first pullbacks to the 21 day and 50 day lines in a new uptrend as add-on or follow-on buy points. https://www.investors.com/research/swing-trading/buying-early-but-buying-smart-with-stock-reversals/ . The 5% to 15% depth and volume numbers are house rules.

**Published hit rate**: none found for this exact setup.

### 2(c) Bull flag and high tight flag

**Bull flag**
- Pole: C rises at least 15% in 5 to 15 sessions. (House rule; Bulkowski only says "steep".)
- Flag: 5 to 15 sessions (Bulkowski: under 3 weeks). Flag depth <= 50% of the pole gain and <= 12% from the pole high.
- Flag slopes flat or down: linear regression slope of C over the flag <= 0.
- Volume: average V in the flag < average V in the pole, and < AvgVol50.
- Trigger: C > highest H of the flag, `CloseRange >= 0.6`, V >= 1.3 x AvgVol50.
- Stop: flag low minus 0.5%. Max 12%.
- Target: sell 1/2 at +2R; measured move (pole height added to the flag low) for the rest.
- Hold: 5 to 20 sessions.
- Published stats (Bulkowski, flags, upward breakout, bull market): failure rate 44%, average rise 9%, target met 46%. Volume falls in the flag 74% of the time. This is a weak pattern on its own. Take it only with the trend template and a GREEN market. https://thepatternsite.com/flags.html

**High tight flag (HTF)**
- Pole: C rises at least 90% in 40 sessions or less (Bulkowski: 90%+ in 2 months; IBD: 100% to 120% in 4 to 8 weeks).
- Flag: 10 to 25 sessions, depth <= 25% from the pole high.
- Volume dries up in the flag: average V in the flag < 0.7 x average V in the pole.
- Trigger: C > highest H of the flag (the pole top), V >= 1.5 x AvgVol50.
- Stop: flag low minus 0.5%, max 10%. Size down so the dollar risk stays the same (see 6).
- Target: sell 1/3 at +2R, 1/3 at +25%, trail the rest with the 10 day SMA (exit on 2 closes below it).
- Hold: 5 to 30 sessions.
- Published stats (Bulkowski, HTF): break even failure rate 15%, average rise 39%, half height target met 82%. https://thepatternsite.com/htf.html

**Invalidation before entry (both)**: close below the flag low; flag gets deeper than the limit; volume rises in the flag (average V in the flag > average V in the pole).

**Known failure modes**: HTFs are rare and very volatile. Gaps down through the stop are common, so fills can be worse than the stop. Small, thin stocks fail more. Many "flags" after news are just one-day spikes, so require the pole to have at least 3 up days.

### 2(d) Earnings gap hold (power earnings gap)

**Definition**
- Earnings were reported before the open, or after the prior close.
- Gap: O >= prior H x 1.04. (House rule. Many traders use 5% to 10% for a "power" gap.)
- Gap day V >= 2.0 x AvgVol50. Better: >= 3.0 x.
- Gap day `CloseRange >= 0.5` and C > O x 0.99 (closes near or above the open, not fading).
- Reported quarterly EPS growth >= 25% year over year and revenue growth >= 15% (or a clear beat and raise). See section 5.
- Stock was above SMA(50) before the gap, or the gap took it to a new 52 week high.

**Trigger options**
- Day 1 entry: buy near the close of the gap day if all the above hold.
- Hold entry (preferred): wait 2 to 10 sessions. Buy when price trades above the gap day high, provided no close has been below the gap day low.

**Stop**: the gap day low minus 0.5%. If that is more than 12% below entry, skip or use the mid point of the gap day bar as the stop.

**Targets**: sell 1/3 at +2R. Then trail with EMA(21). Post earnings drift can last weeks, so let the last part run.

**Expected hold**: 10 to 40 sessions.

**Invalidation before entry**: a close below the gap day low; a close that fills more than half the gap (C < prior C + 0.5 x gap size); gap day closes in the bottom third of its range (`CloseRange < 0.33`).

**Known failure modes**: gaps that fade on day 1 (high open, weak close); gaps into heavy overhead supply (prior highs within 5% above); gaps in a RED market; small caps with thin volume.

**Basis**
- Post earnings announcement drift: prices keep moving in the direction of the earnings surprise for about 60 trading days after the report. Bernard and Thomas (1989), Journal of Accounting Research. https://econpapers.repec.org/RePEc:bla:joares:v:27:y:1989:i::p:1-36
- IBD on breakaway gaps through a buy point. https://www.investors.com/how-to-invest/investors-corner/breakaway-gaps-signal-unusual-strength-buy-stock-market-leaders/
- Power earnings gap description (gap up on strong earnings, close near highs). https://www.tramondo.ch/insights/power-earnings-gap
- Recent research finds part of the drift has shrunk over time. Do not expect the old academic size. https://papers.ssrn.com/sol3/Delivery.cfm/6440878.pdf?abstractid=6440878&mirid=1

**Published hit rate**: none found for the coded setup.

### 2(e) Undercut and rally (shakeout reclaim)

**Definition**
- Passes the trend template, or is at most 1 rule short (for example, C briefly below SMA(50)).
- A clear support level: the lowest L of a prior swing low within the last 10 to 60 sessions, or SMA(50).
- Undercut: L < support x 0.99 (at least 1% below), on 1 to 3 sessions.
- Reclaim: within 3 sessions of the first undercut bar, C > support, `CloseRange >= 0.6`, and V >= AvgVol50.
- Undercut depth: no more than 8% below support.

**Trigger**: buy at the close of the reclaim bar, or above the reclaim bar high next session.

**Volume rule**: reclaim bar V > V of the undercut bar is better. A reclaim on V < 0.8 x AvgVol50 does not count.

**Stop**: the undercut low minus 0.5%. Max 12%.

**Targets**: sell 1/2 at +2R or the last swing high, whichever comes first. Trail the rest with EMA(21).

**Expected hold**: 5 to 20 sessions.

**Invalidation before entry**: no reclaim within 3 sessions; a close more than 8% below support; the undercut happens on V > 2 x AvgVol50 with `CloseRange < 0.3` (that is real selling, not a shakeout).

**Known failure modes**: the "reclaim" is just a dead cat bounce in a downtrend (guard with the trend template); undercuts of the SMA(200) in a RED market; buying the first undercut in a stock that just broke a long term trendline.

**Basis**: O'Neil describes shakeouts below a prior low inside sound bases (the cup low and handle undercut). https://customercenter.investors.com/help/article?topic=Product%20Information&subtopic=Investor%20Education&title=How%20do%20I%20identify%20a%20cup-with-handle%20chart%20pattern%3F&mod=mh_faq_topic . All numbers here are house rules.

**Published hit rate**: none found.

---

## 3. Volume rules

| Rule | Code | Basis |
|---|---|---|
| Breakout volume | Breakout day V >= 1.4 x AvgVol50. Strong: >= 2.0 x. | IBD: 40% to 50% above average. https://www.investors.com/how-to-invest/investors-corner/cup-with-handle-base-harbors-many-winners-before-big-price-runs/ |
| Dry up in base | At least 2 of the last 10 bars before the pivot with V < 0.5 x AvgVol50. Average V of the last 10 bars < 0.8 x AvgVol50. | Minervini VCP volume contraction. https://therighttrader.com/learn/trading-strategies/volatility-contraction-pattern |
| Up/down volume ratio | Sum of V on up days / sum of V on down days, over 50 sessions. >= 1.2 = accumulation. 0.8 to 1.2 = neutral. < 0.8 = distribution. Up day = C > prior C. | IBD up/down volume ratio. House cut-offs. |
| Accumulation / distribution score | Over 65 sessions, count accumulation days (C up >= 1% and V > AvgVol50) and distribution days (C down >= 1% and V > AvgVol50). Score = acc minus dist. Score >= +3 good, <= -3 bad. | IBD Accumulation/Distribution Rating idea. House rule for the count. |
| Pocket pivot | Up day (C > prior C) with V > the highest V of any down day in the prior 10 sessions. Price within 5% of SMA(10) or EMA(21), and stock above SMA(50). Not extended more than 5% above SMA(10). | Morales and Kacher. https://www.chartmill.com/documentation/technical-analysis/indicators/36-Pocket-Pivots |
| Climax warning | After a 25%+ run in under 15 sessions: the largest daily point gain of the run, or the largest V of the run, plus a gap up. Sell into it (at least 1/2). | O'Neil climax top. House numbers. |
| Heavy selling flag | Down day with C <= prior C x 0.97 and V >= 2 x AvgVol50 in an open position: cut position by 1/2 if C < EMA(21). | House rule. |

---

## 4. Option selection

### 4.1 Cash secured puts (CSP)

Only on stocks you are happy to own at the strike for 6 months or more. Every CSP candidate must pass the long term fundamentals list in 5.2, or the swing list in 5.1 plus the trend template.

| Item | Rule | Basis |
|---|---|---|
| Market gate | GREEN: delta 0.20 to 0.30. YELLOW: delta 0.15 to 0.20. RED: none (see 1.3). | House rule on top of tastytrade research. |
| Delta | Short put delta 0.20 to 0.30. Default 0.25. | tastytrade style: about 30 delta short puts. https://whatworksintrading.substack.com/p/mastering-the-tastytrade-short-premium |
| Days to expiry | 30 to 45 DTE at entry. Default the monthly closest to 45. | tastytrade 45 DTE entry. https://thetascanner.com/blog/best-dte-options-selling |
| Strike | At or below support: the lower of the strike chosen by delta, or the nearest strike at or below max(SMA(50), last swing low of 60 sessions, last base pivot). If the delta 0.30 strike is above support, move down. | House rule. |
| IV rank minimum | IV rank >= 30. Prefer >= 50. If IV rank < 30, skip or go to the 0.30 delta end. | tastylive: short premium more attractive with IV rank above 50. https://www.tastylive.com/concepts-strategies/implied-volatility-rank-percentile . 30 floor is a house rule. |
| Premium floor | Credit / strike >= 1.0% for 30 to 45 DTE (about 8% or more a year). | House rule. |
| Earnings | No earnings date between today and expiry. If the date is not confirmed, use the estimated date plus or minus 5 days. | House rule. Earnings can gap through any strike. |
| Liquidity | Option open interest >= 500 at the strike. Bid ask spread <= 10% of mid, and <= 0.10 on options under 3.00. | House rule. |
| Concentration | Cash tied up in one name's puts <= 10% of the account. Max 3 open puts in one sector. | House rule. |

**Manage**
- Take profit: buy back at 50% of the credit received.
- Time exit: at 21 DTE, close or roll, whatever the profit.
- Basis: tastytrade research found managing at 50% profit or 21 DTE gave better risk adjusted results than holding to expiry. https://thetascanner.com/blog/best-dte-options-selling and https://www.tastylive.com/news-insights/options-trading-exploring-probability-touch-various-deltas
- Loss exit: if the stock closes below the support level used for the strike by more than 3%, or the put is worth 2 x the credit or more, close it. Do not hope.

**Roll rules**
- Roll only for a net credit. Roll out 30 to 45 days, same strike or lower.
- Roll only if the stock still passes the fundamentals list and is still above SMA(200).
- Max 2 rolls per position. After that, close or take assignment.
- Never roll into an earnings date.

**Assignment plan**
- Write down before entry: "If assigned, I own N shares at strike minus credit, and that is fine."
- After assignment, the shares follow the long term rules in 6.6, or start the covered call cycle in 4.2.
- First covered call after assignment: strike at or above the cost basis (strike minus all credits), unless the fundamentals broke. If they broke, sell the shares.

### 4.2 Covered calls (CC)

| Item | Rule | Basis |
|---|---|---|
| Delta | 0.20 to 0.30 for stock you want to keep. 0.35 to 0.50 when you are fine to be called away. | House rule. |
| DTE | 30 to 45 DTE. Manage at 50% profit or 21 DTE, like puts. | Same tastytrade research as puts. |
| Strike | At or above resistance: the nearest strike at or above max(the 52 week high, last swing high of 60 sessions). Never below cost basis unless you have decided to sell. | House rule. |
| Earnings | Do not sell a call that expires after the next earnings date on a stock you want to keep. A gap up would cap the gain. | House rule. |
| Ex-dividend | If an ex-dividend date falls before expiry, check the day before: if the call is in the money and its extrinsic value (call price minus (stock price minus strike)) is less than the dividend, early assignment is likely. Roll up and out or accept assignment. | Cboe. https://www.cboe.com/insights/posts/dont-get-stuck-paying-the-dividend-on-your-short-trade/ and https://www.optionvisualizer.com/documentation/education/assignment-and-exercise |
| Strong stocks | Do not sell calls on a swing position in the first 15 sessions after a base breakout, or while the stock is up 20%+ in under 15 sessions. The 8 week hold rule wins. | O'Neil 8 week rule (see 2a). |
| When it runs | If the stock closes above the strike with 21+ DTE left, either roll up and out for a net credit or let it go. Do not buy back at a large loss to keep a stock you sold calls on. | House rule. |

### 4.3 When to buy calls instead

Default: do not. Buy stock or sell puts. Buy calls only when all of these hold:
- Market GREEN.
- Setup is a 2(a) base breakout or 2(d) earnings gap hold that already triggered.
- IV rank <= 30 (options are cheap).
- No earnings before expiry.
- Call delta 0.70 to 0.80, 60 to 120 DTE. Deep in the money calls act like stock with less cash.
- Premium paid <= the dollar risk you would take on the stock trade (see 6.1). Treat the premium as the full risk.
- Exit at the same price stop as the stock trade. Close at 21 DTE no matter what.

---

## 5. Fundamentals checklist

Each line is pass or fail. Data comes from quarterly filings. If a field is missing, mark it "no data", not pass.

### 5.1 Swing (CAN SLIM style)

Pass at least 6 of 8. Lines 1 and 2 must pass.

| # | Check | Pass if |
|---|---|---|
| 1 | Current quarter EPS growth (year over year) | >= 25% |
| 2 | EPS growth last 2 to 3 quarters | Each of the last 3 quarters >= 20%, or growth rate rising for 2 quarters in a row |
| 3 | Annual EPS growth | >= 25% a year over the last 3 years, no down year |
| 4 | Revenue growth, latest quarter | >= 20% (or >= 25% if EPS growth is mainly from cost cuts) |
| 5 | Margins trend | Gross or operating margin in the latest quarter >= same quarter last year |
| 6 | ROE | >= 17% |
| 7 | Institutional sponsorship | Number of funds holding up in the last reported quarter. Not over-owned: funds hold <= 85% of the float. |
| 8 | Insider buying | At least 1 open market purchase by an officer or director in the last 6 months, and no cluster of open market sales (3+ insiders selling in 30 days) |

Basis: CAN SLIM thresholds (C: 25%+ quarterly EPS; A: 25%+ annual EPS over 3 years, ROE 17%+; I: rising sponsorship). https://en.wikipedia.org/wiki/CAN_SLIM and https://smartasset.com/investing/can-slim . Line 8 is a house rule tied to this dashboard's insider data.

### 5.2 Long term (quality at a fair price)

Pass at least 7 of 9. Lines 4 and 6 must pass.

| # | Check | Pass if |
|---|---|---|
| 1 | EPS growth | 5 year EPS growth rate >= 8% a year, and EPS positive in each of the last 4 years |
| 2 | Revenue growth | 3 year revenue growth >= 7% a year |
| 3 | Margins trend | Operating margin over the last 4 quarters (trailing) >= its 3 year average minus 2 points |
| 4 | ROE or ROIC | ROE >= 15% (or ROIC >= 12% when buybacks make ROE misleading) for 3 years in a row |
| 5 | Debt | Net debt / EBITDA <= 2.5. Banks and insurers: skip this line. |
| 6 | Free cash flow | Positive free cash flow in at least 4 of the last 5 years, and trailing FCF > 0 |
| 7 | Valuation vs own history | Current forward P/E (or EV/EBITDA) <= its own 5 year median x 1.10 |
| 8 | Institutional sponsorship | At least 10 institutional holders and fund count flat or rising over 4 quarters |
| 9 | Insider activity | Net insider open market buying over 12 months >= 0 (no heavy net selling beyond planned 10b5-1 sales) |

Basis: these are house thresholds built on standard ratio definitions (Investopedia defines ROE, debt/EBITDA and free cash flow). The O'Neil ROE floor (17%) is relaxed to 15% here because long term holds care about durability more than speed.

---

## 6. Position sizing and exits

### 6.1 Risk per trade
- Risk per swing trade = 0.5% to 1.0% of the account. Default 0.75%. YELLOW market: 0.5%.
- Shares = (account x risk %) / (entry minus stop).
- Max position size = 20% of the account for one swing trade, even if the stop is tight.
- Max total open risk (sum of all R at stop) = 5% of the account.
- Basis: standard fixed fractional sizing. Minervini and O'Neil both cap losses per trade far below the expected gain. House numbers.

### 6.2 Max stop width
- Swing: 12% below entry at most (her rule, 2026-12-02; it was 8%). Skip trades that need more. Over 6%, the
  position is smaller, because size comes from risk (6.1): a wider stop means fewer shares, not a bigger loss.
  This matches `MAX_STOP_PCT` and `WIDE_STOP_PCT` in `stockscan/actions.py`. Updated 2026-12-27.
- Place the stop 2 to 3 x ATR14 below entry (her rule, 2026-12-02). Start from the setup's structure stop (under the
  base, flag, gap or retest low). If it is closer than 2 ATR, move it down to 2 ATR, because normal daily noise would
  hit it. If it is further than 3 ATR, move it up to 3 ATR. Size the position from that stop (6.1). This is what
  `stockscan/actions.py` (`atr_stop`) does on every card. Updated 2026-12-27; it used to say 1.5 to 2 ATR.
- Basis: O'Neil's 7% to 8% loss rule, widened to 12% because the 2 to 3 ATR stop (below) and risk based sizing keep the dollar loss per trade fixed. https://en.wikipedia.org/wiki/CAN_SLIM

### 6.3 Selling into strength
- At +2R: sell 1/3.
- At +3R or +20% (whichever comes first): sell another 1/3.
- Last 1/3: trail with EMA(21) (exit on a close more than 1% below it, or 2 closes below it).
- Exception: the 8 week hold rule in 2(a).

### 6.4 Breakeven stop
- When the trade reaches +1.5R at the close, move the stop to entry.
- When it reaches +3R, move the stop to entry + 1R.
- Basis: house rule. Avoids letting a good gain turn into a loss.

### 6.5 Time stop
- If the trade has not reached +1R after 15 sessions, exit at the next close.
- If it is below entry after 10 sessions and below EMA(21), exit.
- Hard limit: 40 sessions (8 weeks) for a swing. After that it either becomes a long term holding (must pass 5.2) or it is sold.

### 6.6 Long term buys
- Buy in 3 tranches, 1/3 each, at least 10 sessions apart, or on pullbacks to SMA(50) or SMA(200).
- No price stop. Review exit when: 2 lines in 5.2 fail at the same quarterly update, or the stock closes below SMA(200) for 20 sessions in a row and SMA(200) is falling.
- Max 10% of the account in one long term name.

---

## 7. Chart reading checklist (TradingView confirmation)

Run this on the daily chart, then the weekly chart, before entering a top candidate. Each line is yes or no. Enter only if all lines in "must" are yes.

**Setup on the daily chart**
- [ ] (must) Moving averages: EMA(21) > SMA(50) > SMA(200), all rising. Price above all three.
- [ ] (must) Base or pattern matches section 2 numbers. Count the base length and depth with the measure tool.
- [ ] (must) Pivot is marked. Price is within 0 to 5% above it.
- [ ] (must) Stop is marked at a real level (handle low, contraction low, gap day low). Stop distance <= 12%, and the size is set from the stop.

**Candles**
- [ ] Closing range: last 3 up days closed in the top half of their range (`CloseRange >= 0.5`). Breakout day closed in the top third.
- [ ] Wicks: no long upper wick on the breakout day. Upper wick (H minus max(O, C)) < 40% of the day's range.
- [ ] In the base, the down days have small bodies and lower wicks (buyers step in). Several closes in the upper half on down days is good.
- [ ] Tight closes: in the last 5 to 10 bars before the pivot, closes within 1.5% of each other on at least 3 days in a row.
- [ ] Gaps: any gap up in the last 20 sessions has not been filled. Any gap down in the base has been filled.

**Volume bars**
- [ ] (must) Breakout day V >= 1.4 x the 50 day average (use a 50 period MA on volume).
- [ ] Volume dried up in the last part of the base (bars below half of the average).
- [ ] More big green volume bars than big red ones in the last 50 sessions (up/down ratio >= 1.2).
- [ ] No red bar above 2 x average volume in the last 15 sessions.

**Support and resistance**
- [ ] Overhead supply: no prior high within 10% above the entry, or the stock is at a new 52 week high.
- [ ] Nearest support (base low, SMA(50), prior pivot) is within 8% below entry.
- [ ] Weekly chart: price closed in the top half of the weekly range in the last 2 weeks. No weekly reversal (new high, then close in the bottom quarter) on big volume.

**Context**
- [ ] (must) Market gate is GREEN (or YELLOW for setups a and d at half size).
- [ ] (must) No earnings in the next 10 sessions (unless setup d).
- [ ] Relative strength line (stock / SPY) at or near a new high, ideally before price.
- [ ] Group or sector ETF above its SMA(50).

---

## 8. Sources

Market gate
- IBD follow through day: https://education.investors.com/financial-dictionary/ibd-terms/follow--through-day-concept
- IBD distribution days: https://www.investors.com/how-to-invest/investors-corner/stock-market-distribution-days-nasdaq-sp500-institutional-selling/
- IBD customer center, distribution day: https://customercenter.investors.com/help/article?topic=Product%20Information&subtopic=Investor%20Education&title=What%20exactly%20is%20a%20distribution%20day%20in%20a%20market%20index%3F&mod=mh_faq_topic
- Cboe VIX: https://www.cboe.com/tradable_products/vix/

Setups and patterns
- Minervini trend template: https://www.chartmill.com/trading-ideas/645-Mark-Minervinis-Trend-Template-TTP
- VCP: https://www.chartmill.com/documentation/technical-analysis/chart-patterns/531-Volatility-Contraction-Pattern-VCP-How-to-Spot-and-Trade-It and https://therighttrader.com/learn/trading-strategies/volatility-contraction-pattern
- IBD flat base: https://education.investors.com/financial-dictionary/ibd-terms/flat-base
- IBD cup with handle: https://www.investors.com/how-to-invest/investors-corner/cup-with-handle-base-harbors-many-winners-before-big-price-runs/
- Bulkowski cup with handle: https://thepatternsite.com/cup.html
- Bulkowski flags: https://thepatternsite.com/flags.html
- Bulkowski high tight flag: https://thepatternsite.com/htf.html
- IBD breakaway gaps: https://www.investors.com/how-to-invest/investors-corner/breakaway-gaps-signal-unusual-strength-buy-stock-market-leaders/
- IBD pullback and reversal buys: https://www.investors.com/research/swing-trading/buying-early-but-buying-smart-with-stock-reversals/
- Power earnings gap: https://www.tramondo.ch/insights/power-earnings-gap

Volume
- Pocket pivots: https://www.chartmill.com/documentation/technical-analysis/indicators/36-Pocket-Pivots

Options
- tastytrade style entry and management: https://whatworksintrading.substack.com/p/mastering-the-tastytrade-short-premium and https://thetascanner.com/blog/best-dte-options-selling
- tastylive probability of touch and 21 DTE: https://www.tastylive.com/news-insights/options-trading-exploring-probability-touch-various-deltas
- tastylive IV rank: https://www.tastylive.com/concepts-strategies/implied-volatility-rank-percentile
- Cboe dividend risk on short calls: https://www.cboe.com/insights/posts/dont-get-stuck-paying-the-dividend-on-your-short-trade/
- Early assignment rule: https://www.optionvisualizer.com/documentation/education/assignment-and-exercise

Fundamentals
- CAN SLIM: https://en.wikipedia.org/wiki/CAN_SLIM and https://smartasset.com/investing/can-slim

Academic
- Jegadeesh and Titman (1993), momentum: https://www.bauer.uh.edu/rsusmel/phd/jegadeesh-titman93.pdf
- Bernard and Thomas (1989), post earnings drift: https://econpapers.repec.org/RePEc:bla:joares:v:27:y:1989:i::p:1-36
- Recent work on drift size: https://papers.ssrn.com/sol3/Delivery.cfm/6440878.pdf?abstractid=6440878&mirid=1

Notes on source quality
- Several tastytrade numbers are quoted from secondary summaries of tastytrade research, not the original research segments. The 45 DTE entry, 50% profit and 21 DTE exit rules are consistent across them.
- Bulkowski figures are his published averages for the pattern. They were not tested with this playbook's exact filters.
- No reliable published hit rate was found for VCP, the 21 EMA / 50 day pullback, the power earnings gap or the undercut and rally. Backtest these on the dashboard data before trusting them.
