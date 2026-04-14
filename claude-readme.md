# NEPSE Market Inefficiencies & Quantitative Trading Strategies
## Deep Analysis Report — April 2026

---

## 0. Ground Reality Check (Read First)

Before exploring any strategy, internalize these hard constraints. Ignoring them destroys P&L.

### Transaction Cost Stack
Every round trip (buy + sell) on NEPSE costs:

| Cost | Buy | Sell | Notes |
|---|---|---|---|
| Broker commission | 0.27–0.40% | 0.27–0.40% | Tiered by transaction size |
| SEBON fee | 0.015% | 0.015% | On transaction amount |
| DP charge | Rs.25 flat | Rs.25 flat | Per transaction |
| Capital gains tax | — | 7.5% of profit | Holding < 365 days |
| Capital gains tax | — | 5% of profit | Holding > 365 days |

**Total round-trip friction (short-term, ~Rs.1 lakh trade):** ~1.25–1.5% on the transaction + 7.5% CGT on any profit.

Practical implication: A strategy generating 2% gross return on a 90-day hold barely breaks even after friction. **Minimum viable alpha for short-term strategies is ~3–4% gross per trade after modelling realistic entry/exit prices.** This is the first filter any strategy must pass before backtesting.

**The CGT cliff:** Holding for >365 days drops CGT from 7.5% → 5%. For medium-term strategies, this 2.5% difference materially impacts net return. Model it explicitly.

### Market Structure Constraints (2026 State)

- **No short selling.** Long-only. Period.
- **No derivatives** (futures, options). No hedging.
- **Single exchange.** No inter-exchange arbitrage possible.
- **Settlement: T+2** (shares credited to Demat 2 business days after trade). You cannot sell shares you bought today until T+2. Any same-day resell = short-sell violation.
- **Intraday trading: NOT YET AVAILABLE.** SEBON's 2025/26 strategic plan includes a regulatory framework for intraday trading, but as of April 2026 it is not live. NEPSE board is still delaying even margin trading implementation. Do NOT plan around intraday until formally activated.
- **Margin trading: Approved by SEBON directive (Falgun 1, 2082) but not yet live** due to NEPSE board delays in approving internal operating procedures (as of Chaitra 2082 / March 2026). When it activates, this changes capital efficiency significantly.
- **Daily price band: ±10%** from previous close for all regular securities.
- **IPO day 1 band: ±50%.** After day 1, reverts to ±10%.
- **Min lot size: 10 shares** for regular trading. Friday odd-lot day: <10 shares.
- **Pre-open session: 10:45–11:00 AM.** Orders queued, equilibrium price calculated. No execution until 11:00.
- **Regular session: 11:00 AM – 3:00 PM.** 4 hours per day.
- **Order placement window: 6 PM to 6 AM next day** (advance orders for next session).
- **Trading week: Monday–Friday** (post 2-day weekend reform).

### Capital Gains Tax on IPO Listing Day Sell
You get IPO allotted at par (e.g., Rs.100). You sell on listing day at Rs.200. Net gain Rs.100/share. CGT = 7.5% × Rs.100 = Rs.7.5/share. Plus broker commissions both ways. Still very profitable, but model it precisely.

---

## 1. Why NEPSE Is Structurally Inefficient

NEPSE fails all three forms of EMH on measurable metrics:

**Weak form failure:** Academic research using Markov chain analysis on 242 NEPSE-listed companies (2024) found stationary state vectors of [0.447 High, 0.523 Low, 0.030 Same] — demonstrating clear non-random price transitions and serial autocorrelation. Variance ratio tests confirm price deviations from random walk. This means **past price data predicts future price direction** better than chance.

**Semi-strong form failure:** Price reactions to dividend announcements, book closure dates, right share issues, and AGM decisions are slow and incomplete. Retail investors (85–90% of participation) react to news 1–3 days late. A fast automated system reading NEPSE/SEBON announcements beats the crowd by hours.

**Strong form failure:** Insider information leakage is endemic. Stocks frequently move 5–8% the day before official bonus/dividend announcements. This is exploitable as a pattern even if you're not the insider — the pattern of pre-announcement volume spikes is statistically detectable.

