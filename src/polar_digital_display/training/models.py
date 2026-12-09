"""Data models for the training screen."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Period:
    """A named, non-overlapping range of week numbers (e.g. "Prep for Spring Race").

    Args:
        name: The period's display name.
        start_week: First week this period covers, 0-indexed inclusive -- aligned
            with `SeasonPlan.weekly_hours`/week index, same as `Theme.weekly`
            (confirmed against a real device: a week_number-based reading left
            the season's final named period one week short of its actual end).
        end_week: Last week this period covers, 0-indexed inclusive.
    """

    name: str
    start_week: int
    end_week: int


@dataclass(frozen=True)
class Theme:
    """A weekly training focus, possibly active across several, even overlapping, weeks.

    Args:
        name: The theme's display name.
        weekly: One flag per week, 0-indexed -- aligned with `SeasonPlan.weekly_hours`
            and week index, unlike `Period.start_week`/`end_week`.
    """

    name: str
    weekly: list[bool]


@dataclass(frozen=True)
class SeasonPlan:
    """A training plan, reduced to what this display needs.

    Args:
        start_date: The Monday the season's week 0 begins.
        weekly_hours: Target hours for each week, indexed from week 0.
        name: The season's display name (e.g. "My Running Year"), empty if unset.
        periods: Named week-number ranges (e.g. training blocks), empty if unset.
        themes: Weekly training focuses, empty if unset.
    """

    start_date: date
    weekly_hours: list[float]
    name: str = ""
    periods: list[Period] = field(default_factory=list)
    themes: list[Theme] = field(default_factory=list)


@dataclass(frozen=True)
class CurrentWeek:
    """The current week's training target and progress so far.

    Args:
        week_start: The Monday this week began.
        target_hr: Planned hours for this week.
        actual_hr: Hours actually logged so far this week.
        days_elapsed: Days elapsed in the week so far (0-6, Monday = 0).
    """

    week_start: date
    target_hr: float
    actual_hr: float
    days_elapsed: int

    @property
    def remaining_hr(self) -> float:
        """Hours remaining to hit this week's target (never negative)."""
        return max(self.target_hr - self.actual_hr, 0.0)

    @property
    def goal_met(self) -> bool:
        """Whether this week's target has already been reached.

        A target of ``0`` hours (a rest/gap week) is trivially met.
        """
        return self.actual_hr >= self.target_hr
