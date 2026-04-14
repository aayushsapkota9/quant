from __future__ import annotations

from pathlib import Path

from quant.config import QuantPaths
from quant.ingestion.normalize import Normalizer
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


DAILY_BARS_CSV = """trade_date,symbol,open,high,low,close,volume,adjusted_close
2026-04-10,NABIL,450,460,445,458,10000,458
"""

SHARESANSAR_PRICE_HTML = """
<div id="todayshareprice_data">
  <h5>As of : <span class="text-org">2026-04-13</span></h5>
  <table id="headFixed" class="table">
    <thead>
      <tr>
        <th>S.No</th><th>Symbol</th><th>Conf.</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>LTP</th>
        <th>Close - LTP</th><th>Close - LTP %</th><th>VWAP</th><th>Vol</th><th>Prev. Close</th><th>Turnover</th>
        <th>Trans.</th><th>Diff</th><th>Range</th><th>Diff %</th><th>Range %</th><th>VWAP %</th><th>120 Days</th><th>180 Days</th><th>52 Weeks High</th><th>52 Weeks Low</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>1</td><td><a href="https://www.sharesansar.com/company/adbl">ADBL</a></td><td>42.77</td>
        <td>317.00</td><td>318.00</td><td>313.10</td><td>315.30</td><td>315.30</td>
        <td>0.00</td><td>0.00</td><td>315.36</td><td>60,185.00</td><td>316.50</td>
        <td>18,980,234.60</td><td>204</td><td>-1.20</td><td>4.90</td><td>-0.38</td>
        <td>1.56</td><td>0.02</td><td>310.00</td><td>300.00</td><td>340.00</td><td>250.00</td>
      </tr>
    </tbody>
  </table>
</div>
"""

NEPALIPAISA_PRICE_JSON = """
{"statusCode":200,"message":"Success","result":{"stocks":[
  {
    "stockSymbol":"ADBL",
    "companyName":"Agricultural Development Bank Limited",
    "noOfTransactions":204,
    "maxPrice":318.0,
    "minPrice":313.1,
    "openingPrice":317.0,
    "closingPrice":314.0,
    "amount":18980234.6,
    "previousClosing":316.5,
    "differenceRs":-2.5,
    "percentChange":-0.79,
    "volume":60185,
    "asOfDate":"2026-04-13T15:00:00",
    "tradeDate":"2026-04-13"
  }
]}}
"""


def test_normalize_daily_bar_snapshot_is_idempotent(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)
    normalizer = Normalizer(db, snapshots)

    snapshot = snapshots.save_bytes(
        dataset="daily_bars",
        source="manual",
        payload=DAILY_BARS_CSV.encode("utf-8"),
        extension="csv",
    )

    inserted = normalizer.normalize_snapshot(snapshot.snapshot_id)
    repeated = normalizer.normalize_snapshot(snapshot.snapshot_id)
    bars = db.list_daily_bars("NABIL")

    assert inserted == 1
    assert repeated == 0
    assert len(bars) == 1
    assert bars[0].close == 458
    assert db.get_raw_snapshot(snapshot.snapshot_id).normalized_at is not None


def test_normalize_pending_applies_source_priority_for_overlapping_daily_bars(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)
    normalizer = Normalizer(db, snapshots)

    snapshots.save_bytes(
        dataset="sharesansar_daily_prices_html",
        source="https://www.sharesansar.com/today-share-price",
        payload=SHARESANSAR_PRICE_HTML.encode("utf-8"),
        extension="html",
    )
    snapshots.save_bytes(
        dataset="nepalipaisa_daily_prices_json",
        source="https://nepalipaisa.com/api/GetTodaySharePrice?stockSymbol=&tradeDate=2026-04-13",
        payload=NEPALIPAISA_PRICE_JSON.encode("utf-8"),
        extension="json",
    )

    snapshot_count, record_count = normalizer.normalize_pending()
    bars = db.list_daily_bars("ADBL")

    assert snapshot_count == 2
    assert record_count == 2
    assert len(bars) == 1
    assert bars[0].close == 315.3
    assert bars[0].metadata["source"] == "sharesansar_today_share_price"
