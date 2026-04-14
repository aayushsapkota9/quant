from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urljoin
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from quant.domain.models import AuctionItem, CorporateEvent, DailyBar, NewsItem, NoticeItem, SectorBar, Symbol
from quant.domain.sectors import canonicalize_sector


MARKET_NEWS_PATTERNS = [
    r"\bnepse\b",
    r"\bipo\b",
    r"\bshare\b",
    r"\bstock\b",
    r"\bdividend\b",
    r"\bbonus\b",
    r"\brights?\b",
    r"\bagm\b",
    r"\bauction\b",
    r"\bbank\b",
    r"\bfinance\b",
    r"\binsurance\b",
    r"\bhydropower\b",
    r"\bmicrofinance\b",
    r"\bdebenture\b",
]
MARKET_NEWS_RE = re.compile("|".join(MARKET_NEWS_PATTERNS), re.IGNORECASE)
COMPANY_SITE_KEYWORD_RE = re.compile(
    r"notice|announcement|dividend|bonus|rights?|book closure|agm|investor",
    re.IGNORECASE,
)


def _load_json(text: str) -> dict:
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("expected top-level json object")
    return payload


def _money(value: object) -> float:
    text = str(value or "").strip().replace(",", "")
    if not text or text in {"None", "null"}:
        return 0.0
    return float(text)


def _clean_html_text(value: str | None) -> str:
    if not value:
        return ""
    soup = BeautifulSoup(unescape(value), "lxml")
    return " ".join(soup.get_text(" ", strip=True).split())


def _clean_space(value: str | None) -> str:
    return " ".join((value or "").split())


def _parse_optional_date(value: object) -> date | None:
    text = _clean_space(str(value or ""))
    if not text:
        return None
    return date.fromisoformat(text)


def _parse_rights_ratio(value: str | None) -> float | None:
    text = _clean_space(value)
    if not text or ":" not in text:
        return None
    left_text, right_text = text.split(":", 1)
    try:
        left = float(left_text)
        right = float(right_text)
    except ValueError:
        return None
    if left == 0:
        return None
    return right / left


def parse_nepalipaisa_today_share_price_json(text: str) -> list[DailyBar]:
    payload = _load_json(text)
    result = payload.get("result") or {}
    stocks = result.get("stocks") or []
    bars: list[DailyBar] = []
    for stock in stocks:
        trade_date = _parse_optional_date(stock.get("tradeDate"))
        if trade_date is None:
            as_of_text = _clean_space(str(stock.get("asOfDate") or ""))
            if not as_of_text:
                continue
            trade_date = datetime.fromisoformat(as_of_text).date()
        close = _money(stock.get("closingPrice"))
        bars.append(
            DailyBar(
                trade_date=trade_date,
                symbol=_clean_space(str(stock.get("stockSymbol"))).upper(),
                open=_money(stock.get("openingPrice")),
                high=_money(stock.get("maxPrice")),
                low=_money(stock.get("minPrice")),
                close=close,
                volume=_money(stock.get("volume")),
                adjusted_close=close,
                metadata={
                    "company_name": _clean_space(str(stock.get("companyName"))),
                    "previous_close": _money(stock.get("previousClosing")),
                    "turnover": _money(stock.get("amount")),
                    "transactions": int(float(stock.get("noOfTransactions") or 0)),
                    "source": "nepalipaisa_today_share_price",
                },
            )
        )
    return bars


def parse_nepalipaisa_companies_json(text: str) -> list[Symbol]:
    payload = _load_json(text)
    companies = payload.get("result") or []
    symbols: list[Symbol] = []
    for company in companies:
        sector = canonicalize_sector(company.get("sectorName"))
        symbols.append(
            Symbol(
                symbol=_clean_space(str(company.get("stockSymbol"))).upper(),
                name=_clean_space(str(company.get("companyName"))),
                sector=sector,
                metadata={
                    "company_id": company.get("companyId"),
                    "source": "nepalipaisa_companies",
                },
            )
        )
    return symbols


def parse_nepalipaisa_index_history_json(text: str) -> list[SectorBar]:
    payload = _load_json(text)
    rows = payload.get("result") or []
    bars: list[SectorBar] = []
    for row in rows:
        trade_text = _clean_space(str(row.get("tradeDate") or row.get("tradeDateString") or ""))
        if not trade_text:
            continue
        trade_date = datetime.fromisoformat(trade_text).date() if "T" in trade_text else date.fromisoformat(trade_text)
        close = _money(row.get("indexValue"))
        bars.append(
            SectorBar(
                trade_date=trade_date,
                sector=canonicalize_sector(row.get("indexName")) or _clean_space(str(row.get("indexName"))).upper(),
                open=close,
                high=close,
                low=close,
                close=close,
                volume=_money(row.get("turnover")),
                metadata={
                    "difference": _money(row.get("difference")),
                    "pct_change": _money(row.get("percentChange")),
                    "derived_ohlc": True,
                    "source": "nepalipaisa_index_history",
                },
            )
        )
    return bars


