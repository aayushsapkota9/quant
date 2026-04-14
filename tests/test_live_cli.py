from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import requests
from typer.testing import CliRunner

from quant.cli import app


runner = CliRunner()

PRICE_HTML = """
<div id="todayshareprice_data">
  <h5>As of : <span class="text-org">2026-04-13</span></h5>
  <table id="headFixed"><thead><tr>
    <th>S.No</th><th>Symbol</th><th>Conf.</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>LTP</th>
    <th>Close - LTP</th><th>Close - LTP %</th><th>VWAP</th><th>Vol</th><th>Prev. Close</th><th>Turnover</th>
    <th>Trans.</th><th>Diff</th><th>Range</th><th>Diff %</th><th>Range %</th><th>VWAP %</th><th>120 Days</th><th>180 Days</th><th>52 Weeks High</th><th>52 Weeks Low</th>
  </tr></thead><tbody>
    <tr><td>1</td><td><a href="https://www.sharesansar.com/company/umhl">UMHL</a></td><td>39.81</td><td>300.00</td><td>310.00</td><td>295.00</td><td>305.00</td><td>305.00</td><td>0</td><td>0</td><td>304.00</td><td>1000</td><td>299.00</td><td>305000</td><td>10</td><td>6</td><td>15</td><td>2</td><td>5</td><td>1</td><td>290</td><td>280</td><td>340</td><td>250</td></tr>
  </tbody></table>
</div>
"""

BOOK_LISTING_HTML = """
<div class="featured-news-list margin-bottom-15">
  <div class="col-md-10 col-sm-10 col-xs-12">
    <a href="https://www.sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06">
      <h4 class="featured-news-title">United Modi Hydropower Limited Unveils Book Closure Date for its 7.36842% Dividend; Calls AGM on Baishakh 27</h4>
    </a>
    <p><span class="text-org">Monday, April 6, 2026</span></p>
  </div>
</div>
"""

BOOK_DETAIL_HTML = """
<html><head><title>United Modi Hydropower Limited Unveils Book Closure Date for its 7.36842% Dividend; Calls AGM on Baishakh 27 - || ShareSansar ||</title>
<script>var cmpjson=[{"symbol":"UMHL","companyname":"United Modi Hydropower Limited"}];</script></head>
<body>
  <div class="news-detail">
    <p><strong>United Modi Hydropower Limited (UMHL)</strong> has called its AGM.</p>
    <p>Among the other agendas, the AGM will endorse a 7.36842% dividend for the fiscal year 2081/82.</p>
    <p>The book closure date is on Baishakh 04.</p>
  </div>
  <a href="https://www.sharesansar.com/company/umhl">Company</a>
</body></html>
"""

NRB_HTML = """
<ul class="arrowed-list arrowed-list--border">
  <li><div><span class="text-primary"><a href="https://www.nrb.org.np/red/report/">Market report</a></span></div><div class="font-size-xs"><span class="mr-3 text-muted">April 13, 2026</span></div></li>
</ul>
"""

SEBON_HTML = """
<table><tbody><tr><td>Notice title</td><td>2026-04-08</td><td><a href="https://www.sebon.gov.np/uploads/2026/04/08/example.pdf">English</a></td></tr></tbody></table>
"""

INVESTMENT_HTML = """
<div class="indices-block">
  <h5>As of 2026-04-13</h5>
  <table><tbody>
    <tr><td>Banking SubIndex</td><td>1481.50</td><td>1481.50</td><td>1467.11</td><td>1468.90</td><td>467775997.80</td><td>-7.03</td><td>-0.47</td><td>1576.33</td><td>1289.59</td></tr>
    <tr><td>HydroPower Index</td><td>4022.14</td><td>4059.35</td><td>4008.11</td><td>4042.84</td><td>5253792019.70</td><td>26.67</td><td>0.66</td><td>4104.11</td><td>3118.72</td></tr>
  </tbody></table>
</div>
"""

COMPANY_HTML = """
<html><body>
  <h1>United Modi Hydropower Limited ( UMHL )</h1>
  <div>#### Symbol: UMHL</div>
  <div>#### Sector: Hydropower</div>
  <div>Website Link https://www.umhl.com.np</div>
  <div>Symbol UMHL</div>
  <div>Name United Modi Hydropower Limited</div>
  <div>Sector Hydropower</div>
</body></html>
"""

