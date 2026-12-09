"""Fetches in-progress goals from Firestore (external boundary)."""

from __future__ import annotations

import logging

from polar_digital_display.learning.firestore_store import fetch_collection
from polar_digital_display.learning.goal_models import Goal, ProgressUpdate

logger = logging.getLogger(__name__)

_IN_PROGRESS = "IN_PROGRESS"


def _parse_progress_history(raw_entries: object) -> tuple[ProgressUpdate, ...]:
    """Parse a goal's raw `progressHistory` field into `ProgressUpdate`s.

    Firestore data isn't schema-enforced, so a malformed field (missing,
    wrong type, or non-dict entries) degrades to an empty history rather
    than raising.
    """
    if not isinstance(raw_entries, list):
        return ()
    return tuple(
        ProgressUpdate(date=entry.get("date", ""), note=entry.get("note", ""))
        for entry in raw_entries
        if isinstance(entry, dict)
    )


def fetch_in_progress_goals(uid: str, service_account_path: str) -> list[Goal]:
    """Fetch in-progress goals from the `goals` Firestore collection.

    Args:
        uid: The Firebase Auth uid whose goals to read.
        service_account_path: Path to the Firebase Admin SDK service-account JSON key.

    Returns:
        Goals whose `status` field is "IN_PROGRESS" (the Kotlin `GoalStatus` enum's
        default Firestore serialization is its member name -- verify this against a
        real document during the first dry-run against live data).
    """
    logger.info("Fetching in-progress goals for uid=%s", uid)
    raw_goals = fetch_collection(uid, "goals", service_account_path)
    return [
        Goal(
            id=goal["id"],
            title=goal.get("title", ""),
            obstacle=goal.get("obstacle", ""),
            date_set=goal.get("date", ""),
            timeframe=goal.get("dateRange", ""),
            estimated_completion_date=goal.get("estimatedCompletionDate", ""),
            why=goal.get("why", ""),
            progress_history=_parse_progress_history(goal.get("progressHistory")),
        )
        for goal in raw_goals
        if goal.get("status", _IN_PROGRESS) == _IN_PROGRESS
    ]
