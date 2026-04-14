from __future__ import annotations

from dataclasses import dataclass
from math import floor

from pydantic import BaseModel

from quant.backtest.engine import BacktestEngine, PlannedTrade
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import BacktestResult, DailyBar, Signal


class PromotionDecision(BaseModel):
    eligible: bool
    reasons: list[str]


@dataclass(slots=True)
class PortfolioBacktester:
    calendar: NepalTradingCalendar
    costs: NepseCostModel

    def simulate_signals(
        self,
        *,
        strategy_id: str,
        signals: list[Signal],
        bars_by_symbol: dict[str, list[DailyBar]],
        starting_capital: float,
    ) -> BacktestResult:
        engine = BacktestEngine(calendar=self.calendar, costs=self.costs)
        realized_pnls: list[float] = []
        turnover = 0.0
        equity_curve = [starting_capital]
        allocated_capital = starting_capital / max(len(signals), 1)

        for signal in sorted(signals, key=lambda item: (item.signal_date, -item.confidence)):
            bars = sorted(bars_by_symbol.get(signal.symbol, []), key=lambda item: item.trade_date)
            if not bars:
                continue
            bar_lookup = {bar.trade_date: bar for bar in bars}
            entry_bar = bar_lookup.get(signal.entry_window_start)
            if entry_bar is None:
                future_bars = [bar for bar in bars if bar.trade_date >= signal.entry_window_start]
                if not future_bars:
                    continue
                entry_bar = future_bars[0]

            quantity = floor(allocated_capital / max(entry_bar.close, 1) / 10) * 10
            if quantity < 10:
                continue

            hold_target = self.calendar.add_business_days(entry_bar.trade_date, max(signal.expected_holding_days, 1))
            earliest_exit = self.calendar.add_business_days(entry_bar.trade_date, 2)
            requested_exit = next(
                (bar for bar in bars if bar.trade_date >= max(hold_target, earliest_exit)),
                None,
            )
            if requested_exit is None:
                continue
            trade = engine.simulate_trade(
                PlannedTrade(
                    symbol=signal.symbol,
                    entry_date=entry_bar.trade_date,
                    exit_date=requested_exit.trade_date,
                    quantity=quantity,
                    requested_entry_price=entry_bar.close,
                    requested_exit_price=requested_exit.close,
                ),
                bars,
            )
            trade_notional = trade.entry_price * quantity + trade.exit_price * quantity
            turnover += trade_notional
            realized_pnls.append(trade.net_profit)
            equity_curve.append(equity_curve[-1] + trade.net_profit)

        final_capital = equity_curve[-1]
        trade_count = len(realized_pnls)
        winning = [pnl for pnl in realized_pnls if pnl > 0]
        losing = [abs(pnl) for pnl in realized_pnls if pnl < 0]
        max_drawdown = _max_drawdown(equity_curve)
        return BacktestResult(
            strategy_id=strategy_id,
            period="signal-simulation",
            net_return=((final_capital - starting_capital) / starting_capital) if starting_capital else 0.0,
            max_drawdown=max_drawdown,
            win_rate=(len(winning) / trade_count) if trade_count else 0.0,
            profit_factor=(sum(winning) / sum(losing)) if losing else (float("inf") if winning else 0.0),
            expectancy=(sum(realized_pnls) / trade_count) if trade_count else 0.0,
            turnover=(turnover / starting_capital) if starting_capital else 0.0,
            metadata={
                "trade_count": trade_count,
                "final_capital": final_capital,
                "gross_profit_total": sum(winning),
                "gross_loss_total": sum(losing),
            },
        )


def _max_drawdown(equity_curve: list[float]) -> float:
    peak = equity_curve[0]
    drawdown = 0.0
    for value in equity_curve:
        peak = max(peak, value)
        if peak:
            drawdown = max(drawdown, (peak - value) / peak)
    return drawdown


def evaluate_promotion(
    result: BacktestResult,
    *,
    sample_count: int,
    min_samples: int = 30,
    min_profit_factor: float = 1.2,
    min_net_return: float = 0.0,
    max_drawdown: float = 0.20,
) -> PromotionDecision:
    reasons: list[str] = []
    if sample_count < min_samples:
        reasons.append(f"Sample count {sample_count} is below the minimum gate of {min_samples}.")
    if result.net_return <= min_net_return:
        reasons.append(f"Net return {result.net_return:.2%} is not above the minimum gate.")
    if result.profit_factor < min_profit_factor:
        reasons.append(
            f"Profit factor {result.profit_factor:.2f} is below the minimum gate of {min_profit_factor:.2f}."
        )
    if result.max_drawdown > max_drawdown:
        reasons.append(
            f"Max drawdown {result.max_drawdown:.2%} exceeds the allowed gate of {max_drawdown:.2%}."
        )
    return PromotionDecision(eligible=not reasons, reasons=reasons)
