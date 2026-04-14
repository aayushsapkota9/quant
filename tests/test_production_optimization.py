from __future__ import annotations

from datetime import date
from pathlib import Path

from quant.config import QuantPaths
from quant.domain.models import CorporateEvent, DailyBar, SectorBar, Symbol
from quant.historical.optimization import OptimizationService
from quant.research.sector_profiles import SectorProfileResolver, SectorProfileService
from quant.storage.db import Database
from quant.strategies.registry import get_strategy


def _bar(trade_date: str, symbol: str, close: float, sector: str) -> DailyBar:
    trade_day = date.fromisoformat(trade_date)
    return DailyBar(
        trade_date=trade_day,
        symbol=symbol,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=100_000,
        metadata={"sector": sector},
    )


def _sector_bar(trade_date: str, sector: str, close: float) -> SectorBar:
    trade_day = date.fromisoformat(trade_date)
    return SectorBar(
        trade_date=trade_day,
        sector=sector,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1_000_000,
    )


def test_sector_profiles_adjust_entry_window_for_hydros(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    db.upsert_symbols([Symbol(symbol="HDHPC", name="Hydro Dev", sector="HYDROPOWER")])
    db.upsert_daily_bars(
        [
            _bar("2026-04-14", "HDHPC", 200, "HYDROPOWER"),
            _bar("2026-04-15", "HDHPC", 202, "HYDROPOWER"),
            _bar("2026-04-16", "HDHPC", 205, "HYDROPOWER"),
            _bar("2026-04-17", "HDHPC", 208, "HYDROPOWER"),
            _bar("2026-04-18", "HDHPC", 209, "HYDROPOWER"),
            _bar("2026-04-19", "HDHPC", 210, "HYDROPOWER"),
        ]
    )
    db.upsert_sector_bars(
        [
            _sector_bar("2026-04-14", "HYDROPOWER", 1000),
            _sector_bar("2026-04-15", "HYDROPOWER", 1010),
            _sector_bar("2026-04-16", "HYDROPOWER", 1025),
            _sector_bar("2026-04-17", "HYDROPOWER", 1045),
            _sector_bar("2026-04-18", "HYDROPOWER", 1055),
            _sector_bar("2026-04-19", "HYDROPOWER", 1060),
        ]
    )
    db.upsert_corporate_events(
        [
            CorporateEvent(
                event_id="evt-hydro",
                symbol="HDHPC",
                event_type="BOOK_CLOSURE",
                title="Hydro book closure",
                announced_date=date(2026, 4, 10),
                record_date=date(2026, 4, 22),
                value=18.0,
                source="fixtures",
                metadata={"dividend_yield": 0.08},
            )
        ]
    )

    base_strategy = get_strategy("pre-book-closure")
    base_signals = base_strategy.generate_signals(
        as_of=date(2026, 4, 19),
        daily_bars=db.list_daily_bars(),
        corporate_events=db.list_corporate_events(),
    )
    assert base_signals == []

    profiles = SectorProfileService().build_profiles(
        as_of=date(2026, 4, 19),
        sector_bars=db.list_sector_bars(),
        daily_bars=db.list_daily_bars(),
        symbols=db.list_symbols(),
    )
    db.replace_sector_profiles(profiles)

    strategy = get_strategy(
        "pre-book-closure",
        sector_profile_resolver=SectorProfileResolver(db),
    )
    profiled_signals = strategy.generate_signals(
        as_of=date(2026, 4, 19),
        daily_bars=db.list_daily_bars(),
        corporate_events=db.list_corporate_events(),
    )

    assert len(profiled_signals) == 1
    assert profiled_signals[0].symbol == "HDHPC"
    assert profiled_signals[0].metadata["sector_profile_applied"] is True


def test_optimization_service_persists_trials_and_best_run(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    db.upsert_symbols([Symbol(symbol="NABIL", name="Nabil", sector="BANKING")])
    db.upsert_daily_bars(
        [
            _bar("2026-04-14", "NABIL", 500, "BANKING"),
            _bar("2026-04-15", "NABIL", 505, "BANKING"),
            _bar("2026-04-16", "NABIL", 510, "BANKING"),
            _bar("2026-04-19", "NABIL", 515, "BANKING"),
            _bar("2026-04-20", "NABIL", 525, "BANKING"),
            _bar("2026-04-21", "NABIL", 535, "BANKING"),
            _bar("2026-04-22", "NABIL", 545, "BANKING"),
            _bar("2026-04-23", "NABIL", 560, "BANKING"),
        ]
    )
    db.upsert_corporate_events(
        [
            CorporateEvent(
                event_id="evt-nabil",
                symbol="NABIL",
                event_type="BOOK_CLOSURE",
                title="Nabil book closure",
                announced_date=date(2026, 4, 10),
                record_date=date(2026, 4, 22),
                value=35.0,
                source="fixtures",
                metadata={"dividend_yield": 0.07},
            )
        ]
    )

    result = OptimizationService().run_from_database(
        db=db,
        strategy_id="pre-book-closure",
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 23),
        capital=100_000,
        parameter_grid={
            "min_days_to_record": [3, 5],
            "min_dividend_yield": [0.03, 0.05],
        },
    )

    assert result.trial_count == 4
    assert result.best_trial is not None
    assert result.best_trial.summary["trade_count"] >= 1
    assert result.best_trial.parameters["min_dividend_yield"] in {0.03, 0.05}

    runs = db.list_optimization_runs()
    assert len(runs) == 1
    trials = db.list_optimization_trials(runs[0].run_id)
    assert len(trials) == 4
