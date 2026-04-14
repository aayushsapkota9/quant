from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from math import floor
from typing import Iterable

from pydantic import BaseModel

from quant.backtest.engine import BacktestEngine
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import BacktestRun, BacktestTrade, CorporateEvent, DailyBar, EquityCurvePoint, Signal
from quant.storage.db import Database
from quant.strategies.base import Strategy
from quant.strategies.registry import get_strategy, list_strategies


class ReplaySummary(BaseModel):
    run_id: str
    from_date: date
    to_date: date
    portfolio_model: str
    strategy_id: str
    capital: float
    benchmark_symbol: str | None = None
    trade_count: int = 0
    total_buys: int = 0
    total_sells: int = 0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    expectancy: float = 0.0
    turnover: float = 0.0
    max_drawdown: float = 0.0
    final_equity: float = 0.0
    net_return: float = 0.0
    cagr: float = 0.0
    benchmark_return: float = 0.0
    relative_return: float = 0.0


class HistoricalReplayResult(BaseModel):
    run: BacktestRun
    summary: ReplaySummary
    trades: list[BacktestTrade]
    equity_curve: list[EquityCurvePoint]


@dataclass(slots=True)
class _OpenPosition:
    strategy_id: str
    symbol: str
    quantity: int
    entry_date: date
    planned_exit_date: date
    entry_price: float
    buy_amount: float
    buy_cost: float
    signal: Signal