NEPALIPAISA_LAST_CLOSE_JSON = """
{"statusCode":200,"message":"Success","result":{"closingDate":"2026-04-13T15:00:00","closingDateOnlyString":"2026-04-13","closingDateString":"Mon, 13 Apr 2026 | 03:00:00 PM"}}
"""

NEPALIPAISA_PRICES_JSON = """
{"statusCode":200,"message":"Success","result":{"stocks":[
  {"stockSymbol":"UMHL","companyName":"United Modi Hydropower Limited","noOfTransactions":10,"maxPrice":310.0,"minPrice":295.0,"openingPrice":300.0,"closingPrice":305.0,"amount":305000.0,"previousClosing":299.0,"differenceRs":6.0,"percentChange":2.0,"volume":1000,"asOfDate":"2026-04-13T15:00:00","tradeDate":"2026-04-13"}
]}}
"""

NEPALIPAISA_INDEX_LIST_JSON = """
{"statusCode":200,"message":"Success","result":[{"indexName":"HydroPower","indexType":2}]}
"""

NEPALIPAISA_INDEX_HISTORY_JSON = """
{"statusCode":200,"message":"Success","result":[
  {"indexName":"HydroPower","indexValue":4042.84,"percentChange":0.66,"difference":26.67,"turnover":5253792019.70,"tradeDate":"2026-04-13T00:00:00","tradeDateString":"2026-04-13"}
]}
"""

NEPALIPAISA_ANNOUNCEMENTS_JSON = """
{"statusCode":200,"message":"Success","result":{"data":[
  {"circularId":1,"companyName":"United Modi Hydropower Ltd.","stockSymbol":"UMHL","title":"United Modi Hydropower Ltd. has published a notice regarding dividend distribution","summary":"<p>Dividend distribution notice.</p>","body":"<p>Dividend distribution notice.</p>","source":"Company","dateAD":"2026-04-13"}
]}}
"""

NEPALIPAISA_DIVIDEND_RIGHTS_JSON = """
{"statusCode":200,"message":"Success","result":{"data":[
  {"companyName":"United Modi Hydropower Ltd.","stockSymbol":"UMHL","bonus":null,"cash":7.36842,"totalDividend":7.36842,"bookClosureDateAD":"2026-04-17","bookClosureDateBS":"2083-01-04","fiscalYearAD":"2025/2026","fiscalYearBS":"2082/2083","rightShare":null,"rightBookCloseDateAD":"","rightBookCloseDateBS":""}
]}}
"""

NEPALIPAISA_AGMS_JSON = """
{"statusCode":200,"message":"Success","result":{"data":[
  {"agmId":5471,"companyName":"United Modi Hydropower Ltd.","stockSymbol":"UMHL","fiscalYearAD":"2024/2025","fiscalYearBS":"2081/2082","agmName":"12th","agenda":"Cash Dividend, Bonus Share, Book Closure and Miscellaneous.","venueTime":"Kalimati Banquet, Kathmandu","agmDateAD":"2026-05-10","agmDateBS":"2083-01-27","bookCloseDateAD":"2026-04-17","bookCloseDateBS":"2083-01-04"}
]}}
"""

NEPALIPAISA_COMPANIES_JSON = """
{"statusCode":200,"message":"Success","result":[
  {"companyId":180,"companyName":"United Modi Hydropower Ltd.","stockSymbol":"UMHL","sectorName":"HydroPower"}
]}
"""

SHAREHUB_RSS = """
<rss version="2.0"><channel>
  <title>LATEST NEWS: Share Hub</title>
  <item>
    <title>Citizens Bank Launches Digital Month Festival with Special Discounts</title>
    <link>https://sharehubnepal.com/news/citizens-bank-launches-digital-month-festival?utm_source=rss</link>
    <description>Citizens Bank launches a new campaign.</description>
    <pubDate>Tue, 14 Apr 2026 08:59:10 GMT</pubDate>
    <author>Corporate Nepal</author>
  </item>
</channel></rss>
"""

COMPANY_SITE_HTML = """
<html><body>
  <a href="/investor-relations/dividend-notice">Dividend Notice for FY 2082/83</a>
</body></html>
"""


class DummyResponse:
    def __init__(self, payload: str) -> None:
        self.content = payload.encode("utf-8")

    def raise_for_status(self) -> None:
        return None


