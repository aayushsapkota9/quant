from __future__ import annotations

from datetime import date

from quant.domain.models import CorporateEvent, DailyBar
from quant.strategies.pre_book_closure import PreBookClosureStrategy


def test_pre_book_closure_generates_buy_signal_for_qualified_event() -> None:
    strategy = PreBookClosureStrategy()
    bars = [
        DailyBar(
            trade_date=date(2026, 4, 14),
            symbol="NABIL",
            open=500,
            high=505,
            low=495,
            close=500,
            volume=20_000,
            adjusted_close=500,
        )
    ]
    events = [
        CorporateEvent(
            event_id="evt-1",
            symbol="NABIL",
            event_type="CASH_DIVIDEND",
            title="35% cash dividend",
            announced_date=date(2026, 4, 1),
            record_date=date(2026, 4, 22),
            ex_date=None,
            value=35.0,
            source="fixtures",
            metadata={"dividend_yield": 0.07},
        )
    ]

    signals = strategy.generate_signals(
        as_of=date(2026, 4, 14),
        daily_bars=bars,
        corporate_events=events,
    )

    assert len(signals) == 1
    assert signals[0].symbol == "NABIL"
    assert signals[0].side == "BUY"
    assert signals[0].expected_holding_days == 6
    assert "dividend" in signals[0].thesis.lower()
