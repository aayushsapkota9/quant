from __future__ import annotations

from datetime import date, timedelta

from quant.domain.models import BacktestResult, CorporateEvent, DailyBar, Signal
from quant.strategies.base import Strategy


class LockInExpiryStrategy(Strategy):
    strategy_id = "lock-in-expiry"
    warning_window_days = 30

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
        warning_window_days = int(self._parameter("warning_window_days", self.warning_window_days))
        signals: list[Signal] = []
        for event in corporate_events:
            if event.event_type != "LOCK_IN_EXPIRY" or event.record_date is None:
                continue
            if event.symbol not in latest_bars:
                continue
            days_to_expiry = (event.record_date - as_of).days
            if not 0 <= days_to_expiry <= warning_window_days:
                continue
            locked_shares = int(event.metadata.get("locked_shares") or 0)
            confidence = min(0.9, 0.5 + days_to_expiry / warning_window_days * 0.2 + (locked_shares > 0) * 0.1)
            signals.append(
                Signal(
                    strategy_id=self.strategy_id,
                    symbol=event.symbol,
                    side="SELL",
                    signal_date=as_of,
                    entry_window_start=as_of,
                    entry_window_end=event.record_date,
                    confidence=confidence,
                    thesis=(
                        f"Lock-in expiry in {days_to_expiry} days may introduce supply shock "
                        f"from {locked_shares:,} shares."
                    ),
                    expected_holding_days=max(days_to_expiry, 1),
                    invalidation_rule="Cancel if expiry is postponed or supply size is revised materially lower.",
                    metadata={"event_id": event.event_id, "locked_shares": locked_shares},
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
            return "No lock-in-expiry signals."
        return "Lock-in expiry warnings: " + ", ".join(signal.symbol for signal in signals)
