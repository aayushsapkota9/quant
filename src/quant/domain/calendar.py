from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta


@dataclass(slots=True)
class NepalTradingCalendar:
    holidays: set[date] = field(default_factory=set)
    weekend_days: set[int] = field(default_factory=lambda: {5, 6})

    def is_business_day(self, day: date) -> bool:
        return day.weekday() not in self.weekend_days and day not in self.holidays

    def add_business_days(self, start: date, days: int) -> date:
        current = start
        added = 0
        while added < days:
            current += timedelta(days=1)
            if self.is_business_day(current):
                added += 1
        return current

    def next_business_day(self, current: date) -> date:
        day = current
        while not self.is_business_day(day):
            day += timedelta(days=1)
        return day

    def can_sell_on(self, buy_date: date, sell_date: date) -> bool:
        settlement_date = self.add_business_days(buy_date, 2)
        return sell_date >= settlement_date
