from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from io import StringIO
from pathlib import PurePosixPath
from urllib.parse import urlparse

import pandas as pd
from bs4 import BeautifulSoup

from quant.domain.models import CorporateEvent, DailyBar, NoticeItem, SectorBar, Symbol
from quant.domain.sectors import canonicalize_sector


def _normalize_space(value: str) -> str:
    return " ".join(value.split())


def _parse_money(value: object) -> float:
    text = str(value).strip().replace(",", "")
    if not text or text in {"nan", "None"}:
        return 0.0
    return float(text)


def _parse_text_date(value: str) -> date:
    return datetime.strptime(value.strip(), "%A, %B %d, %Y").date()


def _slug_date_from_url(url: str) -> date | None:
    match = re.search(r"(\d{4}-\d{2}-\d{2})(?:/?$)", url)
    if not match:
        return None
    return date.fromisoformat(match.group(1))


@dataclass(slots=True)
class ArticleReference:
    url: str
    title: str
    published_date: date


@dataclass(slots=True)
class CompanyReference:
    symbol: str
    url: str


def parse_sharesansar_today_share_price_html(text: str) -> list[DailyBar]:
    soup = BeautifulSoup(text, "lxml")
    as_of_node = soup.select_one("#todayshareprice_data h5 span.text-org")
    if as_of_node is None:
        raise ValueError("could not find today share price date")
    trade_date = date.fromisoformat(as_of_node.get_text(strip=True))

    table = soup.select_one("table#headFixed")
    if table is None:
        raise ValueError("could not find today share price table")

    dataframe = pd.read_html(StringIO(str(table)))[0]
    bars: list[DailyBar] = []
    for _, row in dataframe.iterrows():
        symbol = str(row["Symbol"]).strip().upper()
        last_traded_price = _parse_money(row.get("LTP", row.get("Close", 0)))
        official_close = _parse_money(row.get("Close", last_traded_price))
        bars.append(
            DailyBar(
                trade_date=trade_date,
                symbol=symbol,
                open=_parse_money(row["Open"]),
                high=_parse_money(row["High"]),
                low=_parse_money(row["Low"]),
                close=last_traded_price,
                volume=_parse_money(row["Vol"]),
                adjusted_close=last_traded_price,
                metadata={
                    "official_close": official_close,
                    "prev_close": _parse_money(row["Prev. Close"]),
                    "turnover": _parse_money(row["Turnover"]),
                    "source": "sharesansar_today_share_price",
                },
            )
        )
    return bars


def parse_sharesansar_company_refs_from_today_share_price_html(text: str) -> list[CompanyReference]:
    soup = BeautifulSoup(text, "lxml")
    refs: list[CompanyReference] = []
    seen: set[str] = set()
    for anchor in soup.select("table#headFixed tbody a[href*='/company/']"):
        symbol = _normalize_space(anchor.get_text(" ", strip=True)).upper()
        url = anchor.get("href", "").strip()
        if not symbol or not url or symbol in seen:
            continue
        refs.append(CompanyReference(symbol=symbol, url=url))
        seen.add(symbol)
    return refs


def parse_sharesansar_book_closure_listing_html(text: str) -> list[ArticleReference]:
    soup = BeautifulSoup(text, "lxml")
    refs: list[ArticleReference] = []
    for item in soup.select(".featured-news-list"):
        anchor = item.select_one("a[href*='/newsdetail/']")
        title_node = item.select_one(".featured-news-title")
        date_node = item.select_one("span.text-org")
        if anchor is None or title_node is None or date_node is None:
            continue
        refs.append(
            ArticleReference(
                url=anchor["href"],
                title=_normalize_space(title_node.get_text(" ", strip=True)),
                published_date=_parse_text_date(date_node.get_text(" ", strip=True)),
            )
        )
    return refs


