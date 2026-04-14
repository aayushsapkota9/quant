from __future__ import annotations

from datetime import date
from pathlib import Path

from quant.config import QuantPaths
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.domain.models import CorporateEvent, DailyBar
from quant.historical.replay import HistoricalReplayService
from quant.storage.db import Database


def _make_bar(trade_date: str, symbol: str, close: float) -> DailyBar:
    trade_day = date.fromisoformat(trade_date)
    return DailyBar(
        trade_date=trade_day,
        symbol=symbol,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=100_000,
        metadata={"sector": "BANKING"},
    )


def test_historical_replay_persists_run_trade_and_equity_curve(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()

    db.upsert_daily_bars(
        [
            _make_bar("2026-04-14", "NABIL", 500),
            _make_bar("2026-04-15", "NABIL", 505),
            _make_bar("2026-04-16", "NABIL", 510),
            _make_bar("2026-04-19", "NABIL", 515),
            _make_bar("2026-04-20", "NABIL", 525),
            _make_bar("2026-04-21", "NABIL", 535),
            _make_bar("2026-04-22", "NABIL", 545),
            _make_bar("2026-04-23", "NABIL", 560),
        ]
    )
    db.upsert_corporate_events(
        [
            CorporateEvent(
                event_id="evt-nabil-dividend",
                symbol="NABIL",
                event_type="BOOK_CLOSURE",
                title="NABIL dividend and book closure",
                announced_date=date(2026, 4, 10),
                record_date=date(2026, 4, 22),
                value=35.0,
                source="fixtures",
                metadata={"dividend_yield": 0.07},
            )
        ]
    )

    service = HistoricalReplayService(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    )
    result = service.run_from_database(
        db=db,
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 23),
        capital=100_000,
        strategy_ids=["pre-book-closure"],
        portfolio_model="reinvesting",
        max_positions=3,
        benchmark_symbol="NABIL",
    )

    assert result.summary.trade_count == 1
    assert result.summary.total_buys == 1
    assert result.summary.total_sells == 1
    assert result.summary.final_equity > 100_000
    assert result.trades[0].symbol == "NABIL"

    stored_runs = db.list_backtest_runs()
    assert len(stored_runs) == 1
    assert stored_runs[0].portfolio_model == "reinvesting"
    assert stored_runs[0].benchmark_symbol == "NABIL"

    equity_curve = db.list_equity_curve_points(stored_runs[0].run_id)
    assert len(equity_curve) >= 3
    assert equity_curve[-1].equity == result.summary.final_equity


def test_historical_replay_supports_alternate_portfolio_models(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()

    bars = []
    for trade_date, close_a, close_b in [
        ("2026-04-14", 500, 300),
        ("2026-04-15", 505, 305),
        ("2026-04-16", 510, 310),
        ("2026-04-19", 515, 315),
        ("2026-04-20", 525, 325),
        ("2026-04-21", 535, 335),
        ("2026-04-22", 545, 345),
        ("2026-04-23", 560, 355),
    ]:
        bars.extend(
            [
                _make_bar(trade_date, "NABIL", close_a),
                _make_bar(trade_date, "EBL", close_b),
            ]
        )
    db.upsert_daily_bars(bars)
    db.upsert_corporate_events(
        [
            CorporateEvent(
                event_id="evt-nabil-dividend",
                symbol="NABIL",
                event_type="BOOK_CLOSURE",
                title="NABIL dividend and book closure",
                announced_date=date(2026, 4, 10),
                record_date=date(2026, 4, 22),
                value=35.0,
                source="fixtures",
                metadata={"dividend_yield": 0.07},
            ),
            CorporateEvent(
                event_id="evt-ebl-dividend",
                symbol="EBL",
                event_type="BOOK_CLOSURE",
                title="EBL dividend and book closure",
                announced_date=date(2026, 4, 10),
                record_date=date(2026, 4, 22),
                value=32.0,
                source="fixtures",
                metadata={"dividend_yield": 0.06},
            ),
        ]
    )

    service = HistoricalReplayService(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    )

    reinvesting = service.run_from_database(
        db=db,
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 23),
        capital=100_000,
        strategy_ids=["pre-book-closure"],
        portfolio_model="reinvesting",
        max_positions=3,
        benchmark_symbol="NABIL",
    )
    single_position = service.run_from_database(
        db=db,
        from_date=date(2026, 4, 14),
        to_date=date(2026, 4, 23),
        capital=100_000,
        strategy_ids=["pre-book-closure"],
        portfolio_model="single-position",
        max_positions=1,
        benchmark_symbol="NABIL",
    )

    assert reinvesting.summary.trade_count == 2
    assert single_position.summary.trade_count == 1
    assert reinvesting.summary.portfolio_model == "reinvesting"
    assert single_position.summary.portfolio_model == "single-position"
