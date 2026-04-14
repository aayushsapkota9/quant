from __future__ import annotations

from datetime import date
from pathlib import Path

from quant.domain.models import CorporateEvent, ExecutionIntent, NoticeItem, Signal


def render_daily_report(
    *,
    as_of: date,
    signals: list[Signal],
    intents: list[ExecutionIntent],
    corporate_events: list[CorporateEvent] | None = None,
    notice_items: list[NoticeItem] | None = None,
) -> str:
    lines = [
        f"# Daily NEPSE Research Report - {as_of.isoformat()}",
        "",
        "## Signals",
    ]
    if not signals:
        lines.append("- No qualifying signals.")
    else:
        for signal in signals:
            lines.append(
                f"- {signal.symbol}: {signal.thesis} "
                f"(confidence {signal.confidence:.2f}, hold ~{signal.expected_holding_days} days)"
            )

    if corporate_events:
        lines.extend(["", "## Recent Corporate Events"])
        for event in corporate_events[-5:]:
            lines.append(f"- {event.symbol}: {event.title}")

    if notice_items:
        lines.extend(["", "## Official Notices"])
        for notice in notice_items[-5:]:
            lines.append(f"- {notice.source}: {notice.title}")

    lines.extend(["", "## Manual Execution Tickets"])
    if not intents:
        lines.append("- No execution intents.")
    else:
        for intent in intents:
            lines.append(
                f"- {intent.symbol} {intent.side} {intent.qty} shares between "
                f"{intent.price_band_low:.2f}-{intent.price_band_high:.2f} by {intent.valid_until.isoformat()}."
            )
    return "\n".join(lines) + "\n"


def write_daily_report(
    *,
    as_of: date,
    output_path: Path,
    signals: list[Signal],
    intents: list[ExecutionIntent],
    corporate_events: list[CorporateEvent] | None = None,
    notice_items: list[NoticeItem] | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_daily_report(
            as_of=as_of,
            signals=signals,
            intents=intents,
            corporate_events=corporate_events,
            notice_items=notice_items,
        ),
        encoding="utf-8",
    )
    return output_path
