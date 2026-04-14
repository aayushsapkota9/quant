from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from typer.testing import CliRunner

from quant.cli import app
from quant.config import QuantPaths
from quant.domain.models import CorporateEvent, DailyBar, NoticeItem, Symbol
from quant.storage.db import Database


runner = CliRunner()


def _seed_cli_workspace(root: Path) -> Database:
    paths = QuantPaths.from_root(root)
    db = Database(paths.database_path)
    db.init_schema()
    db.upsert_symbols([Symbol(symbol="NABIL", name="Nabil", sector="BANKING")])
    db.upsert_daily_bars(
        [
            DailyBar(trade_date=date(2026, 4, 14), symbol="NABIL", open=500, high=500, low=500, close=500, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 15), symbol="NABIL", open=505, high=505, low=505, close=505, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 16), symbol="NABIL", open=510, high=510, low=510, close=510, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 19), symbol="NABIL", open=515, high=515, low=515, close=515, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 20), symbol="NABIL", open=525, high=525, low=525, close=525, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 21), symbol="NABIL", open=535, high=535, low=535, close=535, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 22), symbol="NABIL", open=545, high=545, low=545, close=545, volume=10000, metadata={"sector": "BANKING"}),
            DailyBar(trade_date=date(2026, 4, 23), symbol="NABIL", open=560, high=560, low=560, close=560, volume=10000, metadata={"sector": "BANKING"}),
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
    db.upsert_notice_items(
        [
            NoticeItem(
                notice_id="notice-1",
                source="sharehub",
                published_at=datetime(2026, 4, 14, 10, 0, tzinfo=UTC),
                title="Nabil special dividend approved",
                url="https://example.com/nabil/dividend",
                body="A strong dividend update for shareholders.",
                metadata={"symbol": "NABIL"},
            )
        ]
    )
    return db


def test_cli_exposes_production_commands(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    _seed_cli_workspace(root)

    result = runner.invoke(
        app,
        [
            "optimize",
            "--strategy",
            "pre-book-closure",
            "--from",
            "2026-04-14",
            "--to",
            "2026-04-23",
            "--capital",
            "100000",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "Optimization complete" in result.stdout

    result = runner.invoke(
        app,
        [
            "build-sector-profiles",
            "--as-of",
            "2026-04-23",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "Built" in result.stdout

    result = runner.invoke(
        app,
        [
            "factor-ai",
            "--as-of",
            "2026-04-14",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "AI annotations" in result.stdout

    result = runner.invoke(
        app,
        [
            "prove",
            "--as-of",
            "2026-04-14",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "Provenance checks" in result.stdout

    result = runner.invoke(app, ["serve", "--help"])
    assert result.exit_code == 0
    assert "Run the internal research UI" in result.stdout
