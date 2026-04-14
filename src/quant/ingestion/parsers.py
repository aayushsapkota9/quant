from __future__ import annotations

import csv
import json
from datetime import date, datetime
from io import StringIO

from quant.domain.sectors import canonicalize_sector
from quant.domain.models import AuctionItem, CorporateEvent, DailyBar, FloorsheetTrade, NewsItem, NoticeItem, SectorBar, Symbol


def parse_daily_bars_csv(text: str) -> list[DailyBar]:
    reader = csv.DictReader(StringIO(text))
    bars: list[DailyBar] = []
    for row in reader:
        if not row.get("trade_date") or not row.get("symbol"):
            continue
        bars.append(
            DailyBar(
                trade_date=date.fromisoformat(row["trade_date"]),
                symbol=row["symbol"].strip().upper(),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
                adjusted_close=float(row["adjusted_close"]) if row.get("adjusted_close") else None,
            )
        )
    return bars


def parse_corporate_events_csv(text: str) -> list[CorporateEvent]:
    reader = csv.DictReader(StringIO(text))
    events: list[CorporateEvent] = []
    for row in reader:
        if not row.get("event_id") or not row.get("symbol"):
            continue
        metadata = json.loads(row["metadata_json"]) if row.get("metadata_json") else {}
        events.append(
            CorporateEvent(
                event_id=row["event_id"],
                symbol=row["symbol"].strip().upper(),
                event_type=row["event_type"].strip().upper(),
                title=row["title"].strip(),
                announced_date=date.fromisoformat(row["announced_date"]) if row.get("announced_date") else None,
                record_date=date.fromisoformat(row["record_date"]) if row.get("record_date") else None,
                ex_date=date.fromisoformat(row["ex_date"]) if row.get("ex_date") else None,
                value=float(row["value"]) if row.get("value") else None,
                source=row.get("source", "manual"),
                metadata=metadata,
            )
        )
    return events


def parse_sector_bars_csv(text: str) -> list[SectorBar]:
    reader = csv.DictReader(StringIO(text))
    bars: list[SectorBar] = []
    for row in reader:
        if not row.get("trade_date") or not row.get("sector"):
            continue
        bars.append(
            SectorBar(
                trade_date=date.fromisoformat(row["trade_date"]),
                sector=canonicalize_sector(row["sector"]) or row["sector"].strip().upper(),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
            )
        )
    return bars


def parse_symbols_csv(text: str) -> list[Symbol]:
    reader = csv.DictReader(StringIO(text))
    symbols: list[Symbol] = []
    for row in reader:
        if not row.get("symbol"):
            continue
        metadata = json.loads(row["metadata_json"]) if row.get("metadata_json") else {}
        is_active_value = str(row.get("is_active", "1")).strip().lower()
        symbols.append(
            Symbol(
                symbol=row["symbol"].strip().upper(),
                name=row.get("name") or None,
                sector=canonicalize_sector(row.get("sector")) or None,
                instrument_type=(row.get("instrument_type") or "EQUITY").strip().upper(),
                is_active=is_active_value not in {"0", "false", "no"},
                metadata=metadata,
            )
        )
    return symbols


def parse_floorsheet_trades_csv(text: str) -> list[FloorsheetTrade]:
    reader = csv.DictReader(StringIO(text))
    trades: list[FloorsheetTrade] = []
    for row in reader:
        if not row.get("trade_id"):
            continue
        trades.append(
            FloorsheetTrade(
                trade_id=row["trade_id"],
                trade_date=date.fromisoformat(row["trade_date"]),
                symbol=row["symbol"].strip().upper(),
                buyer_broker=str(row["buyer_broker"]),
                seller_broker=str(row["seller_broker"]),
                qty=int(row["qty"]),
                price=float(row["price"]),
                amount=float(row["amount"]),
            )
        )
    return trades


def parse_notice_items_csv(text: str) -> list[NoticeItem]:
    reader = csv.DictReader(StringIO(text))
    notices: list[NoticeItem] = []
    for row in reader:
        if not row.get("notice_id"):
            continue
        metadata = json.loads(row["metadata_json"]) if row.get("metadata_json") else {}
        notices.append(
            NoticeItem(
                notice_id=row["notice_id"],
                source=row["source"],
                published_at=datetime.fromisoformat(row["published_at"]),
                title=row["title"],
                url=row["url"],
                body=row.get("body"),
                metadata=metadata,
            )
        )
    return notices


def parse_news_items_csv(text: str) -> list[NewsItem]:
    reader = csv.DictReader(StringIO(text))
    items: list[NewsItem] = []
    for row in reader:
        if not row.get("news_id"):
            continue
        metadata = json.loads(row["metadata_json"]) if row.get("metadata_json") else {}
        items.append(
            NewsItem(
                news_id=row["news_id"],
                source=row["source"],
                published_at=datetime.fromisoformat(row["published_at"]),
                title=row["title"],
                url=row["url"],
                body=row.get("body"),
                metadata=metadata,
            )
        )
    return items


def parse_auction_items_csv(text: str) -> list[AuctionItem]:
    reader = csv.DictReader(StringIO(text))
    items: list[AuctionItem] = []
    for row in reader:
        if not row.get("auction_id") or not row.get("symbol"):
            continue
        metadata = json.loads(row["metadata_json"]) if row.get("metadata_json") else {}
        items.append(
            AuctionItem(
                auction_id=row["auction_id"],
                symbol=row["symbol"].strip().upper(),
                company_name=row.get("company_name") or row["symbol"].strip().upper(),
                share_type=row.get("share_type") or "UNKNOWN",
                units=int(row["units"]),
                auction_price=float(row["auction_price"]),
                opening_date=date.fromisoformat(row["opening_date"]) if row.get("opening_date") else None,
                closing_date=date.fromisoformat(row["closing_date"]) if row.get("closing_date") else None,
                status=row.get("status") or "OPEN",
                source=row.get("source") or "manual",
                metadata=metadata,
            )
        )
    return items