def parse_sharesansar_investment_html(text: str) -> list[SectorBar]:
    soup = BeautifulSoup(text, "lxml")
    as_of_node = soup.select_one(".indices-block h5 span.text-org")
    if as_of_node is not None:
        trade_date = date.fromisoformat(as_of_node.get_text(strip=True))
    else:
        as_of_match = re.search(r"As of\s*:?\s*(\d{4}-\d{2}-\d{2})", soup.get_text(" ", strip=True), re.IGNORECASE)
        if not as_of_match:
            raise ValueError("could not find investment sub-index date")
        trade_date = date.fromisoformat(as_of_match.group(1))

    tables = pd.read_html(StringIO(text))
    records: list[SectorBar] = []
    for dataframe in tables:
        for row in dataframe.itertuples(index=False):
            values = list(row)
            if len(values) < 5:
                continue
            row_name = _normalize_space(str(values[0]))
            sector = canonicalize_sector(row_name)
            if sector is None or sector == row_name.upper():
                if "INDEX" not in row_name.upper() and "SUBINDEX" not in row_name.upper():
                    continue
            if len(values) < 8:
                continue
            records.append(
                SectorBar(
                    trade_date=trade_date,
                    sector=sector or row_name.upper(),
                    open=_parse_money(values[1]),
                    high=_parse_money(values[2]),
                    low=_parse_money(values[3]),
                    close=_parse_money(values[4]),
                    volume=_parse_money(values[5]),
                    metadata={
                        "point_change": _parse_money(values[6]),
                        "pct_change": _parse_money(values[7]),
                        "source": "sharesansar_investment",
                    },
                )
            )
        if records:
            break
    if not records:
        raise ValueError("could not parse investment sub-indices table")
    return records


def parse_sharesansar_company_profile_html(text: str, *, url: str) -> Symbol:
    soup = BeautifulSoup(text, "lxml")
    title_text = _normalize_space(soup.select_one("h1").get_text(" ", strip=True)) if soup.select_one("h1") else ""
    lines = [
        _normalize_space(line)
        for line in soup.get_text("\n", strip=True).splitlines()
        if _normalize_space(line)
    ]

    symbol_line = next((line for line in lines if line.startswith("Symbol") or "Symbol:" in line), "")
    sector_line = next((line for line in lines if line.startswith("Sector") or "Sector:" in line), "")
    website_line = next((line for line in lines if line.startswith("Website Link")), "")
    registrar_line = next((line for line in lines if line.startswith("Share Registrar") or "Share Registrar:" in line), "")

    symbol_match = re.search(r"Symbol[:\s]+([A-Z0-9.\-]+)", symbol_line)
    name_match = re.search(r"^(.*?)\(\s*([A-Z0-9.\-]+)\s*\)$", title_text)
    sector_match = re.search(r"Sector[:\s]+(.+)", sector_line)
    website_match = re.search(r"Website Link[:\s]+(https?://\S+)", website_line)
    registrar_match = re.search(r"Share Registrar[:\s]+(.+)", registrar_line)

    symbol = (
        symbol_match.group(1).upper()
        if symbol_match
        else PurePosixPath(urlparse(url).path).name.upper()
    )
    name = name_match.group(1).strip() if name_match else symbol
    sector = canonicalize_sector(sector_match.group(1)) if sector_match else None
    metadata = {
        "url": url,
        "source": "sharesansar_company_profile",
    }
    if website_match:
        metadata["website"] = website_match.group(1)
    if registrar_match:
        metadata["share_registrar"] = _normalize_space(registrar_match.group(1))

    return Symbol(
        symbol=symbol,
        name=name,
        sector=sector,
        metadata=metadata,
    )


def _extract_cmpjson(text: str) -> list[dict]:
    match = re.search(r"var\s+cmpjson\s*=\s*(\[[\s\S]*?\]);", text)
    if not match:
        return []
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return []


def _infer_symbol(soup: BeautifulSoup, text: str, title: str) -> str:
    company_link = soup.select_one("a[href*='/company/']")
    if company_link and company_link.get("href"):
        return PurePosixPath(urlparse(company_link["href"]).path).name.upper()

    match = re.search(r"\(([A-Z0-9.\-]+)\)", text)
    if match:
        return match.group(1).upper()

    for item in _extract_cmpjson(text):
        company_name = str(item.get("companyname", "")).strip()
        symbol = str(item.get("symbol", "")).strip().upper()
        if company_name and symbol and company_name.lower() in title.lower():
            return symbol
    raise ValueError("could not infer company symbol from sharesansar detail page")


