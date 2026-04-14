from __future__ import annotations

from datetime import date
from pathlib import Path

from quant.config import QuantPaths
from quant.domain.models import FloorsheetTrade
from quant.factors.broker_flow import BrokerFlowService
from quant.historical.floorsheet_backfill import (
    FloorsheetBackfillResult,
    FloorsheetProviderAdapter,
    HistoricalFloorsheetBackfillService,
)
from quant.research.store import ResearchStore
from quant.storage.db import Database


class _FakeFloorsheetAdapter(FloorsheetProviderAdapter):
    def __init__(self, *, provider: str, trades_by_date: dict[date, list[FloorsheetTrade]]) -> None:
        super().__init__(provider=provider, fetch_mode="fixture", supports_symbol_filter=True)
        self._trades_by_date = trades_by_date

    def backfill_range(
        self,
        *,
        from_date: date,
        to_date: date,
        symbol: str | None = None,
    ) -> list[FloorsheetTrade]:
        rows: list[FloorsheetTrade] = []
        for trade_date, trades in sorted(self._trades_by_date.items()):
            if trade_date < from_date or trade_date > to_date:
                continue
            for trade in trades:
                if symbol and trade.symbol != symbol:
                    continue
                rows.append(trade)
        return rows


def _trade(
    *,
    trade_id: str,
    trade_date: str,
    symbol: str,
    buyer: str,
    seller: str,
    qty: int,
    price: float,
    provider: str,
    provider_trade_key: str,
) -> FloorsheetTrade:
    return FloorsheetTrade(
        trade_id=trade_id,
        trade_date=date.fromisoformat(trade_date),
        symbol=symbol,
        buyer_broker=buyer,
        seller_broker=seller,
        qty=qty,
        price=price,
        amount=round(qty * price, 2),
        metadata={
            "provider": provider,
            "provider_trade_key": provider_trade_key,
            "source_url": f"https://example.com/{provider}/{trade_date}",
        },
    )


def test_research_store_writes_partitioned_floorsheet_history_and_reads_it_back(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    store = ResearchStore(paths)

    written = store.write_floorsheet_trades(
        [
            _trade(
                trade_id="np-1",
                trade_date="2026-04-14",
                symbol="NABIL",
                buyer="58",
                seller="49",
                qty=100,
                price=500,
                provider="nepalstock",
                provider_trade_key="c-1001",
            ),
            _trade(
                trade_id="np-2",
                trade_date="2026-04-15",
                symbol="NABIL",
                buyer="58",
                seller="51",
                qty=120,
                price=505,
                provider="nepalstock",
                provider_trade_key="c-1002",
            ),
        ]
    )

    assert written == 2
    parquet_files = list((paths.research_dir / "floorsheet_trades").rglob("*.parquet"))
    assert parquet_files

    loaded = store.list_floorsheet_trades(
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 15),
    )

    assert [row.trade_id for row in loaded] == ["np-1", "np-2"]
    assert loaded[0].metadata["provider"] == "nepalstock"


def test_floorsheet_backfill_prefers_nepalstock_and_builds_broker_flow(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    store = ResearchStore(paths)
    service = HistoricalFloorsheetBackfillService(
        db=db,
        store=store,
        broker_flow_service=BrokerFlowService(),
        adapters=[
            _FakeFloorsheetAdapter(
                provider="nepalstock",
                trades_by_date={
                    date(2026, 4, 14): [
                        _trade(
                            trade_id="np-1",
                            trade_date="2026-04-14",
                            symbol="NABIL",
                            buyer="58",
                            seller="49",
                            qty=100,
                            price=500,
                            provider="nepalstock",
                            provider_trade_key="c-1001",
                        )
                    ]
                },
            ),
            _FakeFloorsheetAdapter(
                provider="sharehub",
                trades_by_date={
                    date(2026, 4, 14): [
                        _trade(
                            trade_id="sh-1",
                            trade_date="2026-04-14",
                            symbol="NABIL",
                            buyer="58",
                            seller="49",
                            qty=100,
                            price=500,
                            provider="sharehub",
                            provider_trade_key="c-1001",
                        )
                    ]
                },
            ),
        ],
    )

    result = service.backfill(
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 14),
    )

    assert isinstance(result, FloorsheetBackfillResult)
    assert result.trade_count == 1
    assert result.provider_counts["nepalstock"] == 1
    assert result.provider_counts["sharehub"] == 1

    loaded = store.list_floorsheet_trades(
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 14),
    )
    assert len(loaded) == 1
    assert loaded[0].metadata["provider"] == "nepalstock"

    flows = db.list_broker_flow_daily()
    assert len(flows) == 1
    assert flows[0].symbol == "NABIL"
    assert flows[0].dominant_broker == "58"

    batches = db.list_provider_batches(dataset="floorsheet_trades")
    assert len(batches) == 2
    watermarks = db.list_ingestion_watermarks(dataset="floorsheet_trades")
    assert {watermark.provider for watermark in watermarks} == {"nepalstock", "sharehub"}
