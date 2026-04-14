from __future__ import annotations

from dataclasses import dataclass, field

import requests

from quant.ingestion.html_parsers import parse_sharesansar_book_closure_listing_html
from quant.storage.snapshots import SnapshotStore


USER_AGENT = "quant/0.1"


@dataclass(slots=True)
class SourceCollector:
    dataset: str
    url: str
    extension: str = "html"
    headers: dict[str, str] = field(default_factory=lambda: {"User-Agent": USER_AGENT})

    def fetch(self, url: str | None = None) -> bytes:
        response = requests.get(url or self.url, timeout=30, headers=self.headers)
        response.raise_for_status()
        return response.content

    def run(self, snapshots: SnapshotStore) -> list[str]:
        payload = self.fetch()
        snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=self.url,
            payload=payload,
            extension=self.extension,
            metadata={"url": self.url},
        )
        return [snapshot.snapshot_id]


@dataclass(slots=True)
class SharesansarBookClosureCollector(SourceCollector):
    dataset: str = "sharesansar_book_closure_listing_html"
    url: str = "https://www.sharesansar.com/category/book-closure"
    extension: str = "html"
    detail_limit: int = 10

    def run(self, snapshots: SnapshotStore) -> list[str]:
        listing_payload = self.fetch(self.url)
        snapshot_ids: list[str] = []
        listing_snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=self.url,
            payload=listing_payload,
            extension=self.extension,
            metadata={"url": self.url},
        )
        snapshot_ids.append(listing_snapshot.snapshot_id)

        refs = parse_sharesansar_book_closure_listing_html(listing_payload.decode("utf-8", errors="ignore"))
        for ref in refs[: self.detail_limit]:
            detail_payload = self.fetch(ref.url)
            snapshot = snapshots.save_bytes(
                dataset="sharesansar_book_closure_detail_html",
                source=ref.url,
                payload=detail_payload,
                extension=self.extension,
                metadata={
                    "url": ref.url,
                    "title": ref.title,
                    "published_date": ref.published_date.isoformat(),
                },
            )
            snapshot_ids.append(snapshot.snapshot_id)
        return snapshot_ids


def build_default_collectors() -> dict[str, SourceCollector]:
    return {
        "sharesansar-prices": SourceCollector(
            dataset="sharesansar_daily_prices_html",
            url="https://www.sharesansar.com/today-share-price",
        ),
        "sharesansar-book-closure": SharesansarBookClosureCollector(),
        "nrb-notices": SourceCollector(
            dataset="nrb_notices_html",
            url="https://www.nrb.org.np/category/notices/",
        ),
        "sebon-notices": SourceCollector(
            dataset="sebon_notices_html",
            url="https://www.sebon.gov.np/notices",
        ),
    }
