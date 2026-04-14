from __future__ import annotations

from pathlib import Path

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


class DummyResponse:
    def __init__(self, payload: str) -> None:
        self.content = payload.encode("utf-8")

    def raise_for_status(self) -> None:
        return None


def test_cli_collect_source_and_run_daily_with_mocked_fetch(monkeypatch, tmp_path: Path) -> None:
    payloads = {
        "https://www.sharesansar.com/today-share-price": PRICE_HTML,
        "https://www.sharesansar.com/category/book-closure": BOOK_LISTING_HTML,
        "https://www.sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06": BOOK_DETAIL_HTML,
        "https://www.nrb.org.np/category/notices/": NRB_HTML,
        "https://www.sebon.gov.np/notices": SEBON_HTML,
    }

    def fake_get(url: str, timeout: int, headers: dict) -> DummyResponse:
        return DummyResponse(payloads[url])

    monkeypatch.setattr("quant.collectors.sources.requests.get", fake_get)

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
    assert (root / "reports" / "daily-report-2026-04-13.md").exists()
