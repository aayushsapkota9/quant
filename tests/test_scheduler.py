from __future__ import annotations

from quant.scheduler import default_daily_jobs, render_schedule_plan


def test_schedule_plan_lists_the_recommended_daily_jobs() -> None:
    jobs = default_daily_jobs()
    plan = render_schedule_plan(jobs)

    assert len(jobs) >= 3
    assert "collect-all" in plan
    assert "run-daily" in plan
    assert "18:05" in plan
