from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from quant.config import QuantPaths
from quant.domain.models import (
    AIAnnotation,
    BacktestRun,
    FactorSnapshot,
    NoticeItem,
    Signal,
)
from quant.factors.ai import AIAnnotationService, AIModelProvider, MarketImpactResult
from quant.factors.fusion import DynamicWeightService, FactorFusionService, FactorSignalInput
from quant.provenance.service import ProvenanceService
from quant.server.app import create_app
from quant.storage.db import Database


class _FakeAIProvider(AIModelProvider):
    provider_name = "gemini"
    model_name = "gemini-2.0-flash"

    def classify_market_impact(self, *, title: str, body: str | None, metadata: dict) -> MarketImpactResult:
        return MarketImpactResult(
            impact_direction="POSITIVE",
            impact_magnitude="HIGH",
            impact_horizon="SWING",
            confidence=0.88,
            symbols=[metadata.get("symbol", "NABIL")],
            catalyst_tags=["DIVIDEND", "CAPITAL_RETURN"],
            reasoning_summary="Dividend and capital-return language resembles profitable historical setups.",
        )


def test_ai_annotations_dynamic_weights_and_provenance_gate(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()

    notice = NoticeItem(
        notice_id="notice-1",
        source="sharehub",
        published_at=datetime(2026, 4, 14, 10, 0, tzinfo=UTC),
        title="NABIL approves special dividend and bonus package",
        url="https://example.com/nabil/dividend",
        body="The board approved a high dividend and bonus package.",
        metadata={"symbol": "NABIL"},
    )
    db.upsert_notice_items([notice])

    annotations = AIAnnotationService(providers=[_FakeAIProvider()]).annotate_items(
        db=db,
        items=[notice],
        as_of=date(2026, 4, 14),
    )
    assert len(annotations) == 1
    assert annotations[0].provider == "gemini"
    assert annotations[0].impact_direction == "POSITIVE"

    weight_service = DynamicWeightService()
    weights = weight_service.build_weights(
        db=db,
        as_of=date(2026, 4, 14),
        windows=[
            ("sector", 0.12),
            ("broker", 0.08),
            ("auction", 0.02),
            ("ai_market_impact", 0.25),
            ("catalyst_match", 0.15),
        ],
    )
    assert weights["ai_market_impact"] > weights["auction"]

    fused = FactorFusionService().combine_dynamic(
        as_of=date(2026, 4, 14),
        weights=weights,
        inputs=[
            FactorSignalInput(
                symbol="NABIL",
                sector_score=0.1,
                broker_score=0.05,
                auction_score=0.0,
                sentiment_score=0.0,
                ai_market_impact_score=0.9,
                catalyst_match_score=0.7,
            )
        ],
    )
    assert fused[0].symbol == "NABIL"
    assert fused[0].composite_score > 0.5

    run = BacktestRun(
        run_id="run-1",
        started_at=datetime(2026, 4, 14, tzinfo=UTC),
        finished_at=datetime(2026, 4, 14, 0, 5, tzinfo=UTC),
        from_date=date(2025, 4, 14),
        to_date=date(2026, 4, 14),
        strategy_id="pre-book-closure",
        portfolio_model="reinvesting",
        capital=100_000,
        benchmark_symbol="NEPSE",
        status="COMPLETED",
        summary={
            "trade_count": 36,
            "profit_factor": 1.45,
            "net_return": 0.22,
            "walk_forward_pass": True,
            "out_of_sample_return": 0.09,
        },
    )
    db.upsert_backtest_run(run)
    db.replace_factor_snapshots(
        as_of=date(2026, 4, 14),
        factor_name="fused",
        snapshots=[
            FactorSnapshot(
                as_of=date(2026, 4, 14),
                symbol="NABIL",
                factor_name="fused",
                factor_value=fused[0].composite_score,
                factor_label="PROMISING",
                source="computed",
            )
        ],
    )
    signal = Signal(
        signal_id="signal-1",
        strategy_id="pre-book-closure",
        symbol="NABIL",
        side="BUY",
        signal_date=date(2026, 4, 14),
        entry_window_start=date(2026, 4, 14),
        entry_window_end=date(2026, 4, 18),
        confidence=0.82,
        thesis="Dividend setup with catalyst confirmation.",
        expected_holding_days=4,
        invalidation_rule="Record date changes materially.",
        metadata={
            "backtest_run_id": "run-1",
            "optimization_run_id": "opt-1",
            "factor_snapshot_ids": ["fused"],
            "ai_annotation_ids": [annotations[0].annotation_id],
        },
    )
    db.replace_signals("pre-book-closure", date(2026, 4, 14), [signal])

    result = ProvenanceService().check_signal(db=db, signal=signal, as_of=date(2026, 4, 14))
    assert result.status == "eligible"

    statuses = db.list_signal_release_statuses()
    assert statuses[0].status == "eligible"


def test_server_routes_render_operational_dashboards(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    db.upsert_provider_batch(
        dataset="floorsheet_trades",
        provider="sharehub",
        started_at=datetime(2026, 4, 14, 10, 0, tzinfo=UTC),
        finished_at=datetime(2026, 4, 14, 10, 2, tzinfo=UTC),
        status="COMPLETED",
        record_count=120,
        metadata={"fetch_mode": "html"},
    )
    db.upsert_provenance_check(
        signal_id="signal-1",
        as_of=date(2026, 4, 14),
        status="paper_only",
        summary={"reason": "missing walk-forward depth"},
    )

    client = TestClient(create_app(paths))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    backfills = client.get("/backfills")
    assert backfills.status_code == 200
    assert "floorsheet_trades" in backfills.text

    provenance = client.get("/provenance")
    assert provenance.status_code == 200
    assert "paper_only" in provenance.text