class HistoricalReplayService:
    def __init__(self, *, calendar: NepalTradingCalendar, costs: NepseCostModel) -> None:
        self.calendar = calendar
        self.costs = costs
        self.engine = BacktestEngine(calendar=calendar, costs=costs)

    def run_from_database(
        self,
        *,
        db: Database,
        from_date: date,
        to_date: date,
        capital: float,
        strategy_ids: list[str] | None = None,
        strategies: list[Strategy] | None = None,
        portfolio_model: str = "reinvesting",
        max_positions: int = 3,
        benchmark_symbol: str | None = None,
    ) -> HistoricalReplayResult:
        daily_bars = [
            bar for bar in db.list_daily_bars() if bar.trade_date <= to_date
        ]
        corporate_events = db.list_corporate_events()
        result = self.run(
            from_date=from_date,
            to_date=to_date,
            capital=capital,
            daily_bars=daily_bars,
            corporate_events=corporate_events,
            strategy_ids=strategy_ids,
            strategies=strategies,
            portfolio_model=portfolio_model,
            max_positions=max_positions,
            benchmark_symbol=benchmark_symbol,
        )
        db.upsert_backtest_run(result.run)
        db.replace_backtest_trades(result.run.run_id, result.trades)
        db.replace_equity_curve_points(result.run.run_id, result.equity_curve)
        return result

    def run(
        self,
        *,
        from_date: date,
        to_date: date,
        capital: float,
        daily_bars: Iterable[DailyBar],
        corporate_events: Iterable[CorporateEvent],
        strategy_ids: list[str] | None = None,
        strategies: list[Strategy] | None = None,
        portfolio_model: str = "reinvesting",
        max_positions: int = 3,
        benchmark_symbol: str | None = None,
    ) -> HistoricalReplayResult:
        if strategies is not None:
            active_strategies = strategies
            active_ids = [strategy.strategy_id for strategy in strategies]
        else:
            strategy_map = list_strategies(return_map=True)
            active_ids = strategy_ids or list(strategy_map)
            active_strategies = [strategy_map[strategy_id] for strategy_id in active_ids]
        bars_by_symbol = _group_bars(daily_bars)
        market_dates = sorted(
            {
                bar.trade_date
                for symbol_bars in bars_by_symbol.values()
                for bar in symbol_bars
                if from_date <= bar.trade_date <= to_date
            }
        )
        run = BacktestRun(
            started_at=datetime.now(UTC),
            finished_at=None,
            from_date=from_date,
            to_date=to_date,
            strategy_id=",".join(active_ids),
            portfolio_model=portfolio_model,
            capital=capital,
            benchmark_symbol=benchmark_symbol,
            status="RUNNING",
            summary={},
        )
        if not market_dates:
            summary = ReplaySummary(
                run_id=run.run_id,
                from_date=from_date,
                to_date=to_date,
                portfolio_model=portfolio_model,
                strategy_id=run.strategy_id,
                capital=capital,
                benchmark_symbol=benchmark_symbol,
                final_equity=capital,
            )
            run.finished_at = datetime.now(UTC)
            run.status = "COMPLETED"
            run.summary = summary.model_dump(mode="json")
            return HistoricalReplayResult(run=run, summary=summary, trades=[], equity_curve=[])

        visible_events = list(corporate_events)
        cash = capital
        open_positions: list[_OpenPosition] = []
        closed_trades: list[BacktestTrade] = []
        executed_catalysts: set[str] = set()
        equity_curve: list[EquityCurvePoint] = []
        benchmark_base = _benchmark_base_value(
            benchmark_symbol=benchmark_symbol,
            bars_by_symbol=bars_by_symbol,
            from_date=from_date,
            to_date=to_date,
        )
        last_market_date = market_dates[-1]

        for as_of in market_dates:
            open_positions, new_closed = self._close_positions(
                as_of=as_of,
                positions=open_positions,
                bars_by_symbol=bars_by_symbol,
                force_close=as_of == last_market_date,
            )
            for trade, cash_delta in new_closed:
                closed_trades.append(trade)
                cash += cash_delta

            candidate_signals: list[Signal] = []
            if as_of < last_market_date:
                daily_subset = _bars_up_to(bars_by_symbol, as_of)
                events_subset = [event for event in visible_events if _event_visible_on(event, as_of)]
                for strategy in active_strategies:
                    candidate_signals.extend(
                        strategy.generate_signals(
                            as_of=as_of,
                            daily_bars=daily_subset,
                            corporate_events=events_subset,
                        )
                    )
            candidate_signals.sort(key=lambda signal: (signal.signal_date, signal.confidence, signal.symbol), reverse=True)
            open_positions, cash = self._open_positions(
                as_of=as_of,
                cash=cash,
                starting_capital=capital,
                portfolio_model=portfolio_model,
                max_positions=max_positions,
                positions=open_positions,
                executed_catalysts=executed_catalysts,
                candidate_signals=candidate_signals,
                bars_by_symbol=bars_by_symbol,
            )
            equity_curve.append(
                EquityCurvePoint(
                    run_id=run.run_id,
                    trade_date=as_of,
                    equity=round(_equity_value(as_of, cash, open_positions, bars_by_symbol), 2),
                    cash=round(cash, 2),
                    exposure=round(_exposure_value(as_of, open_positions, bars_by_symbol), 2),
                    benchmark_value=_benchmark_value(
                        benchmark_symbol=benchmark_symbol,
                        benchmark_base=benchmark_base,
                        bars_by_symbol=bars_by_symbol,
                        as_of=as_of,
                        capital=capital,
                    ),
                    drawdown=0.0,
                    metadata={"open_positions": len(open_positions)},
                )
            )

        _apply_drawdowns(equity_curve)
        summary = _build_summary(
            run_id=run.run_id,
            from_date=from_date,
            to_date=to_date,
            portfolio_model=portfolio_model,
            strategy_id=run.strategy_id,
            capital=capital,
            benchmark_symbol=benchmark_symbol,
            trades=closed_trades,
            equity_curve=equity_curve,
        )
        run.finished_at = datetime.now(UTC)
        run.status = "COMPLETED"
        run.summary = summary.model_dump(mode="json")
        return HistoricalReplayResult(run=run, summary=summary, trades=closed_trades, equity_curve=equity_curve)

    def _open_positions(
        self,
        *,
        as_of: date,
        cash: float,
        starting_capital: float,
        portfolio_model: str,
        max_positions: int,
        positions: list[_OpenPosition],
        executed_catalysts: set[str],
        candidate_signals: list[Signal],
        bars_by_symbol: dict[str, list[DailyBar]],
    ) -> tuple[list[_OpenPosition], float]:
        if max_positions <= 0:
            return positions, cash
        available_slots = max(max_positions - len(positions), 0)
        if available_slots == 0:
            return positions, cash
        new_positions = list(positions)
        for signal in candidate_signals:
            if signal.side.upper() != "BUY":
                continue
            if available_slots <= 0:
                break
            catalyst_key = _signal_catalyst_key(signal)
            if catalyst_key in executed_catalysts:
                continue
            if any(open_position.symbol == signal.symbol and open_position.strategy_id == signal.strategy_id for open_position in new_positions):
                continue
            symbol_bars = bars_by_symbol.get(signal.symbol, [])
            entry_bar = _first_bar_after(
                symbol_bars,
                strictly_after=signal.signal_date,
                latest_allowed=signal.entry_window_end,
            )
            if entry_bar is None:
                continue
            entry_price = self._entry_price(entry_bar=entry_bar, symbol_bars=symbol_bars)
            allocation = _allocation_amount(
                portfolio_model=portfolio_model,
                cash=cash,
                starting_capital=starting_capital,
                available_slots=available_slots,
                max_positions=max_positions,
            )
            quantity = floor(allocation / max(entry_price, 1.0) / 10) * 10
            if quantity < 10:
                continue
            buy_amount = entry_price * quantity
            buy_cost = self.costs.transaction_cost(buy_amount)
            required_cash = buy_amount + buy_cost
            if required_cash > cash:
                continue
            planned_exit_date = _planned_exit_date(
                symbol_bars=symbol_bars,
                entry_date=entry_bar.trade_date,
                holding_period=max(signal.expected_holding_days, 2),
            )
            cash -= required_cash
            new_positions.append(
                _OpenPosition(
                    strategy_id=signal.strategy_id,
                    symbol=signal.symbol,
                    quantity=quantity,
                    entry_date=entry_bar.trade_date,
                    planned_exit_date=planned_exit_date,
                    entry_price=entry_price,
                    buy_amount=buy_amount,
                    buy_cost=buy_cost,
                    signal=signal,
                )
            )
            executed_catalysts.add(catalyst_key)
            available_slots -= 1
            if portfolio_model == "single-position":
                break
        return new_positions, cash

    def _close_positions(
        self,
        *,
        as_of: date,
        positions: list[_OpenPosition],
        bars_by_symbol: dict[str, list[DailyBar]],
        force_close: bool,
    ) -> tuple[list[_OpenPosition], list[tuple[BacktestTrade, float]]]:
        remaining: list[_OpenPosition] = []
        closed: list[tuple[BacktestTrade, float]] = []
        for position in positions:
            if not force_close and as_of < position.planned_exit_date:
                remaining.append(position)
                continue
            exit_bar = _bar_on_or_before(bars_by_symbol.get(position.symbol, []), as_of)
            if exit_bar is None or exit_bar.trade_date < position.entry_date:
                remaining.append(position)
                continue
            exit_price = self._exit_price(exit_bar=exit_bar, symbol_bars=bars_by_symbol.get(position.symbol, []))
            sell_amount = exit_price * position.quantity
            sell_cost = self.costs.transaction_cost(sell_amount)
            holding_days = max((exit_bar.trade_date - position.entry_date).days, 1)
            gross_pnl = sell_amount - position.buy_amount
            capital_gains_tax = self.costs.capital_gains_tax(gross_pnl, holding_days)
            net_pnl = gross_pnl - position.buy_cost - sell_cost - capital_gains_tax
            cash_delta = sell_amount - sell_cost - capital_gains_tax
            closed.append(
                (
                    BacktestTrade(
                        run_id=None,
                        strategy_id=position.strategy_id,
                        symbol=position.symbol,
                        entry_date=position.entry_date,
                        exit_date=exit_bar.trade_date,
                        entry_price=position.entry_price,
                        exit_price=exit_price,
                        quantity=position.quantity,
                        gross_pnl=round(gross_pnl, 2),
                        net_pnl=round(net_pnl, 2),
                        holding_days=holding_days,
                        metadata={
                            "signal_id": position.signal.signal_id,
                            "thesis": position.signal.thesis,
                            "event_id": position.signal.metadata.get("event_id"),
                            "portfolio_exit": "forced" if force_close and as_of < position.planned_exit_date else "scheduled",
                        },
                    ),
                    round(cash_delta, 2),
                )
            )
        return remaining, closed

    def _entry_price(self, *, entry_bar: DailyBar, symbol_bars: list[DailyBar]) -> float:
        previous_close = _previous_close(symbol_bars, entry_bar.trade_date) or entry_bar.close
        return self.engine.apply_price_band(
            requested_price=entry_bar.close,
            previous_close=previous_close,
            side="BUY",
        )

    def _exit_price(self, *, exit_bar: DailyBar, symbol_bars: list[DailyBar]) -> float:
        previous_close = _previous_close(symbol_bars, exit_bar.trade_date) or exit_bar.close
        return self.engine.apply_price_band(
            requested_price=exit_bar.close,
            previous_close=previous_close,
            side="SELL",
        )


