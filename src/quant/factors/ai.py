from __future__ import annotations

import hashlib
import json
import os
from abc import ABC, abstractmethod
from datetime import UTC, date, datetime
from typing import Iterable

import requests
from pydantic import BaseModel

from quant.domain.models import AIAnnotation, NewsItem, NoticeItem
from quant.storage.db import Database


class MarketImpactResult(BaseModel):
    impact_direction: str
    impact_magnitude: str
    impact_horizon: str
    confidence: float
    symbols: list[str]
    catalyst_tags: list[str]
    reasoning_summary: str


class AIModelProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def classify_market_impact(self, *, title: str, body: str | None, metadata: dict) -> MarketImpactResult:
        raise NotImplementedError


class HeuristicImpactProvider(AIModelProvider):
    provider_name = "local-heuristic"
    model_name = "fallback-v1"

    def classify_market_impact(self, *, title: str, body: str | None, metadata: dict) -> MarketImpactResult:
        text = f"{title} {body or ''}".lower()
        positive_terms = {"dividend", "bonus", "rights", "approval", "profit", "expansion"}
        negative_terms = {"penalty", "default", "fraud", "loss", "suspension", "delay"}
        positives = sorted(term for term in positive_terms if term in text)
        negatives = sorted(term for term in negative_terms if term in text)
        score = len(positives) - len(negatives)
        direction = "POSITIVE" if score > 0 else "NEGATIVE" if score < 0 else "NEUTRAL"
        magnitude = "HIGH" if abs(score) >= 2 else "MEDIUM" if abs(score) == 1 else "LOW"
        symbol = str(metadata.get("symbol") or "").upper()
        return MarketImpactResult(
            impact_direction=direction,
            impact_magnitude=magnitude,
            impact_horizon="SWING",
            confidence=0.55 if score else 0.35,
            symbols=[symbol] if symbol else [],
            catalyst_tags=[term.upper() for term in positives[:3]],
            reasoning_summary="Fallback heuristic provider used because no external AI key was configured.",
        )


class GeminiProvider(AIModelProvider):
    provider_name = "gemini"

    def __init__(self, *, api_key: str, model_name: str = "gemini-2.0-flash") -> None:
        self.api_key = api_key
        self.model_name = model_name

    def classify_market_impact(self, *, title: str, body: str | None, metadata: dict) -> MarketImpactResult:
        prompt = _build_prompt(title=title, body=body, metadata=metadata)
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent",
            params={"key": self.api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.1},
            },
            timeout=45,
        )
        response.raise_for_status()
        payload = response.json()
        text = (
            ((payload.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}]
        )[0].get("text", "{}")
        return _parse_model_output(text)


class OpenAIProvider(AIModelProvider):
    provider_name = "openai"

    def __init__(self, *, api_key: str, model_name: str = "gpt-5-mini") -> None:
        self.api_key = api_key
        self.model_name = model_name

    def classify_market_impact(self, *, title: str, body: str | None, metadata: dict) -> MarketImpactResult:
        prompt = _build_prompt(title=title, body=body, metadata=metadata)
        response = requests.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model_name,
                "input": prompt,
            },
            timeout=45,
        )
        response.raise_for_status()
        payload = response.json()
        text = ""
        for item in payload.get("output", []):
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    text += content.get("text", "")
        return _parse_model_output(text or "{}")


class AnthropicProvider(AIModelProvider):
    provider_name = "anthropic"

    def __init__(self, *, api_key: str, model_name: str = "claude-3-5-haiku-latest") -> None:
        self.api_key = api_key
        self.model_name = model_name

    def classify_market_impact(self, *, title: str, body: str | None, metadata: dict) -> MarketImpactResult:
        prompt = _build_prompt(title=title, body=body, metadata=metadata)
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": self.model_name,
                "max_tokens": 400,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=45,
        )
        response.raise_for_status()
        payload = response.json()
        parts = payload.get("content") or []
        text = "".join(part.get("text", "") for part in parts if part.get("type") == "text")
        return _parse_model_output(text or "{}")


