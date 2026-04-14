# NEPSE Research Platform Roadmap

## Current State
The platform can now collect live public data, normalize it, generate signals, create paper execution intents, backtest at a portfolio level, report rolling 7-day and 30-day signal performance from the latest stored close, and automatically ingest sector bars plus company profile metadata needed for sector rotation.

Redundancy is now part of the operating model:
- Sharesansar remains the preferred source for daily prices, sector pages, company profiles, and book-closure detail pages.
- Nepali Paisa is now enabled as the first automated fallback for daily prices, sector history, companies, announcements, dividend/rights feeds, and AGM/book-closure data.
- NRB and SEBON remain the official notice sources.
- ShareHub is enabled as a filtered market-news mirror.
- Company websites can now be scanned as a best-effort mirror when a symbol profile includes a website URL.

## Forward Sequence
1. Rolling signal performance from latest stored close
2. Persistent paper-position journaling with daily mark updates
3. Realized exit tracking and strategy outcome review
4. APScheduler-based unattended daily runs
5. Richer portfolio backtesting and walk-forward validation
6. Dashboard/API layer only after the CLI workflow is stable

## Why This Order
- Signal-performance rows are a research lens. They help us understand whether recent signals are moving in the right direction.
- Paper-position journaling is the next step for true lifecycle tracking. It gives us open-position history, daily marks, and a bridge toward realized performance.
- Scheduling comes after journaling, not before. It is more valuable to automate a trustworthy operating flow than to automate a shallow one.

## Phase Detail
### 1. Rolling Signal Performance
- Keep the current derived view from stored `signals` and `daily_bars`
- Improve interpretation and strategy comparison
- Use the view to spot weak setups before expanding strategy breadth

### 2. Paper-Position Journaling
- Persist intended entries as tracked paper positions
- Update marks daily from normalized closes
- Record thesis, invalidation, and status transitions

### 3. Realized Exit Tracking
- Add exit decisions and realized outcomes
- Compare entry thesis with actual outcome
- Start building a strategy review loop that separates timing errors from thesis errors

### 4. Scheduled Daily Runs
- Move `run-daily` into APScheduler jobs
- Add retries, run logs, and failure notifications
- Keep manual override and replay paths

### 5. Richer Research Engine
- Expand the portfolio backtester
- Add walk-forward validation and richer gating rules
- Improve strategy-level diagnostics before promotion

### 6. Dashboard or API Layer
- Add only after the CLI workflow is operationally stable
- Mirror the CLI outputs rather than inventing a second control plane
- Keep the core system local-first and research-first

## Future Source Rule
- News and notice intelligence should use multiple public sources, not a single feed.
- Where practical, company investor-relations or official company notice pages should be included alongside market portals and regulator sites.
- Source diversity matters most for later phases such as lock-in tracking, auction surveillance, and AI-driven notice sentiment.
- NepseAlpha and Smart Wealth Pro are not default live sources yet because they are blocked by Cloudflare or login-gated in this environment. If credentials or browser automation are added later, they should slot in as optional mirrors rather than replacing the current primary/fallback policy.
