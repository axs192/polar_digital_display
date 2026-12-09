"""Small, dependency-free text formatting helpers.

Split out from presentation.py so `coaching.py` can reuse `format_hours`
without presentation.py and coaching.py importing each other.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Sequence
from datetime import date, timedelta


def format_hours(hours: float) -> str:
    """Format decimal hours as e.g. "2h 24m", "3h", or "45m" -- friendlier than "2.4h"."""
    total_minutes = round(hours * 60)
    h, m = divmod(total_minutes, 60)
    if h and m:
        return f"{h}h {m}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def format_date_set(date_set: str) -> str:
    """Format an ISO date string as e.g. "Aug 20" (no year -- rarely needed here).

    Returns "" if `date_set` is empty or not a valid ISO date, so callers can
    treat it the same as "field not set" rather than showing garbage.
    """
    if not date_set:
        return ""
    try:
        parsed = date.fromisoformat(date_set)
    except ValueError:
        return ""
    return parsed.strftime("%b %d")


def days_since(date_str: str, today: date) -> int | None:
    """Days elapsed between an ISO date string and `today`.

    Returns None if `date_str` is empty or not a valid ISO date, so callers
    can treat it the same as "no date recorded" rather than a bogus count.
    """
    if not date_str:
        return None
    try:
        parsed = date.fromisoformat(date_str)
    except ValueError:
        return None
    return (today - parsed).days


def format_recency(days: int) -> str:
    """Format an elapsed day count as e.g. "Today", "Yesterday", "5 days ago".

    Coarsens to weeks past 13 days and months past 59 -- a goal update's exact
    day count stops being the useful signal once it's stale; what matters is
    roughly how neglected it looks. A negative count (a future-dated update)
    is treated as "Today" rather than raising, since it's a data-quality
    oddity rather than something worth surfacing to the user.
    """
    if days <= 0:
        return "Today"
    if days == 1:
        return "Yesterday"
    if days < 7:
        return f"{days} days ago"
    if days < 30:
        weeks = days // 7
        return f"{weeks} week{'s' if weeks != 1 else ''} ago"
    months = days // 30
    return f"{months} month{'s' if months != 1 else ''} ago"


_TIMEFRAME_ABBREVIATIONS = [
    (re.compile(r"\bweeks?\b", re.IGNORECASE), "wk"),
    (re.compile(r"\bmonths?\b", re.IGNORECASE), "mo"),
    (re.compile(r"\byears?\b", re.IGNORECASE), "yr"),
    (re.compile(r"\bdays?\b", re.IGNORECASE), "d"),
    (re.compile(r"\s*-\s*"), "-"),
    (re.compile(r"\s+"), ""),
]


def abbreviate_timeframe(timeframe: str) -> str:
    """Compress a free-text horizon bucket like "1 month - 1 year" to "1mo-1yr".

    The app's timeframe buckets aren't a fixed enum this codebase can rely on,
    so this abbreviates known unit words and otherwise leaves text as-is --
    an unrecognized bucket just doesn't get shorter, it doesn't break.
    """
    result = timeframe
    for pattern, replacement in _TIMEFRAME_ABBREVIATIONS:
        result = pattern.sub(replacement, result)
    return result


_TIMEFRAME_BOUND = re.compile(r"(\d+)\s*(day|week|month|year)s?", re.IGNORECASE)


def _add_months(start: date, months: int) -> date:
    """Add a whole number of calendar months to `start`, clamping the day.

    e.g. Jan 31 + 1 month -> Feb 28/29, not an invalid Feb 31.
    """
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def estimate_completion(date_set: str, timeframe: str) -> date | None:
    """Project a goal's rough completion month from its start date and horizon bucket.

    The app's goal-setting UI only ever collects a free-text horizon bucket
    like "6 months - 1 year" (a short/medium/long-term dropdown), not a fixed
    deadline -- there's no due-date field in its data model. This takes the
    bucket's upper bound (every observed bucket lists its larger unit last,
    e.g. "1 month - 1 year") and projects it forward from `date_set`, purely
    as a display-side estimate -- never a date the user actually chose.

    Returns None if `date_set` or `timeframe` is missing/unparseable, so
    callers can fall back to showing the bucket text itself.
    """
    if not date_set or not timeframe:
        return None
    try:
        start = date.fromisoformat(date_set)
    except ValueError:
        return None
    matches = list(_TIMEFRAME_BOUND.finditer(timeframe))
    if not matches:
        return None
    value_str, unit = matches[-1].groups()
    value = int(value_str)
    unit = unit.lower()
    if unit == "day":
        return start + timedelta(days=value)
    if unit == "week":
        return start + timedelta(weeks=value)
    if unit == "month":
        return _add_months(start, value)
    return _add_months(start, value * 12)


def format_estimated_completion(
    date_set: str, timeframe: str, estimated_completion_date: str = ""
) -> str:
    """Format a goal's estimated completion as e.g. "Aug 2027".

    Prefers `estimated_completion_date` -- an explicit date the user set on the
    goal -- when present and parseable. Otherwise falls back to projecting
    `date_set` + `timeframe` forward, then to the abbreviated horizon-bucket
    text (e.g. "1mo-1yr") when there's no `date_set` to project from; "" when
    there's no timeframe and no explicit date at all.
    """
    if estimated_completion_date:
        try:
            return date.fromisoformat(estimated_completion_date).strftime("%b %Y")
        except ValueError:
            pass
    estimated = estimate_completion(date_set, timeframe)
    if estimated is not None:
        return estimated.strftime("%b %Y")
    return abbreviate_timeframe(timeframe) if timeframe else ""


def _truncate_with_ellipsis(text: str, max_chars: int) -> str:
    """Cut `text` to `max_chars` and append "…" if it didn't already fit.

    Shared by `format_why` and `format_title` -- both back a goal-screen box
    with a fixed CSS height, so the truncation here is what keeps the text
    itself sensible (a clean cut plus an ellipsis) rather than leaving it to
    the CSS `overflow: hidden` clamp, which would chop mid-glyph with no
    indication there's more.
    """
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


_WHY_MAX_CHARS = 130
"""Character cap for a goal's free-text `why`. It's unconstrained input (no
length cap on the source data -- see issue #43's review notes). Sized a bit
under `.goal-why`'s two-line capacity at its font size to leave room for the
"Why: " prefix the goal screen renders in front of it."""


def format_why(why: str, max_chars: int = _WHY_MAX_CHARS) -> str:
    """Truncate a goal's free-text `why` to a fixed length with a trailing "…".

    Returns `why` unchanged (including "") if it's within `max_chars` -- an
    unset why stays "" so callers/JS can treat that as "not set" and show
    placeholder nudge copy instead.
    """
    return _truncate_with_ellipsis(why, max_chars)


_TITLE_MAX_CHARS = 90
"""Character cap for a goal/learning-record title, sized to what `.goal-title`
(the shared header style both screens use) fits in two lines at its font
size -- same fixed-height-box rationale as `_WHY_MAX_CHARS`."""


def format_title(title: str, max_chars: int = _TITLE_MAX_CHARS) -> str:
    """Truncate a goal or learning-record title to a fixed length plus "…"."""
    return _truncate_with_ellipsis(title, max_chars)


def format_theme_names(theme_names: Sequence[str]) -> str:
    """Format a week's active theme names as one clutter-safe label.

    Multiple themes can be active in the same week (a Polar Season Planner
    quirk, not a data error), and this display's 800x480 panel has no room
    to enumerate them all. Shows the first name in full, then summarizes
    anything further as "+N more" -- the same cap-and-summarize idiom
    app.js's MAX_DOTS uses for goal/learning position dots.

    Returns "" if `theme_names` is empty, so callers can hide the row entirely.
    """
    if not theme_names:
        return ""
    label = theme_names[0]
    remaining = len(theme_names) - 1
    if remaining:
        label += f" +{remaining} more"
    return label
