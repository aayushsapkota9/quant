from __future__ import annotations

from datetime import date
from pathlib import Path

from typer.testing import CliRunner

from quant.cli import app
from quant.config import QuantPaths
from quant.domain.models import CorporateEvent, DailyBar
from quant.storage.db import Database


runner = CliRunner()


def _seed_replay_dataset(root: Path) -> Database:
    paths = QuantPaths.from_root(root)
    db = Database(paths.database_path)
    db.init_schema()
    db.upsert_daily_bars(
        [
            DailyBar(trade_date=date(2026, 4, 14), symbol="NABIL", open=500, high=500, low=500, close=500, volume=10000),
            DailyBar(trade_date=date(2026, 4, 15), symbol="NABIL", open=505, high=505, low=505, close=505, volume=10000),
            DailyBar(trade_date=date(2026, 4, 16), symbol="NABIL", open=510, high=510, low=510, close=510, volume=10000),
            DailyBar(trade_date=date(2026, 4, 19), symbol="NABIL", open=520, high=520, low=520, close=520, volume=10000),
            DailyBar(trade_date=date(2026, 4, 20), symbol="NABIL", open=530, high=530, low=530, close=530, volume=10000),
            DailyBar(trade_date=date(2026, 4, 21), symbol="NABIL", open=540, high=540, low=540, close=540, volume=10000),
            DailyBar(trade_date=date(2026, 4, 22), symbol="NABIL", open=550, high=550, low=550, close=550, volume=10000),
            DailyBar(trade_date=date(2026, 4, 23), symbol="NABIL", open=560, high=560, low=560, close=560, volume=10000),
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
    return db


def test_cli_supports_about_sources_replay_and_reporting(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    _seed_replay_dataset(root)

    result = runner.invoke(app, ["about"])
    assert result.exit_code == 0
    assert "Historical replay" in result.stdout

    result = runner.invoke(app, ["sources"])
    assert result.exit_code == 0
    assert "nepalipaisa" in result.stdout.lower()
    assert "floorsheet_trades" in result.stdout.lower()

    result = runner.invoke(
        app,
        [
            "replay",
            "--from",
            "2026-04-14",
            "--to",
            "2026-04-23",
            "--capital",
            "100000",
            "--strategy",
            "pre-book-closure",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "trade_count=1" in result.stdout.lower()

    result = runner.invoke(
        app,
        [
            "report-backtest",
            "--run-id",
            "latest",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "Backtest Report" in result.stdout
    assert "NABIL" in result.stdout


def test_cli_backfill_uses_service_and_reports_summary(monkeypatch, tmp_path: Path) -> None:
    root = tmp_path / "workspace"

    class FakeResult:
        snapshot_count = 4
        normalized_snapshots = 4
        normalized_records = 12
        datasets = ["daily_bars", "notice_items"]

    class FakeService:
        def backfill(self, **kwargs):
            assert kwargs["from_date"] == date(2026, 1, 1)
            assert kwargs["to_date"] == date(2026, 1, 31)
            return FakeResult()

    monkeypatch.setattr("quant.cli.build_historical_backfill_service", lambda root: FakeService())

    result = runner.invoke(
        app,
        [
            "backfill",
            "--from",
            "2026-01-01",
            "--to",
            "2026-01-31",
            "--dataset",
            "daily_bars",
            "--dataset",
            "notice_items",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "snapshots=4" in result.stdout.lower()
    assert "records=12" in result.stdout.lower()


def test_about_document_exists_and_lists_general_user_commands() -> None:
    about_path = Path(__file__).resolve().parents[1] / "ABOUT.md"
    assert about_path.exists()
    about_text = about_path.read_text(encoding="utf-8")
    assert "quant replay" in about_text
    assert "quant backfill" in about_text
    assert "quant report-research" in about_text
