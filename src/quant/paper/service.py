from __future__ import annotations

from datetime import date, datetime
from math import floor

from quant.domain.models import DailyBar, ExecutionIntent, Signal


class PaperTradeService:
    def build_execution_intents(
        self,
        *,
        as_of: date,
        signals: list[Signal],
        latest_bars: dict[str, DailyBar],
        capital: float,
    ) -> list[ExecutionIntent]:
        if not signals:
            return []
        budget_per_signal = capital / len(signals)
        intents: list[ExecutionIntent] = []
        for signal in signals:
            bar = latest_bars.get(signal.symbol)
            if bar is None:
                continue
            raw_qty = floor(budget_per_signal / bar.close / 10) * 10
            qty = max(raw_qty, 10)
            intents.append(
                ExecutionIntent(
                    signal_id=signal.signal_id,
                    strategy_id=signal.strategy_id,
                    symbol=signal.symbol,
                    side=signal.side,
                    qty=qty,
                    price_band_low=round(bar.close * 0.99, 2),
                    price_band_high=round(bar.close * 1.01, 2),
                    valid_until=signal.entry_window_end,
                    rationale=signal.thesis,
                    created_at=datetime.combine(as_of, datetime.min.time()),
                    metadata={"reference_close": bar.close},
                )
            )
        return intents
