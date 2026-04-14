from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from urllib.parse import urlencode, urlparse, urlunparse

import requests

from quant.ingestion.html_parsers import (
    parse_sharesansar_book_closure_listing_html,
    parse_sharesansar_company_refs_from_today_share_price_html,
)
from quant.storage.snapshots import SnapshotStore


USER_AGENT = "quant/0.1"
JSON_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "User-Agent": USER_AGENT,
}


def _toggle_www(url: str) -> str | None:
    parsed = urlparse(url)
    host = parsed.netloc
    if host.startswith("www."):
        return urlunparse(parsed._replace(netloc=host[4:]))
    if host.count(".") == 1:
        return urlunparse(parsed._replace(netloc=f"www.{host}"))
    return None


@dataclass(slots=True)
class SourceCollector:
    dataset: str
    url: str
    extension: str = "html"
    retries: int = 3
    backoff_seconds: float = 1.0
    headers: dict[str, str] = field(default_factory=lambda: {"User-Agent": USER_AGENT})
    source_name: str = ""
    fallback_urls: tuple[str, ...] = ()

    def _candidate_urls(self, url: str) -> list[str]:
        candidates = [url, *self.fallback_urls]
        toggled = _toggle_www(url)
        if toggled:
            candidates.append(toggled)
        deduped: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            if candidate not in seen:
                deduped.append(candidate)
                seen.add(candidate)
        return deduped

    def request(
        self,
        *,
        url: str | None = None,
        method: str = "GET",
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        target = url or self.url
        merged_headers = {**self.headers, **(headers or {})}
        last_error: Exception | None = None
        for candidate_url in self._candidate_urls(target):
            for attempt in range(1, self.retries + 1):
                try:
                    if method.upper() == "POST":
                        response = requests.post(candidate_url, timeout=30, headers=merged_headers, data=data)
                    else:
                        response = requests.get(candidate_url, timeout=30, headers=merged_headers)
                    response.raise_for_status()
                    return response.content
                except Exception as exc:  # pragma: no cover - exercised via retries in integration flow
                    last_error = exc
                    if attempt == self.retries:
                        break
                    time.sleep(self.backoff_seconds * attempt)
        assert last_error is not None
        raise last_error

    def fetch(self, url: str | None = None) -> bytes:
        return self.request(url=url)

    def _snapshot_metadata(self, **extra: object) -> dict[str, object]:
        return {"collector_name": self.source_name or self.dataset, **extra}

    def run(self, snapshots: SnapshotStore) -> list[str]:
        payload = self.fetch()
        snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=self.url,
            payload=payload,
            extension=self.extension,
            metadata=self._snapshot_metadata(url=self.url),
        )
        return [snapshot.snapshot_id]


@dataclass(slots=True)
class SharesansarBookClosureCollector(SourceCollector):
    dataset: str = "sharesansar_book_closure_listing_html"
    url: str = "https://www.sharesansar.com/category/book-closure"
    extension: str = "html"
    source_name: str = "sharesansar-book-closure"
    detail_limit: int = 10

    def run(self, snapshots: SnapshotStore) -> list[str]:
        listing_payload = self.fetch(self.url)
        snapshot_ids: list[str] = []
        listing_snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=self.url,
            payload=listing_payload,
            extension=self.extension,
            metadata=self._snapshot_metadata(url=self.url),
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
                metadata=self._snapshot_metadata(
                    url=ref.url,
                    title=ref.title,
                    published_date=ref.published_date.isoformat(),
                ),
            )
            snapshot_ids.append(snapshot.snapshot_id)
        return snapshot_ids


@dataclass(slots=True)
class SharesansarInvestmentCollector(SourceCollector):
    dataset: str = "sharesansar_investment_html"
    url: str = "https://www.sharesansar.com/investment"
    extension: str = "html"
    source_name: str = "sharesansar-investment"


