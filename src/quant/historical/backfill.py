from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from quant.collectors.sources import JSON_HEADERS, NepaliPaisaCollector
from quant.config import QuantPaths
from quant.factors.broker_flow import BrokerFlowService
from quant.historical.floorsheet_backfill import HistoricalFloorsheetBackfillService
from quant.ingestion.normalize import Normalizer
from quant.research.store import ResearchStore
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


SUPPORTED_BACKFILL_DATASETS = {
    "daily_bars",
    "sector_bars",
    "corporate_events",
    "notice_items",
    "floorsheet_trades",
    "broker_flows",
    "auctions",
    "symbols",
    "news_items",
}


@dataclass(slots=True)
class HistoricalSourceSpec:
    provider: str
    datasets: tuple[str, ...]
    supports_latest: bool
    supports_range: bool
    supports_symbol_filter: bool
    access: str = "public"
    notes: str = ""


@dataclass(slots=True)
class HistoricalBackfillResult:
    snapshot_count: int
    normalized_snapshots: int
    normalized_records: int
    datasets: list[str]
    warnings: list[str]


class HistoricalBackfillService:
    def __init__(self, *, paths: QuantPaths, db: Database, snapshots: SnapshotStore, normalizer: Normalizer) -> None:
        self.paths = paths
        self.db = db
        self.snapshots = snapshots
        self.normalizer = normalizer
        self.collector = NepaliPaisaCollector(dataset="historical_backfill", url="https://nepalipaisa.com/api")
        self.research_store = ResearchStore(paths)
        self.floorsheet_backfill = HistoricalFloorsheetBackfillService(
            db=db,
            store=self.research_store,
            broker_flow_service=BrokerFlowService(),
        )

    def describe_sources(self) -> list[HistoricalSourceSpec]:
        return list(describe_historical_sources())

    def backfill(
        self,
        *,
        from_date: date,
        to_date: date,
        datasets: Iterable[str] | None = None,
        symbol: str | None = None,
    ) -> HistoricalBackfillResult:
        requested = set(datasets or SUPPORTED_BACKFILL_DATASETS)
        invalid = sorted(requested - SUPPORTED_BACKFILL_DATASETS)
        if invalid:
            raise ValueError(f"unsupported historical datasets: {', '.join(invalid)}")
        warnings: list[str] = []
        snapshot_count = 0

        if "daily_bars" in requested:
            snapshot_count += self._backfill_daily_prices(from_date=from_date, to_date=to_date, symbol=symbol)
        if "sector_bars" in requested:
            snapshot_count += self._backfill_sector_history(from_date=from_date, to_date=to_date)
        if "symbols" in requested:
            snapshot_count += self._backfill_companies()
        if "corporate_events" in requested:
            snapshot_count += self._backfill_corporate_events(symbol=symbol)
        if "notice_items" in requested or "news_items" in requested:
            snapshot_count += self._backfill_notices(from_date=from_date, to_date=to_date, symbol=symbol)
        if "auctions" in requested:
            snapshot_count += self._backfill_auctions(symbol=symbol)
        if "floorsheet_trades" in requested:
            floorsheet_result = self.floorsheet_backfill.backfill(
                from_date=from_date,
                to_date=to_date,
                symbol=symbol,
            )
            warnings.extend(floorsheet_result.warnings)
        if "broker_flows" in requested:
            if "floorsheet_trades" not in requested:
                floorsheet_result = self.floorsheet_backfill.backfill(
                    from_date=from_date,
                    to_date=to_date,
                    symbol=symbol,
                )
                warnings.extend(floorsheet_result.warnings)

        normalized_snapshots, normalized_records = self.normalizer.normalize_pending()
        return HistoricalBackfillResult(
            snapshot_count=snapshot_count,
            normalized_snapshots=normalized_snapshots,
            normalized_records=normalized_records,
            datasets=sorted(requested),
            warnings=warnings,
        )

    def _backfill_daily_prices(self, *, from_date: date, to_date: date, symbol: str | None) -> int:
        snapshot_count = 0
        current = from_date
        while current <= to_date:
            params = {
                "stockSymbol": symbol or "",
                "tradeDate": current.isoformat(),
            }
            payload = self.collector.fetch_api("GetTodaySharePrice", params)
            snapshot = self.snapshots.save_bytes(
                dataset="nepalipaisa_daily_prices_json",
                source=self.collector.api_url("GetTodaySharePrice", params),
                payload=payload,
                extension="json",
                metadata={
                    "provider": "nepalipaisa",
                    "trade_date": current.isoformat(),
                    "mode": "historical_backfill",
                },
            )
            if snapshot.snapshot_id:
                snapshot_count += 1
            current += timedelta(days=1)
        return snapshot_count

    def _backfill_sector_history(self, *, from_date: date, to_date: date) -> int:
        payload = self.collector.fetch_api("GetIndexSubIndexList")
        indices = json.loads(payload.decode("utf-8")).get("result") or []
        snapshot_count = 0
        for index_item in indices:
            if int(index_item.get("indexType") or 0) != 2:
                continue
            params = {
                "indexName": index_item["indexName"],
                "fromDate": from_date.isoformat(),
                "toDate": to_date.isoformat(),
            }
            history_payload = self.collector.fetch_api("GetIndexSubIndexHistory", params)
            snapshot = self.snapshots.save_bytes(
                dataset="nepalipaisa_index_history_json",
                source=self.collector.api_url("GetIndexSubIndexHistory", params),
                payload=history_payload,
                extension="json",
                metadata={
                    "provider": "nepalipaisa",
                    "index_name": index_item["indexName"],
                    "from_date": from_date.isoformat(),
                    "to_date": to_date.isoformat(),
                    "mode": "historical_backfill",
                },
            )
            if snapshot.snapshot_id:
                snapshot_count += 1
        return snapshot_count

    def _backfill_companies(self) -> int:
        payload = self.collector.fetch_api_post("GetCompanies", [])
        snapshot = self.snapshots.save_bytes(
            dataset="nepalipaisa_companies_json",
            source=self.collector.api_url("GetCompanies"),
            payload=payload,
            extension="json",
            metadata={"provider": "nepalipaisa", "mode": "historical_backfill"},
        )
        return 1 if snapshot.snapshot_id else 0

    def _backfill_corporate_events(self, *, symbol: str | None) -> int:
        snapshot_count = 0
        for endpoint, dataset in (
            ("GetDividendRights", "nepalipaisa_dividend_rights_json"),
            ("GetAgms", "nepalipaisa_agms_json"),
        ):
            page_no = 1
            while True:
                params = {
                    "stockSymbol": symbol or "",
                    "sectorCode": "",
                    "fiscalYearId": 0,
                    "pageNo": page_no,
                    "itemsPerPage": 100,
                    "pagePerDisplay": 10,
                }
                if endpoint == "GetDividendRights":
                    params.pop("sectorCode", None)
                payload = self.collector.fetch_api(endpoint, params)
                rows = _paged_rows(payload)
                if not rows:
                    break
                snapshot = self.snapshots.save_bytes(
                    dataset=dataset,
                    source=self.collector.api_url(endpoint, params),
                    payload=payload,
                    extension="json",
                    metadata={"provider": "nepalipaisa", "page_no": page_no, "mode": "historical_backfill"},
                )
                if snapshot.snapshot_id:
                    snapshot_count += 1
                if len(rows) < 100:
                    break
                page_no += 1
        return snapshot_count

    def _backfill_notices(self, *, from_date: date, to_date: date, symbol: str | None) -> int:
        snapshot_count = 0
        page_no = 1
        while True:
            params = {
                "fromDate": from_date.isoformat(),
                "toDate": to_date.isoformat(),
                "stockSymbol": symbol or "",
                "sectorCode": "",
                "pageNo": page_no,
                "itemsPerPage": 100,
                "pagePerDisplay": 10,
            }
            payload = self.collector.fetch_api("GetAnnouncements", params)
            rows = _paged_rows(payload)
            if not rows:
                break
            snapshot = self.snapshots.save_bytes(
                dataset="nepalipaisa_announcements_json",
                source=self.collector.api_url("GetAnnouncements", params),
                payload=payload,
                extension="json",
                metadata={
                    "provider": "nepalipaisa",
                    "from_date": from_date.isoformat(),
                    "to_date": to_date.isoformat(),
                    "page_no": page_no,
                    "mode": "historical_backfill",
                },
            )
            if snapshot.snapshot_id:
                snapshot_count += 1
            if len(rows) < 100:
                break
            page_no += 1
        return snapshot_count

    def _backfill_auctions(self, *, symbol: str | None) -> int:
        page_no = 1
        snapshot_count = 0
        while True:
            params = {
                "stockSymbol": symbol or "",
                "pageNo": page_no,
                "itemsPerPage": 100,
                "pagePerDisplay": 10,
            }
            payload = self.collector.fetch_api("GetAuctions", params)
            rows = _paged_rows(payload)
            if not rows:
                break
            snapshot = self.snapshots.save_bytes(
                dataset="nepalipaisa_auctions_json",
                source=self.collector.api_url("GetAuctions", params),
                payload=payload,
                extension="json",
                metadata={"provider": "nepalipaisa", "page_no": page_no, "mode": "historical_backfill"},
            )
            if snapshot.snapshot_id:
                snapshot_count += 1
            if len(rows) < 100:
                break
            page_no += 1
        return snapshot_count


