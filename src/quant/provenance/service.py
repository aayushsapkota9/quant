from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from quant.domain.models import Signal, SignalReleaseStatus
from quant.storage.db import Database


class ProvenanceResult(BaseModel):
    signal_id: str
    status: str
    summary: dict


class ProvenanceService:
    def __init__(self, *, policy_version: str = "v1") -> None:
        self.policy_version = policy_version

    def check_signal(self, *, db: Database, signal: Signal, as_of: date) -> ProvenanceResult:
        summary: dict[str, object] = {
            "has_backtest": False,
            "has_optimization": False,
            "has_factors": False,
            "has_ai": False,
            "walk_forward_pass": False,
            "eligible_metrics": False,
        }
        backtest_run_id = str(signal.metadata.get("backtest_run_id") or "")
        optimization_run_id = str(signal.metadata.get("optimization_run_id") or "")
        factor_snapshot_ids = list(signal.metadata.get("factor_snapshot_ids") or [])
        ai_annotation_ids = list(signal.metadata.get("ai_annotation_ids") or [])

        run = next((row for row in db.list_backtest_runs() if row.run_id == backtest_run_id), None)
        if run is not None:
            summary["has_backtest"] = True
            profit_factor = float(run.summary.get("profit_factor") or 0.0)
            trade_count = int(run.summary.get("trade_count") or 0)
            net_return = float(run.summary.get("net_return") or 0.0)
            walk_forward_pass = bool(run.summary.get("walk_forward_pass"))
            summary["walk_forward_pass"] = walk_forward_pass
            summary["eligible_metrics"] = (
                trade_count >= 30 and profit_factor >= 1.2 and net_return > 0 and walk_forward_pass
            )

        summary["has_optimization"] = bool(optimization_run_id)
        summary["has_factors"] = bool(factor_snapshot_ids)
        summary["has_ai"] = bool(ai_annotation_ids)

        if all(bool(summary[key]) for key in ("has_backtest", "has_optimization", "has_factors", "has_ai")) and bool(
            summary["eligible_metrics"]
        ):
            status = "eligible"
        elif bool(summary["has_backtest"]) and bool(summary["has_factors"]):
            status = "paper_only"
        else:
            status = "research_only"

        db.upsert_provenance_check(
            signal_id=signal.signal_id,
            as_of=as_of,
            status=status,
            summary=summary,
        )
        db.upsert_signal_release_status(
            SignalReleaseStatus(
                signal_id=signal.signal_id,
                as_of=as_of,
                status=status,
                policy_version=self.policy_version,
                summary=summary,
            )
        )
        return ProvenanceResult(signal_id=signal.signal_id, status=status, summary=summary)
