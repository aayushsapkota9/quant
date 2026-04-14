from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from quant.domain.models import BacktestResult, CorporateEvent, DailyBar, Signal


class Strategy(ABC):
    strategy_id: str

    def __init__(self, *, parameters: dict | None = None, sector_profile_resolver=None) -> None:
        self.parameters = parameters or {}
        self.sector_profile_resolver = sector_profile_resolver

    def _parameter(self, name: str, default):
        return self.parameters.get(name, default)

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
