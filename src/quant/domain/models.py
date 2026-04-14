from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class Symbol(BaseModel):
    symbol: str
    name: str | None = None
    sector: str | None = None
    instrument_type: str = "EQUITY"
    is_active: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class DailyBar(BaseModel):
    trade_date: date
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    adjusted_close: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SectorBar(BaseModel):
    trade_date: date
    sector: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class CorporateEvent(BaseModel):
    event_id: str
    symbol: str
    event_type: str
    title: str
    announced_date: date | None = None
    record_date: date | None = None
    ex_date: date | None = None
    value: float | None = None
    source: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class FloorsheetTrade(BaseModel):
    trade_id: str
    trade_date: date
    symbol: str
    buyer_broker: str
    seller_broker: str
    qty: int
    price: float
    amount: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class NoticeItem(BaseModel):
    notice_id: str
    source: str
    published_at: datetime
    title: str
    url: str
    body: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RawSnapshot(BaseModel):
    snapshot_id: str
    dataset: str
    source: str
    format: str
    file_path: str
    fingerprint: str
    captured_at: datetime
    normalized_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Signal(BaseModel):
    signal_id: str = Field(default_factory=lambda: str(uuid4()))
    strategy_id: str
    symbol: str
    side: str
    signal_date: date
    entry_window_start: date
    entry_window_end: date
    confidence: float
    thesis: str
    expected_holding_days: int
    invalidation_rule: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class BacktestTrade(BaseModel):
    trade_id: str = Field(default_factory=lambda: str(uuid4()))
    strategy_id: str
    symbol: str
    entry_date: date
    exit_date: date
    entry_price: float
    exit_price: float
    quantity: int
    gross_pnl: float
    net_pnl: float
    holding_days: int
    metadata: dict[str, Any] = Field(default_factory=dict)


class PaperPosition(BaseModel):
    position_id: str = Field(default_factory=lambda: str(uuid4()))
    strategy_id: str
    symbol: str
    opened_at: datetime
    status: str
    quantity: int
    entry_price: float
    current_price: float | None = None
    stop_price: float | None = None
    target_price: float | None = None
    thesis: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExecutionIntent(BaseModel):
    intent_id: str = Field(default_factory=lambda: str(uuid4()))
    signal_id: str
    strategy_id: str
    symbol: str
    side: str
    qty: int
    price_band_low: float
    price_band_high: float
    valid_until: date
    rationale: str
    status: str = "PENDING"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BacktestResult(BaseModel):
    strategy_id: str
    period: str
    net_return: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    expectancy: float
    turnover: float
    metadata: dict[str, Any] = Field(default_factory=dict)