def _group_bars(daily_bars: Iterable[DailyBar]) -> dict[str, list[DailyBar]]:
    bars_by_symbol: dict[str, list[DailyBar]] = {}
    for bar in daily_bars:
        bars_by_symbol.setdefault(bar.symbol, []).append(bar)
    for rows in bars_by_symbol.values():
        rows.sort(key=lambda item: item.trade_date)
    return bars_by_symbol


def _bars_up_to(bars_by_symbol: dict[str, list[DailyBar]], as_of: date) -> list[DailyBar]:
    rows: list[DailyBar] = []
    for bars in bars_by_symbol.values():
        rows.extend(bar for bar in bars if bar.trade_date <= as_of)
    return rows


def _event_visible_on(event: CorporateEvent, as_of: date) -> bool:
    visible_date = event.announced_date or event.record_date or event.ex_date
    return visible_date is None or visible_date <= as_of


def _signal_catalyst_key(signal: Signal) -> str:
    event_id = str(signal.metadata.get("event_id") or "").strip()
    if event_id:
        return f"{signal.strategy_id}:{signal.symbol}:{event_id}"
    return f"{signal.strategy_id}:{signal.symbol}:{signal.signal_date.isoformat()}:{signal.entry_window_end.isoformat()}"


def _allocation_amount(
    *,
    portfolio_model: str,
    cash: float,
    starting_capital: float,
    available_slots: int,
    max_positions: int,
) -> float:
    if portfolio_model == "single-position":
        return cash
    if portfolio_model == "fixed-notional":
        return min(cash, starting_capital / max(max_positions, 1))
    return min(cash, cash / max(available_slots, 1))


