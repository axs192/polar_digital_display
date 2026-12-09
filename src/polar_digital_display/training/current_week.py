"""Pure date arithmetic for resolving "the current week" within a season plan."""

from __future__ import annotations

from datetime import date, timedelta
from enum import StrEnum

from polar_digital_display.training.models import Period, Theme


class PlanStatus(StrEnum):
    """Which state the training plan is in relative to `today`.

    NO_PLAN means there is no plan to compare with `today`: none is active.
    """

    ACTIVE = "active"
    NOT_STARTED = "not_started"
    EXHAUSTED = "exhausted"
    NO_PLAN = "no_plan"


def resolve_plan_status(start_date: date, today: date, num_weeks: int) -> PlanStatus:
    """Classify a plan as not-yet-started, exhausted, or active for `today`.

    Args:
        start_date: The Monday the season's week 0 begins.
        today: The date to resolve status for.
        num_weeks: Number of weeks available in the plan.

    Returns:
        NOT_STARTED if `today` is before `start_date`; EXHAUSTED if `today` is
        past the last uploaded week; ACTIVE otherwise.
    """
    if today < start_date:
        return PlanStatus.NOT_STARTED
    if current_week_index(start_date, today, num_weeks) is None:
        return PlanStatus.EXHAUSTED
    return PlanStatus.ACTIVE


def current_week_index(start_date: date, today: date, num_weeks: int) -> int | None:
    """Resolve which week index of a season plan `today` falls in.

    Args:
        start_date: The Monday the season's week 0 begins.
        today: The date to resolve a week index for.
        num_weeks: Number of weeks available in the plan (``len(weekly_hours)``).

    Returns:
        The 0-indexed week number, or ``None`` if the plan hasn't started yet
        (``today`` is before ``start_date``) or has run out of uploaded weeks
        (the index would be ``>= num_weeks``).
    """
    if today < start_date:
        return None
    index = (today - start_date).days // 7
    if index >= num_weeks:
        return None
    return index


def week_start_for_index(start_date: date, index: int) -> date:
    """Return the Monday a given week index begins on.

    Args:
        start_date: The Monday the season's week 0 begins.
        index: The 0-indexed week number.

    Returns:
        The Monday that week begins on.
    """
    return start_date + timedelta(weeks=index)


def days_elapsed_in_week(week_start: date, today: date) -> int:
    """Return how many days have elapsed within the week, Monday = 0.

    Args:
        week_start: The Monday the week begins.
        today: The date to measure elapsed days for (assumed within the week).

    Returns:
        0 on the week's Monday, up to 6 on its Sunday.
    """
    return (today - week_start).days


def days_remaining_in_week(days_elapsed: int) -> int:
    """Return how many days are left before the week ends, Monday = 0 elapsed.

    Counts today itself as still available -- the old `6 - days_elapsed`
    formula hit 0 on Sunday, reading as "too late" even though Sunday isn't
    over yet and is still a valid training day (issue #28).

    Args:
        days_elapsed: Days elapsed in the week so far (0-6, Monday = 0).

    Returns:
        7 on the week's Monday, down to 1 on its Sunday.
    """
    return 7 - days_elapsed


def resolve_period_name(periods: list[Period], week_index: int) -> str:
    """Return the name of the period containing `week_index`, or "" if none.

    Args:
        periods: The season plan's periods (0-indexed start_week/end_week, inclusive
            -- aligned with `week_index`, same as `Theme.weekly`).
        week_index: The 0-indexed week to look up.

    Returns:
        The matching period's name, or "" if `week_index` falls in a gap
        (periods aren't guaranteed to cover every week) or `periods` is empty.
    """
    for period in periods:
        if period.start_week <= week_index <= period.end_week:
            return period.name
    return ""


def active_theme_names(themes: list[Theme], week_index: int) -> list[str]:
    """Return the names of every theme active at `week_index`, in list order.

    Args:
        themes: The season plan's themes (0-indexed `weekly` flags, aligned
            with `weekly_hours`/`week_index` -- not `week_number`).
        week_index: The 0-indexed week to look up.

    Returns:
        Zero, one, or several theme names -- multiple themes can be active
        in the same week in a real export.
    """
    return [
        theme.name
        for theme in themes
        if week_index < len(theme.weekly) and theme.weekly[week_index]
    ]


def expected_hours_so_far(target_hr: float, days_elapsed: int) -> float:
    """Return the "if evenly paced" hours you should have logged by now.

    Args:
        target_hr: The week's planned target hours.
        days_elapsed: Days elapsed in the week so far (0-6, Monday = 0).

    Returns:
        ``target_hr`` scaled by ``days_elapsed / 7``.
    """
    return target_hr * days_elapsed / 7