def describe_historical_sources() -> tuple[HistoricalSourceSpec, ...]:
    return (
        HistoricalSourceSpec(
            provider="nepalipaisa",
            datasets=("daily_bars", "sector_bars", "symbols", "corporate_events", "notice_items", "auctions", "floorsheet_trades"),
            supports_latest=True,
            supports_range=True,
            supports_symbol_filter=True,
            access="public",
            notes="Primary public historical API for prices, sectors, announcements, dividend-rights, AGM, auction history, and optional floorsheet fallback.",
        ),
        HistoricalSourceSpec(
            provider="sharesansar",
            datasets=("daily_bars", "sector_bars", "symbols", "corporate_events"),
            supports_latest=True,
            supports_range=False,
            supports_symbol_filter=False,
            access="public",
            notes="Strong latest-market and corporate-event confirmation source used as a mirror and validation feed.",
        ),
        HistoricalSourceSpec(
            provider="sharehub",
            datasets=("floorsheet_trades", "broker_flows", "news_items"),
            supports_latest=True,
            supports_range=True,
            supports_symbol_filter=False,
            access="public",
            notes="Public mirror/fallback for floorsheets plus market-news RSS feeds.",
        ),
        HistoricalSourceSpec(
            provider="nrb",
            datasets=("notice_items",),
            supports_latest=True,
            supports_range=False,
            supports_symbol_filter=False,
            access="public",
            notes="Official regulator notices used as confirmation data.",
        ),
        HistoricalSourceSpec(
            provider="sebon",
            datasets=("notice_items",),
            supports_latest=True,
            supports_range=False,
            supports_symbol_filter=False,
            access="public",
            notes="Official capital-market notices used as confirmation data.",
        ),
        HistoricalSourceSpec(
            provider="company-sites",
            datasets=("notice_items", "corporate_events"),
            supports_latest=True,
            supports_range=False,
            supports_symbol_filter=True,
            access="public",
            notes="Investor-relations and announcement mirrors when a company website is known.",
        ),
        HistoricalSourceSpec(
            provider="nepalstock",
            datasets=("floorsheet_trades", "broker_flows"),
            supports_latest=True,
            supports_range=True,
            supports_symbol_filter=True,
            access="public",
            notes="Authoritative primary floorsheet source. Adapter handles TLS/session quirks and yields to fallbacks on provider failure.",
        ),
        HistoricalSourceSpec(
            provider="nepsealpha",
            datasets=("daily_bars", "floorsheet_trades", "broker_flows"),
            supports_latest=False,
            supports_range=True,
            supports_symbol_filter=True,
            access="optional",
            notes="Optional adapter target for login/browser-gated historical research when access is available.",
        ),
    )


def build_historical_backfill_service(root) -> HistoricalBackfillService:
    paths = QuantPaths.from_root(root)
    paths.ensure_directories()
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)
    normalizer = Normalizer(db, snapshots)
    return HistoricalBackfillService(paths=paths, db=db, snapshots=snapshots, normalizer=normalizer)


def _paged_rows(payload: bytes) -> list[dict]:
    parsed = json.loads(payload.decode("utf-8"))
    result = parsed.get("result") or {}
    if isinstance(result, dict):
        return list(result.get("data") or [])
    if isinstance(result, list):
        return list(result)
    return []
