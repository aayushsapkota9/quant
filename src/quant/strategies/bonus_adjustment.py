from __future__ import annotations

from datetime import date, timedelta

from quant.domain.models import BacktestResult, CorporateEvent, DailyBar, Signal
from quant.strategies.base import Strategy


class BonusAdjustmentStrategy(Strategy):
    strategy_id = "bonus-adjustment"
    min_discount = 0.03

    def prepare_dataset(self, *, daily_bars: list[DailyBar], corporate_events: list[CorporateEvent]) -> dict:
        latest_bars = {bar.symbol: bar for bar in sorted(daily_bars, key=lambda item: item.trade_date)}
        return {"latest_bars": latest_bars, "events": corporate_events}

    def generate_signals(
        self,
        *,
        as_of: date,
        daily_bars: list[DailyBar],
        corporate_events: list[CorporateEvent],
    ) -> list[Signal]:
        latest_bars = self.prepare_dataset(daily_bars=daily_bars, corporate_events=corporate_events)["latest_bars"]
        min_discount = float(self._parameter("min_discount", self.min_discount))
        signals: list[Signal] = []
        for event in corporate_events:
            if event.event_type != "BONUS_ADJUSTMENT":
                continue
            if event.ex_date and event.ex_date != as_of:
                continue
            latest_bar = latest_bars.get(event.symbol)
            if latest_bar is None:
                continue
            bonus_rate = float(event.metadata.get("bonus_rate") or 0)
            reference_close = float(event.metadata.get("reference_close") or latest_bar.close)
            if bonus_rate <= 0:
                continue
            theoretical_price = reference_close / (1 + bonus_rate)
            discount = (theoretical_price - latest_bar.close) / theoretical_price
            if discount < min_discount:
                continue
            signals.append(
                Signal(
                    strategy_id=self.strategy_id,
                    symbol=event.symbol,
                    side="BUY",
                    signal_date=as_of,
                    entry_window_start=as_of,
                    entry_window_end=as_of + timedelta(days=2),
                    confidence=min(0.9, 0.5 + discount * 4),
                    thesis=(
                        f"Bonus-adjustment day discount of {discount:.2%} to theoretical "
                        f"adjusted price {theoretical_price:.2f}."
                    ),
                    expected_holding_days=3,
                    invalidation_rule="Exit if price fails to reclaim the adjusted base within T+2.",
                    metadata={"event_id": event.event_id, "discount": discount},
                )
            )
        return signals

    def simulate(self, *, as_of: date, daily_bars: list[DailyBar], corporate_events: list[CorporateEvent]) -> BacktestResult:
        signals = self.generate_signals(as_of=as_of, daily_bars=daily_bars, corporate_events=corporate_events)
        return BacktestResult(
            strategy_id=self.strategy_id,
            period=as_of.isoformat(),
            net_return=0.0,
            max_drawdown=0.0,
            win_rate=1.0 if signals else 0.0,
            profit_factor=1.0 if signals else 0.0,
            expectancy=float(len(signals)),
            turnover=0.0,
            metadata={"signal_count": len(signals)},
        )

    def summarize(self, signals: list[Signal]) -> str:
        if not signals:
            return "No bonus-adjustment signals."
        return "Bonus-adjustment candidates: " + ", ".join(signal.symbol for signal in signals)
