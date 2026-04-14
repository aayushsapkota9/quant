from __future__ import annotations

from pathlib import Path

from quant.ingestion.api_parsers import (
    news_items_from_notice_items,
    parse_company_site_notice_listing_html,
    parse_nepalipaisa_agms_json,
    parse_nepalipaisa_announcements_json,
    parse_nepalipaisa_auctions_json,
    parse_nepalipaisa_companies_json,
    parse_nepalipaisa_dividend_rights_json,
    parse_nepalipaisa_index_history_json,
    parse_nepalipaisa_today_share_price_json,
    parse_sharehub_news_rss,
)
from quant.ingestion.html_parsers import (
    parse_nrb_notices_html,
    parse_sebon_notices_html,
    parse_sharesansar_book_closure_detail_html,
    parse_sharesansar_company_profile_html,
    parse_sharesansar_investment_html,
    parse_sharesansar_today_share_price_html,
)
from quant.ingestion.parsers import (
    parse_auction_items_csv,
    parse_corporate_events_csv,
    parse_daily_bars_csv,
    parse_floorsheet_trades_csv,
    parse_news_items_csv,
    parse_notice_items_csv,
    parse_sector_bars_csv,
    parse_symbols_csv,
)
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


NORMALIZATION_PRIORITY = {
    "nepalipaisa_daily_prices_json": 10,
    "sharesansar_daily_prices_html": 20,
    "nepalipaisa_index_history_json": 10,
    "sharesansar_investment_html": 20,
    "nepalipaisa_companies_json": 10,
    "sharesansar_company_profile_html": 20,
    "sharehub_news_rss": 5,
    "company_site_notice_listing_html": 10,
    "nepalipaisa_announcements_json": 12,
    "nrb_notices_html": 20,
    "sebon_notices_html": 20,
    "nepalipaisa_dividend_rights_json": 10,
    "nepalipaisa_agms_json": 12,
    "sharesansar_book_closure_detail_html": 20,
}


class Normalizer:
    def __init__(self, db: Database, snapshots: SnapshotStore) -> None:
        self.db = db
        self.snapshots = snapshots

    def normalize_pending(self, dataset: str | None = None) -> tuple[int, int]:
        snapshots = sorted(
            self.db.list_pending_raw_snapshots(dataset),
            key=lambda snapshot: (
                NORMALIZATION_PRIORITY.get(snapshot.dataset, 0),
                snapshot.captured_at.isoformat(),
            ),
        )
        total_records = 0
        for snapshot in snapshots:
            total_records += self.normalize_snapshot(snapshot.snapshot_id)
        return len(snapshots), total_records

    def normalize_snapshot(self, snapshot_id: str) -> int:
        snapshot = self.db.get_raw_snapshot(snapshot_id)
        if snapshot.normalized_at is not None:
            return 0

        text = Path(snapshot.file_path).read_text(encoding="utf-8")
        record_count = 0
        if snapshot.dataset == "daily_bars":
            bars = parse_daily_bars_csv(text)
            record_count = self.db.upsert_daily_bars(bars)
        elif snapshot.dataset == "corporate_events":
            events = parse_corporate_events_csv(text)
            record_count = self.db.upsert_corporate_events(events)
        elif snapshot.dataset == "sector_bars":
            bars = parse_sector_bars_csv(text)
            record_count = self.db.upsert_sector_bars(bars)
        elif snapshot.dataset == "symbols":
            symbols = parse_symbols_csv(text)
            record_count = self.db.upsert_symbols(symbols)
        elif snapshot.dataset == "floorsheet_trades":
            trades = parse_floorsheet_trades_csv(text)
            record_count = self.db.upsert_floorsheet_trades(trades)
        elif snapshot.dataset == "notice_items":
            notices = parse_notice_items_csv(text)
            record_count = self.db.upsert_notice_items(notices)
        elif snapshot.dataset == "news_items":
            items = parse_news_items_csv(text)
            record_count = self.db.upsert_news_items(items)
        elif snapshot.dataset == "auction_items":
            items = parse_auction_items_csv(text)
            record_count = self.db.upsert_auction_items(items)
        elif snapshot.dataset == "sharesansar_daily_prices_html":
            bars = parse_sharesansar_today_share_price_html(text)
            record_count = self.db.upsert_daily_bars(bars)
        elif snapshot.dataset == "nepalipaisa_daily_prices_json":
            bars = parse_nepalipaisa_today_share_price_json(text)
            record_count = self.db.upsert_daily_bars(bars)
        elif snapshot.dataset == "sharesansar_book_closure_listing_html":
            record_count = 0
        elif snapshot.dataset == "sharesansar_book_closure_detail_html":
            event = parse_sharesansar_book_closure_detail_html(
                text,
                url=str(snapshot.metadata.get("url") or snapshot.source),
            )
            record_count = self.db.upsert_corporate_events([event])
        elif snapshot.dataset == "sharesansar_investment_html":
            bars = parse_sharesansar_investment_html(text)
            record_count = self.db.upsert_sector_bars(bars)
        elif snapshot.dataset == "nepalipaisa_index_history_json":
            bars = parse_nepalipaisa_index_history_json(text)
            record_count = self.db.upsert_sector_bars(bars)
        elif snapshot.dataset == "sharesansar_company_profile_html":
            symbol = parse_sharesansar_company_profile_html(
                text,
                url=str(snapshot.metadata.get("url") or snapshot.source),
            )
            record_count = self.db.upsert_symbols([symbol])
        elif snapshot.dataset == "nepalipaisa_companies_json":
            symbols = parse_nepalipaisa_companies_json(text)
            record_count = self.db.upsert_symbols(symbols)
        elif snapshot.dataset == "nepalipaisa_dividend_rights_json":
            events = parse_nepalipaisa_dividend_rights_json(text)
            record_count = self.db.upsert_corporate_events(events)
        elif snapshot.dataset == "nepalipaisa_agms_json":
            events = parse_nepalipaisa_agms_json(text)
            record_count = self.db.upsert_corporate_events(events)
        elif snapshot.dataset == "nepalipaisa_auctions_json":
            items = parse_nepalipaisa_auctions_json(text)
            record_count = self.db.upsert_auction_items(items)
        elif snapshot.dataset == "nrb_notices_html":
            notices = parse_nrb_notices_html(text)
            record_count = self.db.upsert_notice_items(notices)
        elif snapshot.dataset == "sebon_notices_html":
            notices = parse_sebon_notices_html(text)
            record_count = self.db.upsert_notice_items(notices)
        elif snapshot.dataset == "nepalipaisa_announcements_json":
            notices = parse_nepalipaisa_announcements_json(text)
            record_count = self.db.upsert_notice_items(notices)
        elif snapshot.dataset == "sharehub_news_rss":
            notices = parse_sharehub_news_rss(text)
            record_count = self.db.upsert_notice_items(notices)
            record_count += self.db.upsert_news_items(news_items_from_notice_items(notices, source="SHAREHUB"))
        elif snapshot.dataset == "company_site_notice_listing_html":
            notices = parse_company_site_notice_listing_html(
                text,
                url=str(snapshot.metadata.get("website") or snapshot.metadata.get("url") or snapshot.source),
                symbol=str(snapshot.metadata.get("symbol") or ""),
                published_at=snapshot.captured_at,
            )
            record_count = self.db.upsert_notice_items(notices)
        else:
            raise ValueError(f"unsupported dataset: {snapshot.dataset}")

        self.db.mark_raw_snapshot_normalized(snapshot_id)
        return record_count
