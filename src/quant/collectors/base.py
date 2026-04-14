from __future__ import annotations

from abc import ABC, abstractmethod

from quant.storage.snapshots import SnapshotStore


class Collector(ABC):
    dataset: str

    @abstractmethod
    def fetch(self) -> bytes:
        raise NotImplementedError

    @property
    def extension(self) -> str:
        return "json"

    def run(self, snapshots: SnapshotStore, source: str) -> str:
        payload = self.fetch()
        snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=source,
            payload=payload,
            extension=self.extension,
        )
        return snapshot.snapshot_id
