# Rolling Signal Performance and Operations

## Purpose
This feature extends the platform from same-day signal generation into a rolling research view for the last 7 days and last 30 days.

The signal-performance rows answer a simple question:

- when did the signal fire
- what was the first reference price we could reasonably use after the entry window opened
- what is the latest stored close for that symbol
- how much the signal is up or down right now in price and percent terms

## What It Measures
- Mark-to-market signal performance from the first available close on or after `entry_window_start`
- Latest stored close from normalized `daily_bars`
- Rolling windows anchored to `--as-of`
- Summary metrics for each window:
  - total signals
  - priced signals
  - unavailable signals
  - average return
  - win rate
  - best symbol
  - worst symbol

## What It Does Not Measure
- Realized P&L from actual orders
- Intraday fills or slippage
- Rupee profit based on assumed sizing
- Exit timing quality
- Paper-position lifecycle tracking

This is a research lens, not a trade ledger.

## Commands
Collect live source data:

```bash
python -m quant.cli collect-all --root .
```

Normalize pending raw snapshots:

```bash
python -m quant.cli normalize --root .
```

Run rolling signal-performance analysis:

```bash
python -m quant.cli performance --as-of 2026-04-15 --root .
python -m quant.cli performance --as-of 2026-04-15 --window 7 --strategy pre-book-closure --root .
python -m quant.cli performance --as-of 2026-04-15 --output reports/performance-2026-04-15.md --root .
```

Generate a daily report with signal-performance sections:

```bash
python -m quant.cli report --as-of 2026-04-15 --output reports/daily-report-2026-04-15.md --root .
```

Run the end-to-end daily flow:

```bash
python -m quant.cli run-daily --as-of 2026-04-15 --capital 100000 --root .
```

## Interpretation Notes
- The 7-day view is for recency and fast feedback. It helps answer whether the most recent signals are still moving in the expected direction.
- The 30-day view is for a broader read on strategy stability. It is less noisy and better for comparing recent strategy batches.
- `Unavailable signals` means the platform could not price the signal because either:
  - no reference bar existed on or after `entry_window_start`
  - no latest normalized close was available for the symbol
- The `current price` is intentionally the latest normalized close already stored in the database. This keeps the report reproducible across reruns.

## Operating Guidance
- Run `collect-all` and `normalize` before treating the performance report as current.
- Use `performance` when you want the rolling view without generating the full daily markdown report.
- Use `report` or `run-daily` when you want the standard operating artifact for the day.
- Treat strong 7-day performance with weak 30-day performance as a caution signal. The move may be recent and not yet durable.
- Treat weak 7-day performance with solid 30-day performance as a review case. The thesis may still be intact, but timing may need work.
