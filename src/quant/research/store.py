from __future__ import annotations

from datetime import date
import json
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
from typing import Iterable

import duckdb
import polars as pl

from quant.config import QuantPaths
from quant.domain.models import FloorsheetTrade


class ResearchStore:
    def __init__(self, paths: QuantPaths) -> None:
        self.paths = paths
        self.paths.ensure_directories()
        self.base_dir = self.paths.research_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    @property
    def floorsheet_dir(self) -> Path:
        return self.base_dir / "floorsheet_trades"

    def write_floorsheet_trades(self, trades: Iterable[FloorsheetTrade]) -> int:
        rows = list(trades)
        if not rows:
            return 0
        grouped: dict[tuple[str, str], list[FloorsheetTrade]] = {}
        for trade in rows:
            provider = str(trade.metadata.get("provider") or "unknown").lower()
            grouped.setdefault((trade.trade_date.isoformat(), provider), []).append(trade)

        written = 0
        for (trade_date, provider), trade_rows in grouped.items():
            partition_dir = self.floorsheet_dir / f"trade_date={trade_date}" / f"provider={provider}"
            partition_dir.mkdir(parents=True, exist_ok=True)
            batch_key = sha256(
                "|".join(sorted(trade.trade_id for trade in trade_rows)).encode("utf-8")
            ).hexdigest()[:16]
            file_path = partition_dir / f"batch-{batch_key}.parquet"
            frame = pl.DataFrame(
                [
                    {
                        "trade_id": trade.trade_id,
                        "trade_date": trade.trade_date.isoformat(),
                        "symbol": trade.symbol,
                        "buyer_broker": trade.buyer_broker,
                        "seller_broker": trade.seller_broker,
                        "qty": trade.qty,
                        "price": trade.price,
                        "amount": trade.amount,
                        "metadata_json": json.dumps(trade.metadata, sort_keys=True),
                    }
                    for trade in trade_rows
                ]
            )
            frame.write_parquet(file_path)
            written += len(trade_rows)
        return written

    def list_floorsheet_trades(
        self,
        *,
        from_date,
        to_date,
        symbol: str | None = None,
    ) -> list[FloorsheetTrade]:
        if not self.floorsheet_dir.exists():
            return []
        parquet_glob = str(self.floorsheet_dir / "trade_date=*" / "provider=*" / "*.parquet")
        connection = duckdb.connect(database=":memory:")
        query = """
            SELECT trade_id, trade_date, symbol, buyer_broker, seller_broker, qty, price, amount, metadata_json
            FROM read_parquet(?, union_by_name = true)
            WHERE trade_date >= ? AND trade_date <= ?
        """
        params: list[object] = [parquet_glob, from_date.isoformat(), to_date.isoformat()]
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        query += " ORDER BY trade_date ASC, trade_id ASC"
        rows = connection.execute(query, params).fetchall()
        deduped: OrderedDict[str, FloorsheetTrade] = OrderedDict()
        for trade_id, trade_date, row_symbol, buyer_broker, seller_broker, qty, price, amount, metadata_json in rows:
            metadata = json.loads(metadata_json) if metadata_json else {}
            dedupe_key = str(metadata.get("provider_trade_key") or trade_id)
            parsed_trade_date = trade_date if isinstance(trade_date, date) else date.fromisoformat(trade_date)
            deduped[dedupe_key] = FloorsheetTrade(
                trade_id=trade_id,
                trade_date=parsed_trade_date,
                symbol=row_symbol,
                buyer_broker=buyer_broker,
                seller_broker=seller_broker,
                qty=int(qty),
                price=float(price),
                amount=float(amount),
                metadata=metadata,
            )
        return list(deduped.values())
