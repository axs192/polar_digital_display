"""Small built-in sample data for `--fixtures` dev mode -- no AWS/Firebase creds needed."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from polar_digital_display.training.models import Period, SeasonPlan, Theme

# The season's start date is computed relative to "today" (rather than a fixed
# date) so `--fixtures` always lands on the ACTIVE training-plan state,
# whenever it's actually run -- a fixed past date would eventually fall off
# the end of `weekly_hours` and demo the EXHAUSTED state instead.
_TODAY = date.today()
_MOST_RECENT_MONDAY = _TODAY - timedelta(days=_TODAY.weekday())
_SAMPLE_SEASON_START = _MOST_RECENT_MONDAY - timedelta(weeks=2)

# `--fixtures` always lands on week index 2 (see _SAMPLE_SEASON_START above),
# which is set up here to have both a resolved period and two simultaneous
# active themes -- so the period-title and theme "+N more" capping paths are
# both exercised in dev mode without any manual reconfiguration.
SAMPLE_PLAN = SeasonPlan(
    start_date=_SAMPLE_SEASON_START,
    weekly_hours=[6.5, 7.0, 5.0, 8.0, 4.0, 8.5, 7.5, 6.0],
    name="Sample Season",
    periods=[
        Period("Base Building", start_week=1, end_week=4),
        Period("Race Prep", start_week=5, end_week=8),
    ],
    themes=[
        Theme("Easy Aerobic Miles", [True, True, True, False, False, False, False, False]),
        Theme("Hill Repeats", [False, False, True, True, False, False, False, False]),
    ],
)

SAMPLE_ACTIVITY_SCORES: dict[int, float] = {0: 12.0, 1: 35.4, 3: 0.0, 4: 8.0, 5: 65.0, 6: 0.0}
"""Activity score by days before today. Day 2 is left out to demo a day with no data."""

SAMPLE_LEARNING_RECORDS: list[dict[str, Any]] = [
    {
        "id": "l1",
        "title": "Negative splits felt easier than even pacing",
        "category": "Race strategy",
        "date": "2026-08-30",
        "nowWhat": "Start 5-10s/km slower than goal pace and build into it.",
    },
    {
        "id": "l2",
        "title": "Skipped the long run when tired -- recovery run instead",
        "category": "Recovery",
        "date": "2026-08-23",
        "nowWhat": "Listen to fatigue signals before a long run, not just the plan.",
    },
    {
        "id": "l3",
        "title": "New shoes caused calf tightness in week one",
        "category": "Gear",
        "date": "2026-08-16",
        "nowWhat": "Break in new shoes on short easy runs before a long run.",
    },
]

SAMPLE_GOALS: list[dict[str, Any]] = [
    {
        "id": "g1",
        "title": "Run a marathon",
        "status": "IN_PROGRESS",
        "obstacle": "",
        "date": "2026-06-01",
        "dateRange": "6 months - 1 year",
        "why": "On my list for years -- this is the year I stop putting it off.",
        # Updated within the last week -- demos the non-stale state.
        "progressHistory": [
            {"date": (_TODAY - timedelta(weeks=6)).isoformat(), "note": "Signed up for the race."},
            {"date": (_TODAY - timedelta(days=3)).isoformat(), "note": "Long run up to 16k."},
        ],
    },
    {
        "id": "g2",
        "title": "Read 12 books this year",
        "status": "IN_PROGRESS",
        "obstacle": "",
        "date": "2026-01-15",
        "dateRange": "1 year",
        # Untouched for over three weeks -- demos the stale state.
        "progressHistory": [
            {"date": (_TODAY - timedelta(weeks=3)).isoformat(), "note": "Finished book 4."},
        ],
    },
]
