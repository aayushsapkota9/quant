# Source Redundancy Implementation Plan

## Objective

Harden the automated NEPSE data pipeline so live runs do not depend on a single market portal. Keep Sharesansar as the preferred source where it is strongest, add Nepali Paisa as the first live fallback for overlapping datasets, retain official regulator feeds for notices, add ShareHub as a market-news mirror, and add best-effort company-site mirrors when symbol websites are known.

## Dataset policy

- `daily_bars`
  - Primary: Sharesansar today share price
  - Fallback: Nepali Paisa `GetTodaySharePrice`
- `sector_bars`
  - Primary: Sharesansar investment page
  - Fallback: Nepali Paisa `GetIndexSubIndexHistory`
- `symbols`
  - Primary: Sharesansar company profiles
  - Fallback: Nepali Paisa `GetCompanies`
- `corporate_events`
  - Primary: Sharesansar book-closure detail pages
  - Fallback: Nepali Paisa `GetDividendRights` and `GetAgms`
- `notice_items`
  - Primary: NRB and SEBON official notices
  - Mirrors: Nepali Paisa announcements, ShareHub market-news RSS, company-site keyword pages when websites are known

## Implementation slices

1. Add parsers and tests for Nepali Paisa JSON payloads and ShareHub RSS.
2. Add live collectors for Nepali Paisa prices, sectors, companies, announcements, dividends, and AGMs.
3. Add a best-effort company-site mirror collector that scans known issuer websites for notice-like links.
4. Add normalization priority so canonical tables prefer higher-priority sources when multiple sources publish the same record.
5. Update CLI and pipeline tests so `run-daily` succeeds when Sharesansar fails but fallback sources succeed.

## Known constraints

- NepseAlpha is behind a Cloudflare challenge in this environment.
- Smart Wealth Pro requires login-authenticated flows.
- Those two sources are documented as optional future connectors, but not enabled in unattended default collection yet.