def test_cli_collect_source_and_run_daily_with_mocked_fetch(monkeypatch, tmp_path: Path) -> None:
    payloads = {
        "https://www.sharesansar.com/today-share-price": PRICE_HTML,
        "https://sharesansar.com/today-share-price": PRICE_HTML,
        "https://www.sharesansar.com/investment": INVESTMENT_HTML,
        "https://sharesansar.com/investment": INVESTMENT_HTML,
        "https://www.sharesansar.com/company/umhl": COMPANY_HTML,
        "https://sharesansar.com/company/umhl": COMPANY_HTML,
        "https://www.sharesansar.com/category/book-closure": BOOK_LISTING_HTML,
        "https://sharesansar.com/category/book-closure": BOOK_LISTING_HTML,
        "https://www.sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06": BOOK_DETAIL_HTML,
        "https://sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06": BOOK_DETAIL_HTML,
        "https://www.nrb.org.np/category/notices/": NRB_HTML,
        "https://www.sebon.gov.np/notices": SEBON_HTML,
        "https://nepalipaisa.com/api/GetLastCloseDate": NEPALIPAISA_LAST_CLOSE_JSON,
        "https://nepalipaisa.com/api/GetTodaySharePrice?stockSymbol=&tradeDate=2026-04-13": NEPALIPAISA_PRICES_JSON,
        "https://nepalipaisa.com/api/GetIndexSubIndexList": NEPALIPAISA_INDEX_LIST_JSON,
        "https://nepalipaisa.com/api/GetIndexSubIndexHistory?indexName=HydroPower&fromDate=2026-02-12&toDate=2026-04-13": NEPALIPAISA_INDEX_HISTORY_JSON,
        "https://nepalipaisa.com/api/GetAnnouncements?fromDate=2026-03-14&toDate=2026-04-13&stockSymbol=&sectorCode=&pageNo=1&itemsPerPage=100&pagePerDisplay=10": NEPALIPAISA_ANNOUNCEMENTS_JSON,
        "https://nepalipaisa.com/api/GetDividendRights?fiscalYearId=0&stockSymbol=&pageNo=1&itemsPerPage=100&pagePerDisplay=10": NEPALIPAISA_DIVIDEND_RIGHTS_JSON,
        "https://nepalipaisa.com/api/GetAgms?stockSymbol=&sectorCode=&fiscalYearId=0&pageNo=1&itemsPerPage=100&pagePerDisplay=10": NEPALIPAISA_AGMS_JSON,
        "https://sharehubnepal.com/account/api/v1/feed/news.xml": SHAREHUB_RSS,
        "https://www.umhl.com.np": COMPANY_SITE_HTML,
    }

    def fake_get(url: str, timeout: int, headers: dict) -> DummyResponse:
        return DummyResponse(payloads[url])

    def fake_post(url: str, timeout: int, headers: dict, data: bytes | None = None) -> DummyResponse:
        assert data is not None
        return DummyResponse(NEPALIPAISA_COMPANIES_JSON)

    monkeypatch.setattr("quant.collectors.sources.requests.get", fake_get)
    monkeypatch.setattr("quant.collectors.sources.requests.post", fake_post)

    root = tmp_path / "workspace"

    result = runner.invoke(app, ["collect-source", "sharesansar-prices", "--root", str(root)])
    assert result.exit_code == 0
    assert "collected 1 snapshot" in result.stdout.lower()

    result = runner.invoke(
        app,
        ["run-daily", "--as-of", "2026-04-13", "--capital", "100000", "--root", str(root)],
    )
    assert result.exit_code == 0
    assert "daily pipeline complete" in result.stdout.lower()
    report_path = root / "reports" / "daily-report-2026-04-13.md"
    assert report_path.exists()
    report_text = report_path.read_text(encoding="utf-8")
    assert "## Sector Rotation" in report_text
    assert "No sector rotation data available." in report_text


