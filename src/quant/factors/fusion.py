from __future__ import annotations

from collections import defaultdict
from datetime import date
from uuid import uuid4

from pydantic import BaseModel, Field

from quant.domain.models import DynamicFactorWeight, FactorPerformanceWindow
from quant.factors.auctions import AuctionOpportunitySnapshot
from quant.factors.broker_flow import BrokerFlowDaily
from quant.factors.sentiment import SentimentScore
from quant.rotation import SectorRotationSnapshot
from quant.storage.db import Database


class FusedFactorRow(BaseModel):
    symbol: str
    as_of: date
    composite_score: float
    sector_score: float = 0.0
    broker_score: float = 0.0
    auction_score: float = 0.0
    sentiment_score: float = 0.0
    ai_market_impact_score: float = 0.0
    catalyst_match_score: float = 0.0
    labels: list[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class FactorSignalInput(BaseModel):
    symbol: str
    sector_score: float = 0.0
    broker_score: float = 0.0
    auction_score: float = 0.0
    sentiment_score: float = 0.0
    ai_market_impact_score: float = 0.0
    catalyst_match_score: float = 0.0


class DynamicWeightService:
    DEFAULT_WEIGHTS = {
        "sector": 0.25,
        "broker": 0.18,
        "auction": 0.15,
        "sentiment": 0.12,
        "ai_market_impact": 0.18,
        "catalyst_match": 0.12,
    }

    def build_weights(
        self,
        *,
        db: Database | None,
        as_of: date,
        windows: list[tuple[str, float]],
        window_days: int = 30,
    ) -> dict[str, float]:
        scores = {
            factor_name: max(score, 0.01)
            for factor_name, score in windows
        }
        if not scores:
            scores = dict(self.DEFAULT_WEIGHTS)
        total = sum(scores.values()) or 1.0
        weights = {
            factor_name: round(min(max(value / total, 0.05), 0.55), 6)
            for factor_name, value in scores.items()
        }
        normalized_total = sum(weights.values()) or 1.0
        weights = {factor_name: round(value / normalized_total, 6) for factor_name, value in weights.items()}

        if db is not None:
            db.replace_factor_performance_windows(
                as_of=as_of,
                windows=[
                    FactorPerformanceWindow(
                        window_id=str(uuid4()),
                        as_of=as_of,
                        factor_name=factor_name,
                        window_days=window_days,
                        predictive_score=scores[factor_name],
                    )
                    for factor_name in sorted(scores)
                ],
            )
            db.replace_dynamic_factor_weights(
                as_of=as_of,
                weights=[
                    DynamicFactorWeight(
                        weight_id=str(uuid4()),
                        as_of=as_of,
                        factor_name=factor_name,
                        weight=weight,
                        window_days=window_days,
                    )
                    for factor_name, weight in sorted(weights.items())
                ],
            )
        return weights


class FactorFusionService:
    def combine(
        self,
        *,
        as_of: date,
        sector_snapshot: SectorRotationSnapshot,
        broker_flows: list[BrokerFlowDaily],
        auction_snapshot: AuctionOpportunitySnapshot,
        sentiment_scores: list[SentimentScore],
    ) -> list[FusedFactorRow]:
        sector_scores = _sector_scores(sector_snapshot)
        broker_scores = _broker_scores(broker_flows)
        auction_scores = {row.symbol: round(max(row.discount_pct, 0.0), 6) for row in auction_snapshot.rows}
        sentiment_by_symbol = defaultdict(list)
        for score in sentiment_scores:
            sentiment_by_symbol[score.symbol].append(score.score)
        sentiment_scores_by_symbol = {
            symbol: round(sum(values) / len(values), 6) for symbol, values in sentiment_by_symbol.items()
        }

        symbols = {
            *sector_scores.keys(),
            *broker_scores.keys(),
            *auction_scores.keys(),
            *sentiment_scores_by_symbol.keys(),
        }
        fused_rows: list[FusedFactorRow] = []
        for symbol in sorted(symbols):
            sector_score = sector_scores.get(symbol, 0.0)
            broker_score = broker_scores.get(symbol, 0.0)
            auction_score = auction_scores.get(symbol, 0.0)
            sentiment_score = sentiment_scores_by_symbol.get(symbol, 0.0)
            composite_score = round(
                (sector_score * 0.35)
                + (broker_score * 0.20)
                + (auction_score * 0.25)
                + (sentiment_score * 0.20),
                6,
            )
            labels: list[str] = []
            if sector_score > 0:
                labels.append("SECTOR_STRENGTH")
            if broker_score > 0:
                labels.append("BROKER_ACCUMULATION")
            if auction_score > 0:
                labels.append("AUCTION_DISCOUNT")
            if sentiment_score > 0:
                labels.append("POSITIVE_SENTIMENT")
            fused_rows.append(
                FusedFactorRow(
                    symbol=symbol,
                    as_of=as_of,
                    composite_score=composite_score,
                    sector_score=sector_score,
                    broker_score=broker_score,
                    auction_score=auction_score,
                    sentiment_score=sentiment_score,
                    labels=labels,
                    metadata={
                        "sector_snapshot_date": sector_snapshot.as_of.isoformat(),
                    },
                )
            )
        fused_rows.sort(key=lambda row: (row.composite_score, row.sentiment_score, row.symbol), reverse=True)
        return fused_rows

    def combine_dynamic(
        self,
        *,
        as_of: date,
        weights: dict[str, float],
        inputs: list[FactorSignalInput],
    ) -> list[FusedFactorRow]:
        rows: list[FusedFactorRow] = []
        for item in inputs:
            composite = round(
                (item.sector_score * weights.get("sector", 0.0))
                + (item.broker_score * weights.get("broker", 0.0))
                + (item.auction_score * weights.get("auction", 0.0))
                + (item.sentiment_score * weights.get("sentiment", 0.0))
                + (item.ai_market_impact_score * weights.get("ai_market_impact", 0.0))
                + (item.catalyst_match_score * weights.get("catalyst_match", 0.0)),
                6,
            )
            labels = []
            if item.ai_market_impact_score > 0:
                labels.append("AI_MARKET_IMPACT")
            if item.catalyst_match_score > 0:
                labels.append("CATALYST_MATCH")
            if item.sector_score > 0:
                labels.append("SECTOR_STRENGTH")
            if item.broker_score > 0:
                labels.append("BROKER_ACCUMULATION")
            rows.append(
                FusedFactorRow(
                    symbol=item.symbol,
                    as_of=as_of,
                    composite_score=composite,
                    sector_score=item.sector_score,
                    broker_score=item.broker_score,
                    auction_score=item.auction_score,
                    sentiment_score=item.sentiment_score,
                    ai_market_impact_score=item.ai_market_impact_score,
                    catalyst_match_score=item.catalyst_match_score,
                    labels=labels,
                    metadata={"weights": dict(weights)},
                )
            )
        rows.sort(key=lambda row: (row.composite_score, row.symbol), reverse=True)
        return rows


def _sector_scores(snapshot: SectorRotationSnapshot) -> dict[str, float]:
    sector_leadership = {row.sector: row.return_score for row in snapshot.leading_sectors}
    scores: dict[str, float] = {}
    for sector, stocks in snapshot.stock_leaders.items():
        sector_bias = max(sector_leadership.get(sector, 0.0), 0.0)
        for stock in stocks:
            scores[stock.symbol] = round(max(stock.return_score, 0.0) + (sector_bias * 0.25), 6)
    return scores


def _broker_scores(flows: list[BrokerFlowDaily]) -> dict[str, float]:
    by_symbol: dict[str, list[float]] = defaultdict(list)
    for flow in flows:
        by_symbol[flow.symbol].append(flow.accumulation_score)
    return {
        symbol: round(sum(values) / len(values), 6)
        for symbol, values in by_symbol.items()
    }
