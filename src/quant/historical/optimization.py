from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from itertools import product
from typing import Any

from pydantic import BaseModel

from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import OptimizationRun, OptimizationTrial
from quant.historical.replay import HistoricalReplayService
from quant.research.sector_profiles import SectorProfileResolver
from quant.storage.db import Database
from quant.strategies.registry import get_strategy


class OptimizationResult(BaseModel):
    run: OptimizationRun
    trials: list[OptimizationTrial]
    best_trial: OptimizationTrial | None = None
    trial_count: int = 0


class OptimizationService:
    def __init__(self) -> None:
        self.replay = HistoricalReplayService(
            calendar=NepalTradingCalendar(),
            costs=NepseCostModel(),
        )

    def run_from_database(
        self,
        *,
        db: Database,
        strategy_id: str,
        from_date: date,
        to_date: date,
        capital: float,
        parameter_grid: dict[str, list[Any]] | None = None,
        portfolio_model: str = "reinvesting",
        benchmark_symbol: str | None = None,
    ) -> OptimizationResult:
        grid = parameter_grid or {}
        run = OptimizationRun(
            strategy_id=strategy_id,
            from_date=from_date,
            to_date=to_date,
            capital=capital,
            portfolio_model=portfolio_model,
            started_at=datetime.now(UTC),
            status="RUNNING",
            parameter_grid=grid,
        )
        daily_bars = db.list_daily_bars()
        corporate_events = db.list_corporate_events()
        resolver = SectorProfileResolver(db)
        combos = list(_parameter_combinations(grid)) or [{}]
        market_dates = sorted({bar.trade_date for bar in daily_bars if from_date <= bar.trade_date <= to_date})
        split_index = max(int(len(market_dates) * 0.8), 1) if market_dates else 0
        in_sample_to = market_dates[split_index - 1] if split_index else to_date
        out_of_sample_from = market_dates[split_index] if split_index < len(market_dates) else from_date
        trials: list[OptimizationTrial] = []
        for params in combos:
            strategy = get_strategy(
                strategy_id,
                parameters=params,
                sector_profile_resolver=resolver,
            )
            full = self.replay.run(
                from_date=from_date,
                to_date=to_date,
                capital=capital,
                daily_bars=daily_bars,
                corporate_events=corporate_events,
                strategies=[strategy],
                portfolio_model=portfolio_model,
                max_positions=3,
                benchmark_symbol=benchmark_symbol,
            )
            in_sample = self.replay.run(
                from_date=from_date,
                to_date=in_sample_to,
                capital=capital,
                daily_bars=daily_bars,
                corporate_events=corporate_events,
                strategies=[strategy],
                portfolio_model=portfolio_model,
                max_positions=3,
                benchmark_symbol=benchmark_symbol,
            )
            out_of_sample = self.replay.run(
                from_date=out_of_sample_from,
                to_date=to_date,
                capital=capital,
                daily_bars=daily_bars,
                corporate_events=corporate_events,
                strategies=[strategy],
                portfolio_model=portfolio_model,
                max_positions=3,
                benchmark_symbol=benchmark_symbol,
            )
            score = round(
                (out_of_sample.summary.net_return * 0.55)
                + (full.summary.profit_factor * 0.20)
                + (full.summary.net_return * 0.15)
                + (in_sample.summary.net_return * 0.10),
                6,
            )
            trials.append(
                OptimizationTrial(
                    run_id=run.run_id,
                    strategy_id=strategy_id,
                    parameters=params,
                    score=score,
                    summary={
                        "trade_count": full.summary.trade_count,
                        "full_net_return": full.summary.net_return,
                        "full_profit_factor": full.summary.profit_factor,
                        "in_sample_return": in_sample.summary.net_return,
                        "out_of_sample_return": out_of_sample.summary.net_return,
                        "walk_forward_pass": out_of_sample.summary.net_return > 0,
                    },
                    metadata={
                        "portfolio_model": portfolio_model,
                    },
                )
            )

        trials.sort(key=lambda trial: (trial.score, trial.summary.get("out_of_sample_return", 0.0)), reverse=True)
        for index, trial in enumerate(trials, start=1):
            trial.rank = index
        best_trial = trials[0] if trials else None
        run.finished_at = datetime.now(UTC)
        run.status = "COMPLETED"
        run.best_parameters = best_trial.parameters if best_trial else {}
        run.summary = {
            "trial_count": len(trials),
            "best_score": best_trial.score if best_trial else 0.0,
            "profit_sweet_spot": best_trial.parameters if best_trial else {},
            "stability_score": best_trial.summary.get("out_of_sample_return", 0.0) if best_trial else 0.0,
            "degradation_warning": bool(best_trial and best_trial.summary.get("out_of_sample_return", 0.0) < 0),
        }
        db.upsert_optimization_run(run)
        db.replace_optimization_trials(run.run_id, trials)
        return OptimizationResult(run=run, trials=trials, best_trial=best_trial, trial_count=len(trials))


def _parameter_combinations(grid: dict[str, list[Any]]):
    if not grid:
        return []
    keys = list(grid)
    values = [grid[key] for key in keys]
    for combo in product(*values):
        yield dict(zip(keys, combo, strict=False))
