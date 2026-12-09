"""Fetches learning records from Firestore (external boundary)."""

from __future__ import annotations

import logging

from polar_digital_display.learning.firestore_store import fetch_collection
from polar_digital_display.learning.learning_models import LearningRecord

logger = logging.getLogger(__name__)


def fetch_learning_records(uid: str, service_account_path: str) -> list[LearningRecord]:
    """Fetch every learning record from the `learning` Firestore collection.

    Unlike goals, every record is shown -- there's no status/visibility filter
    on the app's side to narrow the recap by.

    Args:
        uid: The Firebase Auth uid whose learning records to read.
        service_account_path: Path to the Firebase Admin SDK service-account JSON key.

    Returns:
        Every learning record found, in no particular order (callers sort/select).
    """
    logger.info("Fetching learning records for uid=%s", uid)
    raw_records = fetch_collection(uid, "learning", service_account_path)
    return [
        LearningRecord(
            id=record["id"],
            title=record.get("title", ""),
            category=record.get("category", ""),
            date_set=record.get("date", ""),
            now_what=record.get("nowWhat", ""),
        )
        for record in raw_records
    ]
