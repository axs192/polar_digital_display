"""Pure view-model builders for the display's screens.

Hardware-agnostic like polar_plan_sign's display/layout.py, but builds plain
data (for Kivy property binding) instead of pixel-level draw operations --
Kivy's own Label/canvas widgets handle text wrapping and rendering, so the
old module's hand-rolled character-width wrapping isn't needed here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from polar_digital_display import coaching
from polar_digital_display.formatting import (
    days_since,
    format_date_set,
    format_estimated_completion,
    format_hours,
    format_recency,
    format_theme_names,
    format_title,
    format_why,
)
from polar_digital_display.learning.goal_models import Goal, ProgressUpdate
from polar_digital_display.learning.learning_models import LearningRecord
from polar_digital_display.training.current_week import PlanStatus, days_remaining_in_week
from polar_digital_display.training.models import CurrentWeek
from polar_digital_display.training.phase import WeekFocus


def fill_fraction(current_week: CurrentWeek) -> float:
    """Fraction of the progress bar filled by hours actually run, 0.0-1.0."""
    if current_week.target_hr <= 0:
        return 1.0
    return min(current_week.actual_hr / current_week.target_hr, 1.0)


def pace_fraction(current_week: CurrentWeek) -> float:
    """Fraction along the bar marking where an even pace would put you today, 0.0-1.0."""
    if current_week.target_hr <= 0:
        return 1.0
    expected = current_week.target_hr * current_week.days_elapsed / 7
    return min(expected / current_week.target_hr, 1.0)


@dataclass(frozen=True)
class TrainingViewModel:
    """Everything the training screen needs to render, already formatted.

    Only `status` and `plan_start_date` are meaningful when `status` is not
    ACTIVE -- the rest default to their empty/zero values in that case.
    """

    status: PlanStatus
    plan_start_date: date | None
    season_name: str = ""
    week_label: str = ""
    is_active: bool = False
    plan_message: str = ""
    done_label: str = ""
    target_label: str = ""
    remaining_label: str = ""
    days_left_label: str = ""
    goal_met: bool = False
    fill_fraction: float = 0.0
    pace_fraction: float = 0.0
    status_label: str = ""
    coaching_headline: str = ""
    coaching_body: str = ""
    period_label: str = ""
    theme_label: str = ""


def build_training_view_model(
    status: PlanStatus,
    current_week: CurrentWeek | None,
    plan_start_date: date | None,
    season_name: str = "",
    week_number: int | None = None,
    period_name: str = "",
    theme_names: Sequence[str] = (),
    focus: WeekFocus = WeekFocus.NORMAL,
    runner_level: str = "intermediate",
) -> TrainingViewModel:
    """Build the training screen's view model from raw training data.

    Args:
        status: Whether the plan is missing, hasn't started, is exhausted, or is active.
        current_week: The current week's target/actual/pace, required (and only
            meaningful) when `status` is ACTIVE.
        plan_start_date: The season's start date, shown in the NOT_STARTED state
            (None when `status` is NO_PLAN).
        season_name: The season's display name, shown in the header.
        week_number: The 1-indexed week number, shown in the header (only
            meaningful when `status` is ACTIVE).
        period_name: The name of the season-plan period covering the current
            week, e.g. "Prep for Spring Race" -- shown as the header's title in
            place of `season_name` when present (only meaningful when `status`
            is ACTIVE).
        theme_names: The names of themes active this week, in order (only
            meaningful when `status` is ACTIVE).
        focus: The current week's classified training focus (see
            `training.phase.classify_week_focus`) -- overrides the pace-based
            coaching message/status label when not NORMAL (only meaningful
            when `status` is ACTIVE).
        runner_level: Which experience tier to pull session-suggestion
            figures from for a HILLS/INTERVALS/STEADY_STATE/TEMPO/ENDURANCE
            `focus` (only meaningful when `status` is ACTIVE).

    Returns:
        The formatted view model for the training screen.

    Raises:
        ValueError: If `status` is ACTIVE but `current_week` is None.
    """
    if status is not PlanStatus.ACTIVE:
        if status is PlanStatus.NO_PLAN:
            plan_message = "No active plan. Activate one in runplan."
        elif status is PlanStatus.NOT_STARTED and plan_start_date is not None:
            plan_message = f"Plan starts {plan_start_date.strftime('%b %d, %Y')}"
        else:
            plan_message = "Plan finished. Activate a new one in runplan."
        return TrainingViewModel(
            status=status,
            plan_start_date=plan_start_date,
            season_name=season_name,
            plan_message=plan_message,
        )

    if current_week is None:
        # A raised exception here beats `assert` since it survives `python -O`.
        raise ValueError("build_training_view_model: status is ACTIVE but current_week is None")

    days_left = days_remaining_in_week(current_week.days_elapsed)
    day_word = "day" if days_left == 1 else "days"
    pace_status = coaching.classify_pace_status(current_week)
    message = coaching.build_coaching_message(current_week, days_left, focus, runner_level)

    return TrainingViewModel(
        status=status,
        plan_start_date=plan_start_date,
        season_name=season_name,
        week_label=f"Week {week_number}" if week_number is not None else "",
        is_active=True,
        done_label=format_hours(current_week.actual_hr),
        target_label=format_hours(current_week.target_hr),
        remaining_label=format_hours(current_week.remaining_hr),
        days_left_label=f"{days_left} {day_word} left this week",
        goal_met=current_week.goal_met,
        fill_fraction=fill_fraction(current_week),
        pace_fraction=pace_fraction(current_week),
        status_label=coaching.focus_badge_label(focus) or coaching.status_label(pace_status),
        coaching_headline=message.headline,
        coaching_body=message.body,
        period_label=period_name,
        theme_label=format_theme_names(theme_names),
    )


_STALE_AFTER_DAYS = 14
"""Behavioral-design threshold (issue #25): a self-reported progress percentage
is too easy to misjudge or game to double as an accountability signal, so the
goal screen shows recency of the last progress-history update instead -- how
long a goal has gone untouched is objective and hard to fudge. Two weeks is
picked as "neglected" because it's the shortest horizon bucket the app itself
offers (`dateRange` starts at "1 month"), so staleness should read as a clear
warning well before a goal's own timeframe could plausibly excuse it."""


def _latest_progress_update(history: tuple[ProgressUpdate, ...]) -> ProgressUpdate | None:
    """Pick the most recently dated entry from a goal's progress history.

    Args:
        history: The goal's progress-history entries, in whatever order
            Firestore returned them (not guaranteed chronological).

    Returns:
        The entry with the latest parseable date; if none have one, the last
        entry in `history` (better than showing nothing for a goal that does
        have an update, just with a malformed/missing date); None if `history`
        is empty.
    """
    if not history:
        return None
    dated: list[tuple[date, ProgressUpdate]] = []
    for update in history:
        try:
            parsed = date.fromisoformat(update.date)
        except ValueError:
            continue
        dated.append((parsed, update))
    if dated:
        return max(dated, key=lambda pair: pair[0])[1]
    return history[-1]


_CHECK_IN_ENCOURAGEMENT = "Nice — checked in recently"
"""Shown next to LAST CHECK-IN once a goal doesn't need attention -- staleness
already gets a warning color below, so the non-stale state gets its own
deliberate positive signal rather than no feedback at all."""


@dataclass(frozen=True)
class GoalViewModel:
    """Everything the goal screen needs to render, already formatted."""

    title: str
    why_label: str = ""
    has_update: bool = False
    last_check_in_label: str = ""
    check_in_needs_attention: bool = False
    check_in_encouragement_label: str = ""
    estimated_completion_label: str = ""


def build_goal_view_model(goal: Goal, today: date) -> GoalViewModel:
    """Build the goal screen's view model from a single in-progress goal.

    Args:
        goal: The goal to display.
        today: The date to compute the last check-in's recency against.

    Returns:
        The formatted view model for the goal screen.
    """
    latest = _latest_progress_update(goal.progress_history)
    elapsed = days_since(latest.date, today) if latest is not None else None
    # A goal that's never been checked in on is at least as neglected as a
    # stale one, so it gets the same attention-grabbing treatment.
    needs_attention = latest is None or (elapsed is not None and elapsed >= _STALE_AFTER_DAYS)
    last_check_in_label = format_recency(elapsed) if elapsed is not None else ""
    return GoalViewModel(
        title=format_title(goal.title),
        why_label=format_why(goal.why),
        has_update=latest is not None,
        last_check_in_label=last_check_in_label,
        check_in_needs_attention=needs_attention,
        check_in_encouragement_label=(
            _CHECK_IN_ENCOURAGEMENT if last_check_in_label and not needs_attention else ""
        ),
        estimated_completion_label=format_estimated_completion(
            goal.date_set, goal.timeframe, goal.estimated_completion_date
        ),
    )


@dataclass(frozen=True)
class LearningViewModel:
    """Everything the learning-recap screen needs to render, already formatted."""

    title: str
    category_label: str
    date_label: str
    now_what_label: str = ""
    has_now_what: bool = False


def build_learning_view_model(record: LearningRecord) -> LearningViewModel:
    """Build the learning-recap screen's view model from a single learning record.

    Args:
        record: The learning record to display.

    Returns:
        The formatted view model for the learning-recap screen.
    """
    return LearningViewModel(
        title=format_title(record.title),
        category_label=record.category,
        date_label=format_date_set(record.date_set),
        now_what_label=record.now_what,
        has_now_what=bool(record.now_what),
    )


_WEEKDAY_LABELS = ("M", "T", "W", "Th", "F", "S", "S")
_ACTIVITY_TARGET = 100
"""The 7-day total at which the ring is full."""


@dataclass(frozen=True)
class ActivityDay:
    """One day's circle on the activity screen."""

    label: str
    score_label: str
    has_score: bool
    """True only for a score above zero, which is what fills the circle."""
    is_today: bool


@dataclass(frozen=True)
class ActivityViewModel:
    """Everything the activity screen needs to render, already formatted."""

    days: tuple[ActivityDay, ...]
    total_label: str
    fill_fraction: float
    goal_met: bool


def build_activity_view_model(scores: Mapping[date, float], today: date) -> ActivityViewModel:
    """Build the activity screen's view model for the seven days ending `today`.

    Args:
        scores: Activity score by day. A day without one shows a dash and counts
            as zero; days outside the window are ignored.
        today: The last (right-most) day shown.

    Returns:
        The formatted view model. Its total is the sum of the whole numbers shown
        for each day, so the screen always adds up.
    """
    days: list[ActivityDay] = []
    total = 0
    for days_ago in range(6, -1, -1):
        day = today - timedelta(days=days_ago)
        score = scores.get(day)
        # Halves round up; round() would take 10.5 down to 10.
        shown = int(score + 0.5) if score is not None else 0
        total += shown
        days.append(
            ActivityDay(
                label="Today" if day == today else _WEEKDAY_LABELS[day.weekday()],
                score_label=str(shown) if score is not None else "–",
                has_score=shown > 0,
                is_today=day == today,
            )
        )
    return ActivityViewModel(
        days=tuple(days),
        total_label=str(total),
        fill_fraction=min(total / _ACTIVITY_TARGET, 1.0),
        goal_met=total >= _ACTIVITY_TARGET,
    )
