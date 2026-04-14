from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel

from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import DailyBar


@dataclass(slots=True)
class PlannedTrade:
    symbol: str
    entry_date: date
    exit_date: date
    quantity: int
    requested_entry_price: float
    requested_exit_price: float


class SimulatedTrade(BaseModel):
    symbol: str
    entry_date: date
    exit_date: date
    entry_price: float
    exit_price: float
    quantity: int
    gross_profit: float
    net_profit: float


class BacktestEngine:
    def __init__(self, calendar: NepalTradingCalendar, costs: NepseCostModel) -> None:
        self.calendar = calendar
        self.costs = costs

    def apply_price_band(self, *, requested_price: float, previous_close: float, side: str) -> float:
        upper_limit = previous_close * 1.10
        lower_limit = previous_close * 0.90
        if side.upper() == "BUY":
            return round(min(requested_price, upper_limit), 2)
        return round(max(requested_price, lower_limit), 2)

    def simulate_trade(self, trade: PlannedTrade, bars: list[DailyBar]) -> SimulatedTrade:
        bars_by_date = {bar.trade_date: bar for bar in sorted(bars, key=lambda item: item.trade_date)}
        ordered_dates = sorted(bars_by_date)

        entry_bar = bars_by_date[trade.entry_date]
        entry_index = ordered_dates.index(trade.entry_date)
        entry_previous_close = bars_by_date[ordered_dates[entry_index - 1]].close if entry_index > 0 else entry_bar.close
        entry_price = self.apply_price_band(
            requested_price=trade.requested_entry_price,
            previous_close=entry_previous_close,
            side="BUY",
        )

        earliest_exit = self.calendar.add_business_days(trade.entry_date, 2)
        target_exit = max(trade.exit_date, earliest_exit)
        exit_date = min(day for day in ordered_dates if day >= target_exit)
        exit_bar = bars_by_date[exit_date]
        exit_index = ordered_dates.index(exit_date)
        exit_previous_close = bars_by_date[ordered_dates[exit_index - 1]].close if exit_index > 0 else exit_bar.close
        exit_price = self.apply_price_band(
            requested_price=trade.requested_exit_price,
            previous_close=exit_previous_close,
            side="SELL",
        )

        buy_amount = entry_price * trade.quantity
        sell_amount = exit_price * trade.quantity
        cost_result = self.costs.round_trip(
            buy_amount=buy_amount,
            sell_amount=sell_amount,
            holding_days=(exit_date - trade.entry_date).days,
        )
        return SimulatedTrade(
            symbol=trade.symbol,
            entry_date=trade.entry_date,
            exit_date=exit_date,
            entry_price=entry_price,
            exit_price=exit_price,
            quantity=trade.quantity,
            gross_profit=cost_result.gross_profit,
            net_profit=cost_result.net_profit,
        )
