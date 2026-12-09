"""Generates the training screen's pace status badge and coaching message.

Classifies actual-vs-expected pace into a handful of buckets and fills a short
template per bucket -- pure and unit-tested, same "no shame" framing principle
as polar_plan_sign's display/layout.py (no judgmental language, the dominant
number is always hours *remaining*, not a deficit).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from polar_digital_display.formatting import format_hours
from polar_digital_display.training.current_week import expected_hours_so_far
from polar_digital_display.training.models import CurrentWeek
from polar_digital_display.training.phase import WeekFocus


class PaceStatus(StrEnum):
    """Where actual hours run sit relative to an even pace through the week."""

    GOAL_MET = "goal_met"
    AHEAD = "ahead"
    ON_TRACK = "on_track"
    BEHIND = "behind"


_STATUS_LABELS: dict[PaceStatus, str] = {
    PaceStatus.GOAL_MET: "Goal met",
    PaceStatus.AHEAD: "Ahead",
    PaceStatus.ON_TRACK: "On track",
    PaceStatus.BEHIND: "Catching up",
}


def status_label(status: PaceStatus) -> str:
    """Return the short badge text for a pace status.

    Args:
        status: The pace status to label.

    Returns:
        A short (1-2 word) label suitable for a status tag/badge.
    """
    return _STATUS_LABELS[status]


def classify_pace_status(current_week: CurrentWeek) -> PaceStatus:
    """Classify actual hours run against an even pace through the week.

    Args:
        current_week: This week's target/actual/days-elapsed.

    Returns:
        GOAL_MET if the week's target is already reached; otherwise AHEAD,
        ON_TRACK, or BEHIND, based on how actual hours compare to the "even
        pace" expected hours for today, within a tolerance band.
    """
    if current_week.goal_met:
        return PaceStatus.GOAL_MET

    expected = expected_hours_so_far(current_week.target_hr, current_week.days_elapsed)
    delta = current_week.actual_hr - expected
    tolerance = max(current_week.target_hr * 0.1, 0.25)

    if delta > tolerance:
        return PaceStatus.AHEAD
    if delta < -tolerance:
        return PaceStatus.BEHIND
    return PaceStatus.ON_TRACK


@dataclass(frozen=True)
class CoachingMessage:
    """A short headline and supporting sentence for the training screen."""

    headline: str
    body: str


def _per_day_label(remaining_hr: float, days_left: int) -> str:
    if days_left <= 0:
        return f"{format_hours(remaining_hr)} left"
    per_day = remaining_hr / days_left
    day_word = "day" if days_left == 1 else "days"
    return f"About {format_hours(per_day)} a day for the next {days_left} {day_word}"


_DEFAULT_RUNNER_LEVEL = "intermediate"
"""Falls back to this tier for an empty or unrecognized `runner_level` (e.g. a
typo'd RUNNER_LEVEL env var) rather than raising -- a wrong-but-plausible set
of numbers beats crashing the coaching message over a config typo."""

# Session-suggestion figures transcribed from *Training Essentials for
# Ultrarunning* (2nd ed.), Tables 9.2-9.4 -- SteadyStateRun/TempoRun/
# RunningIntervals are the three workout types the book tiers by runner
# experience; RecoveryRun/EnduranceRun aren't (see _HILLS/_ENDURANCE below).
_STEADY_STATE_SUGGESTIONS: dict[str, str] = {
    "beginner": "about 1 x 40min hard (RPE 7-8), ~40min at that effort total",
    "intermediate": (
        "about 2 x 25min hard with 4min recovery (RPE 7-8), ~50min at that effort total"
    ),
    "advanced": "about 2 x 30min hard with 4min recovery (RPE 7-8), ~60min at that effort total",
    "pro": "about 2 x 45min hard with 4min recovery (RPE 7-8), ~90min at that effort total",
}

_TEMPO_SUGGESTIONS: dict[str, str] = {
    "beginner": "about 3 x 12min hard with 6min recovery (RPE 8-9), ~36min of tempo work total",
    "intermediate": "about 4 x 12min hard with 6min recovery (RPE 8-9), ~48min of tempo work total",
    "advanced": "about 4 x 15min hard with 7min recovery (RPE 8-9), ~60min of tempo work total",
    "pro": "about 5 x 15min hard with 7min recovery (RPE 8-9), ~75min of tempo work total",
}

_INTERVALS_SUGGESTIONS: dict[str, str] = {
    "beginner": "about 4 x 3min hard with 3min recovery (RPE 9-10), ~12min of hard running total",
    "intermediate": (
        "about 5 x 3min hard with 3min recovery (RPE 9-10), ~15min of hard running total"
    ),
    "advanced": "about 6 x 3min hard with 3min recovery (RPE 9-10), ~18min of hard running total",
    "pro": "about 5 x 4min hard with 4min recovery (RPE 9-10), ~20min of hard running total",
}

_HILLS_SUGGESTION = (
    "Work in a hill session this week -- hard, short climbs (RPE 9-10) build the "
    "same strength and power as flat intervals, with less impact."
)
"""No dedicated hill-session table in the book -- climb effort is self-limiting
by RPE, not a fixed rep scheme, so it isn't tiered by runner_level like the
three workout types above."""

_ENDURANCE_SUGGESTION = (
    "Steady aerobic miles are the focus this week (RPE 5-6) -- nothing structured needed."
)
"""EnduranceRun is the book's RPE 5-6 "forever pace" baseline, not a
structured session with reps, so likewise untiered."""


def _tiered_suggestion(table: dict[str, str], runner_level: str) -> str:
    tier = runner_level.strip().lower()
    return table.get(tier, table[_DEFAULT_RUNNER_LEVEL])


_FOCUS_BADGE_LABELS: dict[WeekFocus, str] = {
    WeekFocus.RACE: "Race week",
    WeekFocus.TAPER: "Taper",
    WeekFocus.RECOVERY: "Recovery",
    WeekFocus.HILLS: "Hill week",
    WeekFocus.INTERVALS: "Interval week",
    WeekFocus.STEADY_STATE: "Steady state",
    WeekFocus.TEMPO: "Tempo week",
    WeekFocus.ENDURANCE: "Endurance week",
}


def focus_badge_label(focus: WeekFocus) -> str | None:
    """Return the status-pill text for a week's training focus.

    Args:
        focus: The week's classified training focus.

    Returns:
        A short badge label, or None for `WeekFocus.NORMAL` -- callers should
        fall back to the pace-based `status_label` in that case.
    """
    return _FOCUS_BADGE_LABELS.get(focus)


def build_coaching_message(
    current_week: CurrentWeek,
    days_left: int,
    focus: WeekFocus = WeekFocus.NORMAL,
    runner_level: str = _DEFAULT_RUNNER_LEVEL,
) -> CoachingMessage:
    """Build the training screen's headline + coaching sentence.

    Args:
        current_week: This week's target/actual/days-elapsed.
        days_left: Days remaining in the week (see `current_week.days_remaining_in_week`).
        focus: The week's classified training focus (see `training.phase`).
            RACE/TAPER/RECOVERY return a dedicated reduced-load message before
            touching pace status at all -- none of them ever mention "a day"
            hours-pacing arithmetic, since the whole point of those weeks is
            reduced, not evenly spread, load. HILLS/INTERVALS/STEADY_STATE/
            TEMPO/ENDURANCE suggest a concrete session for that focus.
            NORMAL (the default) is today's exact pace-based message,
            unchanged.
        runner_level: Which of the book's four experience tiers
            (`"beginner"`/`"intermediate"`/`"advanced"`/`"pro"`) to pull
            session-suggestion figures from; unrecognized values fall back to
            `"intermediate"`. Only affects HILLS/INTERVALS/STEADY_STATE/
            TEMPO/ENDURANCE messages.

    Returns:
        A short, non-judgmental headline and body sentence for the week.
    """
    if focus is WeekFocus.RACE:
        return CoachingMessage(
            "Race week.",
            "Taper's done its job -- keep anything left short and easy, and trust "
            "the training you've already banked.",
        )
    if focus is WeekFocus.TAPER:
        return CoachingMessage(
            "Taper week.",
            "Lower load is the plan here, not a shortfall -- easing in beats "
            "catching up this week.",
        )
    if focus is WeekFocus.RECOVERY:
        return CoachingMessage(
            "Recovery week.",
            "Lower volume is the point this week -- let the legs actually absorb the training.",
        )
    if focus is WeekFocus.HILLS:
        return CoachingMessage("Hill week.", _HILLS_SUGGESTION)
    if focus is WeekFocus.INTERVALS:
        return CoachingMessage(
            "Interval week.",
            f"Try a track/interval session: "
            f"{_tiered_suggestion(_INTERVALS_SUGGESTIONS, runner_level)}.",
        )
    if focus is WeekFocus.STEADY_STATE:
        return CoachingMessage(
            "Steady-state week.",
            f"Work in a steady-state effort: "
            f"{_tiered_suggestion(_STEADY_STATE_SUGGESTIONS, runner_level)}.",
        )
    if focus is WeekFocus.TEMPO:
        return CoachingMessage(
            "Tempo week.",
            f"Try working in a tempo session: "
            f"{_tiered_suggestion(_TEMPO_SUGGESTIONS, runner_level)}.",
        )
    if focus is WeekFocus.ENDURANCE:
        return CoachingMessage("Endurance week.", _ENDURANCE_SUGGESTION)

    status = classify_pace_status(current_week)
    target_label = format_hours(current_week.target_hr)

    if status is PaceStatus.GOAL_MET:
        return CoachingMessage(
            "Goal met.",
            "This week's target is done -- any more hours from here are a bonus.",
        )

    if status is PaceStatus.AHEAD:
        return CoachingMessage(
            "Ahead of pace.",
            f"You're already past an even pace, with {format_hours(current_week.remaining_hr)} "
            f"left to reach your {target_label} goal.",
        )

    if status is PaceStatus.BEHIND:
        return CoachingMessage(
            "Behind pace, still catchable.",
            f"{_per_day_label(current_week.remaining_hr, days_left)} closes the gap to your "
            f"{target_label} goal.",
        )

    # ON_TRACK
    return CoachingMessage(
        "Nice pace this week.",
        f"{_per_day_label(current_week.remaining_hr, days_left)} closes the gap to your "
        f"{target_label} goal.",
    )