@dataclass(slots=True)
class SharesansarCompanyProfileCollector(SourceCollector):
    dataset: str = "sharesansar_company_profile_html"
    url: str = "https://www.sharesansar.com/today-share-price"
    extension: str = "html"
    source_name: str = "sharesansar-companies"
    refresh_existing: bool = False
    detail_limit: int | None = None

    def run(self, snapshots: SnapshotStore) -> list[str]:
        listing_payload = self.fetch(self.url)
        refs = parse_sharesansar_company_refs_from_today_share_price_html(
            listing_payload.decode("utf-8", errors="ignore")
        )
        existing = {
            symbol.symbol
            for symbol in snapshots.db.list_symbols()
            if symbol.name and symbol.sector and not self.refresh_existing
        }
        snapshot_ids: list[str] = []
        refs_to_fetch = [ref for ref in refs if ref.symbol not in existing]
        if self.detail_limit is not None:
            refs_to_fetch = refs_to_fetch[: self.detail_limit]

        for ref in refs_to_fetch:
            try:
                detail_payload = self.fetch(ref.url)
            except Exception:
                continue
            snapshot = snapshots.save_bytes(
                dataset=self.dataset,
                source=ref.url,
                payload=detail_payload,
                extension=self.extension,
                metadata=self._snapshot_metadata(url=ref.url, symbol=ref.symbol),
            )
            snapshot_ids.append(snapshot.snapshot_id)
        return snapshot_ids


@dataclass(slots=True)
class NepaliPaisaCollector(SourceCollector):
    extension: str = "json"
    headers: dict[str, str] = field(default_factory=lambda: dict(JSON_HEADERS))
    api_base_url: str = "https://nepalipaisa.com/api"

    def api_url(self, endpoint: str, params: dict[str, object] | None = None) -> str:
        url = f"{self.api_base_url}/{endpoint}"
        if not params:
            return url
        return f"{url}?{urlencode(params)}"

    def fetch_api(self, endpoint: str, params: dict[str, object] | None = None) -> bytes:
        return self.request(url=self.api_url(endpoint, params=params))

    def fetch_api_post(self, endpoint: str, payload: object) -> bytes:
        return self.request(
            url=self.api_url(endpoint),
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers=JSON_HEADERS,
        )

    def get_last_close_date(self) -> date:
        payload = json.loads(self.fetch_api("GetLastCloseDate").decode("utf-8"))
        return date.fromisoformat(payload["result"]["closingDateOnlyString"])


@dataclass(slots=True)
class NepaliPaisaDailyPricesCollector(NepaliPaisaCollector):
    dataset: str = "nepalipaisa_daily_prices_json"
    url: str = "https://nepalipaisa.com/api/GetTodaySharePrice"
    source_name: str = "nepalipaisa-prices"

    def run(self, snapshots: SnapshotStore) -> list[str]:
        trade_date = self.get_last_close_date()
        params = {"stockSymbol": "", "tradeDate": trade_date.isoformat()}
        payload = self.fetch_api("GetTodaySharePrice", params)
        snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=self.api_url("GetTodaySharePrice", params),
            payload=payload,
            extension=self.extension,
            metadata=self._snapshot_metadata(trade_date=trade_date.isoformat()),
        )
        return [snapshot.snapshot_id]


@dataclass(slots=True)
class NepaliPaisaCompaniesCollector(NepaliPaisaCollector):
    dataset: str = "nepalipaisa_companies_json"
    url: str = "https://nepalipaisa.com/api/GetCompanies"
    source_name: str = "nepalipaisa-companies"

    def run(self, snapshots: SnapshotStore) -> list[str]:
        payload = self.fetch_api_post("GetCompanies", [])
        snapshot = snapshots.save_bytes(
            dataset=self.dataset,
            source=self.url,
            payload=payload,
            extension=self.extension,
            metadata=self._snapshot_metadata(url=self.url),
        )
        return [snapshot.snapshot_id]


