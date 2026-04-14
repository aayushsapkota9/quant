from __future__ import annotations

from datetime import date, datetime

from quant.scheduler import AutomationSchedule, default_daily_jobs, render_schedule_plan


def test_schedule_plan_lists_the_recommended_daily_jobs() -> None:
    jobs = default_daily_jobs()
    plan = render_schedule_plan(jobs)

    assert len(jobs) >= 3
    assert "collect-all" in plan
    assert "run-daily" in plan
    assert "18:05" in plan


def test_automation_schedule_matches_nepal_trading_days() -> None:
    schedule = AutomationSchedule()

    assert schedule.should_run_on(date(2026, 4, 12)) is True
    assert schedule.should_run_on(date(2026, 4, 13)) is True
    assert schedule.should_run_on(date(2026, 4, 17)) is False
    assert schedule.should_run_on(date(2026, 4, 18)) is False

    assert schedule.next_run_after(datetime(2026, 4, 17, 18, 30)) == datetime(2026, 4, 19, 18, 25)