**Structural reasons for persistent inefficiency:**
- Retail dominance: herd behavior, FOMO-driven entries, panic exits
- Zero short-selling: overpriced stocks cannot be corrected by shorts
- No derivatives: no forward-looking price discovery mechanism
- 4 hours/day trading: compressed time amplifies sentiment swings
- Thin float: many stocks have locked-in promoter shares, so tiny order books
- No real-time institutional data: retail can't distinguish smart money from noise
- High CGT: discourages rapid position adjustment, creates stale prices

---

## 2. Strategy Deep Dives

---

### Strategy 1: Pre-Book-Closure Dividend Run

**Mechanism:**  
When a company announces its book closure date for dividend eligibility, the stock price reliably runs up in the days preceding it as retail investors buy to qualify. After book closure, price typically drops (dividend stripping).

**NEPSE-specific mechanics:**  
Under T+2 settlement, to be eligible for dividend on book closure date X, you must buy by day X−2 (so shares settle in your Demat by day X). This means the buying pressure concentrates in days X−5 to X−2.

**Pattern observed:**  
Banking sector stocks (NABIL, EBL, SBI, NIC Asia etc.) show a consistent 3–12% run in the 5–7 trading days before book closure date for both bonus shares and cash dividends. The effect is strongest for banks with high dividend % relative to market price (high dividend yield).

**Backtest approach:**  
- Source: sharesansar.com / merolagani.com dividend calendar (historical book closure dates available)
- For each historical book closure event, calculate: stock return from T−10 to T−2 relative to NEPSE index return in same period
- Filter for statistically significant outperformance (>2σ above index)
- Expected finding: consistent ~4–8% alpha over 5-day window in banking sector

**Key variables to test:**
1. Dividend % vs. run-up magnitude (higher dividend → bigger run?)
2. Does it reverse post-closure? (Dividend stripping — sell the day after book closure opens trades again)
3. Does it work in all market regimes or only in bull markets?
4. Optimal entry day: T−7, T−5, or T−3?

**Execution constraints:**
- T+2 hard deadline: must buy by T−2 or miss dividend eligibility
- High volume days near book closure → slippage manageable for banking stocks
- CGT: hold through book closure date, receiving bonus shares is not a taxable event. The bonus shares increase your total kitta at lower average cost. Model this carefully.

**Expected friction-adjusted alpha:** 2–5% net per event after broker commission + 7.5% CGT on gain component

**Why it persists:** Retail doesn't know the exact book closure date until it's announced (often 1–2 weeks ahead). Automation reading the SEBON/NEPSE announcements gives 7–14 day advance notice. That's your edge window.

---

### Strategy 2: Bonus Share Price Adjustment Mispricing

**Mechanism:**  
When a company issues bonus shares, NEPSE applies a price adjustment the night before trading resumes. The formula:

```
Adjusted Price = Previous Close / (1 + Bonus%)
```

Example: Atmabirha Laghubitta, 14.25% bonus:
- Previous close: Rs.6,365.40
- Adjusted price: 6365.40 / 1.1425 = Rs.5,571.47 ✓ (matches NEPSE announcement)

The adjusted price is the new "base" from which the stock trades. The market re-discovers the fair value on the open.

**The inefficiency:**  
The market systematically misprices the opening on bonus adjustment day. Here's why:
1. Retail investors wake up, see a lower price, assume the stock "fell" — panic sell
2. Others buy thinking it's a discount, without understanding the shares outstanding increased proportionally
3. This creates opening volatility around the adjusted price — typically overshooting below in insurance/MFI stocks, and slightly above for popular banking stocks

**Backtest approach:**
- Collect all historical bonus adjustment events from sharesansar/investopaper
- For each event, compare: adjusted price vs. first-hour VWAP vs. day-1 close
- Calculate: (day-1 close − adjusted price) / adjusted price
- Hypothesis: systematically positive (market trades above adjusted price) OR negative (panic selling below) — determine direction by sector

