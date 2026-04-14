from __future__ import annotations

from datetime import date
from pathlib import Path

from typer.testing import CliRunner

from quant.config import QuantPaths
from quant.cli import app
from quant.domain.models import DailyBar, SectorBar, Signal, Symbol
from quant.storage.db import Database


runner = CliRunner()

DAILY_BARS_CSV = """trade_date,symbol,open,high,low,close,volume,adjusted_close
2026-04-14,NABIL,500,505,495,500,20000,500
"""

CORPORATE_EVENTS_CSV = """event_id,symbol,event_type,title,announced_date,record_date,ex_date,value,source,metadata_json
evt-1,NABIL,CASH_DIVIDEND,35% cash dividend,2026-04-01,2026-04-22,,35,fixtures,"{""dividend_yield"": 0.07}"
"""


def test_cli_supports_import_normalize_scan_paper_and_report(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    daily_bars_path = tmp_path / "daily_bars.csv"
    events_path = tmp_path / "events.csv"
    report_path = tmp_path / "daily-report.md"
    daily_bars_path.write_text(DAILY_BARS_CSV, encoding="utf-8")
    events_path.write_text(CORPORATE_EVENTS_CSV, encoding="utf-8")

    result = runner.invoke(
        app,
        ["import", "daily_bars", str(daily_bars_path), "--root", str(root)],
    )
    assert result.exit_code == 0

    result = runner.invoke(
        app,
        ["import", "corporate_events", str(events_path), "--root", str(root)],
    )
    assert result.exit_code == 0

    result = runner.invoke(app, ["normalize", "--root", str(root)])
    assert result.exit_code == 0
    assert "normalized 2 snapshot" in result.stdout.lower()

    result = runner.invoke(
        app,
        ["scan", "pre-book-closure", "--as-of", "2026-04-14", "--root", str(root)],
    )
    assert result.exit_code == 0
    assert "nabil" in result.stdout.lower()

    result = runner.invoke(
        app,
        ["backtest", "pre-book-closure", "--as-of", "2026-04-14", "--root", str(root)],
    )
    assert result.exit_code == 0
    assert "pre-book-closure" in result.stdout.lower()

    result = runner.invoke(
        app,
        ["paper", "--as-of", "2026-04-14", "--capital", "100000", "--root", str(root)],
    )
    assert result.exit_code == 0
    assert "execution intent" in result.stdout.lower()

    result = runner.invoke(
        app,
        [
            "report",
            "--as-of",
            "2026-04-14",
            "--output",
            str(report_path),
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert report_path.exists()
    report_text = report_path.read_text(encoding="utf-8")
    assert "NABIL" in report_text
    assert "## Last 7 Days Signal Performance" in report_text
    assert "## Last 30 Days Signal Performance" in report_text


def test_cli_supports_rolling_signal_performance_views(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    paths = QuantPaths.from_root(root)
    db = Database(paths.database_path)
    db.init_schema()

    db.upsert_daily_bars(
        [
            DailyBar(
                trade_date=date(2026, 3, 20),
                symbol="BBB",
                open=200,
                high=200,
                low=200,
                close=200,
                volume=1000,
            ),
            DailyBar(
                trade_date=date(2026, 4, 14),
                symbol="AAA",
                open=100,
                high=100,
                low=100,
                close=100,
                volume=1000,
            ),
            DailyBar(
                trade_date=date(2026, 4, 15),
                symbol="AAA",
                open=110,
                high=110,
                low=110,
                close=110,
                volume=1000,
            ),
            DailyBar(
                trade_date=date(2026, 4, 15),
                symbol="BBB",
                open=180,
                high=180,
                low=180,
                close=180,
                volume=1000,
            ),
        ]
    )
    db.replace_signals(
        "pre-book-closure",
        date.fromisoformat("2026-04-14"),
        [
            Signal(
                signal_id="sig-aaa",
                strategy_id="pre-book-closure",
                symbol="AAA",
                side="BUY",
                signal_date=date.fromisoformat("2026-04-14"),
                entry_window_start=date.fromisoformat("2026-04-14"),
                entry_window_end=date.fromisoformat("2026-04-14"),
                confidence=0.9,
                thesis="Recent signal",
                expected_holding_days=5,
                invalidation_rule="Break thesis",
            )
        ],
    )
    db.replace_signals(
        "rights-dislocation",
        date.fromisoformat("2026-03-20"),
        [
            Signal(
                signal_id="sig-bbb",
                strategy_id="rights-dislocation",
                symbol="BBB",
                side="BUY",
                signal_date=date.fromisoformat("2026-03-20"),
                entry_window_start=date.fromisoformat("2026-03-20"),
                entry_window_end=date.fromisoformat("2026-03-20"),
                confidence=0.8,
                thesis="Older signal",
                expected_holding_days=5,
                invalidation_rule="Break thesis",
            )
        ],
    )

    result = runner.invoke(
        app,
        ["performance", "--as-of", "2026-04-15", "--root", str(root)],
    )
    assert result.exit_code == 0
    assert "Last 7 Days Signal Performance" in result.stdout
    assert "Last 30 Days Signal Performance" in result.stdout
    assert "AAA" in result.stdout
    assert "BBB" in result.stdout

    result = runner.invoke(
        app,
        [
            "performance",
            "--as-of",
            "2026-04-15",
            "--window",
            "7",
            "--strategy",
            "pre-book-closure",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "Last 7 Days Signal Performance" in result.stdout
    assert "Last 30 Days Signal Performance" not in result.stdout
    assert "AAA" in result.stdout
    assert "BBB" not in result.stdout


def test_cli_supports_sector_rotation_output(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    paths = QuantPaths.from_root(root)
    db = Database(paths.database_path)
    db.init_schema()

    db.upsert_sector_bars(
        [
            SectorBar(
                trade_date=date(2026, 4, 14),
                sector="HYDRO",
                open=110,
                high=110,
                low=110,
                close=110,
                volume=1_000_000,
            ),
            SectorBar(
                trade_date=date(2026, 4, 15),
                sector="HYDRO",
                open=120,
                high=120,
                low=120,
                close=120,
                volume=1_000_000,
            ),
        ]
    )
    db.upsert_daily_bars(
        [
            DailyBar(
                trade_date=date(2026, 4, 14),
                symbol="UMHL",
                open=250,
                high=250,
                low=250,
                close=250,
                volume=100_000,
            ),
            DailyBar(
                trade_date=date(2026, 4, 15),
                symbol="UMHL",
                open=275,
                high=275,
                low=275,
                close=275,
                volume=100_000,
            ),
        ]
    )
    db.upsert_symbols([Symbol(symbol="UMHL", sector="HYDRO")])

    result = runner.invoke(
        app,
        [
            "sector-rotation",
            "--as-of",
            "2026-04-15",
            "--short-window",
            "2",
            "--medium-window",
            "2",
            "--top-sectors",
            "1",
            "--top-stocks",
            "1",
            "--root",
            str(root),
        ],
    )
    assert result.exit_code == 0
    assert "Sector Rotation Report" in result.stdout
    assert "HYDRO" in result.stdout
    assert "UMHL" in result.stdout