def parse_nepalipaisa_announcements_json(text: str) -> list[NoticeItem]:
    payload = _load_json(text)
    rows = (payload.get("result") or {}).get("data") or []
    notices: list[NoticeItem] = []
    for row in rows:
        published = _parse_optional_date(row.get("dateAD"))
        if published is None:
            continue
        url = f"https://nepalipaisa.com/announcement-detail/{row.get('circularId')}"
        notices.append(
            NoticeItem(
                notice_id=hashlib.sha1(url.encode("utf-8")).hexdigest()[:16],
                source="NEPALI_PAISA",
                published_at=datetime.combine(published, datetime.min.time()),
                title=_clean_space(str(row.get("title"))),
                url=url,
                body=_clean_html_text(row.get("body") or row.get("summary")),
                metadata={
                    "symbol": _clean_space(str(row.get("stockSymbol"))).upper(),
                    "company_name": _clean_space(str(row.get("companyName"))),
                    "category": row.get("category"),
                    "upstream_source": _clean_space(str(row.get("source"))),
                    "source": "nepalipaisa_announcements",
                },
            )
        )
    return notices


def parse_nepalipaisa_dividend_rights_json(text: str) -> list[CorporateEvent]:
    payload = _load_json(text)
    rows = (payload.get("result") or {}).get("data") or []
    events: list[CorporateEvent] = []
    for row in rows:
        symbol = _clean_space(str(row.get("stockSymbol"))).upper()
        title_prefix = _clean_space(str(row.get("companyName"))) or symbol
        right_share = _clean_space(str(row.get("rightShare") or ""))
        if right_share:
            record_date = _parse_optional_date(row.get("rightBookCloseDateAD"))
            event_url = f"https://nepalipaisa.com/company/{symbol.lower()}#dividend-rights"
            events.append(
                CorporateEvent(
                    event_id=hashlib.sha1(f"{symbol}:rights:{right_share}:{record_date}".encode("utf-8")).hexdigest()[:16],
                    symbol=symbol,
                    event_type="RIGHTS_OPEN",
                    title=f"{title_prefix} rights share notice",
                    announced_date=record_date,
                    record_date=record_date,
                    ex_date=None,
                    value=_parse_rights_ratio(right_share),
                    source="Nepali Paisa",
                    metadata={
                        "right_share": right_share,
                        "right_book_close_date_bs": row.get("rightBookCloseDateBS"),
                        "fiscal_year_ad": row.get("fiscalYearAD"),
                        "source": "nepalipaisa_dividend_rights",
                        "url": event_url,
                    },
                )
            )
        total_dividend = row.get("totalDividend")
        bonus = row.get("bonus")
        cash = row.get("cash")
        if total_dividend or bonus or cash:
            record_date = _parse_optional_date(row.get("bookClosureDateAD"))
            event_url = f"https://nepalipaisa.com/company/{symbol.lower()}#dividend-rights"
            events.append(
                CorporateEvent(
                    event_id=hashlib.sha1(f"{symbol}:dividend:{record_date}:{total_dividend}:{bonus}:{cash}".encode("utf-8")).hexdigest()[:16],
                    symbol=symbol,
                    event_type="BOOK_CLOSURE",
                    title=f"{title_prefix} dividend and book closure notice",
                    announced_date=record_date,
                    record_date=record_date,
                    ex_date=None,
                    value=float(total_dividend or bonus or cash or 0),
                    source="Nepali Paisa",
                    metadata={
                        "bonus": _money(bonus),
                        "cash": _money(cash),
                        "total_dividend": _money(total_dividend),
                        "book_closure_date_bs": row.get("bookClosureDateBS"),
                        "fiscal_year_ad": row.get("fiscalYearAD"),
                        "source": "nepalipaisa_dividend_rights",
                        "url": event_url,
                    },
                )
            )
    return events


def parse_nepalipaisa_agms_json(text: str) -> list[CorporateEvent]:
    payload = _load_json(text)
    rows = (payload.get("result") or {}).get("data") or []
    events: list[CorporateEvent] = []
    for row in rows:
        symbol = _clean_space(str(row.get("stockSymbol"))).upper()
        record_date = _parse_optional_date(row.get("bookCloseDateAD"))
        agm_date = _parse_optional_date(row.get("agmDateAD"))
        event_url = f"https://nepalipaisa.com/company/{symbol.lower()}#agm"
        events.append(
            CorporateEvent(
                event_id=hashlib.sha1(f"{symbol}:agm:{row.get('agmId')}:{record_date}".encode("utf-8")).hexdigest()[:16],
                symbol=symbol,
                event_type="BOOK_CLOSURE" if record_date else "CORPORATE_EVENT",
                title=f"{_clean_space(str(row.get('companyName')))} AGM and book closure notice".strip(),
                announced_date=agm_date,
                record_date=record_date,
                ex_date=None,
                value=None,
                source="Nepali Paisa",
                metadata={
                    "agm_name": row.get("agmName"),
                    "agm_date_ad": row.get("agmDateAD"),
                    "venue_time": row.get("venueTime"),
                    "agenda": _clean_space(str(row.get("agenda"))),
                    "book_close_date_bs": row.get("bookCloseDateBS"),
                    "source": "nepalipaisa_agms",
                    "url": event_url,
                },
            )
        )
    return events


