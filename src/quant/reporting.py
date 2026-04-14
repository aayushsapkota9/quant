from __future__ import annotations

from datetime import date
from pathlib import Path

from quant.domain.models import BacktestRun, BacktestTrade, CorporateEvent, EquityCurvePoint, ExecutionIntent, NoticeItem, Signal
from quant.factors.auctions import AuctionOpportunitySnapshot
from quant.factors.broker_flow import BrokerFlowDaily
from quant.factors.fusion import FusedFactorRow
from quant.factors.sentiment import SentimentScore
from quant.performance import SignalPerformanceWindow
from quant.rotation import SectorRotationSnapshot


def render_daily_report(
    *,
    as_of: date,
    signals: list[Signal],
    intents: list[ExecutionIntent],
    collection_issues: list[str] | None = None,
    corporate_events: list[CorporateEvent] | None = None,
    notice_items: list[NoticeItem] | None = None,
    performance_windows: list[SignalPerformanceWindow] | None = None,
    sector_rotation: SectorRotationSnapshot | None = None,
) -> str:
    lines = [f"# Daily NEPSE Research Report - {as_of.isoformat()}"]
    if collection_issues:
        lines.extend(
            [
                "",
                "## Collection Status",
                "",
                "- Live collection had one or more errors. Analysis below uses the latest successfully stored data where a live refresh was unavailable.",
            ]
        )
        for issue in collection_issues:
            lines.append(f"- {issue}")
    lines.extend(["", "## Signals"])
    if not signals:
        lines.append("- No qualifying signals.")
    else:
        for signal in signals:
            lines.append(
                f"- {signal.symbol}: {signal.thesis} "
                f"(confidence {signal.confidence:.2f}, hold ~{signal.expected_holding_days} days)"
            )

    if performance_windows:
        lines.extend([""])
        lines.extend(_render_signal_performance_lines(windows=performance_windows, heading_level=2))

    if sector_rotation is not None:
        lines.extend([""])
        lines.extend(_render_sector_rotation_lines(snapshot=sector_rotation, heading_level=2))

    if corporate_events:
        lines.extend(["", "## Recent Corporate Events"])
        for event in corporate_events[-5:]:
            lines.append(f"- {event.symbol}: {event.title}")

    if notice_items:
        lines.extend(["", "## Official Notices"])
        for notice in notice_items[-5:]:
            lines.append(f"- {notice.source}: {notice.title}")

    lines.extend(["", "## Manual Execution Tickets"])
    if not intents:
        lines.append("- No execution intents.")
    else:
        for intent in intents:
            lines.append(
                f"- {intent.symbol} {intent.side} {intent.qty} shares between "
                f"{intent.price_band_low:.2f}-{intent.price_band_high:.2f} by {intent.valid_until.isoformat()}."
            )
    return "\n".join(lines) + "\n"


def write_daily_report(
    *,
    as_of: date,
    output_path: Path,
    signals: list[Signal],
    intents: list[ExecutionIntent],
    collection_issues: list[str] | None = None,
    corporate_events: list[CorporateEvent] | None = None,
    notice_items: list[NoticeItem] | None = None,
    performance_windows: list[SignalPerformanceWindow] | None = None,
    sector_rotation: SectorRotationSnapshot | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_daily_report(
            as_of=as_of,
            signals=signals,
            intents=intents,
            collection_issues=collection_issues,
            corporate_events=corporate_events,
            notice_items=notice_items,
            performance_windows=performance_windows,
            sector_rotation=sector_rotation,
        ),
        encoding="utf-8",
    )
    return output_path


def render_signal_performance_report(
    *,
    as_of: date,
    windows: list[SignalPerformanceWindow],
) -> str:
    lines = [
        f"# Signal Performance Report - {as_of.isoformat()}",
        "",
    ]
    lines.extend(_render_signal_performance_lines(windows=windows, heading_level=2))
    return "\n".join(lines) + "\n"


def render_sector_rotation_report(
    *,
    as_of: date,
    snapshot: SectorRotationSnapshot,
) -> str:
    lines = [
        f"# Sector Rotation Report - {as_of.isoformat()}",
        "",
    ]
    lines.extend(_render_sector_rotation_lines(snapshot=snapshot, heading_level=2))
    return "\n".join(lines) + "\n"


