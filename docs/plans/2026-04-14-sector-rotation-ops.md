# Sector Rotation Operations

## Purpose
Sector rotation helps answer two questions from current market structure:

- which sectors are beginning to lead on recent momentum
- which stocks inside those sectors are strongest right now

This feature uses sector index bars for sector leadership and stock daily bars for symbol ranking inside those sectors.

## Required Inputs
- `sector_bars`
- `daily_bars`
- `symbols`

The `symbols` dataset is the preferred source for stock-to-sector mapping. If it is missing, the system will fall back to a `sector` value inside daily-bar metadata when available.

## Commands
Run sector rotation on demand:

```bash
python -m quant.cli sector-rotation --as-of 2026-04-15 --root .
```

Use shorter research windows:

```bash
python -m quant.cli sector-rotation --as-of 2026-04-15 --short-window 5 --medium-window 20 --top-sectors 3 --top-stocks 3 --root .
```

Write the output to a markdown file:

```bash
python -m quant.cli sector-rotation --as-of 2026-04-15 --output reports/sector-rotation-2026-04-15.md --root .
```

## Interpretation
- A higher score means the sector or stock is stronger across both short and medium windows.
- `LEADING` means the sector is positive across both windows.
- `IMPROVING` means short-term strength is positive but the medium backdrop is weaker.
- `LAGGING` means recent momentum is still weak.

Use this as a ranking and rotation aid, not as a stand-alone execution signal.

## Operating Notes
- Refresh `sector_bars`, `daily_bars`, and `symbols` before relying on the ranking.
- If a sector appears without stock leaders, the sector data exists but stock-to-sector mapping is incomplete.
- The daily report will include sector rotation automatically when enough sector data is available.