def parse_nepalipaisa_auctions_json(text: str) -> list[AuctionItem]:
    payload = _load_json(text)
    result = payload.get("result") or {}
    rows = result.get("data") if isinstance(result, dict) else result
    rows = rows or []
    items: list[AuctionItem] = []
    for row in rows:
        symbol = _clean_space(str(row.get("stockSymbol") or row.get("symbol"))).upper()
        if not symbol:
            continue
        company_name = _clean_space(str(row.get("companyName") or row.get("stockName") or symbol))
        share_type = _clean_space(
            str(
                row.get("shareType")
                or row.get("shareGroup")
                or row.get("auctionType")
                or row.get("type")
                or "UNCLAIMED RIGHTS"
            )
        )
        opening_date = _parse_optional_date(
            row.get("openingDateAD") or row.get("openDateAD") or row.get("auctionOpenDateAD") or row.get("openingDate")
        )
        closing_date = _parse_optional_date(
            row.get("closingDateAD") or row.get("closeDateAD") or row.get("auctionCloseDateAD") or row.get("closingDate")
        )
        auction_price = _money(
            row.get("auctionPrice") or row.get("minimumPrice") or row.get("minPrice") or row.get("cutOffPrice")
        )
        units = int(float(row.get("units") or row.get("quantity") or row.get("totalQuantity") or row.get("unit") or 0))
        source_id = (
            row.get("auctionId")
            or row.get("id")
            or f"{symbol}:{share_type}:{opening_date}:{closing_date}:{auction_price}:{units}"
        )
        status = _clean_space(str(row.get("status") or row.get("auctionStatus") or "OPEN")).upper()
        items.append(
            AuctionItem(
                auction_id=hashlib.sha1(str(source_id).encode("utf-8")).hexdigest()[:16],
                symbol=symbol,
                company_name=company_name,
                share_type=share_type,
                units=units,
                auction_price=auction_price,
                opening_date=opening_date,
                closing_date=closing_date,
                status=status,
                source="Nepali Paisa",
                metadata={
                    "source": "nepalipaisa_auctions",
                    "raw_id": source_id,
                },
            )
        )
    return items


def parse_sharehub_news_rss(text: str) -> list[NoticeItem]:
    root = ElementTree.fromstring(text)
    notices: list[NoticeItem] = []
    for item in root.findall("./channel/item"):
        title = _clean_space(item.findtext("title"))
        description = _clean_space(item.findtext("description"))
        combined = f"{title} {description}"
        if not MARKET_NEWS_RE.search(combined):
            continue
        url = _clean_space(item.findtext("link"))
        published_text = _clean_space(item.findtext("pubDate"))
        if not url or not published_text:
            continue
        published_at = parsedate_to_datetime(published_text).replace(tzinfo=None)
        author = _clean_space(item.findtext("author"))
        notices.append(
            NoticeItem(
                notice_id=hashlib.sha1(url.encode("utf-8")).hexdigest()[:16],
                source="SHAREHUB",
                published_at=published_at,
                title=title,
                url=url,
                body=description or None,
                metadata={
                    "author": author,
                    "source": "sharehub_news_rss",
                },
            )
        )
    return notices


def news_items_from_notice_items(notices: list[NoticeItem], *, source: str) -> list[NewsItem]:
    return [
        NewsItem(
            news_id=notice.notice_id,
            source=source,
            published_at=notice.published_at,
            title=notice.title,
            url=notice.url,
            body=notice.body,
            metadata=dict(notice.metadata),
        )
        for notice in notices
    ]


def parse_company_site_notice_listing_html(
    text: str,
    *,
    url: str,
    symbol: str,
    published_at: datetime,
) -> list[NoticeItem]:
    soup = BeautifulSoup(text, "lxml")
    notices: list[NoticeItem] = []
    seen_urls: set[str] = set()
    for anchor in soup.select("a[href]"):
        title = _clean_space(anchor.get_text(" ", strip=True))
        href = anchor.get("href", "").strip()
        if not title or not href:
            continue
        absolute_url = urljoin(url, href)
        combined = f"{title} {absolute_url}"
        if not COMPANY_SITE_KEYWORD_RE.search(combined):
            continue
        if absolute_url in seen_urls:
            continue
        seen_urls.add(absolute_url)
        notices.append(
            NoticeItem(
                notice_id=hashlib.sha1(f"{symbol}:{absolute_url}".encode("utf-8")).hexdigest()[:16],
                source="COMPANY_SITE",
                published_at=published_at,
                title=title,
                url=absolute_url,
                body=None,
                metadata={
                    "symbol": symbol,
                    "website": url,
                    "source": "company_site_notice_listing",
                },
            )
        )
    return notices
