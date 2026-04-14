# Automation Hardening

## Goal
Remove the remaining manual data-feeding requirement from the daily NEPSE workflow.

The pipeline should now be able to:

- collect live market prices
- collect live sector sub-indices
- collect company profiles for symbol-to-sector mapping
- collect book-closure events
- collect NRB and SEBON notices
- normalize all new snapshots
- run the daily research pipeline and write the report

## Automated Sources
- `https://www.sharesansar.com/today-share-price`
  - daily bars
  - company profile discovery links
- `https://www.sharesansar.com/investment`
  - current sub-indices for sector bars
- `https://www.sharesansar.com/company/<symbol>`
  - symbol name and sector mapping
- `https://www.sharesansar.com/category/book-closure`
  - listing and detail pages for corporate events
- `https://www.nrb.org.np/category/notices/`
  - official NRB notices
- `https://www.sebon.gov.np/notices`
  - official SEBON notices

## What Changed
- `collect-all` now has enough live sources to populate `daily_bars`, `sector_bars`, `symbols`, `corporate_events`, and `notice_items` without manual CSV input.
- Company profile collection is incremental. It fetches missing symbol metadata from company pages instead of requiring a hand-maintained symbol file.
- Sector rotation is now capable of becoming fully automated because sector bars and symbol mappings are collected from live sources.
- The report shows a sector-rotation empty state on a fresh workspace rather than hiding the section.

## Operational Notes
- A fresh workspace will not have enough sector history on day one to rank leaders. The pipeline will still collect sector data and show an empty-state rotation section until history accumulates.
- The company profile collector is designed to fill missing symbols first. Over time the symbol directory becomes more complete without manual maintenance.
- Sharesansar fetches now use retry behavior so transient request failures are less likely to break the whole run.

## Recommended Daily Run
Use one recurring daily run after market close in Nepal time so the entire flow stays end to end:

```bash
python -m quant.cli run-daily --as-of YYYY-MM-DD --capital 100000 --root .
```

The `run-daily` command should be scheduled on Nepal trading weekdays: Sunday through Thursday.