def _first_bar_after(symbol_bars: list[DailyBar], *, strictly_after: date, latest_allowed: date) -> DailyBar | None:
    for bar in symbol_bars:
        if bar.trade_date <= strictly_after:
            continue
        if bar.trade_date > latest_allowed:
            return None
        return bar
    return None


def _planned_exit_date(*, symbol_bars: list[DailyBar], entry_date: date, holding_period: int) -> date:
    future_dates = [bar.trade_date for bar in symbol_bars if bar.trade_date > entry_date]
    if not future_dates:
        return entry_date
    index = min(max(holding_period, 2) - 1, len(future_dates) - 1)
    return future_dates[index]


def _bar_on_or_before(symbol_bars: list[DailyBar], as_of: date) -> DailyBar | None:
    eligible = [bar for bar in symbol_bars if bar.trade_date <= as_of]
    if not eligible:
        return None
    return eligible[-1]


def _previous_close(symbol_bars: list[DailyBar], trade_date: date) -> float | None:
    previous = [bar.close for bar in symbol_bars if bar.trade_date < trade_date]
    if not previous:
        return None
    return previous[-1]


def _equity_value(
    as_of: date,
    cash: float,
    positions: list[_OpenPosition],
    bars_by_symbol: dict[str, list[DailyBar]],
) -> float:
    equity = cash
    for position in positions:
        latest_bar = _bar_on_or_before(bars_by_symbol.get(position.symbol, []), as_of)
        if latest_bar is None:
            equity += position.buy_amount
            continue
        equity += latest_bar.close * position.quantity
    return equity


