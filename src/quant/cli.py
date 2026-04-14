from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import typer

from quant.backtest.portfolio import PortfolioBacktester, evaluate_promotion
from quant.collectors.sources import build_default_collectors
from quant.collectors.http import HTTPCollector
from quant.config import QuantPaths
from quant.domain.models import FactorSnapshot
from quant.factors.ai import AIAnnotationService
from quant.factors.auctions import AuctionOpportunityService
from quant.factors.broker_flow import BrokerFlowService
from quant.factors.fusion import FactorFusionService
from quant.factors.sentiment import SentimentScoringService
from quant.historical.backfill import build_historical_backfill_service, describe_historical_sources
from quant.historical.optimization import OptimizationService
from quant.historical.replay import HistoricalReplayService
from quant.ingestion.normalize import Normalizer
from quant.paper.service import PaperTradeService
from quant.performance import SignalPerformanceService
from quant.pipeline import DailyPipelineRunner
from quant.provenance.service import ProvenanceService
from quant.research.sector_profiles import SectorProfileService
from quant.reporting import (
    render_backtest_report,
    render_research_report,
    render_sector_rotation_report,
    render_signal_performance_report,
    write_daily_report,
)
from quant.rotation import SectorRotationService
from quant.server.app import create_app
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.scheduler import default_daily_jobs, render_schedule_plan
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore
from quant.strategies.registry import get_strategy


app = typer.Typer(help="Research-first NEPSE trading platform")
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def bootstrap(root: Path) -> tuple[QuantPaths, Database, SnapshotStore, Normalizer]:
    paths = QuantPaths.from_root(root)
    paths.ensure_directories()
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)
    normalizer = Normalizer(db, snapshots)
    return paths, db, snapshots, normalizer


def parse_iso_date(value: str) -> date:
    return date.fromisoformat(value)


def parse_window_option(value: str) -> tuple[int, ...]:
    normalized = value.strip().lower()
    if normalized == "7":
        return (7,)
    if normalized == "30":
        return (30,)
    if normalized == "both":
        return (7, 30)
    raise typer.BadParameter("window must be one of: 7, 30, both")


def parse_portfolio_model(value: str) -> str:
    normalized = value.strip().lower()
    if normalized not in {"reinvesting", "fixed-notional", "single-position"}:
        raise typer.BadParameter("portfolio-model must be one of: reinvesting, fixed-notional, single-position")
    return normalized


def parse_grid_option(values: list[str], *, strategy_id: str) -> dict[str, list[float | int]]:
    if not values:
        return _default_parameter_grid(strategy_id)
    parsed: dict[str, list[float | int]] = {}
    for item in values:
        if "=" not in item:
            raise typer.BadParameter("grid values must look like key=v1,v2")
        key, raw_values = item.split("=", 1)
        choices: list[float | int] = []
        for raw_value in raw_values.split(","):
            value = raw_value.strip()
            if not value:
                continue
            numeric = float(value)
            choices.append(int(numeric) if numeric.is_integer() else numeric)
        parsed[key.strip()] = choices
    return parsed


@app.command()
def about() -> None:
    about_path = PROJECT_ROOT / "ABOUT.md"
    if not about_path.exists():
        raise typer.BadParameter("ABOUT.md is missing from the project root")
    typer.echo(about_path.read_text(encoding="utf-8").rstrip())


@app.command()
def sources() -> None:
    lines = ["# Historical Data Sources", ""]
    for source in describe_historical_sources():
        lines.append(f"- {source.provider}: {', '.join(source.datasets)}")
        lines.append(
            f"  latest={source.supports_latest} range={source.supports_range} "
            f"symbol_filter={source.supports_symbol_filter} access={source.access}"
        )
        if source.notes:
            lines.append(f"  notes={source.notes}")
    typer.echo("\n".join(lines))


@app.command("collect")
def collect_dataset(
    dataset: str,
    url: str,
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
    format_hint: str = typer.Option("html", "--format"),
) -> None:
    _, _, snapshots, _ = bootstrap(root)
    collector = HTTPCollector(dataset=dataset, url=url, extension=format_hint)
    snapshot_id = collector.run(snapshots=snapshots, source=url)
    typer.echo(f"Saved snapshot {snapshot_id} for {dataset}")


