from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from quant.cli import app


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
    assert "NABIL" in report_path.read_text(encoding="utf-8")