class AIAnnotationService:
    def __init__(
        self,
        *,
        providers: list[AIModelProvider] | None = None,
        prompt_version: str = "market-impact-v1",
        schema_version: str = "market-impact-v1",
    ) -> None:
        self.providers = providers or _default_providers()
        self.prompt_version = prompt_version
        self.schema_version = schema_version

    def annotate_items(
        self,
        *,
        db: Database,
        items: Iterable[NoticeItem | NewsItem],
        as_of: date,
        provider_name: str | None = None,
    ) -> list[AIAnnotation]:
        annotations: list[AIAnnotation] = []
        provider = self._select_provider(provider_name)
        for item in items:
            item_id = getattr(item, "notice_id", None) or getattr(item, "news_id", None) or item.url
            content_hash = hashlib.sha256(
                f"{item.title}|{item.body or ''}|{item.url}".encode("utf-8")
            ).hexdigest()
            cached = [
                row
                for row in db.list_ai_annotations(item_id=str(item_id))
                if row.provider == provider.provider_name
                and row.model == provider.model_name
                and row.prompt_version == self.prompt_version
                and row.schema_version == self.schema_version
                and row.content_hash == content_hash
            ]
            if cached:
                annotations.append(cached[0])
                continue
            result = provider.classify_market_impact(
                title=item.title,
                body=item.body,
                metadata=dict(item.metadata),
            )
            annotations.append(
                AIAnnotation(
                    item_id=str(item_id),
                    item_type="notice" if isinstance(item, NoticeItem) else "news",
                    provider=provider.provider_name,
                    model=provider.model_name,
                    prompt_version=self.prompt_version,
                    schema_version=self.schema_version,
                    content_hash=content_hash,
                    annotated_at=datetime.now(UTC),
                    symbol=(result.symbols[0] if result.symbols else str(item.metadata.get("symbol") or "").upper() or None),
                    impact_direction=result.impact_direction,
                    impact_magnitude=result.impact_magnitude,
                    impact_horizon=result.impact_horizon,
                    confidence=result.confidence,
                    catalyst_tags=result.catalyst_tags,
                    reasoning_summary=result.reasoning_summary,
                    metadata={
                        "as_of": as_of.isoformat(),
                        "url": item.url,
                        "source": item.source,
                    },
                )
            )
        db.upsert_ai_annotations(annotations)
        return annotations

    def _select_provider(self, provider_name: str | None) -> AIModelProvider:
        if provider_name:
            for provider in self.providers:
                if provider.provider_name == provider_name:
                    return provider
            raise KeyError(provider_name)
        return self.providers[0]


def _default_providers() -> list[AIModelProvider]:
    providers: list[AIModelProvider] = []
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    if gemini_key:
        providers.append(GeminiProvider(api_key=gemini_key))
    if openai_key:
        providers.append(OpenAIProvider(api_key=openai_key))
    if anthropic_key:
        providers.append(AnthropicProvider(api_key=anthropic_key))
    if not providers:
        providers.append(HeuristicImpactProvider())
    return providers


def _build_prompt(*, title: str, body: str | None, metadata: dict) -> str:
    return (
        "You are classifying NEPSE market notices and news for market impact.\n"
        "Return strict JSON with keys: impact_direction, impact_magnitude, impact_horizon, confidence, symbols, catalyst_tags, reasoning_summary.\n"
        f"Symbol hint: {metadata.get('symbol') or ''}\n"
        f"Title: {title}\n"
        f"Body: {body or ''}\n"
    )


def _parse_model_output(text: str) -> MarketImpactResult:
    start = text.find("{")
    end = text.rfind("}")
    payload = json.loads(text[start : end + 1] if start != -1 and end != -1 else text)
    return MarketImpactResult(
        impact_direction=str(payload.get("impact_direction") or "NEUTRAL").upper(),
        impact_magnitude=str(payload.get("impact_magnitude") or "LOW").upper(),
        impact_horizon=str(payload.get("impact_horizon") or "SWING").upper(),
        confidence=float(payload.get("confidence") or 0.5),
        symbols=[str(symbol).upper() for symbol in (payload.get("symbols") or []) if symbol],
        catalyst_tags=[str(tag).upper() for tag in (payload.get("catalyst_tags") or []) if tag],
        reasoning_summary=str(payload.get("reasoning_summary") or "No reasoning provided."),
    )
