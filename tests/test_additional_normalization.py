from __future__ import annotations

from pathlib import Path

from quant.config import QuantPaths
from quant.ingestion.normalize import Normalizer
from quant.storage.db import Database
from quant.storage.snapshots import SnapshotStore


SECTOR_BARS_CSV = """trade_date,sector,open,high,low,close,volume
2026-04-14,BANKING,2800,2825,2780,2810,1200000
"""

FLOORSHEET_TRADES_CSV = """trade_id,trade_date,symbol,buyer_broker,seller_broker,qty,price,amount
trd-1,2026-04-14,NABIL,58,49,100,500,50000
"""

NOTICE_ITEMS_CSV = """notice_id,source,published_at,title,url,body,metadata_json
ntc-1,NRB,2026-04-14T12:00:00+00:00,Margin circular,https://example.com/circular,Updated lending rule,"{""sector"": ""BANKING""}"
"""

SYMBOLS_CSV = """symbol,name,sector,instrument_type,is_active,metadata_json
NABIL,Nabil Bank,BANKING,EQUITY,1,"{""source"": ""manual""}"
"""


def test_normalize_supports_sector_floorsheet_and_notice_datasets(tmp_path: Path) -> None:
    paths = QuantPaths.from_root(tmp_path)
    db = Database(paths.database_path)
    db.init_schema()
    snapshots = SnapshotStore(paths, db)
    normalizer = Normalizer(db, snapshots)

    for dataset, payload in [
        ("sector_bars", SECTOR_BARS_CSV),
        ("floorsheet_trades", FLOORSHEET_TRADES_CSV),
        ("notice_items", NOTICE_ITEMS_CSV),
        ("symbols", SYMBOLS_CSV),
    ]:
        snapshots.save_bytes(
            dataset=dataset,
            source="manual",
            payload=payload.encode("utf-8"),
            extension="csv",
        )

    snapshot_count, record_count = normalizer.normalize_pending()

    assert snapshot_count == 4
    assert record_count == 4
    assert db.list_sector_bars()[0].sector == "BANKING"
    assert db.list_floorsheet_trades()[0].buyer_broker == "58"
    assert db.list_notice_items()[0].title == "Margin circular"
    assert db.list_symbols()[0].symbol == "NABIL"
