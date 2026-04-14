from __future__ import annotations

from pydantic import BaseModel


class RoundTripResult(BaseModel):
    buy_cost: float
    sell_cost: float
    capital_gains_tax: float
    gross_profit: float
    net_profit: float


class NepseCostModel:
    sebon_rate: float = 0.00015
    dp_fee: float = 25.0
    short_term_cgt: float = 0.075
    long_term_cgt: float = 0.05

    def broker_rate(self, amount: float) -> float:
        if amount <= 50_000:
            return 0.0040
        if amount <= 500_000:
            return 0.0037
        if amount <= 2_000_000:
            return 0.0034
        if amount <= 10_000_000:
            return 0.0030
        if amount <= 50_000_000:
            return 0.0027
        return 0.0024

    def transaction_cost(self, amount: float) -> float:
        return amount * (self.broker_rate(amount) + self.sebon_rate) + self.dp_fee

    def capital_gains_tax(self, gross_profit: float, holding_days: int) -> float:
        if gross_profit <= 0:
            return 0.0
        rate = self.long_term_cgt if holding_days >= 365 else self.short_term_cgt
        return gross_profit * rate

    def round_trip(
        self,
        *,
        buy_amount: float,
        sell_amount: float,
        holding_days: int,
    ) -> RoundTripResult:
        gross_profit = sell_amount - buy_amount
        buy_cost = self.transaction_cost(buy_amount)
        sell_cost = self.transaction_cost(sell_amount)
        capital_gains_tax = self.capital_gains_tax(gross_profit, holding_days)
        net_profit = gross_profit - buy_cost - sell_cost - capital_gains_tax
        return RoundTripResult(
            buy_cost=buy_cost,
            sell_cost=sell_cost,
            capital_gains_tax=capital_gains_tax,
            gross_profit=gross_profit,
            net_profit=net_profit,
        )
