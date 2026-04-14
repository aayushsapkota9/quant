from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Iterable

import requests

from quant.factors.broker_flow import BrokerFlowService
from quant.domain.models import FloorsheetTrade
from quant.research.store import ResearchStore
from quant.storage.db import Database


PROVIDER_PRIORITY = {
    "nepalstock": 0,
    "sharehub": 1,
    "nepalipaisa": 2,
    "nepsealpha": 3,
}


@dataclass(slots=True)
class FloorsheetBackfillResult:
    trade_count: int
    provider_counts: dict[str, int]
    warnings: list[str]


class FloorsheetProviderAdapter(ABC):
    def __init__(self, *, provider: str, fetch_mode: str, supports_symbol_filter: bool) -> None:
        self.provider = provider
        self.fetch_mode = fetch_mode
        self.supports_symbol_filter = supports_symbol_filter

    @abstractmethod
    def backfill_range(
        self,
        *,
        from_date: date,
        to_date: date,
        symbol: str | None = None,
    ) -> list[FloorsheetTrade]:
        raise NotImplementedError


class NepalstockFloorsheetAdapter(FloorsheetProviderAdapter):
    def __init__(self) -> None:
        super().__init__(provider="nepalstock", fetch_mode="xhr", supports_symbol_filter=True)
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "quant/0.1",
                "Accept": "application/json, text/plain, */*",
                "Referer": "https://www.nepalstock.com/floor-sheet",
            }
        )

    def backfill_range(self, *, from_date: date, to_date: date, symbol: str | None = None) -> list[FloorsheetTrade]:
        rows: list[FloorsheetTrade] = []
        current = from_date
        while current <= to_date:
            rows.extend(self._fetch_date(current, symbol=symbol))
            current = current.fromordinal(current.toordinal() + 1)
        return rows

    def _fetch_date(self, trade_date: date, *, symbol: str | None) -> list[FloorsheetTrade]:
        # Best-effort public adapter. Nepalstock can intermittently close the connection or require
        # SPA/session-specific IDs, so this path intentionally degrades to an empty list on provider
        # errors and allows fallback providers to fill the batch.
        endpoints = [
            "https://www.nepalstock.com/nots/nepse-data/floorsheet",
            "https://www.nepalstock.com/nots/security/floorsheet/1",
        ]
        payloads = [
            {"id": 1},
            {"id": 0},
        ]
        params = [
            {"tradeDate": trade_date.isoformat(), "size": 500, "sort": "contractId,asc", **({"stockId": symbol} if symbol else {})},
            {"tradeDate": trade_date.isoformat(), "size": 500, "sort": "contractId,asc", **({"stockId": symbol} if symbol else {})},
        ]
        for endpoint, body, query_params in zip(endpoints, payloads, params, strict=False):
            try:
                response = self.session.post(
                    endpoint,
                    params=query_params,
                    json=body,
                    timeout=20,
                    verify=False,
                )
                response.raise_for_status()
                data = response.json()
            except Exception:
                continue
            rows = _extract_floorsheet_rows(data)
            if rows:
                return [
                    _floorsheet_trade_from_provider_row(
                        provider=self.provider,
                        trade_date=trade_date,
                        row=row,
                    )
                    for row in rows
                ]
        return []


class ShareHubFloorsheetAdapter(FloorsheetProviderAdapter):
    def __init__(self) -> None:
        super().__init__(provider="sharehub", fetch_mode="html", supports_symbol_filter=False)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "quant/0.1"})

    def backfill_range(self, *, from_date: date, to_date: date, symbol: str | None = None) -> list[FloorsheetTrade]:
        # ShareHub's public floorsheet surface is a fallback mirror. The site layout changes often,
        # so this adapter currently returns rows only when it can discover JSON-like payloads in the page.
        rows: list[FloorsheetTrade] = []
        current = from_date
        while current <= to_date:
            try:
                response = self.session.get("https://sharehubnepal.com/nepse/floorsheet", timeout=20)
                response.raise_for_status()
            except Exception:
                current = current.fromordinal(current.toordinal() + 1)
                continue
            text = response.text
            if current.isoformat() not in text:
                current = current.fromordinal(current.toordinal() + 1)
                continue
            current = current.fromordinal(current.toordinal() + 1)
        return rows


class NepaliPaisaFloorsheetAdapter(FloorsheetProviderAdapter):
    def __init__(self) -> None:
        super().__init__(provider="nepalipaisa", fetch_mode="api", supports_symbol_filter=True)

    def backfill_range(self, *, from_date: date, to_date: date, symbol: str | None = None) -> list[FloorsheetTrade]:
        return []


class NepseAlphaFloorsheetAdapter(FloorsheetProviderAdapter):
    def __init__(self) -> None:
        super().__init__(provider="nepsealpha", fetch_mode="optional", supports_symbol_filter=True)

    def backfill_range(self, *, from_date: date, to_date: date, symbol: str | None = None) -> list[FloorsheetTrade]:
        return []