@app.command("collect-source")
def collect_source(
    source_name: str,
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, _, snapshots, _ = bootstrap(root)
    collectors = build_default_collectors()
    if source_name not in collectors:
        raise typer.BadParameter(f"unknown source {source_name}")
    snapshot_ids = collectors[source_name].run(snapshots)
    typer.echo(f"Collected {len(snapshot_ids)} snapshots from {source_name}")


@app.command("collect-all")
def collect_all(
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, _, snapshots, _ = bootstrap(root)
    collectors = build_default_collectors()
    total = 0
    for collector in collectors.values():
        total += len(collector.run(snapshots))
    typer.echo(f"Collected {total} snapshots from {len(collectors)} live sources")


@app.command("import")
def import_dataset(
    dataset: str,
    file_path: Path,
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, _, snapshots, _ = bootstrap(root)
    payload = file_path.read_bytes()
    snapshot = snapshots.save_bytes(
        dataset=dataset,
        source=str(file_path),
        payload=payload,
        extension=file_path.suffix.lstrip(".") or "csv",
    )
    typer.echo(f"Saved snapshot {snapshot.snapshot_id} for {dataset}")


@app.command()
def normalize(
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
    dataset: Optional[str] = typer.Option(None, "--dataset"),
) -> None:
    _, _, _, normalizer = bootstrap(root)
    snapshot_count, record_count = normalizer.normalize_pending(dataset)
    typer.echo(f"Normalized {snapshot_count} snapshots into {record_count} records")


@app.command()
def backfill(
    from_date: str = typer.Option(..., "--from"),
    to_date: str = typer.Option(..., "--to"),
    dataset: list[str] = typer.Option([], "--dataset"),
    symbol: Optional[str] = typer.Option(None, "--symbol"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    service = build_historical_backfill_service(root)
    result = service.backfill(
        from_date=parse_iso_date(from_date),
        to_date=parse_iso_date(to_date),
        datasets=dataset or None,
        symbol=symbol.upper() if symbol else None,
    )
    typer.echo(
        f"Historical backfill complete: snapshots={result.snapshot_count} "
        f"normalized={result.normalized_snapshots} records={result.normalized_records} "
        f"datasets={','.join(result.datasets)}"
    )
    for warning in getattr(result, "warnings", []):
        typer.echo(f"warning: {warning}")


@app.command(help="Run grid-search optimization for a strategy over historical data")
def optimize(
    strategy: str = typer.Option(..., "--strategy"),
    from_date: str = typer.Option(..., "--from"),
    to_date: str = typer.Option(..., "--to"),
    capital: float = typer.Option(100_000, "--capital"),
    grid: list[str] = typer.Option([], "--grid"),
    portfolio_model: str = typer.Option("reinvesting", "--portfolio-model"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    result = OptimizationService().run_from_database(
        db=db,
        strategy_id=strategy,
        from_date=parse_iso_date(from_date),
        to_date=parse_iso_date(to_date),
        capital=capital,
        parameter_grid=parse_grid_option(grid, strategy_id=strategy),
        portfolio_model=parse_portfolio_model(portfolio_model),
    )
    best = result.best_trial
    typer.echo(
        f"Optimization complete: run_id={result.run.run_id} trials={result.trial_count} "
        f"best_score={(best.score if best else 0.0):.4f} best_params={(best.parameters if best else {})}"
    )


@app.command("build-sector-profiles")
def build_sector_profiles(
    as_of: str = typer.Option(..., "--as-of"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    profiles = SectorProfileService().build_profiles(
        as_of=parse_iso_date(as_of),
        sector_bars=db.list_sector_bars(),
        daily_bars=db.list_daily_bars(),
        symbols=db.list_symbols(),
    )
    db.replace_sector_profiles(profiles)
    typer.echo(f"Built {len(profiles)} sector profiles")


@app.command()
def scan(
    strategy_name: str,
    as_of: str = typer.Option(..., "--as-of"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    strategy = get_strategy(strategy_name)
    as_of_date = parse_iso_date(as_of)
    signals = strategy.generate_signals(
        as_of=as_of_date,
        daily_bars=db.list_daily_bars(),
        corporate_events=db.list_corporate_events(),
    )
    db.replace_signals(strategy.strategy_id, as_of_date, signals)
    typer.echo(strategy.summarize(signals))
    for signal in signals:
        typer.echo(f"{signal.symbol} {signal.side} {signal.confidence:.2f} {signal.entry_window_end.isoformat()}")


@app.command()
def backtest(
    strategy_name: str,
    as_of: str = typer.Option(..., "--as-of"),
    capital: float = typer.Option(100_000, "--capital"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    strategy = get_strategy(strategy_name)
    as_of_date = parse_iso_date(as_of)
    signals = strategy.generate_signals(
        as_of=as_of_date,
        daily_bars=db.list_daily_bars(),
        corporate_events=db.list_corporate_events(),
    )
    result = PortfolioBacktester(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    ).simulate_signals(
        strategy_id=strategy.strategy_id,
        signals=signals,
        bars_by_symbol=_bars_by_symbol(db.list_daily_bars()),
        starting_capital=capital,
    )
    gate = evaluate_promotion(
        result,
        sample_count=int(result.metadata.get("trade_count", 0)),
    )
    typer.echo(
        f"{result.strategy_id} backtest {result.period} "
        f"trades={result.metadata.get('trade_count', 0)} "
        f"net_return={result.net_return:.2%} profit_factor={result.profit_factor:.2f} "
        f"promotion={'PASS' if gate.eligible else 'HOLD'}"
    )


@app.command()
def replay(
    from_date: str = typer.Option(..., "--from"),
    to_date: str = typer.Option(..., "--to"),
    capital: float = typer.Option(100_000, "--capital"),
    strategy: list[str] = typer.Option([], "--strategy"),
    portfolio_model: str = typer.Option("reinvesting", "--portfolio-model"),
    max_positions: int = typer.Option(3, "--max-positions"),
    benchmark: Optional[str] = typer.Option(None, "--benchmark"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    result = HistoricalReplayService(
        calendar=NepalTradingCalendar(),
        costs=NepseCostModel(),
    ).run_from_database(
        db=db,
        from_date=parse_iso_date(from_date),
        to_date=parse_iso_date(to_date),
        capital=capital,
        strategy_ids=strategy or None,
        portfolio_model=parse_portfolio_model(portfolio_model),
        max_positions=max_positions,
        benchmark_symbol=benchmark,
    )
    typer.echo(
        f"Historical replay complete: run_id={result.run.run_id} "
        f"trade_count={result.summary.trade_count} final_equity={result.summary.final_equity:.2f} "
        f"net_return={result.summary.net_return:.2%}"
    )


@app.command()
def paper(
    as_of: str = typer.Option(..., "--as-of"),
    capital: float = typer.Option(..., "--capital"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    service = PaperTradeService()
    as_of_date = parse_iso_date(as_of)
    signals = db.list_signals(signal_date=as_of_date)
    intents = service.build_execution_intents(
        as_of=as_of_date,
        signals=signals,
        latest_bars=db.latest_daily_bars_by_symbol(),
        capital=capital,
    )
    db.replace_execution_intents(as_of_date, intents)
    typer.echo(f"Created {len(intents)} execution intents")
    for intent in intents:
        typer.echo(
            f"Execution intent: {intent.symbol} {intent.side} {intent.qty} "
            f"@ {intent.price_band_low:.2f}-{intent.price_band_high:.2f}"
        )


@app.command()
def report(
    as_of: str = typer.Option(..., "--as-of"),
    output: Path = typer.Option(..., "--output"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    as_of_date = parse_iso_date(as_of)
    signals = db.list_signals(signal_date=as_of_date)
    intents = db.list_execution_intents()
    performance_windows = SignalPerformanceService().build_windows_from_database(
        db=db,
        as_of=as_of_date,
    )
    sector_rotation = SectorRotationService().build_snapshot(
        as_of=as_of_date,
        sector_bars=db.list_sector_bars(),
        daily_bars=db.list_daily_bars(),
        symbols=db.list_symbols(),
    )
    path = write_daily_report(
        as_of=as_of_date,
        output_path=output,
        signals=signals,
        intents=intents,
        corporate_events=db.list_corporate_events(),
        notice_items=db.list_notice_items(),
        performance_windows=performance_windows,
        sector_rotation=sector_rotation,
    )
    typer.echo(f"Wrote report to {path}")


@app.command("report-backtest")
def report_backtest(
    run_id: str = typer.Option("latest", "--run-id"),
    output: Optional[Path] = typer.Option(None, "--output"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    runs = db.list_backtest_runs()
    if not runs:
        raise typer.BadParameter("no backtest runs found")
    selected = runs[0] if run_id == "latest" else next((run for run in runs if run.run_id == run_id), None)
    if selected is None:
        raise typer.BadParameter(f"unknown backtest run {run_id}")
    rendered = render_backtest_report(
        run=selected,
        trades=db.list_backtest_trades(selected.run_id),
        equity_curve=db.list_equity_curve_points(selected.run_id),
    )
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote backtest report to {output}")
        return
    typer.echo(rendered.rstrip())


@app.command()
def performance(
    as_of: str = typer.Option(..., "--as-of"),
    window: str = typer.Option("both", "--window"),
    strategy: Optional[str] = typer.Option(None, "--strategy"),
    output: Optional[Path] = typer.Option(None, "--output"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    as_of_date = parse_iso_date(as_of)
    windows = SignalPerformanceService().build_windows_from_database(
        db=db,
        as_of=as_of_date,
        window_days=parse_window_option(window),
        strategy_id=strategy,
    )
    rendered = render_signal_performance_report(as_of=as_of_date, windows=windows)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote performance report to {output}")
        return
    typer.echo(rendered.rstrip())


@app.command("sector-rotation")
def sector_rotation(
    as_of: str = typer.Option(..., "--as-of"),
    short_window: int = typer.Option(5, "--short-window"),
    medium_window: int = typer.Option(20, "--medium-window"),
    top_sectors: int = typer.Option(3, "--top-sectors"),
    top_stocks: int = typer.Option(3, "--top-stocks"),
    output: Optional[Path] = typer.Option(None, "--output"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    as_of_date = parse_iso_date(as_of)
    snapshot = SectorRotationService().build_snapshot(
        as_of=as_of_date,
        sector_bars=db.list_sector_bars(),
        daily_bars=db.list_daily_bars(),
        symbols=db.list_symbols(),
        short_window=short_window,
        medium_window=medium_window,
        top_sectors=top_sectors,
        top_stocks=top_stocks,
    )
    rendered = render_sector_rotation_report(as_of=as_of_date, snapshot=snapshot)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote sector rotation report to {output}")
        return
    typer.echo(rendered.rstrip())


@app.command("factor-broker-flow")
def factor_broker_flow(
    as_of: str = typer.Option(..., "--as-of"),
    lookback_days: int = typer.Option(20, "--lookback-days"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    flows = _build_broker_flow_snapshot(db=db, as_of=parse_iso_date(as_of), lookback_days=lookback_days)
    typer.echo(f"Broker flow factors computed: symbols={len(flows)}")
    for flow in flows[:10]:
        typer.echo(
            f"{flow.trade_date.isoformat()} {flow.symbol} dominant={flow.dominant_broker or 'n/a'} "
            f"net_qty={flow.dominant_net_qty} accumulation={flow.accumulation_score:.2%}"
        )


@app.command("factor-auctions")
def factor_auctions(
    as_of: str = typer.Option(..., "--as-of"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    snapshot = _build_auction_snapshot(db=db, as_of=parse_iso_date(as_of))
    typer.echo(f"Auction factors computed: symbols={len(snapshot.rows)}")
    for row in snapshot.rows[:10]:
        typer.echo(
            f"{row.symbol} auction={row.auction_price:.2f} market={row.market_price:.2f} discount={row.discount_pct:.2%}"
        )


@app.command("factor-sentiment")
def factor_sentiment(
    as_of: str = typer.Option(..., "--as-of"),
    lookback_days: int = typer.Option(30, "--lookback-days"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    scores = _build_sentiment_scores(db=db, as_of=parse_iso_date(as_of), lookback_days=lookback_days)
    typer.echo(f"Sentiment factors computed: items={len(scores)}")
    for score in scores[:10]:
        typer.echo(f"{score.symbol} {score.label} {score.score:.2f} {score.title}")


@app.command("factor-ai")
def factor_ai(
    as_of: str = typer.Option(..., "--as-of"),
    lookback_days: int = typer.Option(30, "--lookback-days"),
    provider: Optional[str] = typer.Option(None, "--provider"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    as_of_date = parse_iso_date(as_of)
    window_start = as_of_date - timedelta(days=lookback_days)
    items = [
        item for item in [*db.list_notice_items(), *db.list_news_items()]
        if window_start <= item.published_at.date() <= as_of_date
    ]
    annotations = AIAnnotationService().annotate_items(
        db=db,
        items=items,
        as_of=as_of_date,
        provider_name=provider,
    )
    typer.echo(f"AI annotations computed: items={len(annotations)}")
    for annotation in annotations[:10]:
        typer.echo(
            f"{annotation.symbol or 'n/a'} {annotation.impact_direction} {annotation.impact_magnitude} "
            f"{annotation.provider}:{annotation.model}"
        )


@app.command("report-research")
def report_research(
    as_of: str = typer.Option(..., "--as-of"),
    output: Optional[Path] = typer.Option(None, "--output"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    as_of_date = parse_iso_date(as_of)
    sector_snapshot = SectorRotationService().build_snapshot(
        as_of=as_of_date,
        sector_bars=db.list_sector_bars(),
        daily_bars=db.list_daily_bars(),
        symbols=db.list_symbols(),
    )
    broker_flows = _build_broker_flow_snapshot(db=db, as_of=as_of_date)
    auction_snapshot = _build_auction_snapshot(db=db, as_of=as_of_date)
    sentiment_scores = _build_sentiment_scores(db=db, as_of=as_of_date)
    fused_rows = FactorFusionService().combine(
        as_of=as_of_date,
        sector_snapshot=sector_snapshot,
        broker_flows=broker_flows,
        auction_snapshot=auction_snapshot,
        sentiment_scores=sentiment_scores,
    )
    db.replace_factor_snapshots(
        as_of=as_of_date,
        factor_name="fusion",
        snapshots=[
            FactorSnapshot(
                as_of=as_of_date,
                symbol=row.symbol,
                factor_name="fusion",
                factor_value=row.composite_score,
                factor_label=",".join(row.labels),
                metadata={
                    "sector_score": row.sector_score,
                    "broker_score": row.broker_score,
                    "auction_score": row.auction_score,
                    "sentiment_score": row.sentiment_score,
                },
            )
            for row in fused_rows
        ],
    )
    rendered = render_research_report(
        as_of=as_of_date,
        sector_rotation=sector_snapshot,
        broker_flows=broker_flows,
        auction_snapshot=auction_snapshot,
        sentiment_scores=sentiment_scores,
        fused_rows=fused_rows,
    )
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote research report to {output}")
        return
    typer.echo(rendered.rstrip())


@app.command()
def prove(
    as_of: str = typer.Option(..., "--as-of"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    _, db, _, _ = bootstrap(root)
    as_of_date = parse_iso_date(as_of)
    service = ProvenanceService()
    signals = db.list_signals(signal_date=as_of_date)
    results = [service.check_signal(db=db, signal=signal, as_of=as_of_date) for signal in signals]
    typer.echo(f"Provenance checks complete: signals={len(results)}")
    for result in results[:10]:
        typer.echo(f"{result.signal_id} {result.status}")


@app.command("run-daily")
def run_daily(
    as_of: str = typer.Option(..., "--as-of"),
    capital: float = typer.Option(..., "--capital"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
    skip_collect: bool = typer.Option(False, "--skip-collect"),
    strict_collect: bool = typer.Option(False, "--strict-collect"),
) -> None:
    paths = QuantPaths.from_root(root)
    runner = DailyPipelineRunner(paths=paths)
    result = runner.run(
        as_of=parse_iso_date(as_of),
        capital=capital,
        skip_collect=skip_collect,
        fail_on_collect_error=strict_collect,
    )
    typer.echo(
        f"Daily pipeline complete: collected={result.collected_snapshots} "
        f"collector_failures={result.collector_failures} "
        f"normalized={result.normalized_snapshots}/{result.normalized_records} "
        f"signals={result.signal_count} intents={result.intent_count} "
        f"report={result.report_path}"
    )


@app.command("schedule-plan")
def schedule_plan() -> None:
    typer.echo(render_schedule_plan(default_daily_jobs()))


@app.command(help="Run the internal research UI")
def serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8000, "--port"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
) -> None:
    import uvicorn

    paths = QuantPaths.from_root(root)
    uvicorn.run(create_app(paths), host=host, port=port)


def _bars_by_symbol(bars):
    grouped: dict[str, list] = {}
    for bar in bars:
        grouped.setdefault(bar.symbol, []).append(bar)
    return grouped


def _build_broker_flow_snapshot(*, db: Database, as_of: date, lookback_days: int = 20):
    start_date = as_of - timedelta(days=max(lookback_days * 2, lookback_days))
    trades = [
        trade for trade in db.list_floorsheet_trades() if start_date <= trade.trade_date <= as_of
    ]
    flows = BrokerFlowService().build_daily(trades)
    db.upsert_broker_flow_daily(flows)
    latest_by_symbol = {}
    for flow in flows:
        latest_by_symbol[flow.symbol] = flow
    db.replace_factor_snapshots(
        as_of=as_of,
        factor_name="broker_flow",
        snapshots=[
            FactorSnapshot(
                as_of=as_of,
                symbol=flow.symbol,
                factor_name="broker_flow",
                factor_value=flow.accumulation_score,
                factor_label=flow.dominant_broker,
                metadata={
                    "trade_date": flow.trade_date.isoformat(),
                    "dominant_net_qty": flow.dominant_net_qty,
                    "top_buyer_broker": flow.top_buyer_broker,
                    "top_seller_broker": flow.top_seller_broker,
                },
            )
            for flow in latest_by_symbol.values()
        ],
    )
    return sorted(
        latest_by_symbol.values(),
        key=lambda flow: (flow.accumulation_score, flow.trade_date, flow.symbol),
        reverse=True,
    )


def _build_auction_snapshot(*, db: Database, as_of: date):
    snapshot = AuctionOpportunityService().build_snapshot(
        as_of=as_of,
        auctions=db.list_auction_items(),
        latest_bars=db.latest_daily_bars_by_symbol(),
    )
    db.replace_factor_snapshots(
        as_of=as_of,
        factor_name="auction_discount",
        snapshots=[
            FactorSnapshot(
                as_of=as_of,
                symbol=row.symbol,
                factor_name="auction_discount",
                factor_value=row.discount_pct,
                factor_label=row.share_type,
                metadata={
                    "auction_id": row.auction_id,
                    "closing_date": row.closing_date.isoformat() if row.closing_date else None,
                    "auction_price": row.auction_price,
                    "market_price": row.market_price,
                },
            )
            for row in snapshot.rows
        ],
    )
    return snapshot


def _build_sentiment_scores(*, db: Database, as_of: date, lookback_days: int = 30):
    window_start = as_of - timedelta(days=lookback_days)
    items = [
        item for item in db.list_notice_items() if window_start <= item.published_at.date() <= as_of
    ]
    items.extend(
        item for item in db.list_news_items() if window_start <= item.published_at.date() <= as_of
    )
    scores = SentimentScoringService().score_items(items=items)
    averages: dict[str, list[float]] = {}
    labels: dict[str, str] = {}
    for score in scores:
        averages.setdefault(score.symbol, []).append(score.score)
        labels[score.symbol] = score.label
    db.replace_factor_snapshots(
        as_of=as_of,
        factor_name="sentiment",
        snapshots=[
            FactorSnapshot(
                as_of=as_of,
                symbol=symbol,
                factor_name="sentiment",
                factor_value=round(sum(values) / len(values), 6),
                factor_label=labels.get(symbol),
                metadata={"lookback_days": lookback_days},
            )
            for symbol, values in averages.items()
        ],
    )
    return scores


def _default_parameter_grid(strategy_id: str) -> dict[str, list[float | int]]:
    if strategy_id == "pre-book-closure":
        return {
            "min_days_to_record": [3, 5, 7],
            "min_dividend_yield": [0.03, 0.05, 0.07],
        }
    if strategy_id == "bonus-adjustment":
        return {"min_discount": [0.02, 0.03, 0.05]}
    if strategy_id == "rights-dislocation":
        return {"min_discount": [0.10, 0.15, 0.20]}
    if strategy_id == "lock-in-expiry":
        return {"warning_window_days": [15, 30, 45]}
    return {}


def main() -> None:
    app()


if __name__ == "__main__":
    main()
