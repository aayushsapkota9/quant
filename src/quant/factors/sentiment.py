from __future__ import annotations

import re
from typing import Iterable

from pydantic import BaseModel, Field

from quant.domain.models import NewsItem, NoticeItem


POSITIVE_TERMS = {
    "growth",
    "expansion",
    "profit",
    "profitable",
    "dividend",
    "bonus",
    "approval",
    "rights",
    "award",
    "strong",
    "increase",
    "launch",
    "partnership",
}
NEGATIVE_TERMS = {
    "loss",
    "decline",
    "penalty",
    "fine",
    "default",
    "downgrade",
    "suspension",
    "warning",
    "fraud",
    "delay",
    "cut",
    "lawsuit",
    "drop",
    "shock",
}
WORD_RE = re.compile(r"[A-Za-z][A-Za-z\-]+")


class SentimentScore(BaseModel):
    symbol: str
    item_id: str
    published_at: object
    source: str
    title: str
    score: float
    label: str
    matched_positive: list[str] = Field(default_factory=list)
    matched_negative: list[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class SentimentScoringService:
    def score_items(self, *, items: Iterable[NoticeItem | NewsItem]) -> list[SentimentScore]:
        rows: list[SentimentScore] = []
        for item in items:
            symbol = str(item.metadata.get("symbol") or "").upper()
            if not symbol:
                continue
            text = f"{item.title} {item.body or ''}".lower()
            terms = set(WORD_RE.findall(text))
            matched_positive = sorted(term for term in POSITIVE_TERMS if term in terms)
            matched_negative = sorted(term for term in NEGATIVE_TERMS if term in terms)
            raw_score = len(matched_positive) - len(matched_negative)
            total_matches = len(matched_positive) + len(matched_negative)
            normalized = round(raw_score / max(total_matches, 1), 6)
            if normalized > 0:
                label = "POSITIVE"
            elif normalized < 0:
                label = "NEGATIVE"
            else:
                label = "NEUTRAL"

            item_id = getattr(item, "notice_id", None) or getattr(item, "news_id", None) or item.url
            rows.append(
                SentimentScore(
                    symbol=symbol,
                    item_id=str(item_id),
                    published_at=item.published_at,
                    source=item.source,
                    title=item.title,
                    score=normalized,
                    label=label,
                    matched_positive=matched_positive,
                    matched_negative=matched_negative,
                    metadata=dict(item.metadata),
                )
            )
        rows.sort(key=lambda row: (row.published_at, row.score, row.symbol), reverse=True)
        return rows
