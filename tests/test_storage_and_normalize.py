from __future__ import annotations

from pathlib import Path

from quant.config import QuantPaths
from quant.ingestion.normalize import Normalizer
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


DAILY_BARS_CSV = """trade_date,symbol,open,high,low,close,volume,adjusted_close
2026-04-10,NABIL,450,460,445,458,10000,458
"""


def test_normalize_daily_bar_snapshot_is_idempotent(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)
    normalizer = Normalizer(db, snapshots)

    snapshot = snapshots.save_bytes(
        dataset="daily_bars",
        source="manual",
        payload=DAILY_BARS_CSV.encode("utf-8"),
        extension="csv",
    )

    inserted = normalizer.normalize_snapshot(snapshot.snapshot_id)
    repeated = normalizer.normalize_snapshot(snapshot.snapshot_id)
    bars = db.list_daily_bars("NABIL")

    assert inserted == 1
    assert repeated == 0
    assert len(bars) == 1
    assert bars[0].close == 458
    assert db.get_raw_snapshot(snapshot.snapshot_id).normalized_at is not None
