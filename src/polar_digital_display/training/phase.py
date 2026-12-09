"""Classifies a week's training focus from the season plan's periods/themes.

Pure and symmetrical with `training/current_week.py`. `classify_week_focus`
checks theme names against a small keyword vocabulary, in priority order --
taper/recovery weeks always override any session-type signal, since the
whole point of those weeks is reduced load, and among session types the
most specific/actionable one wins when several themes are active the same
week (a real Polar Season Planner quirk, not a data error).
"""

from __future__ import annotations

from enum import StrEnum

from polar_digital_display.training.models import Period, Theme


class WeekFocus(StrEnum):
    """What kind of week this is, for coaching-message purposes.

    RACE/TAPER/RECOVERY describe reduced-load weeks where linear hours-pacing
    advice doesn't apply. HILLS/INTERVALS/STEADY_STATE/TEMPO/ENDURANCE name a
    specific workout type worth suggesting, drawn from *Training Essentials
    for Ultrarunning*'s five-workout taxonomy. NORMAL means no theme matched
    -- today's plain pace-based coaching message applies.
    """

    RACE = "race"
    TAPER = "taper"
    RECOVERY = "recovery"
    HILLS = "hills"
    INTERVALS = "intervals"
    STEADY_STATE = "steady_state"
    TEMPO = "tempo"
    ENDURANCE = "endurance"
    NORMAL = "normal"


def _theme_active_matches(themes: list[Theme], week_index: int, keyword: str) -> bool:
    keyword = keyword.lower()
    return any(
        keyword in theme.name.lower()
        and week_index < len(theme.weekly)
        and theme.weekly[week_index]
        for theme in themes
    )


def _period_ends_in_race(periods: list[Period], week_index: int) -> bool:
    return any(
        period.end_week == week_index and period.name.strip().lower().endswith("race")
        for period in periods
    )


def classify_week_focus(periods: list[Period], themes: list[Theme], week_index: int) -> WeekFocus:
    """Classify a week's training focus from its active periods/themes.

    Args:
        periods: The season plan's periods (0-indexed start_week/end_week,
            inclusive -- aligned with `week_index`, same as `Theme.weekly`).
        themes: The season plan's themes (0-indexed `weekly` flags).
        week_index: The 0-indexed week to classify.

    Returns:
        RACE requires both a `"taper"`-named theme active this week AND a
        period whose name (lowered) ends with `"race"` ending this exact
        week -- deliberately conservative, so a false positive needs two
        independent signals to agree, not one fuzzy guess. TAPER covers any
        other taper-tagged week. RECOVERY, then HILLS, INTERVALS,
        STEADY_STATE, TEMPO, ENDURANCE follow, each triggered by a
        case-insensitive substring match on an active theme's name, checked
        in that priority order (most specific/overriding first). NORMAL if
        nothing matches.
    """
    if _theme_active_matches(themes, week_index, "taper"):
        if _period_ends_in_race(periods, week_index):
            return WeekFocus.RACE
        return WeekFocus.TAPER
    if _theme_active_matches(themes, week_index, "recovery"):
        return WeekFocus.RECOVERY
    if _theme_active_matches(themes, week_index, "hill"):
        return WeekFocus.HILLS
    if _theme_active_matches(themes, week_index, "interval"):
        return WeekFocus.INTERVALS
    if _theme_active_matches(themes, week_index, "steady"):
        return WeekFocus.STEADY_STATE
    if _theme_active_matches(themes, week_index, "tempo"):
        return WeekFocus.TEMPO
    if _theme_active_matches(themes, week_index, "endurance"):
        return WeekFocus.ENDURANCE
    return WeekFocus.NORMAL
