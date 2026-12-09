"""Data model for the goal-of-the-day accountability screen."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProgressUpdate:
    """One dated entry from a goal's `progressHistory` Firestore field.

    Field-name mapping (`date`/`note`) confirmed against real data on 2026-09-13.

    Args:
        date: The update's ISO date string. Empty string if not set.
        note: The free-text note attached to the update. Empty string if not set.
    """

    date: str
    note: str = ""


@dataclass(frozen=True)
class Goal:
    """One in-progress goal from the Android app's `goals` Firestore collection.

    Mirrors the fields this display actually uses from the app's `Goal.kt` model --
    not every field on that model (e.g. `keyResult`, `characterTraitIds`, and,
    as of the goal screen's behavioural-review pass, `ifThenPlan`) is needed here.

    Args:
        id: The Firestore document id.
        title: The goal's title.
        obstacle: What's in the way of the goal -- empty string if not set.
        date_set: The goal's `date` field, an ISO date string -- in practice this
            is when the goal was created, not a deadline (there is no due-date
            field in the app's model). Empty string if not set.
        timeframe: The goal's `dateRange` field, a free-text horizon bucket like
            "1 month - 1 year" rather than a specific date. Empty string if not set.
        estimated_completion_date: The goal's `estimatedCompletionDate` field, an
            optional ISO date string the user set explicitly -- confirmed against
            real data on 2026-09-14, only present on some goal documents. Empty
            string if not set, in which case display code falls back to
            projecting `date_set` + `timeframe` forward.
        why: The goal's `why` field -- the user's own stated reason the goal
            exists. Empty string if not set (in practice, an unset `why` is
            itself a signal worth surfacing -- see issue's follow-up review).
        progress_history: The goal's `progressHistory` field -- dated notes added
            each time the user records an update, oldest first in practice
            (Firestore array order isn't guaranteed, so callers needing "the
            latest" should sort rather than trust it). Empty tuple if not set.
            Shown instead of the app's self-reported progress percentage, which
            is too easy to game/misjudge to be a trustworthy accountability
            signal on its own -- see issue #25.
    """

    id: str
    title: str
    obstacle: str
    date_set: str = ""
    timeframe: str = ""
    estimated_completion_date: str = ""
    why: str = ""
    progress_history: tuple[ProgressUpdate, ...] = ()
