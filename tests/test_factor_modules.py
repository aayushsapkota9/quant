from __future__ import annotations

from datetime import datetime

from quant.domain.models import AuctionItem, DailyBar, FloorsheetTrade, NoticeItem
from quant.factors.auctions import AuctionOpportunityService
from quant.factors.broker_flow import BrokerFlowService
from quant.factors.fusion import FactorFusionService
from quant.factors.sentiment import SentimentScoringService
from quant.rotation import SectorRotationService


def test_broker_flow_service_builds_daily_flow_from_floorsheet() -> None:
    trades = [
        FloorsheetTrade(
            trade_id="t1",
            trade_date=datetime(2026, 4, 14).date(),
            symbol="NABIL",
            buyer_broker="58",
            seller_broker="49",
            qty=1000,
            price=500,
            amount=500000,
        ),
        FloorsheetTrade(
            trade_id="t2",
            trade_date=datetime(2026, 4, 14).date(),
            symbol="NABIL",
            buyer_broker="58",
            seller_broker="51",
            qty=500,
            price=502,
            amount=251000,
        ),
        FloorsheetTrade(
            trade_id="t3",
            trade_date=datetime(2026, 4, 14).date(),
            symbol="NABIL",
            buyer_broker="60",
            seller_broker="58",
            qty=300,
            price=501,
            amount=150300,
        ),
    ]

    flows = BrokerFlowService().build_daily(trades)

    assert len(flows) == 1
    assert flows[0].symbol == "NABIL"
    assert flows[0].dominant_broker == "58"
    assert flows[0].dominant_net_qty == 1200


def test_auction_and_sentiment_factors_feed_fusion_score() -> None:
    opportunities = AuctionOpportunityService().build_snapshot(
        as_of=datetime(2026, 4, 14).date(),
        auctions=[
            AuctionItem(
                auction_id="auc-1",
                symbol="NABIL",
                company_name="Nabil Bank Limited",
                share_type="rights",
                units=10000,
                auction_price=450,
                opening_date=datetime(2026, 4, 10).date(),
                closing_date=datetime(2026, 4, 20).date(),
                status="OPEN",
                source="fixtures",
            )
        ],
        latest_bars={
            "NABIL": DailyBar(
                trade_date=datetime(2026, 4, 14).date(),
                symbol="NABIL",
                open=500,
                high=500,
                low=500,
                close=500,
                volume=10000,
            )
        },
    )
    sentiments = SentimentScoringService().score_items(
        items=[
            NoticeItem(
                notice_id="n1",
                source="fixtures",
                published_at=datetime(2026, 4, 14, 12, 0, 0),
                title="Nabil Bank announces dividend growth and strategic expansion",
                url="https://example.com/nabil",
                body="Strong profit growth, expansion, dividend, and regulatory approval.",
                metadata={"symbol": "NABIL"},
            )
        ]
    )

    fused = FactorFusionService().combine(
        as_of=datetime(2026, 4, 14).date(),
        sector_snapshot=SectorRotationService().build_snapshot(
            as_of=datetime(2026, 4, 14).date(),
            sector_bars=[],
            daily_bars=[],
            symbols=[],
            short_window=1,
            medium_window=1,
        ),
        broker_flows=[],
        auction_snapshot=opportunities,
        sentiment_scores=sentiments,
    )

    assert opportunities.rows[0].discount_pct == 0.1
    assert sentiments[0].label == "POSITIVE"
    assert fused[0].symbol == "NABIL"
    assert fused[0].composite_score > 0