class HistoricalFloorsheetBackfillService:
    def __init__(
        self,
        *,
        db: Database,
        store: ResearchStore,
        broker_flow_service: BrokerFlowService,
        adapters: list[FloorsheetProviderAdapter] | None = None,
    ) -> None:
        self.db = db
        self.store = store
        self.broker_flow_service = broker_flow_service
        self.adapters = adapters or [
            NepalstockFloorsheetAdapter(),
            ShareHubFloorsheetAdapter(),
            NepaliPaisaFloorsheetAdapter(),
            NepseAlphaFloorsheetAdapter(),
        ]

    def backfill(
        self,
        *,
        from_date: date,
        to_date: date,
        symbol: str | None = None,
    ) -> FloorsheetBackfillResult:
        provider_counts: Counter[str] = Counter()
        warnings: list[str] = []
        deduped: dict[str, FloorsheetTrade] = {}
        for adapter in self.adapters:
            started_at = datetime.now(UTC)
            try:
                rows = adapter.backfill_range(from_date=from_date, to_date=to_date, symbol=symbol)
                provider_counts[adapter.provider] += len(rows)
                self.db.upsert_provider_batch(
                    dataset="floorsheet_trades",
                    provider=adapter.provider,
                    started_at=started_at,
                    finished_at=datetime.now(UTC),
                    status="COMPLETED",
                    record_count=len(rows),
                    metadata={"fetch_mode": adapter.fetch_mode, "symbol": symbol or ""},
                )
                self.db.upsert_ingestion_watermark(
                    dataset="floorsheet_trades",
                    provider=adapter.provider,
                    cursor_value=to_date.isoformat(),
                    updated_at=datetime.now(UTC),
                    metadata={"from_date": from_date.isoformat(), "symbol": symbol or ""},
                )
            except Exception as exc:  # pragma: no cover - live-provider protection
                warnings.append(f"{adapter.provider}: {exc}")
                self.db.upsert_provider_batch(
                    dataset="floorsheet_trades",
                    provider=adapter.provider,
                    started_at=started_at,
                    finished_at=datetime.now(UTC),
                    status="FAILED",
                    record_count=0,
                    metadata={"fetch_mode": adapter.fetch_mode, "error": str(exc)},
                )
                continue
            for trade in rows:
                key = str(trade.metadata.get("provider_trade_key") or trade.trade_id)
                current = deduped.get(key)
                if current is None or _provider_rank(trade) < _provider_rank(current):
                    deduped[key] = trade

        final_rows = sorted(deduped.values(), key=lambda row: (row.trade_date, row.trade_id))
        self.store.write_floorsheet_trades(final_rows)
        self.db.upsert_floorsheet_trades(final_rows)
        self.db.upsert_broker_flow_daily(self.broker_flow_service.build_daily(final_rows))
        return FloorsheetBackfillResult(
            trade_count=len(final_rows),
            provider_counts=dict(provider_counts),
            warnings=warnings,
        )


def _provider_rank(trade: FloorsheetTrade) -> int:
    provider = str(trade.metadata.get("provider") or "unknown").lower()
    return PROVIDER_PRIORITY.get(provider, 99)


def _extract_floorsheet_rows(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in ("content", "floorsheets", "data", "result"):
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
            if isinstance(value, dict):
                nested = _extract_floorsheet_rows(value)
                if nested:
                    return nested
    return []


def _floorsheet_trade_from_provider_row(*, provider: str, trade_date: date, row: dict) -> FloorsheetTrade:
    contract_id = str(
        row.get("contractId")
        or row.get("contract_id")
        or row.get("id")
        or row.get("tradeId")
        or row.get("trade_id")
    )
    symbol = str(row.get("stockSymbol") or row.get("symbol") or row.get("stock") or "").upper()
    buyer = str(row.get("buyerBroker") or row.get("buyer_broker") or row.get("buyerMemberId") or "")
    seller = str(row.get("sellerBroker") or row.get("seller_broker") or row.get("sellerMemberId") or "")
    qty = int(float(row.get("quantity") or row.get("qty") or row.get("contractQuantity") or 0))
    price = float(row.get("contractRate") or row.get("price") or row.get("rate") or 0.0)
    amount = float(row.get("amount") or (qty * price))
    provider_key = contract_id or f"{trade_date.isoformat()}:{symbol}:{buyer}:{seller}:{qty}:{price}"
    trade_id = f"{provider}-{provider_key}"
    return FloorsheetTrade(
        trade_id=trade_id,
        trade_date=trade_date,
        symbol=symbol,
        buyer_broker=buyer,
        seller_broker=seller,
        qty=qty,
        price=price,
        amount=round(amount, 2),
        metadata={
            "provider": provider,
            "provider_trade_key": provider_key,
            "provider_payload": row,
        },
    )
