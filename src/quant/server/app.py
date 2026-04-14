from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from quant.config import QuantPaths
from quant.storage.db import Database


def create_app(paths: QuantPaths) -> FastAPI:
    app = FastAPI(title="Quant Research Console")

    def _db() -> Database:
        db = Database(paths.database_path)
        db.init_schema()
        return db

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "database": str(paths.database_path)}

    @app.get("/backfills", response_class=HTMLResponse)
    def backfills() -> str:
        db = _db()
        batches = db.list_provider_batches()
        watermarks = db.list_ingestion_watermarks()
        lines = ["<h1>Backfills</h1>", "<ul>"]
        for batch in batches:
            lines.append(
                f"<li>{batch.dataset} | {batch.provider} | {batch.status} | records={batch.record_count}</li>"
            )
        lines.append("</ul><h2>Watermarks</h2><ul>")
        for watermark in watermarks:
            lines.append(f"<li>{watermark.dataset} | {watermark.provider} | {watermark.cursor_value}</li>")
        lines.append("</ul>")
        return "".join(lines)

    @app.get("/optimization", response_class=HTMLResponse)
    def optimization() -> str:
        db = _db()
        runs = db.list_optimization_runs()
        lines = ["<h1>Optimization</h1><ul>"]
        for run in runs:
            lines.append(
                f"<li>{run.strategy_id} | trials={run.summary.get('trial_count', 0)} | best={run.best_parameters}</li>"
            )
        lines.append("</ul>")
        return "".join(lines)

    @app.get("/factor-weights", response_class=HTMLResponse)
    def factor_weights() -> str:
        db = _db()
        rows = db.list_dynamic_factor_weights()
        lines = ["<h1>Factor Weights</h1><ul>"]
        for row in rows:
            lines.append(f"<li>{row.factor_name} | weight={row.weight:.4f}</li>")
        lines.append("</ul>")
        return "".join(lines)

    @app.get("/provenance", response_class=HTMLResponse)
    def provenance() -> str:
        db = _db()
        statuses = db.list_signal_release_statuses()
        checks = db.list_provenance_checks()
        lines = ["<h1>Provenance</h1><ul>"]
        for status in statuses:
            lines.append(f"<li>{status.signal_id} | {status.status}</li>")
        lines.append("</ul><h2>Checks</h2><ul>")
        for check in checks:
            lines.append(f"<li>{check.signal_id} | {check.status}</li>")
        lines.append("</ul>")
        return "".join(lines)

    return app
