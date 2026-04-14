# NEPSE Quant Research Platform

This system is a research-first NEPSE trading platform for collecting market data, studying past setups, replaying strategies over historical data, optimizing parameters, scoring catalysts with AI, and proving whether a signal is strong enough for paper or live consideration.

## What It Does Now

- Collects and normalizes NEPSE-related data from multiple public sources.
- Stores daily prices, sector history, corporate events, official notices, news mirrors, auctions, and automated floorsheet history.
- Replays strategies over historical data day by day without intentional lookahead.
- Tracks trades, equity curves, profit/loss, drawdown, and benchmark-relative performance.
- Runs grid-search optimization to find parameter bands and profit sweet spots.
- Builds sector sensitivity profiles so strategies can behave differently in sectors like Hydropower and Banking.
- Builds research factors for sector strength, broker accumulation, auction discounts, market-impact AI scoring, and catalyst matching.
- Runs provenance checks before marking a signal as research-only, paper-only, or eligible.
- Produces daily reports, backtest reports, research reports, and exposes an internal web UI for operations.

## What It Can Do

- Historical replay:
  Run a strategy from past dates and see the number of buys and sells, final equity, win rate, drawdown, and trade journal.
- Historical backfill:
  Pull public history from providers such as Nepalstock, ShareHub, Nepali Paisa, Sharesansar, and public regulator/company sources into the research database.
- Research overlays:
  Rank sectors, check broker-flow pressure from floorsheet data, measure auction discounts, and score notices/news with an auditable market-impact model.
- Optimization:
  Sweep strategy parameters over many combinations and store the strongest settings with in-sample and out-of-sample metrics.
- Provenance gate:
  Keep signals in research or paper mode until data lineage, factor lineage, AI lineage, and replay evidence all pass policy checks.
- Internal UI:
  Inspect provider batches, backfills, factor weights, and provenance state in a small browser dashboard.
- Daily validation:
  Continue running the daily pipeline after historical research is already in place.

## What Historical Replay Means

Historical replay means the platform walks through market dates one day at a time and only uses data that should have been visible by that day. It generates signals, simulates entries and exits with NEPSE trading rules, and records how the portfolio would have evolved.

This is the main workflow for proving whether a strategy is worth trusting. The live daily run is still useful, but it comes after historical validation.

## Data Used By The Platform

- `daily_bars`: symbol-level price and volume history
- `sector_bars`: sector index history
- `symbols`: company and sector mapping
- `corporate_events`: dividend, rights, AGM, and other event history
- `notice_items`: official notices and announcements
- `news_items`: market-news mirror items
- `floorsheet_trades`: historical trade-by-trade broker data from automated providers and backfills
- `broker_flow_daily`: derived broker accumulation/distribution snapshots
- `auction_items`: auction opportunities such as unclaimed rights
- `signals`, `backtest_runs`, `backtest_trades`, `equity_curve_points`: strategy and replay outputs
- `optimization_runs`, `optimization_trials`: historical grid-search results
- `sector_profiles`: sector timing and behavior profiles
- `ai_annotations`, `catalyst_patterns`, `catalyst_matches`: AI market-impact and catalyst memory
- `provenance_checks`, `signal_release_status`: release gating and signal eligibility state

## Common Commands

- `quant about`
  Show this guide in the terminal.
- `quant sources`
  List the historical data providers, access modes, and supported datasets.
- `quant backfill --from 2025-01-01 --to 2025-12-31`
  Collect available historical data for the selected date range.
- `quant backfill --from 2025-01-01 --to 2025-12-31 --dataset floorsheet_trades`
  Backfill automated floorsheet history and derived broker flow.
- `quant normalize`
  Process pending raw snapshots into canonical datasets.
- `quant replay --from 2025-01-01 --to 2025-12-31 --capital 100000 --strategy pre-book-closure`
  Run a historical replay for one strategy.
- `quant optimize --strategy pre-book-closure --from 2025-01-01 --to 2025-12-31 --capital 100000`
  Run grid-search optimization and store the best parameter set.
- `quant build-sector-profiles --as-of 2026-04-14`
  Build sector timing filters used by sector-aware strategies.
- `quant report-backtest --run-id latest`
  Render the latest historical replay report.
- `quant report-research --as-of 2026-04-14`
  Render the current research-factor report.
- `quant factor-broker-flow --as-of 2026-04-14`
  Build broker-flow research factors from floorsheet history.
- `quant factor-auctions --as-of 2026-04-14`
  Build auction discount factors.
- `quant factor-sentiment --as-of 2026-04-14`
  Run the legacy text-based sentiment factor.
- `quant factor-ai --as-of 2026-04-14`
  Run the market-impact AI factor over stored notices and news.
- `quant prove --as-of 2026-04-14`
  Run provenance checks on current signals.
- `quant run-daily --as-of 2026-04-14 --capital 100000`
  Run the live validation pipeline using the latest available data.
- `quant serve`
  Start the internal research dashboard in a browser-friendly server.

## Typical Historical Workflow

1. `quant backfill --from 2025-01-01 --to 2025-12-31`
2. `quant optimize --strategy pre-book-closure --from 2025-01-01 --to 2025-12-31 --capital 100000`
3. `quant build-sector-profiles --as-of 2026-04-14`
4. `quant factor-ai --as-of 2026-04-14`
5. `quant replay --from 2025-01-01 --to 2025-12-31 --capital 100000 --strategy pre-book-closure`
6. `quant prove --as-of 2026-04-14`
7. `quant report-backtest --run-id latest`
8. `quant report-research --as-of 2026-04-14`

## Main Task Ahead

The platform is now moving toward a more professional quant workflow:
collect and backfill history, store heavy datasets in the research plane, optimize and replay strategies, rank opportunities with multiple factors, provenance-check them, then validate them forward with daily runs and the internal UI.
