from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from quant.collectors.sources import build_default_collectors
from quant.config import QuantPaths
from quant.ingestion.normalize import Normalizer
from quant.paper.service import PaperTradeService
from quant.performance import SignalPerformanceService
from quant.reporting import write_daily_report
from quant.rotation import SectorRotationService
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore
from quant.strategies.registry import list_strategies


@dataclass(slots=True)
class DailyPipelineResult:
    collected_snapshots: int
    collector_failures: int
    collection_issues: list[str]
    normalized_snapshots: int
    normalized_records: int
    signal_count: int
    intent_count: int
    report_path: Path


class DailyPipelineRunner:
    def __init__(
        self,
        *,
        paths: QuantPaths,
        db: Database | None = None,
        snapshots: SnapshotStore | None = None,
        collectors: dict | None = None,
    ) -> None:
        self.paths = paths
        self.paths.ensure_directories()
        self.db = db or Database(self.paths.database_path)
        self.db.init_schema()
        self.snapshots = snapshots or SnapshotStore(self.paths, self.db)
        self.normalizer = Normalizer(self.db, self.snapshots)
        self.collectors = collectors or build_default_collectors()

    def run(
        self,
        *,
        as_of: date,
        capital: float,
        sources: list[str] | None = None,
        strategy_ids: list[str] | None = None,
        skip_collect: bool = False,
        fail_on_collect_error: bool = False,
    ) -> DailyPipelineResult:
        collected_snapshots = 0
        collection_issues: list[str] = []
        if not skip_collect:
            active_sources = sources or list(self.collectors)
            for source_name in active_sources:
                collector = self.collectors[source_name]
                started_at = datetime.now(UTC)
                dataset = getattr(collector, "dataset", source_name)
                source = getattr(collector, "url", source_name)
                try:
                    collected = collector.run(self.snapshots)
                    collected_snapshots += len(collected)
                    self.db.insert_collector_run(
                        dataset=dataset,
                        source=source,
                        status="SUCCESS",
                        record_count=len(collected),
                        started_at=started_at,
                        finished_at=datetime.now(UTC),
                    )
                except Exception as exc:
                    issue = f"{source_name} failed: {type(exc).__name__}: {exc}"
                    collection_issues.append(issue)
                    self.db.insert_collector_run(
                        dataset=dataset,
                        source=source,
                        status="FAILED",
                        record_count=0,
                        error=issue,
                        started_at=started_at,
                        finished_at=datetime.now(UTC),
                    )
                    if fail_on_collect_error:
                        raise

        normalized_snapshots, normalized_records = self.normalizer.normalize_pending()

        active_strategies = strategy_ids or list_strategies()
        all_signals = []
        for strategy_id in active_strategies:
            strategy = list_strategies(return_map=True)[strategy_id]
            signals = strategy.generate_signals(
                as_of=as_of,
                daily_bars=self.db.list_daily_bars(),
                corporate_events=self.db.list_corporate_events(),
            )
            self.db.replace_signals(strategy.strategy_id, as_of, signals)
            all_signals.extend(signals)

        paper_service = PaperTradeService()
        intents = paper_service.build_execution_intents(
            as_of=as_of,
            signals=all_signals,
            latest_bars=self.db.latest_daily_bars_by_symbol(),
            capital=capital,
        )
        self.db.replace_execution_intents(as_of, intents)
        performance_windows = SignalPerformanceService().build_windows_from_database(
            db=self.db,
            as_of=as_of,
        )
        sector_rotation = SectorRotationService().build_snapshot(
            as_of=as_of,
            sector_bars=self.db.list_sector_bars(),
            daily_bars=self.db.list_daily_bars(),
            symbols=self.db.list_symbols(),
        )
        report_path = self.paths.reports_dir / f"daily-report-{as_of.isoformat()}.md"
        write_daily_report(
            as_of=as_of,
            output_path=report_path,
            signals=all_signals,
            intents=intents,
            collection_issues=collection_issues,
            corporate_events=self.db.list_corporate_events(),
            notice_items=self.db.list_notice_items(),
            performance_windows=performance_windows,
            sector_rotation=sector_rotation,
        )
        return DailyPipelineResult(
            collected_snapshots=collected_snapshots,
            collector_failures=len(collection_issues),
            collection_issues=collection_issues,
            normalized_snapshots=normalized_snapshots,
            normalized_records=normalized_records,
            signal_count=len(all_signals),
            intent_count=len(intents),
            report_path=report_path,
        )
