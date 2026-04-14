from __future__ import annotations

from datetime import date, timedelta

from quant.domain.models import BacktestResult, CorporateEvent, DailyBar, Signal
from quant.strategies.base import Strategy


class PreBookClosureStrategy(Strategy):
    strategy_id = "pre-book-closure"
    min_days_to_record = 5
    max_days_to_record = 10
    min_dividend_yield = 0.03

    def prepare_dataset(
        self,
        *,
        daily_bars: list[DailyBar],
        corporate_events: list[CorporateEvent],
    ) -> dict:
        latest_bars = {bar.symbol: bar for bar in sorted(daily_bars, key=lambda item: item.trade_date)}
        symbol_sector_map = {
            bar.symbol.upper(): str(bar.metadata.get("sector") or "").upper()
            for bar in daily_bars
            if bar.metadata.get("sector")
        }
        return {"latest_bars": latest_bars, "events": corporate_events, "symbol_sector_map": symbol_sector_map}

    def generate_signals(
        self,
        *,
        as_of: date,
        daily_bars: list[DailyBar],
        corporate_events: list[CorporateEvent],
    ) -> list[Signal]:
        prepared = self.prepare_dataset(daily_bars=daily_bars, corporate_events=corporate_events)
        latest_bars = prepared["latest_bars"]
        symbol_sector_map = prepared["symbol_sector_map"]
        min_days_to_record = int(self._parameter("min_days_to_record", self.min_days_to_record))
        max_days_to_record = int(self._parameter("max_days_to_record", self.max_days_to_record))
        min_dividend_yield = float(self._parameter("min_dividend_yield", self.min_dividend_yield))
        signals: list[Signal] = []
        for event in corporate_events:
            if event.record_date is None:
                continue
            sector = symbol_sector_map.get(event.symbol.upper())
            entry_shift = self.sector_profile_resolver.entry_window_shift_days(sector) if self.sector_profile_resolver else 0
            holding_bias = self.sector_profile_resolver.holding_period_bias_days(sector) if self.sector_profile_resolver else 0
            effective_min_days = max(min_days_to_record - entry_shift, 1)
            effective_max_days = max(max_days_to_record - entry_shift, effective_min_days)
            days_to_record = (event.record_date - as_of).days
            if days_to_record < effective_min_days or days_to_record > effective_max_days:
                continue
            latest_bar = latest_bars.get(event.symbol)
            if latest_bar is None:
                continue
            dividend_yield = float(event.metadata.get("dividend_yield") or 0)
            if dividend_yield <= 0 and event.value:
                dividend_yield = event.value / latest_bar.close
            if dividend_yield < min_dividend_yield:
                continue

            holding_days = max(days_to_record - 2 + holding_bias, 1)
            confidence = min(0.95, 0.55 + dividend_yield * 3)
            signals.append(
                Signal(
                    strategy_id=self.strategy_id,
                    symbol=event.symbol,
                    side="BUY",
                    signal_date=as_of,
                    entry_window_start=as_of,
                    entry_window_end=event.record_date - timedelta(days=2),
                    confidence=confidence,
                    thesis=(
                        f"Dividend/book-closure setup with estimated dividend yield "
                        f"of {dividend_yield:.2%} ahead of record date {event.record_date.isoformat()}."
                    ),
                    expected_holding_days=holding_days,
                    invalidation_rule="Abort if record date moves or price breaks below the recent base.",
                    metadata={
                        "event_id": event.event_id,
                        "dividend_yield": dividend_yield,
                        "record_date": event.record_date.isoformat(),
                        "sector": sector,
                        "sector_profile_applied": bool(self.sector_profile_resolver and sector),
                        "entry_window_shift_days": entry_shift,
                    },
                )
            )
        return sorted(signals, key=lambda item: item.confidence, reverse=True)

    def simulate(
        self,
        *,
        as_of: date,
        daily_bars: list[DailyBar],
        corporate_events: list[CorporateEvent],
    ) -> BacktestResult:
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
            return "No pre-book-closure signals."
        joined = ", ".join(signal.symbol for signal in signals)
        return f"Pre-book-closure candidates: {joined}"
