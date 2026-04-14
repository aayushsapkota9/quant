# quant

Developer guide for the NEPSE research-first trading platform.

## Purpose

This repo is building a local-first quant research environment for NEPSE:

- collect and normalize market/event/news data
- store high-volume research data in a parquet-backed research plane
- backfill historical datasets
- replay strategies over past data without intentional lookahead
- optimize parameter grids and sector timing profiles
- compute factor overlays such as sector strength, broker flow, auction discounts, and AI market impact
- provenance-check signals before they move beyond research mode
- generate daily, backtest, and research reports
- expose a small internal web UI for operations and inspection

`ABOUT.md` is the general-user document. This README is for setup, architecture, and development workflows.

## Setup

1. Create and activate a Python 3.12 virtual environment.
2. Install the package in editable mode:

```bash
pip install -e .
```

3. Optional AI provider keys:

```bash
export GEMINI_API_KEY=...
export OPENAI_API_KEY=...
export ANTHROPIC_API_KEY=...
```

4. Run the test suite:

```bash
pytest -q
```

## Project Layout

- `src/quant/cli.py`
  Main Typer CLI entrypoint.
- `src/quant/storage/`
  SQLite-backed persistence and raw snapshot storage.
- `src/quant/research/`
  Research-plane storage and sector profile logic.
- `src/quant/ingestion/`
  CSV, HTML, XML, and JSON parsers plus normalization logic.
- `src/quant/collectors/`
  Source collectors for live/public providers.
- `src/quant/historical/`
  Historical backfill, floorsheet automation, replay, and optimization services.
- `src/quant/strategies/`
  Strategy definitions and signal generation.
- `src/quant/factors/`
  Broker-flow, auction, AI market-impact, sentiment, and fusion factor logic.
- `src/quant/provenance/`
  Research-first release gating.
- `src/quant/server/`
  Internal FastAPI operational UI.
- `src/quant/reporting.py`
  Daily, backtest, and research report rendering.
- `tests/`
  Regression and workflow tests.

## Data Flow

```text
collect/backfill raw snapshots
-> normalize into canonical datasets and research-plane parquet
-> generate signals or research factors
-> optimize / replay / provenance-check
-> historical replay and/or daily run
-> reports and persisted analytics
```

## Important Commands

### Historical workflow

```bash
quant sources
quant backfill --from 2025-01-01 --to 2025-12-31
quant normalize
quant optimize --strategy pre-book-closure --from 2025-01-01 --to 2025-12-31 --capital 100000
quant build-sector-profiles --as-of 2026-04-14
quant factor-ai --as-of 2026-04-14
quant replay --from 2025-01-01 --to 2025-12-31 --capital 100000 --strategy pre-book-closure
quant prove --as-of 2026-04-14
quant report-backtest --run-id latest
quant report-research --as-of 2026-04-14
```

### Live/daily workflow

```bash
quant collect-all
quant normalize
quant run-daily --as-of 2026-04-14 --capital 100000
quant serve
```

### Factor workflows

```bash
quant factor-broker-flow --as-of 2026-04-14
quant factor-auctions --as-of 2026-04-14
quant factor-sentiment --as-of 2026-04-14
quant factor-ai --as-of 2026-04-14
```

## Architecture Notes

- Control plane:
  SQLite in `data/quant.db` stores runs, signals, lineage, provenance, and rollups.
- Research plane:
  DuckDB/Parquet in `data/research/` stores heavy historical datasets such as floorsheets.
- Floorsheet priority:
  Nepalstock first, ShareHub fallback, Nepali Paisa additional fallback, NepseAlpha optional.
- AI provider order:
  Gemini first when configured, then OpenAI, then Anthropic, then local heuristic fallback.
- Provenance gate:
  Signals should remain `research_only` or `paper_only` until the stored lineage and replay evidence pass policy.

## Notes On Historical Backfill

- Public historical backfill is strongest through Nepali Paisa today.
- Nepalstock, ShareHub, Sharesansar, regulator pages, and company sites are used as redundancy and confirmation sources.
- Floorsheet and broker-flow history now have an automated research-plane path, with provider fallbacks and batch/watermark tracking.
- NepseAlpha is treated as an optional adapter target when access exists.

## Testing Focus

The suite covers:

- normalization and idempotency
- parser behavior
- portfolio/backtest constraints
- signal performance
- sector rotation
- live pipeline resilience
- historical replay and factor modules
- research-plane floorsheet automation
- optimization and sector profile persistence
- AI annotations, provenance gating, and server routes

Run targeted slices while iterating, then finish with the full suite.
