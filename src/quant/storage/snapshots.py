from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from quant.config import QuantPaths
from quant.domain.models import RawSnapshot
from quant.storage.db import Database


class SnapshotStore:
    def __init__(self, paths: QuantPaths, db: Database) -> None:
        self.paths = paths
        self.db = db
        self.paths.ensure_directories()

    def save_bytes(
        self,
        *,
        dataset: str,
        source: str,
        payload: bytes,
        extension: str,
        metadata: dict | None = None,
    ) -> RawSnapshot:
        fingerprint = hashlib.sha256(f"{dataset}:{source}:".encode("utf-8") + payload).hexdigest()
        extension = extension.lstrip(".")
        dataset_dir = self.paths.raw_dir / dataset
        dataset_dir.mkdir(parents=True, exist_ok=True)
        file_path = dataset_dir / f"{fingerprint}.{extension}"
        if not file_path.exists():
            file_path.write_bytes(payload)

        snapshot = RawSnapshot(
            snapshot_id=fingerprint,
            dataset=dataset,
            source=source,
            format=extension,
            file_path=str(file_path),
            fingerprint=fingerprint,
            captured_at=datetime.now(UTC),
            metadata={"bytes": len(payload), **(metadata or {})},
        )
        return self.db.insert_raw_snapshot(snapshot)