def _exposure_value(as_of: date, positions: list[_OpenPosition], bars_by_symbol: dict[str, list[DailyBar]]) -> float:
    exposure = 0.0
    for position in positions:
        latest_bar = _bar_on_or_before(bars_by_symbol.get(position.symbol, []), as_of)
        if latest_bar is None:
            continue
        exposure += latest_bar.close * position.quantity
    return exposure


def _apply_drawdowns(points: list[EquityCurvePoint]) -> None:
    peak = 0.0
    for point in points:
        peak = max(peak, point.equity)
        point.drawdown = round(((peak - point.equity) / peak), 6) if peak else 0.0


def _benchmark_base_value(
    *,
    benchmark_symbol: str | None,
    bars_by_symbol: dict[str, list[DailyBar]],
    from_date: date,
    to_date: date,
) -> float | None:
    if not benchmark_symbol:
        return None
    for bar in bars_by_symbol.get(benchmark_symbol, []):
        if from_date <= bar.trade_date <= to_date:
            return bar.close
    return None


def _benchmark_value(
    *,
    benchmark_symbol: str | None,
    benchmark_base: float | None,
    bars_by_symbol: dict[str, list[DailyBar]],
    as_of: date,
    capital: float,
) -> float | None:
    if not benchmark_symbol or not benchmark_base:
        return None
    latest_bar = _bar_on_or_before(bars_by_symbol.get(benchmark_symbol, []), as_of)
    if latest_bar is None:
        return None
    return round(capital * (latest_bar.close / benchmark_base), 2)


def _build_summary(
    *,
    run_id: str,
    from_date: date,
    to_date: date,
    portfolio_model: str,
    strategy_id: str,
    capital: float,
    benchmark_symbol: str | None,
    trades: list[BacktestTrade],
    equity_curve: list[EquityCurvePoint],
) -> ReplaySummary:
    final_equity = round(equity_curve[-1].equity if equity_curve else capital, 2)
    winning = [trade.net_pnl for trade in trades if trade.net_pnl > 0]
    losing = [abs(trade.net_pnl) for trade in trades if trade.net_pnl < 0]
    trade_count = len(trades)
    benchmark_return = 0.0
    if equity_curve and equity_curve[0].benchmark_value and equity_curve[-1].benchmark_value:
        benchmark_return = round((equity_curve[-1].benchmark_value / equity_curve[0].benchmark_value) - 1, 6)
    day_span = max((to_date - from_date).days, 1)
    net_return = round((final_equity / capital) - 1, 6) if capital else 0.0
    cagr = round(((final_equity / capital) ** (365 / day_span)) - 1, 6) if capital > 0 else 0.0
    turnover_value = sum((trade.entry_price * trade.quantity) + (trade.exit_price * trade.quantity) for trade in trades)
    return ReplaySummary(
        run_id=run_id,
        from_date=from_date,
        to_date=to_date,
        portfolio_model=portfolio_model,
        strategy_id=strategy_id,
        capital=capital,
        benchmark_symbol=benchmark_symbol,
        trade_count=trade_count,
        total_buys=trade_count,
        total_sells=trade_count,
        win_rate=round((len(winning) / trade_count), 6) if trade_count else 0.0,
        profit_factor=round((sum(winning) / sum(losing)), 6) if losing else (float("inf") if winning else 0.0),
        expectancy=round((sum(trade.net_pnl for trade in trades) / trade_count), 2) if trade_count else 0.0,
        turnover=round((turnover_value / capital), 6) if capital else 0.0,
        max_drawdown=max((point.drawdown for point in equity_curve), default=0.0),
        final_equity=final_equity,
        net_return=net_return,
        cagr=cagr,
        benchmark_return=benchmark_return,
        relative_return=round(net_return - benchmark_return, 6),
    )
