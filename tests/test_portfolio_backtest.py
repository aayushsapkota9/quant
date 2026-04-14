from __future__ import annotations

from datetime import date

from quant.backtest.portfolio import PortfolioBacktester, evaluate_promotion
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import DailyBar, Signal


def test_portfolio_backtester_calculates_metrics_from_signals() -> None:
    bars = {
        "NABIL": [
            DailyBar(
                trade_date=date(2026, 4, 14),
                symbol="NABIL",
                open=500,
                high=505,
                low=495,
                close=500,
                volume=10_000,
                adjusted_close=500,
            ),
            DailyBar(
                trade_date=date(2026, 4, 15),
                symbol="NABIL",
                open=510,
                high=515,
                low=508,
                close=510,
                volume=10_000,
                adjusted_close=510,
            ),
            DailyBar(
                trade_date=date(2026, 4, 16),
                symbol="NABIL",
                open=525,
                high=530,
                low=520,
                close=525,
                volume=10_000,
                adjusted_close=525,
            ),
            DailyBar(
                trade_date=date(2026, 4, 17),
                symbol="NABIL",
                open=535,
                high=540,
                low=530,
                close=535,
                volume=10_000,
                adjusted_close=535,
            ),
        ]
    }
    signals = [
        Signal(
            strategy_id="pre-book-closure",
            symbol="NABIL",
            side="BUY",
            signal_date=date(2026, 4, 14),
            entry_window_start=date(2026, 4, 14),
            entry_window_end=date(2026, 4, 14),
            confidence=0.75,
            thesis="Dividend setup",
            expected_holding_days=2,
            invalidation_rule="n/a",
        )
    ]

    result = PortfolioBacktester(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    ).simulate_signals(
        strategy_id="pre-book-closure",
        signals=signals,
        bars_by_symbol=bars,
        starting_capital=100_000,
    )

    assert result.net_return > 0
    assert result.win_rate == 1.0
    assert result.profit_factor > 1.0
    assert result.metadata["trade_count"] == 1


def test_promotion_gate_reports_why_strategy_is_not_ready() -> None:
    bars = {
        "NABIL": [
            DailyBar(
                trade_date=date(2026, 4, 14),
                symbol="NABIL",
                open=500,
                high=505,
                low=495,
                close=500,
                volume=10_000,
                adjusted_close=500,
            ),
            DailyBar(
                trade_date=date(2026, 4, 15),
                symbol="NABIL",
                open=490,
                high=492,
                low=485,
                close=490,
                volume=10_000,
                adjusted_close=490,
            ),
            DailyBar(
                trade_date=date(2026, 4, 16),
                symbol="NABIL",
                open=480,
                high=485,
                low=475,
                close=480,
                volume=10_000,
                adjusted_close=480,
            ),
        ]
    }
    signals = [
        Signal(
            strategy_id="pre-book-closure",
            symbol="NABIL",
            side="BUY",
            signal_date=date(2026, 4, 14),
            entry_window_start=date(2026, 4, 14),
            entry_window_end=date(2026, 4, 14),
            confidence=0.5,
            thesis="Weak setup",
            expected_holding_days=1,
            invalidation_rule="n/a",
        )
    ]
    result = PortfolioBacktester(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    ).simulate_signals(
        strategy_id="pre-book-closure",
        signals=signals,
        bars_by_symbol=bars,
        starting_capital=100_000,
    )

    gate = evaluate_promotion(result, sample_count=1)

    assert gate.eligible is False
    assert any("sample" in reason.lower() for reason in gate.reasons)
