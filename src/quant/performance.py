from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, Sequence

from pydantic import BaseModel, Field

from quant.domain.models import DailyBar, Signal
from quant.storage.db import Database


class SignalPerformanceRow(BaseModel):
    strategy_id: str
    symbol: str
    signal_date: date
    entry_reference_date: date
    entry_reference_price: float
    latest_trade_date: date
    current_price: float
    price_change: float
    return_pct: float
    days_open: int
    thesis: str


class SignalPerformanceSummary(BaseModel):
    window_days: int
    total_signals: int
    priced_signals: int
    unavailable_signals: int
    avg_return_pct: float
    win_rate: float
    best_symbol: str | None = None
    best_return_pct: float | None = None
    worst_symbol: str | None = None
    worst_return_pct: float | None = None


class SignalPerformanceWindow(BaseModel):
    window_days: int
    start_date: date
    end_date: date
    summary: SignalPerformanceSummary
    rows: list[SignalPerformanceRow] = Field(default_factory=list)


class SignalPerformanceService:
    def build_windows_from_database(
        self,
        *,
        db: Database,
        as_of: date,
        window_days: Sequence[int] = (7, 30),
        strategy_id: str | None = None,
    ) -> list[SignalPerformanceWindow]:
        normalized_windows = _normalize_window_days(window_days)
        if not normalized_windows:
            return []

        start_date = as_of - timedelta(days=max(normalized_windows) - 1)
        signals = db.list_signals_between(start_date, as_of)
        if strategy_id:
            signals = [signal for signal in signals if signal.strategy_id == strategy_id]
        if not signals:
            return self.build_windows(
                as_of=as_of,
                signals=[],
                bars_by_symbol={},
                latest_bars={},
                window_days=normalized_windows,
            )

        symbols = {signal.symbol for signal in signals}
        min_entry_reference_date = min(signal.entry_window_start for signal in signals)
        bars_by_symbol = _group_bars(
            db.list_daily_bars_for_symbols(symbols, start_date=min_entry_reference_date)
        )
        latest_bars = db.latest_daily_bars_by_symbol(symbols)
        return self.build_windows(
            as_of=as_of,
            signals=signals,
            bars_by_symbol=bars_by_symbol,
            latest_bars=latest_bars,
            window_days=normalized_windows,
        )

    def build_windows(
        self,
        *,
        as_of: date,
        signals: Iterable[Signal],
        bars_by_symbol: dict[str, list[DailyBar]],
        latest_bars: dict[str, DailyBar],
        window_days: Sequence[int] = (7, 30),
    ) -> list[SignalPerformanceWindow]:
        normalized_windows = _normalize_window_days(window_days)
        relevant_signals = [signal for signal in signals if signal.signal_date <= as_of]

        priced_rows: dict[str, SignalPerformanceRow] = {}
        for signal in relevant_signals:
            row = self._build_row(
                signal=signal,
                bars=sorted(bars_by_symbol.get(signal.symbol, []), key=lambda bar: bar.trade_date),
                latest_bar=latest_bars.get(signal.symbol),
            )
            if row is not None:
                priced_rows[signal.signal_id] = row

        windows: list[SignalPerformanceWindow] = []
        for days in normalized_windows:
            start_date = as_of - timedelta(days=days - 1)
            window_signals = [
                signal for signal in relevant_signals if start_date <= signal.signal_date <= as_of
            ]
            rows = [
                priced_rows[signal.signal_id]
                for signal in window_signals
                if signal.signal_id in priced_rows
            ]
            rows.sort(key=lambda row: (row.signal_date, row.return_pct, row.symbol), reverse=True)
            summary = self._summarize(days=days, total_signals=len(window_signals), rows=rows)
            windows.append(
                SignalPerformanceWindow(
                    window_days=days,
                    start_date=start_date,
                    end_date=as_of,
                    summary=summary,
                    rows=rows,
                )
            )
        return windows

    def _build_row(
        self,
        *,
        signal: Signal,
        bars: list[DailyBar],
        latest_bar: DailyBar | None,
    ) -> SignalPerformanceRow | None:
        if latest_bar is None:
            return None
        entry_bar = next(
            (bar for bar in bars if bar.trade_date >= signal.entry_window_start),
            None,
        )
        if entry_bar is None:
            return None

        price_change = round(latest_bar.close - entry_bar.close, 6)
        return_pct = round(price_change / entry_bar.close, 6) if entry_bar.close else 0.0
        return SignalPerformanceRow(
            strategy_id=signal.strategy_id,
            symbol=signal.symbol,
            signal_date=signal.signal_date,
            entry_reference_date=entry_bar.trade_date,
            entry_reference_price=entry_bar.close,
            latest_trade_date=latest_bar.trade_date,
            current_price=latest_bar.close,
            price_change=price_change,
            return_pct=return_pct,
            days_open=max((latest_bar.trade_date - signal.signal_date).days, 0),
            thesis=signal.thesis,
        )

    def _summarize(
        self,
        *,
        days: int,
        total_signals: int,
        rows: list[SignalPerformanceRow],
    ) -> SignalPerformanceSummary:
        if not rows:
            return SignalPerformanceSummary(
                window_days=days,
                total_signals=total_signals,
                priced_signals=0,
                unavailable_signals=total_signals,
                avg_return_pct=0.0,
                win_rate=0.0,
            )

        best_row = max(rows, key=lambda row: (row.return_pct, row.signal_date, row.symbol))
        worst_row = min(rows, key=lambda row: (row.return_pct, row.signal_date, row.symbol))
        return SignalPerformanceSummary(
            window_days=days,
            total_signals=total_signals,
            priced_signals=len(rows),
            unavailable_signals=total_signals - len(rows),
            avg_return_pct=round(sum(row.return_pct for row in rows) / len(rows), 6),
            win_rate=round(sum(1 for row in rows if row.return_pct > 0) / len(rows), 6),
            best_symbol=best_row.symbol,
            best_return_pct=best_row.return_pct,
            worst_symbol=worst_row.symbol,
            worst_return_pct=worst_row.return_pct,
        )


def _normalize_window_days(window_days: Sequence[int]) -> tuple[int, ...]:
    return tuple(sorted({days for days in window_days if days > 0}))


def _group_bars(bars: Iterable[DailyBar]) -> dict[str, list[DailyBar]]:
    grouped: dict[str, list[DailyBar]] = {}
    for bar in bars:
        grouped.setdefault(bar.symbol, []).append(bar)
    return grouped
