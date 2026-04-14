from __future__ import annotations

from datetime import date
from pathlib import Path

from quant.config import QuantPaths
from quant.pipeline import DailyPipelineRunner
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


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


class FakeCollector:
    def __init__(self, dataset: str, payloads: list[tuple[str, bytes]]) -> None:
        self.dataset = dataset
        self.payloads = payloads

    def run(self, snapshots: SnapshotStore) -> list[str]:
        snapshot_ids: list[str] = []
        for suffix, payload in self.payloads:
            snapshot = snapshots.save_bytes(
                dataset=self.dataset if suffix == "main" else suffix,
                source=f"fake:{suffix}",
                payload=payload,
                extension="html",
                metadata={"url": f"https://example.com/{suffix}"},
            )
            snapshot_ids.append(snapshot.snapshot_id)
        return snapshot_ids


def test_daily_pipeline_runs_collect_normalize_and_report(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)

    collectors = {
        "sharesansar-prices": FakeCollector("sharesansar_daily_prices_html", [("main", PRICE_HTML.encode("utf-8"))]),
        "sharesansar-book-closure": FakeCollector(
            "sharesansar_book_closure_listing_html",
            [
                ("main", BOOK_LISTING_HTML.encode("utf-8")),
                ("sharesansar_book_closure_detail_html", BOOK_DETAIL_HTML.encode("utf-8")),
            ],
        ),
        "nrb-notices": FakeCollector("nrb_notices_html", [("main", NRB_HTML.encode("utf-8"))]),
        "sebon-notices": FakeCollector("sebon_notices_html", [("main", SEBON_HTML.encode("utf-8"))]),
    }

    runner = DailyPipelineRunner(paths=paths, db=db, snapshots=snapshots, collectors=collectors)
    result = runner.run(as_of=date(2026, 4, 13), capital=100_000)

    assert result.collected_snapshots == 5
    assert result.normalized_snapshots == 5
    assert result.normalized_records >= 4
    assert result.report_path.exists()
    assert "UMHL" in result.report_path.read_text(encoding="utf-8")
