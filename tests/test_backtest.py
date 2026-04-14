from __future__ import annotations

from datetime import date

from quant.backtest.engine import BacktestEngine, PlannedTrade
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import DailyBar


def test_backtest_defers_exit_until_t_plus_two() -> None:
    bars = [
        DailyBar(
            trade_date=date(2026, 4, 14),
            symbol="NABIL",
            open=100,
            high=101,
            low=99,
            close=100,
            volume=1_000,
            adjusted_close=100,
        ),
        DailyBar(
            trade_date=date(2026, 4, 15),
            symbol="NABIL",
            open=102,
            high=103,
            low=101,
            close=102,
            volume=1_000,
            adjusted_close=102,
        ),
        DailyBar(
            trade_date=date(2026, 4, 16),
            symbol="NABIL",
            open=105,
            high=106,
            low=104,
            close=105,
            volume=1_000,
            adjusted_close=105,
        ),
    ]

    engine = BacktestEngine(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    )

    result = engine.simulate_trade(
        PlannedTrade(
            symbol="NABIL",
            entry_date=date(2026, 4, 14),
            exit_date=date(2026, 4, 15),
            quantity=100,
            requested_entry_price=100,
            requested_exit_price=102,
        ),
        bars,
    )

    assert result.exit_date == date(2026, 4, 16)


def test_backtest_caps_buy_fill_at_upper_price_band() -> None:
    engine = BacktestEngine(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    )

    fill = engine.apply_price_band(
        requested_price=120,
        previous_close=100,
        side="BUY",
    )

    assert fill == 110