def test_run_daily_continues_when_live_collection_has_dns_failures(monkeypatch, tmp_path: Path) -> None:
    payloads = {
        "https://www.sharesansar.com/investment": INVESTMENT_HTML,
        "https://sharesansar.com/investment": INVESTMENT_HTML,
        "https://www.sharesansar.com/category/book-closure": BOOK_LISTING_HTML,
        "https://sharesansar.com/category/book-closure": BOOK_LISTING_HTML,
        "https://www.sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06": BOOK_DETAIL_HTML,
        "https://sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06": BOOK_DETAIL_HTML,
        "https://www.nrb.org.np/category/notices/": NRB_HTML,
        "https://www.sebon.gov.np/notices": SEBON_HTML,
        "https://nepalipaisa.com/api/GetLastCloseDate": NEPALIPAISA_LAST_CLOSE_JSON,
        "https://nepalipaisa.com/api/GetTodaySharePrice?stockSymbol=&tradeDate=2026-04-13": NEPALIPAISA_PRICES_JSON,
        "https://nepalipaisa.com/api/GetIndexSubIndexList": NEPALIPAISA_INDEX_LIST_JSON,
        "https://nepalipaisa.com/api/GetIndexSubIndexHistory?indexName=HydroPower&fromDate=2026-02-12&toDate=2026-04-13": NEPALIPAISA_INDEX_HISTORY_JSON,
        "https://nepalipaisa.com/api/GetAnnouncements?fromDate=2026-03-14&toDate=2026-04-13&stockSymbol=&sectorCode=&pageNo=1&itemsPerPage=100&pagePerDisplay=10": NEPALIPAISA_ANNOUNCEMENTS_JSON,
        "https://nepalipaisa.com/api/GetDividendRights?fiscalYearId=0&stockSymbol=&pageNo=1&itemsPerPage=100&pagePerDisplay=10": NEPALIPAISA_DIVIDEND_RIGHTS_JSON,
        "https://nepalipaisa.com/api/GetAgms?stockSymbol=&sectorCode=&fiscalYearId=0&pageNo=1&itemsPerPage=100&pagePerDisplay=10": NEPALIPAISA_AGMS_JSON,
        "https://sharehubnepal.com/account/api/v1/feed/news.xml": SHAREHUB_RSS,
    }

    def fake_get(url: str, timeout: int, headers: dict) -> DummyResponse:
        if url == "https://www.sharesansar.com/today-share-price":
            raise requests.ConnectionError("dns failure")
        return DummyResponse(payloads[url])

    def fake_post(url: str, timeout: int, headers: dict, data: bytes | None = None) -> DummyResponse:
        return DummyResponse(NEPALIPAISA_COMPANIES_JSON)

    monkeypatch.setattr("quant.collectors.sources.requests.get", fake_get)
    monkeypatch.setattr("quant.collectors.sources.requests.post", fake_post)

    root = tmp_path / "workspace"

    result = runner.invoke(
        app,
        ["run-daily", "--as-of", "2026-04-13", "--capital", "100000", "--root", str(root)],
    )
    assert result.exit_code == 0
    assert "daily pipeline complete" in result.stdout.lower()
    assert "collector_failures=2" in result.stdout.lower()
    report_path = root / "reports" / "daily-report-2026-04-13.md"
    assert report_path.exists()
    report_text = report_path.read_text(encoding="utf-8")
    assert "## Collection Status" in report_text
    assert "sharesansar-prices failed" in report_text


def test_source_collector_tries_url_variant_when_www_host_fails(monkeypatch) -> None:
    calls: list[str] = []

    def fake_get(url: str, timeout: int, headers: dict) -> DummyResponse:
        calls.append(url)
        if url == "https://www.sharesansar.com/today-share-price":
            raise requests.ConnectionError("dns failure")
        return DummyResponse(PRICE_HTML)

    monkeypatch.setattr("quant.collectors.sources.requests.get", fake_get)

    from quant.collectors.sources import SourceCollector

    payload = SourceCollector(
        dataset="sharesansar_daily_prices_html",
        url="https://www.sharesansar.com/today-share-price",
        retries=1,
    ).fetch()

    assert payload == PRICE_HTML.encode("utf-8")
    assert calls == [
        "https://www.sharesansar.com/today-share-price",
        "https://sharesansar.com/today-share-price",
    ]


def test_python_module_entrypoint_invokes_typer_app() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = "src"

    result = subprocess.run(
        [sys.executable, "-m", "quant.cli", "--help"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "Research-first NEPSE trading platform" in result.stdout


def test_repo_launcher_script_invokes_typer_app() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/quant_cli.py", "--help"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "Research-first NEPSE trading platform" in result.stdout
