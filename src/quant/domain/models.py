from __future__ import annotations

from datetime import UTC, date, datetime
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


class BrokerFlowDaily(BaseModel):
    trade_date: date
    symbol: str
    total_qty: int
    turnover: float
    dominant_broker: str | None = None
    dominant_net_qty: int = 0
    top_buyer_broker: str | None = None
    top_buyer_qty: int = 0
    top_seller_broker: str | None = None
    top_seller_qty: int = 0
    accumulation_score: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class AuctionItem(BaseModel):
    auction_id: str
    symbol: str
    company_name: str
    share_type: str
    units: int
    auction_price: float
    opening_date: date | None = None
    closing_date: date | None = None
    status: str
    source: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class NoticeItem(BaseModel):
    notice_id: str
    source: str
    published_at: datetime
    title: str
    url: str
    body: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NewsItem(BaseModel):
    news_id: str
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
    run_id: str | None = None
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


class BacktestRun(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    started_at: datetime
    finished_at: datetime | None = None
    from_date: date
    to_date: date
    strategy_id: str
    portfolio_model: str
    capital: float
    benchmark_symbol: str | None = None
    status: str = "COMPLETED"
    summary: dict[str, Any] = Field(default_factory=dict)


class EquityCurvePoint(BaseModel):
    run_id: str
    trade_date: date
    equity: float
    cash: float
    exposure: float
    benchmark_value: float | None = None
    drawdown: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class FactorSnapshot(BaseModel):
    snapshot_id: str = Field(default_factory=lambda: str(uuid4()))
    as_of: date
    symbol: str
    factor_name: str
    factor_value: float
    factor_label: str | None = None
    source: str = "computed"
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestionWatermark(BaseModel):
    dataset: str
    provider: str
    cursor_value: str
    updated_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderBatch(BaseModel):
    batch_id: str = Field(default_factory=lambda: str(uuid4()))
    dataset: str
    provider: str
    started_at: datetime
    finished_at: datetime | None = None
    status: str
    record_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class OptimizationRun(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    strategy_id: str
    from_date: date
    to_date: date
    capital: float
    portfolio_model: str
    started_at: datetime
    finished_at: datetime | None = None
    status: str = "COMPLETED"
    parameter_grid: dict[str, list[Any]] = Field(default_factory=dict)
    best_parameters: dict[str, Any] = Field(default_factory=dict)
    summary: dict[str, Any] = Field(default_factory=dict)


class OptimizationTrial(BaseModel):
    trial_id: str = Field(default_factory=lambda: str(uuid4()))
    run_id: str
    strategy_id: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    rank: int = 0
    score: float = 0.0
    summary: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SectorProfile(BaseModel):
    as_of: date
    sector: str
    volatility_score: float = 0.0
    turnover_score: float = 0.0
    gap_score: float = 0.0
    holding_decay_score: float = 0.0
    entry_window_shift_days: int = 0
    holding_period_bias_days: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class FactorPerformanceWindow(BaseModel):
    window_id: str = Field(default_factory=lambda: str(uuid4()))
    as_of: date
    factor_name: str
    window_days: int
    predictive_score: float
    sector: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DynamicFactorWeight(BaseModel):
    weight_id: str = Field(default_factory=lambda: str(uuid4()))
    as_of: date
    factor_name: str
    weight: float
    window_days: int
    sector: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AIAnnotation(BaseModel):
    annotation_id: str = Field(default_factory=lambda: str(uuid4()))
    item_id: str
    item_type: str
    provider: str
    model: str
    prompt_version: str
    schema_version: str
    content_hash: str
    annotated_at: datetime
    symbol: str | None = None
    impact_direction: str
    impact_magnitude: str
    impact_horizon: str
    confidence: float
    catalyst_tags: list[str] = Field(default_factory=list)
    reasoning_summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class CatalystPattern(BaseModel):
    pattern_id: str = Field(default_factory=lambda: str(uuid4()))
    tag: str
    sample_count: int
    win_rate: float
    avg_return: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class CatalystMatch(BaseModel):
    match_id: str = Field(default_factory=lambda: str(uuid4()))
    annotation_id: str
    pattern_id: str
    symbol: str | None = None
    match_score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProvenanceCheck(BaseModel):
    check_id: str = Field(default_factory=lambda: str(uuid4()))
    signal_id: str
    as_of: date
    status: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    summary: dict[str, Any] = Field(default_factory=dict)


class SignalReleaseStatus(BaseModel):
    signal_id: str
    as_of: date
    status: str
    policy_version: str = "v1"
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    summary: dict[str, Any] = Field(default_factory=dict)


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