def render_backtest_report(
    *,
    run: BacktestRun,
    trades: list[BacktestTrade],
    equity_curve: list[EquityCurvePoint],
) -> str:
    summary = dict(run.summary)
    lines = [
        f"# Backtest Report - {run.run_id}",
        "",
        f"- Period: {run.from_date.isoformat()} to {run.to_date.isoformat()}",
        f"- Strategy scope: {run.strategy_id}",
        f"- Portfolio model: {run.portfolio_model}",
        f"- Starting capital: {run.capital:,.2f}",
        f"- Final equity: {_format_float(summary.get('final_equity', run.capital))}",
        f"- Trade count: {summary.get('trade_count', len(trades))}",
        f"- Win rate: {_format_pct(float(summary.get('win_rate', 0.0)))}",
        f"- Profit factor: {_format_ratio(summary.get('profit_factor', 0.0))}",
        f"- Net return: {_format_pct(float(summary.get('net_return', 0.0)))}",
        f"- CAGR: {_format_pct(float(summary.get('cagr', 0.0)))}",
        f"- Max drawdown: {_format_pct(float(summary.get('max_drawdown', 0.0)))}",
    ]
    if run.benchmark_symbol:
        lines.append(f"- Benchmark: {run.benchmark_symbol}")
        lines.append(f"- Benchmark return: {_format_pct(float(summary.get('benchmark_return', 0.0)))}")
        lines.append(f"- Relative return: {_format_pct(float(summary.get('relative_return', 0.0)))}")

    lines.extend(["", "## Trade Journal", ""])
    if not trades:
        lines.append("- No closed trades in this run.")
    else:
        lines.extend(
            [
                "| Symbol | Strategy | Entry | Exit | Qty | Entry Px | Exit Px | Gross P&L | Net P&L | Hold Days |",
                "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for trade in trades:
            lines.append(
                f"| {trade.symbol} | {trade.strategy_id} | {trade.entry_date.isoformat()} | {trade.exit_date.isoformat()} | "
                f"{trade.quantity} | {trade.entry_price:.2f} | {trade.exit_price:.2f} | {trade.gross_pnl:.2f} | "
                f"{trade.net_pnl:.2f} | {trade.holding_days} |"
            )

    lines.extend(["", "## Equity Curve", ""])
    if not equity_curve:
        lines.append("- No equity points recorded.")
    else:
        lines.extend(
            [
                "| Trade Date | Equity | Cash | Exposure | Drawdown |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for point in equity_curve:
            lines.append(
                f"| {point.trade_date.isoformat()} | {point.equity:.2f} | {point.cash:.2f} | "
                f"{point.exposure:.2f} | {_format_pct(point.drawdown)} |"
            )
    return "\n".join(lines) + "\n"


def render_research_report(
    *,
    as_of: date,
    sector_rotation: SectorRotationSnapshot,
    broker_flows: list[BrokerFlowDaily],
    auction_snapshot: AuctionOpportunitySnapshot,
    sentiment_scores: list[SentimentScore],
    fused_rows: list[FusedFactorRow],
) -> str:
    lines = [f"# Historical Research Report - {as_of.isoformat()}", ""]
    lines.extend(_render_sector_rotation_lines(snapshot=sector_rotation, heading_level=2))
    lines.extend(["", "## Broker Flow"])
    if not broker_flows:
        lines.extend(["", "- No broker-flow data available."])
    else:
        lines.extend(
            [
                "",
                "| Trade Date | Symbol | Dominant Broker | Net Qty | Accumulation |",
                "| --- | --- | --- | ---: | ---: |",
            ]
        )
        for flow in broker_flows[:10]:
            lines.append(
                f"| {flow.trade_date.isoformat()} | {flow.symbol} | {flow.dominant_broker or 'n/a'} | "
                f"{flow.dominant_net_qty} | {_format_pct(flow.accumulation_score)} |"
            )

    lines.extend(["", "## Auction Opportunities"])
    if not auction_snapshot.rows:
        lines.extend(["", "- No open auction discounts found."])
    else:
        lines.extend(
            [
                "",
                "| Symbol | Share Type | Auction Px | Market Px | Discount | Close Date |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for row in auction_snapshot.rows[:10]:
            lines.append(
                f"| {row.symbol} | {row.share_type} | {row.auction_price:.2f} | {row.market_price:.2f} | "
                f"{_format_pct(row.discount_pct)} | {(row.closing_date.isoformat() if row.closing_date else 'n/a')} |"
            )

    lines.extend(["", "## Notice And News Sentiment"])
    if not sentiment_scores:
        lines.extend(["", "- No sentiment-scored notices or news items."])
    else:
        lines.extend(
            [
                "",
                "| Symbol | Label | Score | Source | Title |",
                "| --- | --- | ---: | --- | --- |",
            ]
        )
        for score in sentiment_scores[:10]:
            lines.append(
                f"| {score.symbol} | {score.label} | {score.score:.2f} | {score.source} | {score.title} |"
            )

    lines.extend(["", "## Fused Candidates"])
    if not fused_rows:
        lines.extend(["", "- No fused factor candidates available."])
    else:
        lines.extend(
            [
                "",
                "| Symbol | Composite | Sector | Broker | Auction | Sentiment | Labels |",
                "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for row in fused_rows[:15]:
            lines.append(
                f"| {row.symbol} | {row.composite_score:.2f} | {row.sector_score:.2f} | {row.broker_score:.2f} | "
                f"{row.auction_score:.2f} | {row.sentiment_score:.2f} | {', '.join(row.labels) or 'n/a'} |"
            )
    return "\n".join(lines) + "\n"


def _render_signal_performance_lines(
    *,
    windows: list[SignalPerformanceWindow],
    heading_level: int,
) -> list[str]:
    lines: list[str] = []
    heading_prefix = "#" * heading_level
    for index, window in enumerate(windows):
        if index:
            lines.append("")
        lines.append(f"{heading_prefix} Last {window.window_days} Days Signal Performance")
        lines.append("")
        lines.append("Mark-to-market signal performance from reference entry price; not realized trade P&L.")
        lines.append("")
        lines.append(f"- Signals in window: {window.summary.total_signals}")
        lines.append(f"- Priced signals: {window.summary.priced_signals}")
        lines.append(f"- Unavailable signals: {window.summary.unavailable_signals}")
        lines.append(f"- Average return: {_format_pct(window.summary.avg_return_pct)}")
        lines.append(f"- Win rate: {_format_pct(window.summary.win_rate)}")
        if window.summary.best_symbol and window.summary.best_return_pct is not None:
            lines.append(
                f"- Best: {window.summary.best_symbol} ({_format_pct(window.summary.best_return_pct)})"
            )
        if window.summary.worst_symbol and window.summary.worst_return_pct is not None:
            lines.append(
                f"- Worst: {window.summary.worst_symbol} ({_format_pct(window.summary.worst_return_pct)})"
            )
        lines.append("")
        if not window.rows:
            lines.append("- No priced signals in this window.")
            continue

        lines.extend(
            [
                "| Signal Date | Strategy | Symbol | Entry Ref Date | Entry Ref | Current | Change | Return | Days Open |",
                "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for row in window.rows:
            lines.append(
                f"| {row.signal_date.isoformat()} | {row.strategy_id} | {row.symbol} | "
                f"{row.entry_reference_date.isoformat()} | {row.entry_reference_price:.2f} | "
                f"{row.current_price:.2f} | {row.price_change:.2f} | {_format_pct(row.return_pct)} | "
                f"{row.days_open} |"
            )
    return lines


def _render_sector_rotation_lines(
    *,
    snapshot: SectorRotationSnapshot,
    heading_level: int,
) -> list[str]:
    heading_prefix = "#" * heading_level
    lines = [f"{heading_prefix} Sector Rotation", ""]
    lines.append(
        f"Using {snapshot.short_window}-session short momentum and {snapshot.medium_window}-session medium momentum."
    )
    lines.append("")
    if not snapshot.leading_sectors:
        lines.append("- No sector rotation data available.")
        return lines

    lines.extend(
        [
            "| Sector | Label | Short Return | Medium Return | Score | Latest Close |",
            "| --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for sector in snapshot.leading_sectors:
        lines.append(
            f"| {sector.sector} | {sector.leadership_label} | {_format_pct(sector.short_return_pct)} | "
            f"{_format_pct(sector.medium_return_pct)} | {_format_pct(sector.return_score)} | {sector.latest_close:.2f} |"
        )
        stocks = snapshot.stock_leaders.get(sector.sector, [])
        if not stocks:
            lines.append(f"| {sector.sector} stock leaders | n/a | n/a | n/a | n/a | n/a |")
            continue
        for stock in stocks:
            lines.append(
                f"| {stock.symbol} ({stock.sector}) | stock leader | {_format_pct(stock.short_return_pct)} | "
                f"{_format_pct(stock.medium_return_pct)} | {_format_pct(stock.return_score)} | {stock.latest_close:.2f} |"
            )
    return lines


def _format_pct(value: float) -> str:
    return f"{value:.2%}"


def _format_float(value: object) -> str:
    return f"{float(value):,.2f}"


def _format_ratio(value: object) -> str:
    numeric = float(value)
    if numeric == float("inf"):
        return "inf"
    return f"{numeric:.2f}"
