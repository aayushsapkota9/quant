from __future__ import annotations

from datetime import date
from typing import Iterable

from pydantic import BaseModel, Field

from quant.domain.models import AuctionItem, DailyBar


class AuctionOpportunityRow(BaseModel):
    auction_id: str
    symbol: str
    company_name: str
    share_type: str
    units: int
    auction_price: float
    market_price: float
    discount_pct: float
    status: str
    opening_date: date | None = None
    closing_date: date | None = None
    metadata: dict = Field(default_factory=dict)


class AuctionOpportunitySnapshot(BaseModel):
    as_of: date
    rows: list[AuctionOpportunityRow] = Field(default_factory=list)


class AuctionOpportunityService:
    def build_snapshot(
        self,
        *,
        as_of: date,
        auctions: Iterable[AuctionItem],
        latest_bars: dict[str, DailyBar],
    ) -> AuctionOpportunitySnapshot:
        rows: list[AuctionOpportunityRow] = []
        for auction in auctions:
            latest_bar = latest_bars.get(auction.symbol)
            if latest_bar is None or latest_bar.close <= 0:
                continue
            if auction.closing_date and auction.closing_date < as_of:
                continue
            market_price = latest_bar.close
            discount_pct = round((market_price - auction.auction_price) / market_price, 6)
            rows.append(
                AuctionOpportunityRow(
                    auction_id=auction.auction_id,
                    symbol=auction.symbol,
                    company_name=auction.company_name,
                    share_type=auction.share_type,
                    units=auction.units,
                    auction_price=auction.auction_price,
                    market_price=market_price,
                    discount_pct=discount_pct,
                    status=auction.status,
                    opening_date=auction.opening_date,
                    closing_date=auction.closing_date,
                    metadata=auction.metadata,
                )
            )
        rows.sort(key=lambda row: (row.discount_pct, row.closing_date or as_of, row.symbol), reverse=True)
        return AuctionOpportunitySnapshot(as_of=as_of, rows=rows)
