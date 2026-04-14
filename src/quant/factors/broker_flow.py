from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from quant.domain.models import BrokerFlowDaily, FloorsheetTrade


class BrokerFlowService:
    def build_daily(self, trades: Iterable[FloorsheetTrade]) -> list[BrokerFlowDaily]:
        grouped: dict[tuple, list[FloorsheetTrade]] = defaultdict(list)
        for trade in trades:
            grouped[(trade.trade_date, trade.symbol)].append(trade)

        flows: list[BrokerFlowDaily] = []
        for (trade_date, symbol), rows in sorted(grouped.items()):
            broker_nets: dict[str, int] = defaultdict(int)
            buyer_qtys: dict[str, int] = defaultdict(int)
            seller_qtys: dict[str, int] = defaultdict(int)
            total_qty = 0
            turnover = 0.0
            for row in rows:
                qty = int(row.qty)
                total_qty += qty
                turnover += row.amount
                broker_nets[row.buyer_broker] += qty
                broker_nets[row.seller_broker] -= qty
                buyer_qtys[row.buyer_broker] += qty
                seller_qtys[row.seller_broker] += qty

            dominant_broker, dominant_net_qty = ("", 0)
            if broker_nets:
                dominant_broker, dominant_net_qty = max(
                    broker_nets.items(),
                    key=lambda item: (abs(item[1]), item[1], item[0]),
                )
            top_buyer_broker, top_buyer_qty = ("", 0)
            if buyer_qtys:
                top_buyer_broker, top_buyer_qty = max(
                    buyer_qtys.items(),
                    key=lambda item: (item[1], item[0]),
                )
            top_seller_broker, top_seller_qty = ("", 0)
            if seller_qtys:
                top_seller_broker, top_seller_qty = max(
                    seller_qtys.items(),
                    key=lambda item: (item[1], item[0]),
                )

            flows.append(
                BrokerFlowDaily(
                    trade_date=trade_date,
                    symbol=symbol,
                    total_qty=total_qty,
                    turnover=round(turnover, 2),
                    dominant_broker=dominant_broker or None,
                    dominant_net_qty=int(dominant_net_qty),
                    top_buyer_broker=top_buyer_broker or None,
                    top_buyer_qty=int(top_buyer_qty),
                    top_seller_broker=top_seller_broker or None,
                    top_seller_qty=int(top_seller_qty),
                    accumulation_score=round((dominant_net_qty / total_qty), 6) if total_qty else 0.0,
                    metadata={
                        "broker_nets": dict(sorted(broker_nets.items())),
                    },
                )
            )
        return flows
