from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ScheduledJob:
    time_of_day: str
    command: str
    description: str


def default_daily_jobs() -> list[ScheduledJob]:
    return [
        ScheduledJob(
            time_of_day="18:05",
            command="quant collect-all --root <workspace>",
            description="Fetch the latest live market, event, and notice pages into raw snapshots.",
        ),
        ScheduledJob(
            time_of_day="18:15",
            command="quant normalize --root <workspace>",
            description="Normalize new raw snapshots into curated market, event, and notice records.",
        ),
        ScheduledJob(
            time_of_day="18:25",
            command="quant run-daily --as-of <YYYY-MM-DD> --capital <capital> --root <workspace> --skip-collect",
            description="Generate signals, paper intents, and the daily report after normalization completes.",
        ),
    ]


def render_schedule_plan(jobs: list[ScheduledJob]) -> str:
    lines = ["Recommended daily schedule:"]
    for job in jobs:
        lines.append(f"- {job.time_of_day} {job.command}  # {job.description}")
    return "\n".join(lines)