**Execution:**  
- You know the adjusted price the night before (NEPSE announces it evening before trading resumes)
- If historical data shows consistent first-day overshoot above adjusted price: queue buy orders at or below adjusted price in pre-open session
- If consistent undershoot: buy at open, sell intraday... wait, no intraday. Buy at open, sell next day (T+2 constraint means you can't sell same-day purchase anyway)

**Critical constraint:** Since you can't sell same-day due to T+2, this becomes a 3-day minimum hold. Need price to hold or rise for 3 days minimum.

**Realistic edge:** Research needed on direction and magnitude. But given the formula is deterministic and retail misunderstands it, first-day mispricings of 2–5% above/below adjusted price are plausible.

---

### Strategy 3: Lock-In Expiry Supply Shock

**Mechanism:**  
Hydropower, hotel, manufacturing, and investment company promoters + project-affected locals are locked in for 3 years post-IPO. When this lock-in expires, a large supply of previously unavailable shares enters the market. This creates predictable downward pressure.

**NEPSE-specific data (2024–2028 pipeline):**
- 2024: 9 hydropower companies' lock-ins expire
- 2025: 2 more expire
- 2026: 16 hydropower companies expire (major year)
- 2027–28: 19+ more

All expiry dates are knowable from IPO prospectus filings and SEBON records.

**Pattern:**  
The textbook pattern: stock price peaks 4–8 weeks before expiry (existing shareholders front-run anticipating selling), then drops sharply in the 2–4 weeks around expiry as promoter shares hit the market.

**Backtest approach:**
- Collect IPO dates for all hydro companies → calculate 3-year expiry dates
- Track price behavior: [−90 days, −60 days, −30 days, −14 days, expiry, +14 days, +30 days]
- Measure: drawdown from pre-expiry peak to post-expiry trough
- Hypothesis: consistent 10–20% price decline around expiry date

**Current limitation:** No short selling. You can't directly short the stock pre-expiry. What you CAN do:
1. **Avoid holding** hydropower stocks where lock-in is 2–4 months away (exit early)
2. **Buy the dip** post-expiry when panic selling exhausts (mean reversion entry)
3. When margin trading activates + T+1 settles, this becomes a borrowing-to-hold-and-sell-fast play

**Post-expiry buy thesis:** After 3–6 weeks of selling pressure, price stabilizes at lower level. If the company has solid fundamentals (good PPA rates, operating hydro plant, dividend history), this becomes a value buy. Entry after expiry-driven selling = lower average cost.

---

### Strategy 4: Sector Rotation Signal

**Mechanism:**  
NEPSE has well-documented rotation cycles: Banking → Hydropower → Insurance → Microfinance (MFI) → back to Banking. The cycle is driven by:
1. NRB policy announcements (interest rate changes, CD ratio, NPL thresholds)
2. Dividend season (Q3 results typically in Ashwin–Kartik, Oct–Nov)
3. Remittance inflows during Dashain–Tihar (Oct–Nov, Nepali New Year in April)
4. IPO pipeline hype (new hydro IPOs create sector excitement)
5. Margin lending availability (when loose → hot sector rallies; when tight → correction)

**The rotation pattern (observed, approximate):**
```
Phase 1: Banks rally (dividend announcement season, NRB easing)
Phase 2: Retail chases → hydro IPO excitement, hydro sector index rises
Phase 3: Banks plateau, hydro dominates turnover
Phase 4: NRB tightens (margin lending rules, CD ratio) → hydro/MFI corrects
Phase 5: Rotation back to banks and insurers (defensive, dividend-rich)
```

**Quantifying the signal:**  
Build a relative strength index across NEPSE sub-indices (not the RSI indicator — this is ratio of sub-index return vs NEPSE index return over rolling N-day window):

```python
# Pseudocode
banking_rs = rolling_return(banking_index, 20) / rolling_return(nepse_index, 20)
hydro_rs = rolling_return(hydro_index, 20) / rolling_return(nepse_index, 20)
insurance_rs = rolling_return(insurance_index, 20) / rolling_return(nepse_index, 20)
mfi_rs = rolling_return(mfi_index, 20) / rolling_return(nepse_index, 20)

# Signal: buy sector with highest RS when it crosses above 1.0 (outperforming NEPSE)
# Exit when RS crosses below 1.0
```

**Backtest approach:**
- Source sub-index data from sharesansar historical data
- For each N in [10, 20, 30, 40, 60] days, compute RS crossovers
- Simulate: when banking_rs > 1 and rising, hold banking stocks (or sector-representative stocks)
- Compare: strategy return vs. buy-and-hold NEPSE index

**NRB policy as a leading signal:**  
NRB announcements act as catalysts. When NRB eases margin lending → hydro/MFI sector tends to rally within 2–5 trading days. When NRB tightens CD ratio or NPL thresholds → banking sector initially drops but recovers faster. Monitoring NRB website for new circulars gives 24–48 hours of lead time on retail.

---

### Strategy 5: Floorsheet Broker Flow Analysis

**The single most unexploited structural edge on NEPSE.**

**What the floorsheet contains:**  
Every single executed trade on NEPSE is published daily with: buyer broker code, seller broker code, quantity, price, symbol. This is public data. No equivalent transparency exists on most exchanges (NSE India doesn't publish individual broker codes per trade).

**The signal:**  
Certain broker codes represent institutional clients (mutual funds, insurance companies, etc.) or informed operators. When these broker codes show consistent net accumulation (buying > selling) of a stock over 5–10 consecutive days, a price move typically follows within 15–30 days.

**Building the model:**
```
For each trading day D, for each stock S:
  net_flow[broker_i] = Σ(buy_qty × price) - Σ(sell_qty × price) for broker_i in stock S
  
  accumulation_score[S] = weighted sum of net_flow for "institutional-like" broker codes

If accumulation_score[S] crosses +2σ threshold over 10-day window:
  → BUY SIGNAL for stock S
```

**Identifying "smart money" broker codes:**  
This requires analysis of historical data. Look for broker codes whose net flow in a stock precedes large price moves by 5–30 days. These are the informed brokers. Build a ranking of broker codes by their historical predictive power.

**Backtest approach:**
- Collect daily floorsheets for 2+ years
- For each stock, compute 10-day rolling broker concentration (Herfindahl-Hirschman Index of buying brokers)
- When concentration spikes (few brokers buying large) + volume above 30-day average → test forward returns
- Hypothesis: 15–30 day forward return is significantly positive following concentration spikes

**Why this edge persists:**  
Requires custom data ingestion + SQL analysis of large floorsheet datasets. 99% of retail investors never look at broker codes. Even if a few do, they don't systematize it.

---

### Strategy 6: NRB Circular Reaction Trade

**Mechanism:**  
Nepal Rastra Bank is the single most powerful market mover on NEPSE. A single circular about margin lending, interest rates, CD ratio adjustments, NPL provisioning requirements, or bank merger mandates can move the banking index 3–8% within hours.

**Historical examples of NRB-driven moves:**
- CD ratio tightening → bank stocks fall 3–5% over 2–3 days
- Interest rate cut → bank NIM concern, stock dip; hydro/real estate stocks rally
- Margin lending restriction → hydro/MFI sector correction 10–20%
- Merger directive → target bank stocks pump 5–15% immediately

**The edge:**  
NRB posts circulars on nrb.org.np. These go live at various times during the day or evening. Retail investors find out about them through news portals (Sharesansar, Onlinekhabar, Kantipur) 2–6 hours later, and most retail price reaction happens the next trading day.

If you're monitoring NRB's website and can parse the circular within minutes of publication, you have a 12–18 hour lead time on retail reaction.

**Implementation:**
```
Scraper: Poll nrb.org.np/contents/notices every 5 minutes
Parser: Extract circular text → classify as: 
  POSITIVE_BANKING | NEGATIVE_BANKING | POSITIVE_HYDRO | NEGATIVE_MACRO | NEUTRAL
Action: Queue corresponding trades for next-morning pre-open (6 PM onward)
```

**LLM application:** This is where Claude/GPT becomes genuinely useful. NRB circulars are written in dense regulatory Nepali/English. An LLM with a well-crafted system prompt can classify sentiment and affected sectors in seconds.

**Backtest approach:**
- Collect NRB circular publication timestamps (approximate from NRB website archive)
- Cross-reference with NEPSE index + banking sub-index the following 2–3 trading days
- Quantify: what % of NRB circulars with "margin lending" keyword correlated with >2% banking index move?
- Hypothesis: 60–75% directional accuracy, average move 3–6%

---

### Strategy 7: Pre-Open Order Imbalance Signal

**Mechanism:**  
NEPSE's pre-open session (10:45–11:00 AM) collects all advance orders. The equilibrium price is calculated before 11:00 AM. The order imbalance (total buy volume at equilibrium price vs. total sell volume) is a strong signal of the day's direction.

**How to observe it:**  
The TMS system shows live order depth during pre-open. If at 10:55 AM the buy queue for NABIL at Rs.450 is 50,000 shares but the sell queue is only 8,000 shares, the opening price will be at or above Rs.450, and the day will likely be positive for NABIL.

**Signal construction:**
```
Imbalance Ratio = (Buy Volume at/above equilibrium) / (Total Volume at equilibrium)
> 0.65 → Strong bullish open
0.50–0.65 → Neutral
< 0.35 → Bearish open
```

**Backtest:**  
Requires TMS screen scraping or API access to pre-open order book data (10:45–11:00 AM window). If you have this data for even 6 months, regress next-day returns on opening imbalance ratio. Expected Sharpe on this signal alone in frontier markets: 0.4–0.7 (useful but not sufficient alone).

**Combination signal:**  
Pre-open imbalance + sector rotation RS signal + NRB no bad news = high-confidence entry.

---

### Strategy 8: Right Share Subscription Discount

**Mechanism:**  
Companies issue right shares at par value (Rs.100 per share typically, occasionally higher). If the current market price is Rs.400, the right has ~Rs.300 of intrinsic value. Shareholders who receive right entitlements but don't want to exercise them can sell the rights in the market.

Due to:
1. Retail investors' lack of capital to exercise all rights
2. Poor understanding of right share value
3. Liquidity needs

...rights often trade at a discount to their intrinsic value during the subscription period.

**Formula:**
```
Theoretical Right Value = (Market Price − Issue Price) / (1 + Rights Ratio)
e.g., Market = 400, Issue = 100, Rights ratio = 1:1 (1 right share per 1 existing share)
Theoretical = (400 - 100) / 2 = Rs.150
```

If rights are trading in the market at Rs.120, that's a 20% discount to intrinsic value.

**Strategy:** Buy rights at discount, exercise them (pay Rs.100 per right), receive shares at below-market cost basis.

**Backtest approach:**
- Source: sharesansar right share announcement calendar
- For each right share opening, track: market price of right vs. theoretical value during subscription period
- Calculate discount to fair value
- Model post-rights-listing adjusted share price

**Key risk:** If company stock drops below Rs.200 before you exercise (in our example above), the right becomes worthless. Execution requires capital liquidity to exercise rights, which ties up funds.

---

### Strategy 9: Closed-End Mutual Fund NAV Discount Arbitrage

**The setup:**  
NEPSE has 41 closed-end mutual funds. These trade as stocks. Their Net Asset Value (NAV) is published weekly. Historically, closed-end funds trade at 15–35% discount to NAV due to:
1. Retail ignorance of NAV vs. price
2. Illiquidity premium demanded
3. Fear of poor fund management

**The arb:**  
Closed-end funds have a maturity date. Upon maturity, the fund dissolves and NAV is distributed to unitholders. As maturity approaches (typically 5–7 years from inception, now many are in 2–4 year horizon to maturity), the discount to NAV compresses dramatically.

Buy a fund trading at 20% discount to NAV when maturity is 2 years away. If the discount compresses to 5% at maturity, that's ~19% gain on top of whatever the underlying portfolio does.

**Backtest:**  
NEPSE mutual fund NAV data available from SEBON/sharesansar weekly. Track: NAV vs. market price over time for funds approaching maturity. Verify that discount compresses predictably in final 18–24 months before maturity.

**Risk:** Fund managers may underperform, eroding NAV. Or SEBON may extend the fund's life (has happened with some Nepali funds). Check maturity extension history.

---

### Strategy 10: Seasonal Patterns (Calendar Effects)

**Documented NEPSE seasonal patterns:**

**1. Dashain–Tihar effect (Oct–Nov):**  
Nepal receives 40–50% of annual remittances in Q3 (Aug–Oct) as NRNs send money home for festivals. Bank deposits rise → lending capacity up → market liquidity improves. NEPSE index historically runs up 8–20% in Sep–Oct before Dashain. You can verify this against historical index data.

**2. Fiscal year-end (Ashadh, mid-July):**  
Banks close their books for fiscal year (end of Ashadh/mid-July). The preceding 4–6 weeks see window-dressing behavior: institutional managers buy winners to show good portfolio allocation. Turnover spikes, index often rises 5–12% in May–June.

**3. Baisakh (April) new year effect:**  
Nepal's new year (Baisakh 1, approx April 13–14) often brings a short rally as fresh retail money enters. Less consistent than Dashain effect, but worth testing.

**4. Monday/first-day-of-week effect:**  
With the working week running Mon–Fri, Sunday (previously first trading day) showed day-of-week effects in historical data. Now on Monday open (first of new week), check if there's still a systematic opening gap pattern.

**Backtest:**  
Take 10 years of NEPSE daily index data. Compute average daily returns by month and by day-of-week. Use a t-test to identify statistically significant calendar effects (α=0.05). Expect Dashain-window to be the strongest signal.

---

## 3. Transaction Cost Modeling (Critical Before Any Backtest)

The minimum gross return required to be profitable after all costs:

### For short-term trades (< 365 days):

```
Gross required = (broker_buy + SEBON_buy) + (broker_sell + SEBON_sell) + CGT_rate × gross_profit

For a Rs.1 lakh trade (0.37% commission tier):
  Buy friction: 0.37% + 0.015% = 0.385%  → Rs.385
  Sell friction: same → Rs.385
  Total before CGT: 0.77% → Rs.770

  If sell price = buy price × (1 + R):
  CGT = 7.5% × R × 100,000
  Net profit = R × 100,000 - 770 - 7,500 × R = 92,500R - 770

  Break-even R: 92,500R = 770 → R = 0.83%

  So minimum gross return to break even = ~0.85%
  For 3% net target: need gross return = (3,000 + 770) / 92,500 = ~4.1%
```

**Practical rule of thumb:** Any short-term NEPSE strategy must generate >4% gross per trade to deliver ~3% net. This kills most high-frequency ideas and makes low-amplitude momentum plays unviable.

### For long-term trades (> 365 days):

```
CGT drops to 5%. Break-even gross return ≈ 0.82% (similar, since CGT applies to profit not principal)
For 10% net return target with 1-year hold:
  Approximate gross needed: ~11.5% depending on position size
```

---

## 4. What to Actually Build (Implementation Roadmap)

Given your NestJS/PostgreSQL/Redis/BullMQ stack, here's the technical breakdown:

### Module 1: Data Ingestion (you already have parts of this)

```
Data sources:
- NEPSE official API (nepalstock.com) → live prices, indices
- Floorsheet: scrape or pull from nepalstock.com (daily CSVs)
- Corporate events: sharesansar.com announcements (book closure, dividend, right share, AGM, bonus)
- NRB circulars: nrb.org.np/contents/notices (polling every 5 min)
- SEBON notices: sebon.gov.np

Storage schema:
- prices(date, symbol, open, high, low, close, volume, adjusted_close)
- floorsheet(date, symbol, buyer_broker, seller_broker, qty, price, amount)
- corporate_events(symbol, event_type, record_date, announced_date, value, metadata)
- nrb_circulars(published_at, url, raw_text, classified_sentiment, affected_sectors)
```

### Module 2: Strategy Signal Engine

Each strategy is a BullMQ job that runs on a schedule:

```
BookClosureSignal: 
  - Daily at 9 PM → check corporate_events for upcoming book closures in 5–10 days
  - Compute: expected run magnitude based on dividend %
  - Output: BUY signal for qualifying stocks with entry window

FloorsheetBrokerFlow:
  - Daily at 7 PM (after floorsheet published) → ingest + compute 10-day rolling broker_net_flow per stock
  - Flag: stocks with unusual accumulation by historically predictive broker codes
  - Output: ACCUMULATION SIGNAL with confidence score

NRBCircularWatch:
  - Cron every 5 min → fetch NRB notices page, diff against last known state
  - If new circular detected: extract text, call LLM for classification
  - Output: immediate SECTOR SIGNAL (POSITIVE_BANKING, NEGATIVE_HYDRO, etc.)

SectorRotation:
  - Daily → compute 20-day relative strength for each sector sub-index
  - Output: current rotation phase (1–5) + recommended sector

BonusAdjustment:
  - Nightly → check next-day bonus adjustment announcements
  - Compute adjusted price using formula
  - Compare to last close and theoretical fair value
  - Output: MISPRICING SIGNAL with expected direction
```

### Module 3: Backtesting Engine

Build a custom backtester that respects NEPSE constraints:

```python
class NEPSEBacktester:
    """
    Critical constraints to model:
    - T+2 settlement: shares only available to sell 2 business days after buy
    - No short selling: only long positions
    - ±10% daily price band: cap simulated fills at LTP ± 10%
    - Transaction costs: tiered broker commission + SEBON + DP + CGT
    - Lot size: minimum 10 shares (unless Friday odd-lot)
    - Holiday calendar: Nepal's official public holidays
    """
    
    def can_sell(self, buy_date, current_date, calendar):
        # Account for weekends + holidays in T+2 calculation
        settlement_date = add_business_days(buy_date, 2, calendar)
        return current_date >= settlement_date
    
    def fill_price(self, signal_price, direction, prev_close):
        # Can't trade outside ±10% band
        upper_limit = prev_close * 1.10
        lower_limit = prev_close * 0.90
        if direction == 'BUY':
            return min(signal_price, upper_limit)
        else:
            return max(signal_price, lower_limit)
    
    def transaction_cost(self, amount, direction, holding_days, profit):
        broker_rate = self.get_broker_rate(amount)  # tiered
        sebon_fee = amount * 0.00015
        dp = 25
        commission = amount * broker_rate + sebon_fee + dp
        
        if direction == 'SELL' and profit > 0:
            cgt_rate = 0.05 if holding_days >= 365 else 0.075
            cgt = profit * cgt_rate
        else:
            cgt = 0
        
        return commission + cgt
    
    def get_broker_rate(self, amount):
        # Tiered commission (updated May 2024 rates)
        if amount <= 50_000: return 0.0040
        elif amount <= 500_000: return 0.0037
        elif amount <= 2_000_000: return 0.0034
        elif amount <= 10_000_000: return 0.0030
        elif amount <= 50_000_000: return 0.0027
        else: return 0.0024
```

### Module 4: LLM-Powered Signal Classifier

For NRB circulars and news sentiment:

```javascript
// NestJS service
async classifyNRBCircular(circularText: string) {
  const response = await fetch('https://api.anthropic.com/v1/messages', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model: 'claude-sonnet-4-6',
      max_tokens: 500,
      system: `You are a NEPSE market analyst specializing in NRB (Nepal Rastra Bank) regulatory analysis.
               Analyze the given NRB circular and output ONLY valid JSON with these fields:
               {
                 "affected_sectors": ["BANKING"|"HYDRO"|"INSURANCE"|"MFI"|"GENERAL"|"NONE"],
                 "sentiment": "POSITIVE"|"NEGATIVE"|"NEUTRAL",
                 "magnitude": "HIGH"|"MEDIUM"|"LOW",
                 "rationale": "max 50 words",
                 "key_metric": "the specific number or rule change if any"
               }`,
      messages: [{ role: 'user', content: circularText }]
    })
  });
  // parse and return
}
```

---

## 5. What Does NOT Work on NEPSE (Explicitly)

**IPO day-1 buying:** You correctly identified this. Volume on day 1 of an IPO is absurdly thin — as low as 500 kittas across the entire session. By the time you get your order filled, the stock is at +40–50% already. The liquidity simply doesn't exist to deploy meaningful capital. **IPO buying on listing day is not a viable systematic strategy.** The only IPO edge is allotment + sell on or after day 1, not buying on day 1.

**High-frequency trading:** 4 hours/day, T+2, no intraday, no co-location facilities, no HFT infrastructure at NEPSE. Entirely irrelevant.

**Statistical pairs trading:** Theoretically two correlated NEPSE stocks should mean-revert. Problem: correlation is largely macro-driven (all stocks go up/down with NEPSE index). True pair divergences that are company-specific are rare, and with no shorting, you can only take the long leg. Half a pairs trade is just a long trade with extra steps.

**Momentum ignoring circuit limits:** Strategies that assume you can buy a stock at +5% intraday don't work when the +10% circuit freezes trading. Your fill may never execute if the stock hits circuit.

**Options strategies:** Options don't exist. No covered calls, no protective puts, no straddles. Irrelevant.

**Arbitrage vs. indices or ETFs:** No ETFs tracking NEPSE exist. No liquid index futures. No replication arbitrage.

---

## 6. Current Market Context (April 2026)

Relevant for understanding backtest regime:

- **NEPSE index:** ~2,837–2,950 range (recovering from correction, approaching 2021 ATH of 3,198)
- **Market cap:** ~NPR 4.4–4.65 lakh crore (~$34B USD)
- **Current sentiment:** Confidence crisis from broker scam investigations (Bhrikuti Securities), but macroeconomic tailwinds (remittance surge +35.6%, FX reserves at 21.7 months of import cover, low inflation 1.63%)
- **Margin trading:** Approved by SEBON but not live due to NEPSE board gridlock
- **Intraday trading:** In SEBON's 4-year plan (2025/26–2028/29), regulatory framework "to be introduced" — not live, not imminent
- **New circuit breaker rules (April 8, 2026):** NEPSE revised CB rules. First CB at 5% (was 4%) in first hour, halts for 15 min. Widened stock-specific bands. Also enabled 6 PM–6 AM advance order window.
- **Premium IPO freeze:** SEBON hasn't approved premium-priced IPOs for ~2 years. All new IPOs at par. This changes IPO profit dynamics.
- **NPL stress:** Commercial bank NPL at 5.26% — elevated. Banking sector faces headwinds. Dividend yields remain attractive but NPL risk real.

---

## 7. Backtesting Priority Order

Given your infrastructure, tackle in this sequence:

1. **Pre-book-closure dividend run** — easiest to backtest, cleanest event, most data available, high confidence of real edge. Do this first.

2. **Floorsheet broker flow** — requires floorsheet data ingestion but you have pipelines. This is the most unique NEPSE edge. Build the broker_net_flow table and run correlation analysis with 30-day forward returns.

3. **Sector rotation RS signal** — straightforward quant work on sub-index data. Clean, testable, well-documented internationally in emerging markets.

4. **Bonus adjustment mispricing** — depends on direction (up or down from adjusted price). Run descriptive stats first to understand the pattern before backtesting a trade.

5. **Lock-in expiry supply shock** — limited data points (few companies expire per year) so statistical significance requires careful analysis. Lower priority.

6. **Seasonal patterns** — good for academic validation and market timing overlay, not a standalone strategy. Use as a filter on other strategies.

7. **NRB circular reaction** — hard to backtest historically (need to reconstruct circular publication timestamps). Prioritize implementation over historical backtest for this one. Forward-test it live once the NRB scraper is built.

8. **Closed-end fund NAV discount** — lower turnover, longer horizon. Valid but ties up capital for 12–24 months. Backtest when you have capacity.

---

## 8. Data Sources Summary

| Data Type | Source | Format | Availability |
|---|---|---|---|
| Daily OHLCV | nepalstock.com | Web/API | Full history |
| Floorsheet | nepalstock.com | Daily CSV/Web | 2–3 years scrape |
| Corporate events | sharesansar.com | Web scrape | Full history |
| Dividend calendar | merolagani.com / sharesansar | Web | Ongoing |
| Book closure dates | sharesansar.com | Web | Historical |
| IPO results | meroshare.cdsc.com.np | Web | Historical |
| NRB circulars | nrb.org.np/contents/notices | Web | Full archive |
| SEBON notices | sebon.gov.np | Web | Full archive |
| Sub-index prices | nepalstock.com / nepsealpha.com | Web | Multi-year |
| Mutual fund NAV | sebon.gov.np / merolagani | Weekly PDF | Historical |
| Company financials | merolagani.com / sharesansar | Web/PDF | Quarterly |

---

## 9. Key Formulas

**Bonus share adjusted price:**
```
Adjusted Price = Last Close / (1 + Bonus_Rate)
e.g., 14.25% bonus: Adjusted = Close / 1.1425
```

**Cash dividend adjusted price:**
```
Adjusted Price = Last Close − Cash Dividend Per Share
```

**Combined bonus + cash dividend adjustment:**
```
Adjusted Price = (Last Close − Cash_DPS) / (1 + Bonus_Rate)
```

**Right share theoretical value:**
```
Right Value = (Market Price − Issue Price) / (1 + 1/Rights_Ratio)
```

**Break-even gross return (short-term, general formula):**
```
Gross_BE = (2 × broker_rate + 2 × SEBON_rate + 50/Amount) / (1 − CGT_rate)
At Amount = 100,000, short-term: ≈ 0.85%
```

**Relative Sector Strength (rolling N days):**
```
RS_sector = (Sector_Index_today / Sector_Index_{today-N}) / (NEPSE_today / NEPSE_{today-N})
RS > 1: sector outperforming
RS < 1: sector underperforming
```

---

*Settlement: T+2 (confirmed current as of April 2026). Intraday: not available. Margin trading: approved but not operationally live. All strategy designs assume long-only, minimum 3-day hold (T+2 hard constraint).*
