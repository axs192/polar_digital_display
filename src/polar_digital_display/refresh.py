"""Fetches fresh training/goal data and builds their view models.

Thin orchestration, mostly untested by unit tests -- every piece of real
logic it calls into (parsing, date math, view-model building) is pure and
already covered; this glue is verified by actually running the server. The
one exception is `_resolve_current_week`'s `now` ordering (see issue #46 /
tests/test_refresh.py): a plain call-order bug there directly caused wrong
data on-device, so it gets a real test despite the rest of this module not.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta

from polar_digital_display import sample_data
from polar_digital_display.config import Config
from polar_digital_display.learning import goals_store, learning_store
from polar_digital_display.learning.goal_models import Goal, ProgressUpdate
from polar_digital_display.learning.learning_models import LearningRecord
from polar_digital_display.presentation import (
    ActivityViewModel,
    TrainingViewModel,
    build_activity_view_model,
    build_training_view_model,
)
from polar_digital_display.training import activity_store, actuals_store, runplan_store
from polar_digital_display.training.current_week import (
    PlanStatus,
    active_theme_names,
    current_week_index,
    days_elapsed_in_week,
    resolve_period_name,
    resolve_plan_status,
    week_start_for_index,
)
from polar_digital_display.training.models import CurrentWeek
from polar_digital_display.training.phase import WeekFocus, classify_week_focus

_SAMPLE_ACTUAL_HR = 4.5
"""Fixture value for hours actually run -- `--fixtures` must never touch
DynamoDB, so this stands in for `actuals_store.actual_hours_this_week`."""


def _resolve_current_week(
    plan_start: date,
    weekly_hours: list[float],
    config: Config,
    today: date,
    use_fixtures: bool,
    now_fn: Callable[[], datetime] = datetime.now,
) -> tuple[PlanStatus, CurrentWeek | None, int | None]:
    status = resolve_plan_status(plan_start, today, len(weekly_hours))
    if status is not PlanStatus.ACTIVE:
        return status, None, None

    index = current_week_index(plan_start, today, len(weekly_hours))
    if index is None:
        # Unreachable given status is ACTIVE for the same (plan_start, today, count) --
        # a RuntimeError here beats `assert` since it survives `python -O`.
        raise RuntimeError("current_week_index() returned None while plan status was ACTIVE")
    week_start = week_start_for_index(plan_start, index)
    target_hr = weekly_hours[index]
    actual_hr = (
        _SAMPLE_ACTUAL_HR
        if use_fixtures
        # `now` is captured here, right before the query it bounds, rather than once at
        # the top of fetch_training_view_model() -- see issue #46: the plan fetch
        # above this runs first and can itself stall for hours (DNS resolution
        # isn't bounded by BOTO3_CONFIG's socket timeouts), and a `now` captured before
        # that stall silently excludes everything that happened during it from this query.
        else actuals_store.actual_hours_this_week(
            config.runplan_uid, week_start, now_fn(), config.actuals_dynamodb_table
        )
    )
    days_elapsed = days_elapsed_in_week(week_start, today)
    return status, CurrentWeek(week_start, target_hr, actual_hr, days_elapsed), index


def fetch_training_view_model(
    config: Config, use_fixtures: bool, now_fn: Callable[[], datetime] = datetime.now
) -> TrainingViewModel:
    """Fetch the active plan and current-week actuals, and build the view model.

    Args:
        config: Runtime configuration (runplan user id and table names, etc.).
        use_fixtures: When True, use built-in sample data instead of AWS.
        now_fn: Returns the current time; only called after the plan fetch
            below, immediately before the actuals query it bounds (see
            `_resolve_current_week`). Overridable for tests.

    Returns:
        The training screen's view model; its status is NO_PLAN if no plan is
        active.
    """
    today = date.today()
    plan = (
        sample_data.SAMPLE_PLAN
        if use_fixtures
        else runplan_store.fetch_active_season_plan(
            config.runplan_uid, config.plans_dynamodb_table, config.sessions_dynamodb_table
        )
    )
    if plan is None:
        return build_training_view_model(PlanStatus.NO_PLAN, None, None)
    status, current_week, week_index = _resolve_current_week(
        plan.start_date, plan.weekly_hours, config, today, use_fixtures, now_fn
    )
    week_number = week_index + 1 if week_index is not None else None
    period_name = resolve_period_name(plan.periods, week_index) if week_index is not None else ""
    theme_names = active_theme_names(plan.themes, week_index) if week_index is not None else []
    # runplan's phase is both the period (the title) and a theme: don't show it twice.
    theme_names = [name for name in theme_names if name != period_name]
    focus = (
        classify_week_focus(plan.periods, plan.themes, week_index)
        if week_index is not None
        else WeekFocus.NORMAL
    )
    return build_training_view_model(
        status,
        current_week,
        plan.start_date,
        season_name=plan.name,
        week_number=week_number,
        period_name=period_name,
        theme_names=theme_names,
        focus=focus,
        runner_level=config.runner_level,
    )


def fetch_activity_view_model(config: Config, use_fixtures: bool) -> ActivityViewModel:
    """Fetch the last seven days of activity scores and build the view model.

    Args:
        config: Runtime configuration (runplan user id and health table name).
        use_fixtures: When True, use built-in sample data instead of AWS.

    Returns:
        The activity screen's view model.
    """
    today = date.today()
    scores = (
        {
            today - timedelta(days=days_ago): score
            for days_ago, score in sample_data.SAMPLE_ACTIVITY_SCORES.items()
        }
        if use_fixtures
        else activity_store.daily_activity_scores(
            config.runplan_uid, today, config.health_dynamodb_table
        )
    )
    return build_activity_view_model(scores, today)


def fetch_goals(config: Config, use_fixtures: bool) -> list[Goal]:
    """Fetch the current in-progress goals.

    Args:
        config: Runtime configuration (Firestore uid/service-account path).
        use_fixtures: When True, use built-in sample data instead of Firestore.

    Returns:
        In-progress goals, in no particular order (callers sort/select).
    """
    if use_fixtures:
        return [
            Goal(
                id=g["id"],
                title=g["title"],
                obstacle=g.get("obstacle", ""),
                date_set=g.get("date", ""),
                timeframe=g.get("dateRange", ""),
                why=g.get("why", ""),
                progress_history=tuple(
                    ProgressUpdate(date=entry["date"], note=entry.get("note", ""))
                    for entry in g.get("progressHistory", [])
                ),
            )
            for g in sample_data.SAMPLE_GOALS
            if g.get("status") == "IN_PROGRESS"
        ]
    return goals_store.fetch_in_progress_goals(
        config.firebase_uid, config.firebase_service_account_path
    )


def fetch_learning_records(config: Config, use_fixtures: bool) -> list[LearningRecord]:
    """Fetch the learning-recap records.

    Args:
        config: Runtime configuration (Firestore uid/service-account path).
        use_fixtures: When True, use built-in sample data instead of Firestore.

    Returns:
        Every learning record, in no particular order (callers sort/select).
    """
    if use_fixtures:
        return [
            LearningRecord(
                id=r["id"],
                title=r.get("title", ""),
                category=r.get("category", ""),
                date_set=r.get("date", ""),
                now_what=r.get("nowWhat", ""),
            )
            for r in sample_data.SAMPLE_LEARNING_RECORDS
        ]
    return learning_store.fetch_learning_records(
        config.firebase_uid, config.firebase_service_account_path
    )
