from __future__ import annotations

from pathlib import Path

from quant.ingestion.html_parsers import (
    parse_nrb_notices_html,
    parse_sebon_notices_html,
    parse_sharesansar_book_closure_detail_html,
    parse_sharesansar_today_share_price_html,
)
from quant.ingestion.parsers import (
    parse_corporate_events_csv,
    parse_daily_bars_csv,
    parse_floorsheet_trades_csv,
    parse_notice_items_csv,
    parse_sector_bars_csv,
)
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


class Normalizer:
    def __init__(self, db: Database, snapshots: SnapshotStore) -> None:
        self.db = db
        self.snapshots = snapshots

    def normalize_pending(self, dataset: str | None = None) -> tuple[int, int]:
        snapshots = self.db.list_pending_raw_snapshots(dataset)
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
        elif snapshot.dataset == "floorsheet_trades":
            trades = parse_floorsheet_trades_csv(text)
            record_count = self.db.upsert_floorsheet_trades(trades)
        elif snapshot.dataset == "notice_items":
            notices = parse_notice_items_csv(text)
            record_count = self.db.upsert_notice_items(notices)
        elif snapshot.dataset == "sharesansar_daily_prices_html":
            bars = parse_sharesansar_today_share_price_html(text)
            record_count = self.db.upsert_daily_bars(bars)
        elif snapshot.dataset == "sharesansar_book_closure_listing_html":
            record_count = 0
        elif snapshot.dataset == "sharesansar_book_closure_detail_html":
            event = parse_sharesansar_book_closure_detail_html(
                text,
                url=str(snapshot.metadata.get("url") or snapshot.source),
            )
            record_count = self.db.upsert_corporate_events([event])
        elif snapshot.dataset == "nrb_notices_html":
            notices = parse_nrb_notices_html(text)
            record_count = self.db.upsert_notice_items(notices)
        elif snapshot.dataset == "sebon_notices_html":
            notices = parse_sebon_notices_html(text)
            record_count = self.db.upsert_notice_items(notices)
        else:
            raise ValueError(f"unsupported dataset: {snapshot.dataset}")

        self.db.mark_raw_snapshot_normalized(snapshot_id)
        return record_count
