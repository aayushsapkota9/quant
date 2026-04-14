from __future__ import annotations

from datetime import date
from typing import Iterable

from pydantic import BaseModel, Field

from quant.domain.sectors import canonicalize_sector
from quant.domain.models import DailyBar, SectorBar, Symbol


class SectorRotationSector(BaseModel):
    sector: str
    latest_trade_date: date
    latest_close: float
    short_return_pct: float
    medium_return_pct: float
    return_score: float
    leadership_label: str


class SectorRotationStock(BaseModel):
    symbol: str
    sector: str
    latest_trade_date: date
    latest_close: float
    short_return_pct: float
    medium_return_pct: float
    return_score: float


class SectorRotationSnapshot(BaseModel):
    as_of: date
    short_window: int
    medium_window: int
    leading_sectors: list[SectorRotationSector] = Field(default_factory=list)
    stock_leaders: dict[str, list[SectorRotationStock]] = Field(default_factory=dict)


class SectorRotationService:
    def build_snapshot(
        self,
        *,
        as_of: date,
        sector_bars: Iterable[SectorBar],
        daily_bars: Iterable[DailyBar],
        symbols: Iterable[Symbol],
        short_window: int = 5,
        medium_window: int = 20,
        top_sectors: int = 3,
        top_stocks: int = 3,
    ) -> SectorRotationSnapshot:
        short_window = max(short_window, 1)
        medium_window = max(medium_window, short_window)

        sector_histories = _group_sector_bars(sector_bars=sector_bars, as_of=as_of)
        sector_rows = [
            row
            for sector, bars in sector_histories.items()
            if (row := _build_sector_row(sector=sector, bars=bars, short_window=short_window, medium_window=medium_window))
            is not None
        ]
        sector_rows.sort(key=lambda row: (row.return_score, row.short_return_pct, row.sector), reverse=True)
        leading_sectors = sector_rows[:top_sectors]

        symbol_sector_map = _build_symbol_sector_map(symbols=symbols, daily_bars=daily_bars)
        stock_histories = _group_daily_bars(daily_bars=daily_bars, as_of=as_of)
        stock_leaders: dict[str, list[SectorRotationStock]] = {}
        leading_sector_names = {sector.sector for sector in leading_sectors}
        for sector_name in leading_sector_names:
            candidates: list[SectorRotationStock] = []
            for symbol, bars in stock_histories.items():
                if symbol_sector_map.get(symbol) != sector_name:
                    continue
                stock = _build_stock_row(
                    symbol=symbol,
                    sector=sector_name,
                    bars=bars,
                    short_window=short_window,
                    medium_window=medium_window,
                )
                if stock is not None:
                    candidates.append(stock)
            candidates.sort(key=lambda stock: (stock.return_score, stock.short_return_pct, stock.symbol), reverse=True)
            stock_leaders[sector_name] = candidates[:top_stocks]

        return SectorRotationSnapshot(
            as_of=as_of,
            short_window=short_window,
            medium_window=medium_window,
            leading_sectors=leading_sectors,
            stock_leaders=stock_leaders,
        )


def _group_sector_bars(*, sector_bars: Iterable[SectorBar], as_of: date) -> dict[str, list[SectorBar]]:
    grouped: dict[str, list[SectorBar]] = {}
    for bar in sector_bars:
        if bar.trade_date > as_of:
            continue
        grouped.setdefault(bar.sector.upper(), []).append(bar)
    for bars in grouped.values():
        bars.sort(key=lambda item: item.trade_date)
    return grouped


def _group_daily_bars(*, daily_bars: Iterable[DailyBar], as_of: date) -> dict[str, list[DailyBar]]:
    grouped: dict[str, list[DailyBar]] = {}
    for bar in daily_bars:
        if bar.trade_date > as_of:
            continue
        grouped.setdefault(bar.symbol.upper(), []).append(bar)
    for bars in grouped.values():
        bars.sort(key=lambda item: item.trade_date)
    return grouped


def _build_symbol_sector_map(*, symbols: Iterable[Symbol], daily_bars: Iterable[DailyBar]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for symbol in symbols:
        if symbol.sector:
            mapping[symbol.symbol.upper()] = canonicalize_sector(symbol.sector) or symbol.sector.upper()
    for bar in daily_bars:
        if bar.symbol.upper() in mapping:
            continue
        sector = canonicalize_sector(str(bar.metadata.get("sector", "")).strip())
        if sector:
            mapping[bar.symbol.upper()] = sector
    return mapping


def _build_sector_row(
    *,
    sector: str,
    bars: list[SectorBar],
    short_window: int,
    medium_window: int,
) -> SectorRotationSector | None:
    latest_bar = _latest_bar(bars)
    short_return = _window_return_pct(bars, short_window)
    medium_return = _window_return_pct(bars, medium_window)
    if latest_bar is None or short_return is None or medium_return is None:
        return None
    return SectorRotationSector(
        sector=sector,
        latest_trade_date=latest_bar.trade_date,
        latest_close=latest_bar.close,
        short_return_pct=short_return,
        medium_return_pct=medium_return,
        return_score=_return_score(short_return, medium_return),
        leadership_label=_leadership_label(short_return, medium_return),
    )


def _build_stock_row(
    *,
    symbol: str,
    sector: str,
    bars: list[DailyBar],
    short_window: int,
    medium_window: int,
) -> SectorRotationStock | None:
    latest_bar = _latest_bar(bars)
    short_return = _window_return_pct(bars, short_window)
    medium_return = _window_return_pct(bars, medium_window)
    if latest_bar is None or short_return is None or medium_return is None:
        return None
    return SectorRotationStock(
        symbol=symbol,
        sector=sector,
        latest_trade_date=latest_bar.trade_date,
        latest_close=latest_bar.close,
        short_return_pct=short_return,
        medium_return_pct=medium_return,
        return_score=_return_score(short_return, medium_return),
    )


def _window_return_pct(bars: list[DailyBar] | list[SectorBar], window: int) -> float | None:
    if len(bars) < window:
        return None
    latest_bar = bars[-1]
    reference_bar = bars[-window]
    if reference_bar.close == 0:
        return None
    return round((latest_bar.close / reference_bar.close) - 1, 6)


def _latest_bar(bars: list[DailyBar] | list[SectorBar]) -> DailyBar | SectorBar | None:
    if not bars:
        return None
    return bars[-1]


def _return_score(short_return: float, medium_return: float) -> float:
    return round((short_return * 0.65) + (medium_return * 0.35), 6)


def _leadership_label(short_return: float, medium_return: float) -> str:
    if short_return > 0 and medium_return > 0:
        return "LEADING"
    if short_return > 0:
        return "IMPROVING"
    return "LAGGING"