def _infer_event_type(title: str, tag_text: str) -> str:
    combined = f"{title} {tag_text}".lower()
    if "right share" in combined or "rights share" in combined or "right alert" in combined:
        return "RIGHTS_OPEN"
    if "bonus" in combined:
        return "BONUS_DECLARATION"
    if "book closure" in combined or "dividend" in combined:
        return "BOOK_CLOSURE"
    return "CORPORATE_EVENT"


def parse_sharesansar_book_closure_detail_html(text: str, *, url: str) -> CorporateEvent:
    soup = BeautifulSoup(text, "lxml")
    title = ""
    title_node = soup.select_one(".news-title")
    if title_node is not None:
        title = _normalize_space(title_node.get_text(" ", strip=True))
    elif soup.title and soup.title.string:
        title = _normalize_space(soup.title.string.split("- ||")[0].strip())
    body_node = soup.select_one("#newsdetail-content") or soup.select_one(".news-detail")
    body_text = _normalize_space(body_node.get_text(" ", strip=True) if body_node else "")
    tag_text = " ".join(node.get_text(" ", strip=True) for node in soup.select(".tags"))
    symbol = _infer_symbol(soup, text, title)

    dividend_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*dividend", f"{title} {body_text}", re.IGNORECASE)
    raw_record_date_match = re.search(
        r"book closure date is\s+(?:on\s+)?([^.]+)",
        body_text,
        re.IGNORECASE,
    )
    event_id = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    return CorporateEvent(
        event_id=event_id,
        symbol=symbol,
        event_type=_infer_event_type(title, tag_text),
        title=title,
        announced_date=_slug_date_from_url(url),
        record_date=None,
        ex_date=None,
        value=float(dividend_match.group(1)) if dividend_match else None,
        source=url,
        metadata={
            "url": url,
            "body_text": body_text,
            "tags": tag_text.split(),
            "raw_record_date_text": _normalize_space(raw_record_date_match.group(1)) if raw_record_date_match else None,
            "source": "sharesansar_book_closure_detail",
        },
    )


def parse_nrb_notices_html(text: str) -> list[NoticeItem]:
    soup = BeautifulSoup(text, "lxml")
    items: list[NoticeItem] = []
    for node in soup.select("ul.arrowed-list li"):
        anchor = node.select_one("a[href]")
        date_node = node.select_one(".text-muted")
        if anchor is None or date_node is None:
            continue
        url = anchor["href"]
        title = _normalize_space(anchor.get_text(" ", strip=True))
        published_at = datetime.combine(
            datetime.strptime(date_node.get_text(" ", strip=True), "%B %d, %Y").date(),
            time.min,
        )
        items.append(
            NoticeItem(
                notice_id=hashlib.sha1(url.encode("utf-8")).hexdigest()[:16],
                source="NRB",
                published_at=published_at,
                title=title,
                url=url,
                body=None,
                metadata={"source": "nrb_notices_html"},
            )
        )
    return items


def parse_sebon_notices_html(text: str) -> list[NoticeItem]:
    soup = BeautifulSoup(text, "lxml")
    items: list[NoticeItem] = []
    for row in soup.select("table tr"):
        columns = row.find_all("td")
        if len(columns) < 3:
            continue
        title = _normalize_space(columns[0].get_text(" ", strip=True))
        published_text = _normalize_space(columns[1].get_text(" ", strip=True))
        link = columns[2].find("a", href=True)
        if not title or not published_text or link is None:
            continue
        published_at = datetime.combine(date.fromisoformat(published_text), time.min)
        url = link["href"]
        items.append(
            NoticeItem(
                notice_id=hashlib.sha1(url.encode("utf-8")).hexdigest()[:16],
                source="SEBON",
                published_at=published_at,
                title=title,
                url=url,
                body=None,
                metadata={"language": _normalize_space(link.get_text(" ", strip=True)), "source": "sebon_notices_html"},
            )
        )
    return items