@dataclass(slots=True)
class NepaliPaisaIndexHistoryCollector(NepaliPaisaCollector):
    dataset: str = "nepalipaisa_index_history_json"
    url: str = "https://nepalipaisa.com/api/GetIndexSubIndexHistory"
    source_name: str = "nepalipaisa-sector-history"
    lookback_days: int = 60

    def run(self, snapshots: SnapshotStore) -> list[str]:
        as_of = self.get_last_close_date()
        from_date = as_of - timedelta(days=self.lookback_days)
        index_payload = self.fetch_api("GetIndexSubIndexList")
        indices = json.loads(index_payload.decode("utf-8")).get("result") or []
        snapshot_ids: list[str] = []
        for index_item in indices:
            if int(index_item.get("indexType") or 0) != 2:
                continue
            params = {
                "indexName": index_item["indexName"],
                "fromDate": from_date.isoformat(),
                "toDate": as_of.isoformat(),
            }
            payload = self.fetch_api("GetIndexSubIndexHistory", params)
            snapshot = snapshots.save_bytes(
                dataset=self.dataset,
                source=self.api_url("GetIndexSubIndexHistory", params),
                payload=payload,
                extension=self.extension,
                metadata=self._snapshot_metadata(
                    index_name=index_item["indexName"],
                    from_date=from_date.isoformat(),
                    to_date=as_of.isoformat(),
                ),
            )
            snapshot_ids.append(snapshot.snapshot_id)
        return snapshot_ids


@dataclass(slots=True)
class NepaliPaisaPagedCollector(NepaliPaisaCollector):
    endpoint: str = ""
    items_per_page: int = 100
    max_pages: int = 5

    def build_params(self, page_no: int, *, as_of: date) -> dict[str, object]:
        raise NotImplementedError

    def extract_rows(self, payload: dict) -> list[dict]:
        return list(((payload.get("result") or {}).get("data")) or [])

    def run(self, snapshots: SnapshotStore) -> list[str]:
        as_of = self.get_last_close_date()
        snapshot_ids: list[str] = []
        for page_no in range(1, self.max_pages + 1):
            params = self.build_params(page_no, as_of=as_of)
            payload_bytes = self.fetch_api(self.endpoint, params)
            payload = json.loads(payload_bytes.decode("utf-8"))
            rows = self.extract_rows(payload)
            if not rows:
                break
            snapshot = snapshots.save_bytes(
                dataset=self.dataset,
                source=self.api_url(self.endpoint, params),
                payload=payload_bytes,
                extension=self.extension,
                metadata=self._snapshot_metadata(page_no=page_no),
            )
            snapshot_ids.append(snapshot.snapshot_id)
            if len(rows) < self.items_per_page:
                break
        return snapshot_ids


@dataclass(slots=True)
class NepaliPaisaAnnouncementsCollector(NepaliPaisaPagedCollector):
    dataset: str = "nepalipaisa_announcements_json"
    url: str = "https://nepalipaisa.com/api/GetAnnouncements"
    source_name: str = "nepalipaisa-announcements"
    endpoint: str = "GetAnnouncements"
    lookback_days: int = 30

    def build_params(self, page_no: int, *, as_of: date) -> dict[str, object]:
        return {
            "fromDate": (as_of - timedelta(days=self.lookback_days)).isoformat(),
            "toDate": as_of.isoformat(),
            "stockSymbol": "",
            "sectorCode": "",
            "pageNo": page_no,
            "itemsPerPage": self.items_per_page,
            "pagePerDisplay": 10,
        }


@dataclass(slots=True)
class NepaliPaisaDividendRightsCollector(NepaliPaisaPagedCollector):
    dataset: str = "nepalipaisa_dividend_rights_json"
    url: str = "https://nepalipaisa.com/api/GetDividendRights"
    source_name: str = "nepalipaisa-dividend-rights"
    endpoint: str = "GetDividendRights"

    def build_params(self, page_no: int, *, as_of: date) -> dict[str, object]:
        return {
            "fiscalYearId": 0,
            "stockSymbol": "",
            "pageNo": page_no,
            "itemsPerPage": self.items_per_page,
            "pagePerDisplay": 10,
        }


