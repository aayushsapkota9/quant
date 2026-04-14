from __future__ import annotations

from datetime import date

from quant.domain.models import DailyBar, Signal
from quant.performance import SignalPerformanceService


def make_signal(
    *,
    signal_id: str,
    strategy_id: str,
    symbol: str,
    signal_date: date,
    entry_window_start: date,
    thesis: str = "Test thesis",
) -> Signal:
    return Signal(
        signal_id=signal_id,
        strategy_id=strategy_id,
        symbol=symbol,
        side="BUY",
        signal_date=signal_date,
        entry_window_start=entry_window_start,
        entry_window_end=entry_window_start,
        confidence=0.75,
        thesis=thesis,
        expected_holding_days=5,
        invalidation_rule="Test invalidation",
    )


def make_bar(symbol: str, trade_date: date, close: float) -> DailyBar:
    return DailyBar(
        trade_date=trade_date,
        symbol=symbol,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1_000,
    )


def test_signal_performance_service_builds_rolling_windows_and_metrics() -> None:
    as_of = date(2026, 4, 15)
    signals = [
        make_signal(
            signal_id="sig-1",
            strategy_id="pre-book-closure",
            symbol="AAA",
            signal_date=date(2026, 4, 14),
            entry_window_start=date(2026, 4, 14),
            thesis="Recent winner",
        ),
        make_signal(
            signal_id="sig-2",
            strategy_id="rights-dislocation",
            symbol="BBB",
            signal_date=date(2026, 3, 20),
            entry_window_start=date(2026, 3, 20),
            thesis="Older loser",
        ),
        make_signal(
            signal_id="sig-3",
            strategy_id="bonus-adjustment",
            symbol="CCC",
            signal_date=date(2026, 3, 10),
            entry_window_start=date(2026, 3, 10),
            thesis="Outside window",
        ),
    ]
    bars_by_symbol = {
        "AAA": [
            make_bar("AAA", date(2026, 4, 14), 100.0),
            make_bar("AAA", date(2026, 4, 15), 110.0),
        ],
        "BBB": [
            make_bar("BBB", date(2026, 3, 20), 200.0),
            make_bar("BBB", date(2026, 4, 15), 180.0),
        ],
        "CCC": [
            make_bar("CCC", date(2026, 3, 10), 50.0),
            make_bar("CCC", date(2026, 4, 15), 70.0),
        ],
    }
    latest_bars = {symbol: bars[-1] for symbol, bars in bars_by_symbol.items()}

    windows = SignalPerformanceService().build_windows(
        as_of=as_of,
        signals=signals,
        bars_by_symbol=bars_by_symbol,
        latest_bars=latest_bars,
    )
    windows_by_days = {window.window_days: window for window in windows}

    seven_day = windows_by_days[7]
    assert seven_day.summary.total_signals == 1
    assert seven_day.summary.priced_signals == 1
    assert seven_day.summary.unavailable_signals == 0
    assert len(seven_day.rows) == 1
    assert seven_day.rows[0].symbol == "AAA"
    assert seven_day.rows[0].entry_reference_date == date(2026, 4, 14)
    assert seven_day.rows[0].current_price == 110.0
    assert seven_day.rows[0].price_change == 10.0
    assert seven_day.rows[0].return_pct == 0.10
    assert seven_day.rows[0].days_open == 1

    thirty_day = windows_by_days[30]
    assert thirty_day.summary.total_signals == 2
    assert thirty_day.summary.priced_signals == 2
    assert thirty_day.summary.unavailable_signals == 0
    assert thirty_day.summary.avg_return_pct == 0.0
    assert thirty_day.summary.win_rate == 0.5
    assert thirty_day.summary.best_symbol == "AAA"
    assert thirty_day.summary.best_return_pct == 0.10
    assert thirty_day.summary.worst_symbol == "BBB"
    assert thirty_day.summary.worst_return_pct == -0.10
    assert [row.symbol for row in thirty_day.rows] == ["AAA", "BBB"]


def test_signal_performance_service_counts_missing_prices_as_unavailable() -> None:
    as_of = date(2026, 4, 15)
    signals = [
        make_signal(
            signal_id="sig-missing-entry",
            strategy_id="pre-book-closure",
            symbol="MISSREF",
            signal_date=date(2026, 4, 14),
            entry_window_start=date(2026, 4, 14),
        ),
        make_signal(
            signal_id="sig-missing-latest",
            strategy_id="pre-book-closure",
            symbol="MISSLATEST",
            signal_date=date(2026, 4, 13),
            entry_window_start=date(2026, 4, 13),
        ),
    ]
    bars_by_symbol = {
        "MISSLATEST": [make_bar("MISSLATEST", date(2026, 4, 13), 100.0)],
    }
    latest_bars = {}

    windows = SignalPerformanceService().build_windows(
        as_of=as_of,
        signals=signals,
        bars_by_symbol=bars_by_symbol,
        latest_bars=latest_bars,
    )
    seven_day = {window.window_days: window for window in windows}[7]

    assert seven_day.summary.total_signals == 2
    assert seven_day.summary.priced_signals == 0
    assert seven_day.summary.unavailable_signals == 2
    assert seven_day.rows == []
