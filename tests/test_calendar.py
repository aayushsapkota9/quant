from __future__ import annotations

from datetime import date

from quant.domain.calendar import NepalTradingCalendar


def test_add_business_days_skips_weekends_and_holidays() -> None:
    calendar = NepalTradingCalendar(holidays={date(2026, 4, 15)})

    assert calendar.add_business_days(date(2026, 4, 13), 2) == date(2026, 4, 16)


def test_can_sell_only_after_t_plus_two_settlement() -> None:
    calendar = NepalTradingCalendar(holidays={date(2026, 4, 15)})

    buy_date = date(2026, 4, 14)

    assert calendar.can_sell_on(buy_date, date(2026, 4, 16)) is False
    assert calendar.can_sell_on(buy_date, date(2026, 4, 17)) is True
