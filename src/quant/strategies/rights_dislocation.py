from __future__ import annotations

from datetime import date, timedelta

from quant.domain.models import BacktestResult, CorporateEvent, DailyBar, Signal
from quant.strategies.base import Strategy


class RightsDislocationStrategy(Strategy):
    strategy_id = "rights-dislocation"
    min_discount = 0.15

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
            if event.event_type != "RIGHTS_OPEN":
                continue
            latest_bar = latest_bars.get(event.symbol)
            if latest_bar is None or event.value is None:
                continue
            rights_ratio = float(event.metadata.get("rights_ratio") or 0)
            traded_right_price = float(event.metadata.get("traded_right_price") or 0)
            if rights_ratio <= 0 or traded_right_price <= 0:
                continue
            theoretical_value = (latest_bar.close - event.value) / (1 + 1 / rights_ratio)
            if theoretical_value <= 0:
                continue
            discount = (theoretical_value - traded_right_price) / theoretical_value
            if discount < min_discount:
                continue
            signals.append(
                Signal(
                    strategy_id=self.strategy_id,
                    symbol=event.symbol,
                    side="BUY",
                    signal_date=as_of,
                    entry_window_start=as_of,
                    entry_window_end=(event.record_date or as_of) + timedelta(days=5),
                    confidence=min(0.92, 0.55 + discount * 2),
                    thesis=(
                        f"Rights market discount of {discount:.2%} versus theoretical value "
                        f"{theoretical_value:.2f}."
                    ),
                    expected_holding_days=14,
                    invalidation_rule="Exit if the underlying price compresses the right's intrinsic value.",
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
            return "No rights-dislocation signals."
        return "Rights-dislocation candidates: " + ", ".join(signal.symbol for signal in signals)
