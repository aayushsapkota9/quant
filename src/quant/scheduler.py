from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass(slots=True)
class ScheduledJob:
    time_of_day: str
    command: str
    description: str


@dataclass(slots=True)
class AutomationSchedule:
    time_of_day: str = "18:25"
    weekdays: tuple[int, ...] = (6, 0, 1, 2, 3)

    def should_run_on(self, target_date: date) -> bool:
        return target_date.weekday() in self.weekdays

    def next_run_after(self, moment: datetime) -> datetime:
        run_time = self._parse_time()
        current_date = moment.date()
        for offset in range(0, 14):
            candidate_date = current_date + timedelta(days=offset)
            if not self.should_run_on(candidate_date):
                continue
            candidate = datetime.combine(candidate_date, run_time)
            if candidate > moment:
                return candidate
        raise RuntimeError("could not compute next automation run")

    def _parse_time(self) -> time:
        hour, minute = self.time_of_day.split(":", 1)
        return time(hour=int(hour), minute=int(minute))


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