@dataclass(slots=True)
class NepaliPaisaAgmsCollector(NepaliPaisaPagedCollector):
    dataset: str = "nepalipaisa_agms_json"
    url: str = "https://nepalipaisa.com/api/GetAgms"
    source_name: str = "nepalipaisa-agms"
    endpoint: str = "GetAgms"

    def build_params(self, page_no: int, *, as_of: date) -> dict[str, object]:
        return {
            "stockSymbol": "",
            "sectorCode": "",
            "fiscalYearId": 0,
            "pageNo": page_no,
            "itemsPerPage": self.items_per_page,
            "pagePerDisplay": 10,
        }


@dataclass(slots=True)
class NepaliPaisaAuctionsCollector(NepaliPaisaPagedCollector):
    dataset: str = "nepalipaisa_auctions_json"
    url: str = "https://nepalipaisa.com/api/GetAuctions"
    source_name: str = "nepalipaisa-auctions"
    endpoint: str = "GetAuctions"

    def build_params(self, page_no: int, *, as_of: date) -> dict[str, object]:
        return {
            "stockSymbol": "",
            "pageNo": page_no,
            "itemsPerPage": self.items_per_page,
            "pagePerDisplay": 10,
        }


@dataclass(slots=True)
class ShareHubNewsCollector(SourceCollector):
    dataset: str = "sharehub_news_rss"
    url: str = "https://sharehubnepal.com/account/api/v1/feed/news.xml"
    extension: str = "xml"
    source_name: str = "sharehub-news"


@dataclass(slots=True)
class CompanySiteMirrorCollector(SourceCollector):
    dataset: str = "company_site_notice_listing_html"
    url: str = "company-site-mirrors"
    extension: str = "html"
    source_name: str = "company-site-mirrors"
    per_run_limit: int = 25

    def run(self, snapshots: SnapshotStore) -> list[str]:
        snapshot_ids: list[str] = []
        symbols = [
            symbol
            for symbol in snapshots.db.list_symbols()
            if symbol.metadata.get("website")
        ]
        for symbol in symbols[: self.per_run_limit]:
            website = str(symbol.metadata.get("website")).strip()
            if not website:
                continue
            try:
                payload = self.fetch(website)
            except Exception:
                continue
            snapshot = snapshots.save_bytes(
                dataset=self.dataset,
                source=website,
                payload=payload,
                extension=self.extension,
                metadata=self._snapshot_metadata(url=website, website=website, symbol=symbol.symbol),
            )
            snapshot_ids.append(snapshot.snapshot_id)
        return snapshot_ids


def build_default_collectors() -> dict[str, SourceCollector]:
    return {
        "sharesansar-prices": SourceCollector(
            dataset="sharesansar_daily_prices_html",
            url="https://www.sharesansar.com/today-share-price",
            source_name="sharesansar-prices",
        ),
        "nepalipaisa-prices": NepaliPaisaDailyPricesCollector(),
        "sharesansar-investment": SharesansarInvestmentCollector(),
        "nepalipaisa-sector-history": NepaliPaisaIndexHistoryCollector(),
        "sharesansar-companies": SharesansarCompanyProfileCollector(),
        "nepalipaisa-companies": NepaliPaisaCompaniesCollector(),
        "sharesansar-book-closure": SharesansarBookClosureCollector(),
        "nepalipaisa-dividend-rights": NepaliPaisaDividendRightsCollector(),
        "nepalipaisa-agms": NepaliPaisaAgmsCollector(),
        "nepalipaisa-announcements": NepaliPaisaAnnouncementsCollector(),
        "sharehub-news": ShareHubNewsCollector(),
        "nrb-notices": SourceCollector(
            dataset="nrb_notices_html",
            url="https://www.nrb.org.np/category/notices/",
            source_name="nrb-notices",
        ),
        "sebon-notices": SourceCollector(
            dataset="sebon_notices_html",
            url="https://www.sebon.gov.np/notices",
            source_name="sebon-notices",
        ),
        "company-site-mirrors": CompanySiteMirrorCollector(),
    }
