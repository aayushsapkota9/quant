from __future__ import annotations

from datetime import date

from quant.domain.models import CorporateEvent, DailyBar
from quant.strategies.bonus_adjustment import BonusAdjustmentStrategy
from quant.strategies.lock_in_expiry import LockInExpiryStrategy
from quant.strategies.rights_dislocation import RightsDislocationStrategy


def test_bonus_adjustment_strategy_flags_discount_to_theoretical_price() -> None:
    strategy = BonusAdjustmentStrategy()
    bars = [
        DailyBar(
            trade_date=date(2026, 4, 14),
            symbol="NABIL",
            open=330,
            high=335,
            low=325,
            close=330,
            volume=20_000,
            adjusted_close=330,
        )
    ]
    events = [
        CorporateEvent(
            event_id="bonus-1",
            symbol="NABIL",
            event_type="BONUS_ADJUSTMENT",
            title="20% bonus adjustment",
            announced_date=date(2026, 4, 13),
            record_date=date(2026, 4, 14),
            ex_date=date(2026, 4, 14),
            value=None,
            source="fixtures",
            metadata={"bonus_rate": 0.20, "reference_close": 420},
        )
    ]

    signals = strategy.generate_signals(
        as_of=date(2026, 4, 14),
        daily_bars=bars,
        corporate_events=events,
    )

    assert len(signals) == 1
    assert signals[0].side == "BUY"
    assert signals[0].symbol == "NABIL"


def test_rights_dislocation_strategy_detects_discounted_rights_value() -> None:
    strategy = RightsDislocationStrategy()
    bars = [
        DailyBar(
            trade_date=date(2026, 4, 14),
            symbol="NABIL",
            open=400,
            high=405,
            low=395,
            close=400,
            volume=20_000,
            adjusted_close=400,
        )
    ]
    events = [
        CorporateEvent(
            event_id="rights-1",
            symbol="NABIL",
            event_type="RIGHTS_OPEN",
            title="1:1 rights open",
            announced_date=date(2026, 4, 10),
            record_date=date(2026, 4, 20),
            ex_date=None,
            value=100,
            source="fixtures",
            metadata={"rights_ratio": 1.0, "traded_right_price": 120},
        )
    ]

    signals = strategy.generate_signals(
        as_of=date(2026, 4, 14),
        daily_bars=bars,
        corporate_events=events,
    )

    assert len(signals) == 1
    assert signals[0].side == "BUY"
    assert "rights" in signals[0].thesis.lower()


def test_lock_in_expiry_strategy_warns_before_supply_shock() -> None:
    strategy = LockInExpiryStrategy()
    bars = [
        DailyBar(
            trade_date=date(2026, 4, 14),
            symbol="HYDRO1",
            open=240,
            high=245,
            low=238,
            close=240,
            volume=50_000,
            adjusted_close=240,
        )
    ]
    events = [
        CorporateEvent(
            event_id="lock-1",
            symbol="HYDRO1",
            event_type="LOCK_IN_EXPIRY",
            title="Promoter lock-in expiry",
            announced_date=date(2026, 4, 1),
            record_date=date(2026, 5, 1),
            ex_date=None,
            value=None,
            source="fixtures",
            metadata={"locked_shares": 1_000_000},
        )
    ]

    signals = strategy.generate_signals(
        as_of=date(2026, 4, 14),
        daily_bars=bars,
        corporate_events=events,
    )

    assert len(signals) == 1
    assert signals[0].side == "SELL"
    assert signals[0].symbol == "HYDRO1"
