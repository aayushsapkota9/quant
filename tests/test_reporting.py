from __future__ import annotations

from datetime import date

from quant.domain.models import DailyBar, SectorBar, Symbol
from quant.performance import SignalPerformanceService
from quant.rotation import SectorRotationService
from quant.reporting import render_daily_report


def test_daily_report_renders_empty_signal_performance_sections() -> None:
    windows = SignalPerformanceService().build_windows(
        as_of=date(2026, 4, 15),
        signals=[],
        bars_by_symbol={},
        latest_bars={},
    )

    report = render_daily_report(
        as_of=date(2026, 4, 15),
        signals=[],
        intents=[],
        performance_windows=windows,
    )

    assert "## Last 7 Days Signal Performance" in report
    assert "## Last 30 Days Signal Performance" in report
    assert "Mark-to-market signal performance from reference entry price; not realized trade P&L." in report
    assert "No priced signals in this window." in report


def test_daily_report_renders_sector_rotation_section_when_present() -> None:
    rotation = SectorRotationService().build_snapshot(
        as_of=date(2026, 4, 15),
        sector_bars=[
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
        ],
        daily_bars=[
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
        ],
        symbols=[Symbol(symbol="UMHL", sector="HYDRO")],
        short_window=2,
        medium_window=2,
        top_sectors=1,
        top_stocks=1,
    )

    report = render_daily_report(
        as_of=date(2026, 4, 15),
        signals=[],
        intents=[],
        sector_rotation=rotation,
    )

    assert "## Sector Rotation" in report
    assert "HYDRO" in report
    assert "UMHL" in report


def test_daily_report_renders_collection_issues_when_present() -> None:
    report = render_daily_report(
        as_of=date(2026, 4, 15),
        signals=[],
        intents=[],
        collection_issues=[
            "sharesansar-prices failed: ConnectionError: dns failure",
        ],
    )

    assert "## Collection Status" in report
    assert "latest successfully stored data" in report
    assert "sharesansar-prices failed" in report
