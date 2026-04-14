from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from quant.domain.models import BacktestResult, CorporateEvent, DailyBar, Signal


class Strategy(ABC):
    strategy_id: str

    @abstractmethod
    def prepare_dataset(
        self,
        *,
        daily_bars: list[DailyBar],
        corporate_events: list[CorporateEvent],
    ) -> dict:
        raise NotImplementedError

    @abstractmethod
    def generate_signals(
        self,
        *,
        as_of: date,
        daily_bars: list[DailyBar],
        corporate_events: list[CorporateEvent],
    ) -> list[Signal]:
        raise NotImplementedError

    @abstractmethod
    def simulate(self, *, as_of: date, daily_bars: list[DailyBar], corporate_events: list[CorporateEvent]) -> BacktestResult:
        raise NotImplementedError

    @abstractmethod
    def summarize(self, signals: list[Signal]) -> str:
        raise NotImplementedError
