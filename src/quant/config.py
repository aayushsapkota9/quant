from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class QuantPaths:
    root: Path
    data_dir: Path
    raw_dir: Path
    research_dir: Path
    reports_dir: Path
    database_path: Path

    @classmethod
    def from_root(cls, root: Path | str) -> "QuantPaths":
        root_path = Path(root).expanduser().resolve()
        return cls(
            root=root_path,
            data_dir=root_path / "data",
            raw_dir=root_path / "data" / "raw",
            research_dir=root_path / "data" / "research",
            reports_dir=root_path / "reports",
            database_path=root_path / "data" / "quant.db",
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.research_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
