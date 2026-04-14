from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Iterable
from uuid import uuid4

from quant.domain.models import (
    AIAnnotation,
    AuctionItem,
    BacktestRun,
    CatalystMatch,
    CatalystPattern,
    CorporateEvent,
    DailyBar,
    DynamicFactorWeight,
    EquityCurvePoint,
    ExecutionIntent,
    FactorSnapshot,
    FactorPerformanceWindow,
    FloorsheetTrade,
    BrokerFlowDaily,
    IngestionWatermark,
    NewsItem,
    NoticeItem,
    OptimizationRun,
    OptimizationTrial,
    ProviderBatch,
    ProvenanceCheck,
    RawSnapshot,
    SectorProfile,
    SectorBar,
    Signal,
    SignalReleaseStatus,
    Symbol,
    BacktestTrade,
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

CREATE TABLE IF NOT EXISTS broker_flow_daily (
    trade_date TEXT NOT NULL,
    symbol TEXT NOT NULL,
    total_qty INTEGER NOT NULL,
    turnover REAL NOT NULL,
    dominant_broker TEXT,
    dominant_net_qty INTEGER NOT NULL,
    top_buyer_broker TEXT,
    top_buyer_qty INTEGER NOT NULL,
    top_seller_broker TEXT,
    top_seller_qty INTEGER NOT NULL,
    accumulation_score REAL NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (trade_date, symbol)
);

CREATE TABLE IF NOT EXISTS auction_items (
    auction_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    company_name TEXT NOT NULL,
    share_type TEXT NOT NULL,
    units INTEGER NOT NULL,
    auction_price REAL NOT NULL,
    opening_date TEXT,
    closing_date TEXT,
    status TEXT NOT NULL,
    source TEXT NOT NULL,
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

CREATE TABLE IF NOT EXISTS news_items (
    news_id TEXT PRIMARY KEY,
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
    run_id TEXT,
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

CREATE TABLE IF NOT EXISTS backtest_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    from_date TEXT NOT NULL,
    to_date TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    portfolio_model TEXT NOT NULL,
    capital REAL NOT NULL,
    benchmark_symbol TEXT,
    status TEXT NOT NULL,
    summary_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS equity_curve_points (
    run_id TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    equity REAL NOT NULL,
    cash REAL NOT NULL,
    exposure REAL NOT NULL,
    benchmark_value REAL,
    drawdown REAL NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (run_id, trade_date)
);

CREATE TABLE IF NOT EXISTS factor_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    as_of TEXT NOT NULL,
    symbol TEXT NOT NULL,
    factor_name TEXT NOT NULL,
    factor_value REAL NOT NULL,
    factor_label TEXT,
    source TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_watermarks (
    dataset TEXT NOT NULL,
    provider TEXT NOT NULL,
    cursor_value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (dataset, provider)
);

CREATE TABLE IF NOT EXISTS provider_batches (
    batch_id TEXT PRIMARY KEY,
    dataset TEXT NOT NULL,
    provider TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    record_count INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS optimization_runs (
    run_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    from_date TEXT NOT NULL,
    to_date TEXT NOT NULL,
    capital REAL NOT NULL,
    portfolio_model TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    parameter_grid_json TEXT NOT NULL,
    best_parameters_json TEXT NOT NULL,
    summary_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS optimization_trials (
    trial_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    parameters_json TEXT NOT NULL,
    rank INTEGER NOT NULL,
    score REAL NOT NULL,
    summary_json TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sector_profiles (
    as_of TEXT NOT NULL,
    sector TEXT NOT NULL,
    volatility_score REAL NOT NULL,
    turnover_score REAL NOT NULL,
    gap_score REAL NOT NULL,
    holding_decay_score REAL NOT NULL,
    entry_window_shift_days INTEGER NOT NULL,
    holding_period_bias_days INTEGER NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (as_of, sector)
);

CREATE TABLE IF NOT EXISTS factor_performance_windows (
    window_id TEXT PRIMARY KEY,
    as_of TEXT NOT NULL,
    factor_name TEXT NOT NULL,
    window_days INTEGER NOT NULL,
    predictive_score REAL NOT NULL,
    sector TEXT,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dynamic_factor_weights (
    weight_id TEXT PRIMARY KEY,
    as_of TEXT NOT NULL,
    factor_name TEXT NOT NULL,
    weight REAL NOT NULL,
    window_days INTEGER NOT NULL,
    sector TEXT,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_annotations (
    annotation_id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL,
    item_type TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    annotated_at TEXT NOT NULL,
    symbol TEXT,
    impact_direction TEXT NOT NULL,
    impact_magnitude TEXT NOT NULL,
    impact_horizon TEXT NOT NULL,
    confidence REAL NOT NULL,
    catalyst_tags_json TEXT NOT NULL,
    reasoning_summary TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    UNIQUE(content_hash, provider, model, prompt_version, schema_version)
);

CREATE TABLE IF NOT EXISTS catalyst_patterns (
    pattern_id TEXT PRIMARY KEY,
    tag TEXT NOT NULL,
    sample_count INTEGER NOT NULL,
    win_rate REAL NOT NULL,
    avg_return REAL NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS catalyst_matches (
    match_id TEXT PRIMARY KEY,
    annotation_id TEXT NOT NULL,
    pattern_id TEXT NOT NULL,
    symbol TEXT,
    match_score REAL NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS provenance_checks (
    check_id TEXT PRIMARY KEY,
    signal_id TEXT NOT NULL,
    as_of TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    summary_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS signal_release_status (
    signal_id TEXT NOT NULL,
    as_of TEXT NOT NULL,
    status TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    PRIMARY KEY (signal_id, as_of)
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
            self._ensure_column(conn, table="backtest_trades", column="run_id", column_type="TEXT")

    def _ensure_column(
        self,
        conn: sqlite3.Connection,
        *,
        table: str,
        column: str,
        column_type: str,
    ) -> None:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        if any(row["name"] == column for row in rows):
            return
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")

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

    def insert_collector_run(
        self,
        *,
        dataset: str,
        source: str,
        status: str,
        record_count: int = 0,
        error: str | None = None,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
    ) -> str:
        run_id = str(uuid4())
        started = started_at or datetime.now(UTC)
        finished = finished_at or datetime.now(UTC)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO collector_runs (
                    run_id, dataset, source, status, started_at, finished_at, record_count, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    dataset,
                    source,
                    status,
                    started.isoformat(),
                    finished.isoformat(),
                    record_count,
                    error,
                ),
            )
        return run_id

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

    def upsert_symbols(self, symbols: Iterable[Symbol]) -> int:
        rows = list(symbols)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO symbols (
                    symbol, name, sector, instrument_type, is_active, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    name = excluded.name,
                    sector = excluded.sector,
                    instrument_type = excluded.instrument_type,
                    is_active = excluded.is_active,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        symbol.symbol,
                        symbol.name,
                        symbol.sector,
                        symbol.instrument_type,
                        1 if symbol.is_active else 0,
                        _dump_json(symbol.metadata),
                    )
                    for symbol in rows
                ],
            )
        return len(rows)

    def list_symbols(self) -> list[Symbol]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM symbols ORDER BY symbol ASC"
            ).fetchall()
        return [
            Symbol(
                symbol=row["symbol"],
                name=row["name"],
                sector=row["sector"],
                instrument_type=row["instrument_type"],
                is_active=bool(row["is_active"]),
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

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

    def list_daily_bars_for_symbols(
        self,
        symbols: Iterable[str],
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[DailyBar]:
        symbol_list = sorted(set(symbols))
        if not symbol_list:
            return []
        placeholders = ", ".join("?" for _ in symbol_list)
        query = f"SELECT * FROM daily_bars WHERE symbol IN ({placeholders})"
        params: list[str] = list(symbol_list)
        if start_date:
            query += " AND trade_date >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND trade_date <= ?"
            params.append(end_date.isoformat())
        query += " ORDER BY symbol ASC, trade_date ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._daily_bar_from_row(row) for row in rows]

    def latest_daily_bars_by_symbol(self, symbols: Iterable[str] | None = None) -> dict[str, DailyBar]:
        symbol_list = sorted(set(symbols)) if symbols is not None else None
        if symbol_list == []:
            return {}
        latest_filters = ""
        params: list[str] = []
        if symbol_list is not None:
            placeholders = ", ".join("?" for _ in symbol_list)
            latest_filters = f"WHERE symbol IN ({placeholders})"
            params.extend(symbol_list)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT d.*
                FROM daily_bars d
                JOIN (
                    SELECT symbol, MAX(trade_date) AS trade_date
                    FROM daily_bars
                    {latest_filters}
                    GROUP BY symbol
                ) latest
                ON d.symbol = latest.symbol AND d.trade_date = latest.trade_date
                ORDER BY d.symbol ASC
                """,
                params,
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

    def upsert_broker_flow_daily(self, flows: Iterable[BrokerFlowDaily]) -> int:
        rows = list(flows)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO broker_flow_daily (
                    trade_date, symbol, total_qty, turnover, dominant_broker, dominant_net_qty,
                    top_buyer_broker, top_buyer_qty, top_seller_broker, top_seller_qty,
                    accumulation_score, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(trade_date, symbol) DO UPDATE SET
                    total_qty = excluded.total_qty,
                    turnover = excluded.turnover,
                    dominant_broker = excluded.dominant_broker,
                    dominant_net_qty = excluded.dominant_net_qty,
                    top_buyer_broker = excluded.top_buyer_broker,
                    top_buyer_qty = excluded.top_buyer_qty,
                    top_seller_broker = excluded.top_seller_broker,
                    top_seller_qty = excluded.top_seller_qty,
                    accumulation_score = excluded.accumulation_score,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        flow.trade_date.isoformat(),
                        flow.symbol,
                        flow.total_qty,
                        flow.turnover,
                        flow.dominant_broker,
                        flow.dominant_net_qty,
                        flow.top_buyer_broker,
                        flow.top_buyer_qty,
                        flow.top_seller_broker,
                        flow.top_seller_qty,
                        flow.accumulation_score,
                        _dump_json(flow.metadata),
                    )
                    for flow in rows
                ],
            )
        return len(rows)

    def list_broker_flow_daily(
        self,
        *,
        symbol: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[BrokerFlowDaily]:
        query = "SELECT * FROM broker_flow_daily WHERE 1 = 1"
        params: list[str] = []
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        if start_date:
            query += " AND trade_date >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND trade_date <= ?"
            params.append(end_date.isoformat())
        query += " ORDER BY trade_date ASC, symbol ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            BrokerFlowDaily(
                trade_date=date.fromisoformat(row["trade_date"]),
                symbol=row["symbol"],
                total_qty=row["total_qty"],
                turnover=row["turnover"],
                dominant_broker=row["dominant_broker"],
                dominant_net_qty=row["dominant_net_qty"],
                top_buyer_broker=row["top_buyer_broker"],
                top_buyer_qty=row["top_buyer_qty"],
                top_seller_broker=row["top_seller_broker"],
                top_seller_qty=row["top_seller_qty"],
                accumulation_score=row["accumulation_score"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def upsert_auction_items(self, items: Iterable[AuctionItem]) -> int:
        rows = list(items)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO auction_items (
                    auction_id, symbol, company_name, share_type, units, auction_price,
                    opening_date, closing_date, status, source, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(auction_id) DO UPDATE SET
                    symbol = excluded.symbol,
                    company_name = excluded.company_name,
                    share_type = excluded.share_type,
                    units = excluded.units,
                    auction_price = excluded.auction_price,
                    opening_date = excluded.opening_date,
                    closing_date = excluded.closing_date,
                    status = excluded.status,
                    source = excluded.source,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        item.auction_id,
                        item.symbol,
                        item.company_name,
                        item.share_type,
                        item.units,
                        item.auction_price,
                        item.opening_date.isoformat() if item.opening_date else None,
                        item.closing_date.isoformat() if item.closing_date else None,
                        item.status,
                        item.source,
                        _dump_json(item.metadata),
                    )
                    for item in rows
                ],
            )
        return len(rows)

    def list_auction_items(self) -> list[AuctionItem]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM auction_items ORDER BY COALESCE(closing_date, opening_date) ASC, symbol ASC"
            ).fetchall()
        return [
            AuctionItem(
                auction_id=row["auction_id"],
                symbol=row["symbol"],
                company_name=row["company_name"],
                share_type=row["share_type"],
                units=row["units"],
                auction_price=row["auction_price"],
                opening_date=date.fromisoformat(row["opening_date"]) if row["opening_date"] else None,
                closing_date=date.fromisoformat(row["closing_date"]) if row["closing_date"] else None,
                status=row["status"],
                source=row["source"],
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

    def upsert_news_items(self, items: Iterable[NewsItem]) -> int:
        rows = list(items)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO news_items (
                    news_id, source, published_at, title, url, body, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(news_id) DO UPDATE SET
                    source = excluded.source,
                    published_at = excluded.published_at,
                    title = excluded.title,
                    url = excluded.url,
                    body = excluded.body,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        item.news_id,
                        item.source,
                        item.published_at.isoformat(),
                        item.title,
                        item.url,
                        item.body,
                        _dump_json(item.metadata),
                    )
                    for item in rows
                ],
            )
        return len(rows)

    def list_news_items(self) -> list[NewsItem]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM news_items ORDER BY published_at ASC, title ASC"
            ).fetchall()
        return [
            NewsItem(
                news_id=row["news_id"],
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

    def list_signals_between(self, start_date: date, end_date: date) -> list[Signal]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM signals
                WHERE signal_date >= ? AND signal_date <= ?
                ORDER BY signal_date DESC, confidence DESC, symbol ASC
                """,
                (start_date.isoformat(), end_date.isoformat()),
            ).fetchall()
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

    def upsert_backtest_run(self, run: BacktestRun) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO backtest_runs (
                    run_id, started_at, finished_at, from_date, to_date, strategy_id,
                    portfolio_model, capital, benchmark_symbol, status, summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    started_at = excluded.started_at,
                    finished_at = excluded.finished_at,
                    from_date = excluded.from_date,
                    to_date = excluded.to_date,
                    strategy_id = excluded.strategy_id,
                    portfolio_model = excluded.portfolio_model,
                    capital = excluded.capital,
                    benchmark_symbol = excluded.benchmark_symbol,
                    status = excluded.status,
                    summary_json = excluded.summary_json
                """,
                (
                    run.run_id,
                    run.started_at.isoformat(),
                    run.finished_at.isoformat() if run.finished_at else None,
                    run.from_date.isoformat(),
                    run.to_date.isoformat(),
                    run.strategy_id,
                    run.portfolio_model,
                    run.capital,
                    run.benchmark_symbol,
                    run.status,
                    _dump_json(run.summary),
                ),
            )

    def list_backtest_runs(self) -> list[BacktestRun]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM backtest_runs ORDER BY started_at DESC"
            ).fetchall()
        return [
            BacktestRun(
                run_id=row["run_id"],
                started_at=datetime.fromisoformat(row["started_at"]),
                finished_at=datetime.fromisoformat(row["finished_at"]) if row["finished_at"] else None,
                from_date=date.fromisoformat(row["from_date"]),
                to_date=date.fromisoformat(row["to_date"]),
                strategy_id=row["strategy_id"],
                portfolio_model=row["portfolio_model"],
                capital=row["capital"],
                benchmark_symbol=row["benchmark_symbol"],
                status=row["status"],
                summary=_load_json(row["summary_json"]),
            )
            for row in rows
        ]

    def replace_backtest_trades(
        self,
        run_id: str,
        trades: Iterable[BacktestTrade],
    ) -> int:
        rows = list(trades)
        with self.connect() as conn:
            conn.execute("DELETE FROM backtest_trades WHERE run_id = ?", (run_id,))
            conn.executemany(
                """
                INSERT INTO backtest_trades (
                    trade_id, run_id, strategy_id, symbol, entry_date, exit_date, entry_price,
                    exit_price, quantity, gross_pnl, net_pnl, holding_days, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        trade.trade_id,
                        run_id,
                        trade.strategy_id,
                        trade.symbol,
                        trade.entry_date.isoformat(),
                        trade.exit_date.isoformat(),
                        trade.entry_price,
                        trade.exit_price,
                        trade.quantity,
                        trade.gross_pnl,
                        trade.net_pnl,
                        trade.holding_days,
                        _dump_json(trade.metadata),
                    )
                    for trade in rows
                ],
            )
        return len(rows)

    def list_backtest_trades(self, run_id: str | None = None) -> list[BacktestTrade]:
        query = "SELECT * FROM backtest_trades"
        params: list[str] = []
        if run_id:
            query += " WHERE run_id = ?"
            params.append(run_id)
        query += " ORDER BY entry_date ASC, symbol ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            BacktestTrade(
                trade_id=row["trade_id"],
                run_id=row["run_id"],
                strategy_id=row["strategy_id"],
                symbol=row["symbol"],
                entry_date=date.fromisoformat(row["entry_date"]),
                exit_date=date.fromisoformat(row["exit_date"]),
                entry_price=row["entry_price"],
                exit_price=row["exit_price"],
                quantity=row["quantity"],
                gross_pnl=row["gross_pnl"],
                net_pnl=row["net_pnl"],
                holding_days=row["holding_days"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def replace_equity_curve_points(self, run_id: str, points: Iterable[EquityCurvePoint]) -> int:
        rows = list(points)
        with self.connect() as conn:
            conn.execute("DELETE FROM equity_curve_points WHERE run_id = ?", (run_id,))
            conn.executemany(
                """
                INSERT INTO equity_curve_points (
                    run_id, trade_date, equity, cash, exposure, benchmark_value, drawdown, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        point.trade_date.isoformat(),
                        point.equity,
                        point.cash,
                        point.exposure,
                        point.benchmark_value,
                        point.drawdown,
                        _dump_json(point.metadata),
                    )
                    for point in rows
                ],
            )
        return len(rows)

    def list_equity_curve_points(self, run_id: str) -> list[EquityCurvePoint]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM equity_curve_points WHERE run_id = ? ORDER BY trade_date ASC",
                (run_id,),
            ).fetchall()
        return [
            EquityCurvePoint(
                run_id=row["run_id"],
                trade_date=date.fromisoformat(row["trade_date"]),
                equity=row["equity"],
                cash=row["cash"],
                exposure=row["exposure"],
                benchmark_value=row["benchmark_value"],
                drawdown=row["drawdown"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def replace_factor_snapshots(
        self,
        *,
        as_of: date,
        factor_name: str,
        snapshots: Iterable[FactorSnapshot],
    ) -> int:
        rows = list(snapshots)
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM factor_snapshots WHERE as_of = ? AND factor_name = ?",
                (as_of.isoformat(), factor_name),
            )
            conn.executemany(
                """
                INSERT INTO factor_snapshots (
                    snapshot_id, as_of, symbol, factor_name, factor_value, factor_label, source, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot.snapshot_id,
                        snapshot.as_of.isoformat(),
                        snapshot.symbol,
                        snapshot.factor_name,
                        snapshot.factor_value,
                        snapshot.factor_label,
                        snapshot.source,
                        _dump_json(snapshot.metadata),
                    )
                    for snapshot in rows
                ],
            )
        return len(rows)

    def list_factor_snapshots(
        self,
        *,
        as_of: date | None = None,
        factor_name: str | None = None,
        symbol: str | None = None,
    ) -> list[FactorSnapshot]:
        query = "SELECT * FROM factor_snapshots WHERE 1 = 1"
        params: list[str] = []
        if as_of:
            query += " AND as_of = ?"
            params.append(as_of.isoformat())
        if factor_name:
            query += " AND factor_name = ?"
            params.append(factor_name)
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        query += " ORDER BY factor_name ASC, factor_value DESC, symbol ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            FactorSnapshot(
                snapshot_id=row["snapshot_id"],
                as_of=date.fromisoformat(row["as_of"]),
                symbol=row["symbol"],
                factor_name=row["factor_name"],
                factor_value=row["factor_value"],
                factor_label=row["factor_label"],
                source=row["source"],
                metadata=_load_json(row["metadata_json"]),
            )
            for row in rows
        ]

    def upsert_ingestion_watermark(
        self,
        *,
        dataset: str,
        provider: str,
        cursor_value: str,
        updated_at: datetime,
        metadata: dict | None = None,
    ) -> IngestionWatermark:
        watermark = IngestionWatermark(
            dataset=dataset,
            provider=provider,
            cursor_value=cursor_value,
            updated_at=updated_at,
            metadata=metadata or {},
        )
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_watermarks (
                    dataset, provider, cursor_value, updated_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(dataset, provider) DO UPDATE SET
                    cursor_value = excluded.cursor_value,
                    updated_at = excluded.updated_at,
                    metadata_json = excluded.metadata_json
                """,
                (
                    watermark.dataset,
                    watermark.provider,
                    watermark.cursor_value,
                    watermark.updated_at.isoformat(),
                    _dump_json(watermark.metadata),
                ),
            )
        return watermark

    def get_ingestion_watermark(self, dataset: str, provider: str) -> IngestionWatermark | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM ingestion_watermarks WHERE dataset = ? AND provider = ?",
                (dataset, provider),
            ).fetchone()
        return self._ingestion_watermark_from_row(row) if row else None

    def list_ingestion_watermarks(
        self,
        *,
        dataset: str | None = None,
        provider: str | None = None,
    ) -> list[IngestionWatermark]:
        query = "SELECT * FROM ingestion_watermarks WHERE 1 = 1"
        params: list[str] = []
        if dataset:
            query += " AND dataset = ?"
            params.append(dataset)
        if provider:
            query += " AND provider = ?"
            params.append(provider)
        query += " ORDER BY dataset ASC, provider ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._ingestion_watermark_from_row(row) for row in rows]

    def upsert_provider_batch(
        self,
        *,
        dataset: str,
        provider: str,
        started_at: datetime,
        finished_at: datetime | None,
        status: str,
        record_count: int,
        metadata: dict | None = None,
        batch_id: str | None = None,
    ) -> ProviderBatch:
        batch = ProviderBatch(
            batch_id=batch_id or str(uuid4()),
            dataset=dataset,
            provider=provider,
            started_at=started_at,
            finished_at=finished_at,
            status=status,
            record_count=record_count,
            metadata=metadata or {},
        )
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO provider_batches (
                    batch_id, dataset, provider, started_at, finished_at, status, record_count, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(batch_id) DO UPDATE SET
                    dataset = excluded.dataset,
                    provider = excluded.provider,
                    started_at = excluded.started_at,
                    finished_at = excluded.finished_at,
                    status = excluded.status,
                    record_count = excluded.record_count,
                    metadata_json = excluded.metadata_json
                """,
                (
                    batch.batch_id,
                    batch.dataset,
                    batch.provider,
                    batch.started_at.isoformat(),
                    batch.finished_at.isoformat() if batch.finished_at else None,
                    batch.status,
                    batch.record_count,
                    _dump_json(batch.metadata),
                ),
            )
        return batch

    def list_provider_batches(
        self,
        *,
        dataset: str | None = None,
        provider: str | None = None,
    ) -> list[ProviderBatch]:
        query = "SELECT * FROM provider_batches WHERE 1 = 1"
        params: list[str] = []
        if dataset:
            query += " AND dataset = ?"
            params.append(dataset)
        if provider:
            query += " AND provider = ?"
            params.append(provider)
        query += " ORDER BY started_at DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._provider_batch_from_row(row) for row in rows]

    def upsert_optimization_run(self, run: OptimizationRun) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO optimization_runs (
                    run_id, strategy_id, from_date, to_date, capital, portfolio_model,
                    started_at, finished_at, status, parameter_grid_json, best_parameters_json, summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    strategy_id = excluded.strategy_id,
                    from_date = excluded.from_date,
                    to_date = excluded.to_date,
                    capital = excluded.capital,
                    portfolio_model = excluded.portfolio_model,
                    started_at = excluded.started_at,
                    finished_at = excluded.finished_at,
                    status = excluded.status,
                    parameter_grid_json = excluded.parameter_grid_json,
                    best_parameters_json = excluded.best_parameters_json,
                    summary_json = excluded.summary_json
                """,
                (
                    run.run_id,
                    run.strategy_id,
                    run.from_date.isoformat(),
                    run.to_date.isoformat(),
                    run.capital,
                    run.portfolio_model,
                    run.started_at.isoformat(),
                    run.finished_at.isoformat() if run.finished_at else None,
                    run.status,
                    _dump_json(run.parameter_grid),
                    _dump_json(run.best_parameters),
                    _dump_json(run.summary),
                ),
            )

    def list_optimization_runs(self) -> list[OptimizationRun]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM optimization_runs ORDER BY started_at DESC").fetchall()
        return [self._optimization_run_from_row(row) for row in rows]

    def replace_optimization_trials(self, run_id: str, trials: Iterable[OptimizationTrial]) -> int:
        rows = list(trials)
        with self.connect() as conn:
            conn.execute("DELETE FROM optimization_trials WHERE run_id = ?", (run_id,))
            conn.executemany(
                """
                INSERT INTO optimization_trials (
                    trial_id, run_id, strategy_id, parameters_json, rank, score, summary_json, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        trial.trial_id,
                        run_id,
                        trial.strategy_id,
                        _dump_json(trial.parameters),
                        trial.rank,
                        trial.score,
                        _dump_json(trial.summary),
                        _dump_json(trial.metadata),
                    )
                    for trial in rows
                ],
            )
        return len(rows)

    def list_optimization_trials(self, run_id: str) -> list[OptimizationTrial]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM optimization_trials WHERE run_id = ? ORDER BY rank ASC, score DESC",
                (run_id,),
            ).fetchall()
        return [self._optimization_trial_from_row(row) for row in rows]

    def replace_sector_profiles(self, profiles: Iterable[SectorProfile]) -> int:
        rows = list(profiles)
        if not rows:
            return 0
        as_of_values = sorted({row.as_of.isoformat() for row in rows})
        with self.connect() as conn:
            for as_of in as_of_values:
                conn.execute("DELETE FROM sector_profiles WHERE as_of = ?", (as_of,))
            conn.executemany(
                """
                INSERT INTO sector_profiles (
                    as_of, sector, volatility_score, turnover_score, gap_score,
                    holding_decay_score, entry_window_shift_days, holding_period_bias_days, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        profile.as_of.isoformat(),
                        profile.sector,
                        profile.volatility_score,
                        profile.turnover_score,
                        profile.gap_score,
                        profile.holding_decay_score,
                        profile.entry_window_shift_days,
                        profile.holding_period_bias_days,
                        _dump_json(profile.metadata),
                    )
                    for profile in rows
                ],
            )
        return len(rows)

    def list_sector_profiles(self, *, as_of: date | None = None) -> list[SectorProfile]:
        query = "SELECT * FROM sector_profiles"
        params: list[str] = []
        if as_of:
            query += " WHERE as_of = ?"
            params.append(as_of.isoformat())
        query += " ORDER BY as_of DESC, sector ASC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._sector_profile_from_row(row) for row in rows]

    def replace_factor_performance_windows(self, *, as_of: date, windows: Iterable[FactorPerformanceWindow]) -> int:
        rows = list(windows)
        with self.connect() as conn:
            conn.execute("DELETE FROM factor_performance_windows WHERE as_of = ?", (as_of.isoformat(),))
            conn.executemany(
                """
                INSERT INTO factor_performance_windows (
                    window_id, as_of, factor_name, window_days, predictive_score, sector, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        window.window_id,
                        window.as_of.isoformat(),
                        window.factor_name,
                        window.window_days,
                        window.predictive_score,
                        window.sector,
                        _dump_json(window.metadata),
                    )
                    for window in rows
                ],
            )
        return len(rows)

    def list_factor_performance_windows(self, *, as_of: date | None = None) -> list[FactorPerformanceWindow]:
        query = "SELECT * FROM factor_performance_windows"
        params: list[str] = []
        if as_of:
            query += " WHERE as_of = ?"
            params.append(as_of.isoformat())
        query += " ORDER BY as_of DESC, predictive_score DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._factor_performance_window_from_row(row) for row in rows]

    def replace_dynamic_factor_weights(self, *, as_of: date, weights: Iterable[DynamicFactorWeight]) -> int:
        rows = list(weights)
        with self.connect() as conn:
            conn.execute("DELETE FROM dynamic_factor_weights WHERE as_of = ?", (as_of.isoformat(),))
            conn.executemany(
                """
                INSERT INTO dynamic_factor_weights (
                    weight_id, as_of, factor_name, weight, window_days, sector, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        weight.weight_id,
                        weight.as_of.isoformat(),
                        weight.factor_name,
                        weight.weight,
                        weight.window_days,
                        weight.sector,
                        _dump_json(weight.metadata),
                    )
                    for weight in rows
                ],
            )
        return len(rows)

    def list_dynamic_factor_weights(self, *, as_of: date | None = None) -> list[DynamicFactorWeight]:
        query = "SELECT * FROM dynamic_factor_weights"
        params: list[str] = []
        if as_of:
            query += " WHERE as_of = ?"
            params.append(as_of.isoformat())
        query += " ORDER BY as_of DESC, weight DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._dynamic_factor_weight_from_row(row) for row in rows]

    def upsert_ai_annotations(self, annotations: Iterable[AIAnnotation]) -> int:
        rows = list(annotations)
        if not rows:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO ai_annotations (
                    annotation_id, item_id, item_type, provider, model, prompt_version, schema_version,
                    content_hash, annotated_at, symbol, impact_direction, impact_magnitude,
                    impact_horizon, confidence, catalyst_tags_json, reasoning_summary, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(content_hash, provider, model, prompt_version, schema_version) DO UPDATE SET
                    item_id = excluded.item_id,
                    item_type = excluded.item_type,
                    annotated_at = excluded.annotated_at,
                    symbol = excluded.symbol,
                    impact_direction = excluded.impact_direction,
                    impact_magnitude = excluded.impact_magnitude,
                    impact_horizon = excluded.impact_horizon,
                    confidence = excluded.confidence,
                    catalyst_tags_json = excluded.catalyst_tags_json,
                    reasoning_summary = excluded.reasoning_summary,
                    metadata_json = excluded.metadata_json
                """,
                [
                    (
                        annotation.annotation_id,
                        annotation.item_id,
                        annotation.item_type,
                        annotation.provider,
                        annotation.model,
                        annotation.prompt_version,
                        annotation.schema_version,
                        annotation.content_hash,
                        annotation.annotated_at.isoformat(),
                        annotation.symbol,
                        annotation.impact_direction,
                        annotation.impact_magnitude,
                        annotation.impact_horizon,
                        annotation.confidence,
                        _dump_json({"values": annotation.catalyst_tags}),
                        annotation.reasoning_summary,
                        _dump_json(annotation.metadata),
                    )
                    for annotation in rows
                ],
            )
        return len(rows)

    def list_ai_annotations(
        self,
        *,
        item_id: str | None = None,
        symbol: str | None = None,
    ) -> list[AIAnnotation]:
        query = "SELECT * FROM ai_annotations WHERE 1 = 1"
        params: list[str] = []
        if item_id:
            query += " AND item_id = ?"
            params.append(item_id)
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        query += " ORDER BY annotated_at DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._ai_annotation_from_row(row) for row in rows]

    def replace_catalyst_patterns(self, patterns: Iterable[CatalystPattern]) -> int:
        rows = list(patterns)
        with self.connect() as conn:
            conn.execute("DELETE FROM catalyst_patterns")
            conn.executemany(
                """
                INSERT INTO catalyst_patterns (
                    pattern_id, tag, sample_count, win_rate, avg_return, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        pattern.pattern_id,
                        pattern.tag,
                        pattern.sample_count,
                        pattern.win_rate,
                        pattern.avg_return,
                        _dump_json(pattern.metadata),
                    )
                    for pattern in rows
                ],
            )
        return len(rows)

    def list_catalyst_patterns(self) -> list[CatalystPattern]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM catalyst_patterns ORDER BY sample_count DESC, tag ASC").fetchall()
        return [self._catalyst_pattern_from_row(row) for row in rows]

    def replace_catalyst_matches(self, matches: Iterable[CatalystMatch]) -> int:
        rows = list(matches)
        with self.connect() as conn:
            conn.execute("DELETE FROM catalyst_matches")
            conn.executemany(
                """
                INSERT INTO catalyst_matches (
                    match_id, annotation_id, pattern_id, symbol, match_score, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        match.match_id,
                        match.annotation_id,
                        match.pattern_id,
                        match.symbol,
                        match.match_score,
                        _dump_json(match.metadata),
                    )
                    for match in rows
                ],
            )
        return len(rows)

    def list_catalyst_matches(self) -> list[CatalystMatch]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM catalyst_matches ORDER BY match_score DESC").fetchall()
        return [self._catalyst_match_from_row(row) for row in rows]

    def upsert_provenance_check(
        self,
        *,
        signal_id: str,
        as_of: date,
        status: str,
        summary: dict | None = None,
        created_at: datetime | None = None,
        check_id: str | None = None,
    ) -> ProvenanceCheck:
        check = ProvenanceCheck(
            check_id=check_id or str(uuid4()),
            signal_id=signal_id,
            as_of=as_of,
            status=status,
            created_at=created_at or datetime.now(UTC),
            summary=summary or {},
        )
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO provenance_checks (
                    check_id, signal_id, as_of, status, created_at, summary_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(check_id) DO UPDATE SET
                    signal_id = excluded.signal_id,
                    as_of = excluded.as_of,
                    status = excluded.status,
                    created_at = excluded.created_at,
                    summary_json = excluded.summary_json
                """,
                (
                    check.check_id,
                    check.signal_id,
                    check.as_of.isoformat(),
                    check.status,
                    check.created_at.isoformat(),
                    _dump_json(check.summary),
                ),
            )
        return check

    def list_provenance_checks(self, *, signal_id: str | None = None) -> list[ProvenanceCheck]:
        query = "SELECT * FROM provenance_checks"
        params: list[str] = []
        if signal_id:
            query += " WHERE signal_id = ?"
            params.append(signal_id)
        query += " ORDER BY created_at DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._provenance_check_from_row(row) for row in rows]

    def upsert_signal_release_status(self, status_row: SignalReleaseStatus) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO signal_release_status (
                    signal_id, as_of, status, policy_version, updated_at, summary_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(signal_id, as_of) DO UPDATE SET
                    status = excluded.status,
                    policy_version = excluded.policy_version,
                    updated_at = excluded.updated_at,
                    summary_json = excluded.summary_json
                """,
                (
                    status_row.signal_id,
                    status_row.as_of.isoformat(),
                    status_row.status,
                    status_row.policy_version,
                    status_row.updated_at.isoformat(),
                    _dump_json(status_row.summary),
                ),
            )

    def list_signal_release_statuses(self) -> list[SignalReleaseStatus]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM signal_release_status ORDER BY updated_at DESC, signal_id ASC"
            ).fetchall()
        return [self._signal_release_status_from_row(row) for row in rows]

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

    def _ingestion_watermark_from_row(self, row: sqlite3.Row) -> IngestionWatermark:
        return IngestionWatermark(
            dataset=row["dataset"],
            provider=row["provider"],
            cursor_value=row["cursor_value"],
            updated_at=datetime.fromisoformat(row["updated_at"]),
            metadata=_load_json(row["metadata_json"]),
        )

    def _provider_batch_from_row(self, row: sqlite3.Row) -> ProviderBatch:
        return ProviderBatch(
            batch_id=row["batch_id"],
            dataset=row["dataset"],
            provider=row["provider"],
            started_at=datetime.fromisoformat(row["started_at"]),
            finished_at=datetime.fromisoformat(row["finished_at"]) if row["finished_at"] else None,
            status=row["status"],
            record_count=row["record_count"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _optimization_run_from_row(self, row: sqlite3.Row) -> OptimizationRun:
        return OptimizationRun(
            run_id=row["run_id"],
            strategy_id=row["strategy_id"],
            from_date=date.fromisoformat(row["from_date"]),
            to_date=date.fromisoformat(row["to_date"]),
            capital=row["capital"],
            portfolio_model=row["portfolio_model"],
            started_at=datetime.fromisoformat(row["started_at"]),
            finished_at=datetime.fromisoformat(row["finished_at"]) if row["finished_at"] else None,
            status=row["status"],
            parameter_grid=_load_json(row["parameter_grid_json"]),
            best_parameters=_load_json(row["best_parameters_json"]),
            summary=_load_json(row["summary_json"]),
        )

    def _optimization_trial_from_row(self, row: sqlite3.Row) -> OptimizationTrial:
        return OptimizationTrial(
            trial_id=row["trial_id"],
            run_id=row["run_id"],
            strategy_id=row["strategy_id"],
            parameters=_load_json(row["parameters_json"]),
            rank=row["rank"],
            score=row["score"],
            summary=_load_json(row["summary_json"]),
            metadata=_load_json(row["metadata_json"]),
        )

    def _sector_profile_from_row(self, row: sqlite3.Row) -> SectorProfile:
        return SectorProfile(
            as_of=date.fromisoformat(row["as_of"]),
            sector=row["sector"],
            volatility_score=row["volatility_score"],
            turnover_score=row["turnover_score"],
            gap_score=row["gap_score"],
            holding_decay_score=row["holding_decay_score"],
            entry_window_shift_days=row["entry_window_shift_days"],
            holding_period_bias_days=row["holding_period_bias_days"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _factor_performance_window_from_row(self, row: sqlite3.Row) -> FactorPerformanceWindow:
        return FactorPerformanceWindow(
            window_id=row["window_id"],
            as_of=date.fromisoformat(row["as_of"]),
            factor_name=row["factor_name"],
            window_days=row["window_days"],
            predictive_score=row["predictive_score"],
            sector=row["sector"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _dynamic_factor_weight_from_row(self, row: sqlite3.Row) -> DynamicFactorWeight:
        return DynamicFactorWeight(
            weight_id=row["weight_id"],
            as_of=date.fromisoformat(row["as_of"]),
            factor_name=row["factor_name"],
            weight=row["weight"],
            window_days=row["window_days"],
            sector=row["sector"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _ai_annotation_from_row(self, row: sqlite3.Row) -> AIAnnotation:
        return AIAnnotation(
            annotation_id=row["annotation_id"],
            item_id=row["item_id"],
            item_type=row["item_type"],
            provider=row["provider"],
            model=row["model"],
            prompt_version=row["prompt_version"],
            schema_version=row["schema_version"],
            content_hash=row["content_hash"],
            annotated_at=datetime.fromisoformat(row["annotated_at"]),
            symbol=row["symbol"],
            impact_direction=row["impact_direction"],
            impact_magnitude=row["impact_magnitude"],
            impact_horizon=row["impact_horizon"],
            confidence=row["confidence"],
            catalyst_tags=list((_load_json(row["catalyst_tags_json"]) or {}).get("values") or []),
            reasoning_summary=row["reasoning_summary"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _catalyst_pattern_from_row(self, row: sqlite3.Row) -> CatalystPattern:
        return CatalystPattern(
            pattern_id=row["pattern_id"],
            tag=row["tag"],
            sample_count=row["sample_count"],
            win_rate=row["win_rate"],
            avg_return=row["avg_return"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _catalyst_match_from_row(self, row: sqlite3.Row) -> CatalystMatch:
        return CatalystMatch(
            match_id=row["match_id"],
            annotation_id=row["annotation_id"],
            pattern_id=row["pattern_id"],
            symbol=row["symbol"],
            match_score=row["match_score"],
            metadata=_load_json(row["metadata_json"]),
        )

    def _provenance_check_from_row(self, row: sqlite3.Row) -> ProvenanceCheck:
        return ProvenanceCheck(
            check_id=row["check_id"],
            signal_id=row["signal_id"],
            as_of=date.fromisoformat(row["as_of"]),
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            summary=_load_json(row["summary_json"]),
        )

    def _signal_release_status_from_row(self, row: sqlite3.Row) -> SignalReleaseStatus:
        return SignalReleaseStatus(
            signal_id=row["signal_id"],
            as_of=date.fromisoformat(row["as_of"]),
            status=row["status"],
            policy_version=row["policy_version"],
            updated_at=datetime.fromisoformat(row["updated_at"]),
            summary=_load_json(row["summary_json"]),
        )
