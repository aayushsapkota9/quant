from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Iterable

from quant.domain.models import (
    CorporateEvent,
    DailyBar,
    ExecutionIntent,
    FloorsheetTrade,
    NoticeItem,
    RawSnapshot,
    SectorBar,
    Signal,
)


SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    dataset TEXT NOT NULL,
    source TEXT NOT NULL,
    format TEXT NOT NULL,
    file_path TEXT NOT NULL,
    fingerprint TEXT NOT NULL UNIQUE,
    captured_at TEXT NOT NULL,
    normalized_at TEXT,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS symbols (
    symbol TEXT PRIMARY KEY,
    name TEXT,
    sector TEXT,
    instrument_type TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS daily_bars (
    trade_date TEXT NOT NULL,
    symbol TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    adjusted_close REAL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (trade_date, symbol)
);

CREATE TABLE IF NOT EXISTS sector_bars (
    trade_date TEXT NOT NULL,
    sector TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (trade_date, sector)
);

CREATE TABLE IF NOT EXISTS corporate_events (
    event_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    announced_date TEXT,
    record_date TEXT,
    ex_date TEXT,
    value REAL,
    source TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS floorsheet_trades (
    trade_id TEXT PRIMARY KEY,
    trade_date TEXT NOT NULL,
    symbol TEXT NOT NULL,
    buyer_broker TEXT NOT NULL,
    seller_broker TEXT NOT NULL,
    qty INTEGER NOT NULL,
    price REAL NOT NULL,
    amount REAL NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notice_items (
    notice_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    published_at TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    body TEXT,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS collector_runs (
    run_id TEXT PRIMARY KEY,
    dataset TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    record_count INTEGER NOT NULL DEFAULT 0,
    error TEXT
);

CREATE TABLE IF NOT EXISTS strategy_runs (
    run_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    signal_count INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    error TEXT
);

CREATE TABLE IF NOT EXISTS signals (
    signal_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    signal_date TEXT NOT NULL,
    entry_window_start TEXT NOT NULL,
    entry_window_end TEXT NOT NULL,
    confidence REAL NOT NULL,
    thesis TEXT NOT NULL,
    expected_holding_days INTEGER NOT NULL,
    invalidation_rule TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS backtest_trades (
    trade_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    entry_date TEXT NOT NULL,
    exit_date TEXT NOT NULL,
    entry_price REAL NOT NULL,
    exit_price REAL NOT NULL,
    quantity INTEGER NOT NULL,
    gross_pnl REAL NOT NULL,
    net_pnl REAL NOT NULL,
    holding_days INTEGER NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS paper_positions (
    position_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    opened_at TEXT NOT NULL,
    status TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    entry_price REAL NOT NULL,
    current_price REAL,
    stop_price REAL,
    target_price REAL,
    thesis TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_intents (
    intent_id TEXT PRIMARY KEY,
    signal_id TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    qty INTEGER NOT NULL,
    price_band_low REAL NOT NULL,
    price_band_high REAL NOT NULL,
    valid_until TEXT NOT NULL,
    rationale TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);
"""


def _dump_json(value: dict) -> str:
    return json.dumps(value, sort_keys=True)


def _load_json(value: str | None) -> dict:
    if not value:
        return {}
    return json.loads(value)


class Database:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    def insert_raw_snapshot(self, snapshot: RawSnapshot) -> RawSnapshot:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO raw_snapshots (
                    snapshot_id, dataset, source, format, file_path, fingerprint,
                    captured_at, normalized_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot.snapshot_id,
                    snapshot.dataset,
                    snapshot.source,
                    snapshot.format,
                    snapshot.file_path,
                    snapshot.fingerprint,
                    snapshot.captured_at.isoformat(),
                    snapshot.normalized_at.isoformat() if snapshot.normalized_at else None,
                    _dump_json(snapshot.metadata),
                ),
            )
            row = conn.execute(
                "SELECT * FROM raw_snapshots WHERE fingerprint = ?",
                (snapshot.fingerprint,),
            ).fetchone()
        return self._raw_snapshot_from_row(row)

    def get_raw_snapshot(self, snapshot_id: str) -> RawSnapshot:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM raw_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()
        if row is None:
            raise KeyError(snapshot_id)
        return self._raw_snapshot_from_row(row)

    def list_pending_raw_snapshots(self, dataset: str | None = None) -> list[RawSnapshot]:
        query = "SELECT * FROM raw_snapshots WHERE normalized_at IS NULL"
        params: list[str] = []
        if dataset:
            query += " AND dataset = ?"
            params.append(dataset)
        query += " ORDER BY captured_at ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._raw_snapshot_from_row(row) for row in rows]

    def mark_raw_snapshot_normalized(self, snapshot_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE raw_snapshots SET normalized_at = ? WHERE snapshot_id = ?",
                (datetime.now(UTC).isoformat(), snapshot_id),
            )

    def upsert_daily_bars(self, bars: Iterable[DailyBar]) -> int:
        rows = list(bars)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO daily_bars (
                    trade_date, symbol, open, high, low, close, volume, adjusted_close, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(trade_date, symbol) DO UPDATE SET
                    open = excluded.open,
                    high = excluded.high,
                    low = excluded.low,
                    close = excluded.close,
                    volume = excluded.volume,
                    adjusted_close = excluded.adjusted_close,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        bar.trade_date.isoformat(),
                        bar.symbol,
                        bar.open,
                        bar.high,
                        bar.low,
                        bar.close,
                        bar.volume,
                        bar.adjusted_close,
                        _dump_json(bar.metadata),
                    )
                    for bar in rows
                ],
            )
        return len(rows)

    def list_daily_bars(self, symbol: str | None = None) -> list[DailyBar]:
        query = "SELECT * FROM daily_bars"
        params: list[str] = []
        if symbol:
            query += " WHERE symbol = ?"
            params.append(symbol)
        query += " ORDER BY trade_date ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._daily_bar_from_row(row) for row in rows]

    def latest_daily_bars_by_symbol(self) -> dict[str, DailyBar]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT d.*
                FROM daily_bars d
                JOIN (
                    SELECT symbol, MAX(trade_date) AS trade_date
                    FROM daily_bars
                    GROUP BY symbol
                ) latest
                ON d.symbol = latest.symbol AND d.trade_date = latest.trade_date
                """
            ).fetchall()
        return {row["symbol"]: self._daily_bar_from_row(row) for row in rows}

    def upsert_corporate_events(self, events: Iterable[CorporateEvent]) -> int:
        rows = list(events)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO corporate_events (
                    event_id, symbol, event_type, title, announced_date, record_date, ex_date,
                    value, source, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    symbol = excluded.symbol,
                    event_type = excluded.event_type,
                    title = excluded.title,
                    announced_date = excluded.announced_date,
                    record_date = excluded.record_date,
                    ex_date = excluded.ex_date,
                    value = excluded.value,
                    source = excluded.source,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        event.event_id,
                        event.symbol,
                        event.event_type,
                        event.title,
                        event.announced_date.isoformat() if event.announced_date else None,
                        event.record_date.isoformat() if event.record_date else None,
                        event.ex_date.isoformat() if event.ex_date else None,
                        event.value,
                        event.source,
                        _dump_json(event.metadata),
                    )
                    for event in rows
                ],
            )
        return len(rows)

    def list_corporate_events(self) -> list[CorporateEvent]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM corporate_events ORDER BY COALESCE(record_date, announced_date) ASC"
            ).fetchall()
        return [self._corporate_event_from_row(row) for row in rows]

    def upsert_sector_bars(self, bars: Iterable[SectorBar]) -> int:
        rows = list(bars)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO sector_bars (
                    trade_date, sector, open, high, low, close, volume, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(trade_date, sector) DO UPDATE SET
                    open = excluded.open,
                    high = excluded.high,
                    low = excluded.low,
                    close = excluded.close,
                    volume = excluded.volume,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        bar.trade_date.isoformat(),
                        bar.sector,
                        bar.open,
                        bar.high,
                        bar.low,
                        bar.close,
                        bar.volume,
                        _dump_json(bar.metadata),
                    )
                    for bar in rows
                ],
            )
        return len(rows)

    def list_sector_bars(self) -> list[SectorBar]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sector_bars ORDER BY trade_date ASC, sector ASC"
            ).fetchall()
        return [
            SectorBar(
                trade_date=date.fromisoformat(row["trade_date"]),
                sector=row["sector"],
                open=row["open"],
                high=row["high"],
                low=row["low"],
                close=row["close"],
                volume=row["volume"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def upsert_floorsheet_trades(self, trades: Iterable[FloorsheetTrade]) -> int:
        rows = list(trades)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO floorsheet_trades (
                    trade_id, trade_date, symbol, buyer_broker, seller_broker, qty,
                    price, amount, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(trade_id) DO UPDATE SET
                    trade_date = excluded.trade_date,
                    symbol = excluded.symbol,
                    buyer_broker = excluded.buyer_broker,
                    seller_broker = excluded.seller_broker,
                    qty = excluded.qty,
                    price = excluded.price,
                    amount = excluded.amount,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        trade.trade_id,
                        trade.trade_date.isoformat(),
                        trade.symbol,
                        trade.buyer_broker,
                        trade.seller_broker,
                        trade.qty,
                        trade.price,
                        trade.amount,
                        _dump_json(trade.metadata),
                    )
                    for trade in rows
                ],
            )
        return len(rows)

    def list_floorsheet_trades(self) -> list[FloorsheetTrade]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM floorsheet_trades ORDER BY trade_date ASC, trade_id ASC"
            ).fetchall()
        return [
            FloorsheetTrade(
                trade_id=row["trade_id"],
                trade_date=date.fromisoformat(row["trade_date"]),
                symbol=row["symbol"],
                buyer_broker=row["buyer_broker"],
                seller_broker=row["seller_broker"],
                qty=row["qty"],
                price=row["price"],
                amount=row["amount"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def upsert_notice_items(self, notices: Iterable[NoticeItem]) -> int:
        rows = list(notices)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO notice_items (
                    notice_id, source, published_at, title, url, body, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(notice_id) DO UPDATE SET
                    source = excluded.source,
                    published_at = excluded.published_at,
                    title = excluded.title,
                    url = excluded.url,
                    body = excluded.body,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        notice.notice_id,
                        notice.source,
                        notice.published_at.isoformat(),
                        notice.title,
                        notice.url,
                        notice.body,
                        _dump_json(notice.metadata),
                    )
                    for notice in rows
                ],
            )
        return len(rows)

    def list_notice_items(self) -> list[NoticeItem]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notice_items ORDER BY published_at ASC"
            ).fetchall()
        return [
            NoticeItem(
                notice_id=row["notice_id"],
                source=row["source"],
                published_at=datetime.fromisoformat(row["published_at"]),
                title=row["title"],
                url=row["url"],
                body=row["body"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def replace_signals(self, strategy_id: str, signal_date: date, signals: Iterable[Signal]) -> int:
        rows = list(signals)
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM signals WHERE strategy_id = ? AND signal_date = ?",
                (strategy_id, signal_date.isoformat()),
            )
            conn.executemany(
                """
                INSERT INTO signals (
                    signal_id, strategy_id, symbol, side, signal_date, entry_window_start,
                    entry_window_end, confidence, thesis, expected_holding_days,
                    invalidation_rule, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        signal.signal_id,
                        signal.strategy_id,
                        signal.symbol,
                        signal.side,
                        signal.signal_date.isoformat(),
                        signal.entry_window_start.isoformat(),
                        signal.entry_window_end.isoformat(),
                        signal.confidence,
                        signal.thesis,
                        signal.expected_holding_days,
                        signal.invalidation_rule,
                        _dump_json(signal.metadata),
                    )
                    for signal in rows
                ],
            )
        return len(rows)

    def list_signals(self, signal_date: date | None = None) -> list[Signal]:
        query = "SELECT * FROM signals"
        params: list[str] = []
        if signal_date:
            query += " WHERE signal_date = ?"
            params.append(signal_date.isoformat())
        query += " ORDER BY confidence DESC, symbol ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._signal_from_row(row) for row in rows]

    def replace_execution_intents(
        self,
        as_of: date,
        intents: Iterable[ExecutionIntent],
    ) -> int:
        rows = list(intents)
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM execution_intents WHERE date(created_at) = ?",
                (as_of.isoformat(),),
            )
            conn.executemany(
                """
                INSERT INTO execution_intents (
                    intent_id, signal_id, strategy_id, symbol, side, qty, price_band_low,
                    price_band_high, valid_until, rationale, status, created_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        intent.intent_id,
                        intent.signal_id,
                        intent.strategy_id,
                        intent.symbol,
                        intent.side,
                        intent.qty,
                        intent.price_band_low,
                        intent.price_band_high,
                        intent.valid_until.isoformat(),
                        intent.rationale,
                        intent.status,
                        intent.created_at.isoformat(),
                        _dump_json(intent.metadata),
                    )
                    for intent in rows
                ],
            )
        return len(rows)

    def list_execution_intents(self) -> list[ExecutionIntent]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM execution_intents ORDER BY created_at DESC, symbol ASC"
            ).fetchall()
        return [self._execution_intent_from_row(row) for row in rows]

    def _raw_snapshot_from_row(self, row: sqlite3.Row) -> RawSnapshot:
        return RawSnapshot(
            snapshot_id=row["snapshot_id"],
            dataset=row["dataset"],
            source=row["source"],
            format=row["format"],
            file_path=row["file_path"],
            fingerprint=row["fingerprint"],
            captured_at=datetime.fromisoformat(row["captured_at"]),
            normalized_at=datetime.fromisoformat(row["normalized_at"]) if row["normalized_at"] else None,
            metadata=_load_json(row["metadata_json"]),
        )

    def _daily_bar_from_row(self, row: sqlite3.Row) -> DailyBar:
        return DailyBar(
            trade_date=date.fromisoformat(row["trade_date"]),
            symbol=row["symbol"],
            open=row["open"],
            high=row["high"],
            low=row["low"],
            close=row["close"],
            volume=row["volume"],
            adjusted_close=row["adjusted_close"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _corporate_event_from_row(self, row: sqlite3.Row) -> CorporateEvent:
        return CorporateEvent(
            event_id=row["event_id"],
            symbol=row["symbol"],
            event_type=row["event_type"],
            title=row["title"],
            announced_date=date.fromisoformat(row["announced_date"]) if row["announced_date"] else None,
            record_date=date.fromisoformat(row["record_date"]) if row["record_date"] else None,
            ex_date=date.fromisoformat(row["ex_date"]) if row["ex_date"] else None,
            value=row["value"],
            source=row["source"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _signal_from_row(self, row: sqlite3.Row) -> Signal:
        return Signal(
            signal_id=row["signal_id"],
            strategy_id=row["strategy_id"],
            symbol=row["symbol"],
            side=row["side"],
            signal_date=date.fromisoformat(row["signal_date"]),
            entry_window_start=date.fromisoformat(row["entry_window_start"]),
            entry_window_end=date.fromisoformat(row["entry_window_end"]),
            confidence=row["confidence"],
            thesis=row["thesis"],
            expected_holding_days=row["expected_holding_days"],
            invalidation_rule=row["invalidation_rule"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _execution_intent_from_row(self, row: sqlite3.Row) -> ExecutionIntent:
        return ExecutionIntent(
            intent_id=row["intent_id"],
            signal_id=row["signal_id"],
            strategy_id=row["strategy_id"],
            symbol=row["symbol"],
            side=row["side"],
            qty=row["qty"],
            price_band_low=row["price_band_low"],
            price_band_high=row["price_band_high"],
            valid_until=date.fromisoformat(row["valid_until"]),
            rationale=row["rationale"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            metadata=_load_json(row["metadata_json"]),
        )
