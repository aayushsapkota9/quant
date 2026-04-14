from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

import typer

from quant.backtest.portfolio import PortfolioBacktester, evaluate_promotion
from quant.collectors.sources import build_default_collectors
from quant.collectors.http import HTTPCollector
from quant.config import QuantPaths
from quant.ingestion.normalize import Normalizer
from quant.paper.service import PaperTradeService
from quant.pipeline import DailyPipelineRunner
from quant.reporting import write_daily_report
from quant.domain.calendar import NepalTradingCalendar
from quant.domain.costs import NepseCostModel
from quant.scheduler import default_daily_jobs, render_schedule_plan
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore
from quant.strategies.registry import get_strategy


app = typer.Typer(help="Research-first NEPSE trading platform")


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
    path = write_daily_report(as_of=as_of_date, output_path=output, signals=signals, intents=intents)
    typer.echo(f"Wrote report to {path}")


@app.command("run-daily")
def run_daily(
    as_of: str = typer.Option(..., "--as-of"),
    capital: float = typer.Option(..., "--capital"),
    root: Path = typer.Option(Path("."), "--root", file_okay=False, dir_okay=True),
    skip_collect: bool = typer.Option(False, "--skip-collect"),
) -> None:
    paths = QuantPaths.from_root(root)
    runner = DailyPipelineRunner(paths=paths)
    result = runner.run(
        as_of=parse_iso_date(as_of),
        capital=capital,
        skip_collect=skip_collect,
    )
    typer.echo(
        f"Daily pipeline complete: collected={result.collected_snapshots} "
        f"normalized={result.normalized_snapshots}/{result.normalized_records} "
        f"signals={result.signal_count} intents={result.intent_count} "
        f"report={result.report_path}"
    )


@app.command("schedule-plan")
def schedule_plan() -> None:
    typer.echo(render_schedule_plan(default_daily_jobs()))


def _bars_by_symbol(bars):
    grouped: dict[str, list] = {}
    for bar in bars:
        grouped.setdefault(bar.symbol, []).append(bar)
    return grouped
