# Historical Replay And Backfill Implementation

## What Changed

- Added a historical backfill service for range-based data collection.
- Added a point-in-time replay engine with persistent run, trade, and equity-curve storage.
- Added factor modules for broker flow, auction discounts, sentiment scoring, and fused ranking.
- Added user-facing CLI and documentation for historical workflows.

## What This Enables

- One-year historical studies without waiting for future daily runs.
- Trade-by-trade analysis of strategy behavior.
- Research overlays that can later be fed into ranking and position sizing.

## Immediate Follow-Up

- Increase historical provider depth for floorsheet and broker-history coverage.
- Add richer auction coverage and company-site history.
- Expand AI notice/news scoring from lexicon baseline to auditable model-assisted classification.
