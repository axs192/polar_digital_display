"""Data model for the learning-recap screen."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LearningRecord:
    """One learning record from the Android app's `learning` Firestore collection.

    The full record has three long sections -- What, So What, Now What -- but
    per the feature's definition of done, only a short recap is shown on the
    Pi's small screen: title, category, date, and (optionally) Now What.
    Field-name mapping confirmed against real data on 2026-09-11.

    Args:
        id: The Firestore document id.
        title: The learning record's title.
        category: The record's category/topic label. Empty string if not set.
        date_set: The record's `date` field, an ISO date string -- when the
            record was created. Empty string if not set.
        now_what: The record's "Now What" section -- the short takeaway/action,
            not the full What/So What/Now What write-up. Empty string if not set.
    """

    id: str
    title: str
    category: str
    date_set: str = ""
    now_what: str = ""
