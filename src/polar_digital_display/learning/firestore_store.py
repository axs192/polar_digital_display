"""Fetches raw per-user documents from Firestore (external boundary).

Uses the Firebase Admin SDK with a service-account key -- the Admin SDK bypasses
Firestore security rules entirely (by design, not a workaround), so the Pi reads
independently of any signed-in user session, same pattern as the app's own
one-off migration scripts.
"""

from __future__ import annotations

import logging
from typing import Any

import firebase_admin
from firebase_admin import credentials, firestore

logger = logging.getLogger(__name__)

_app: firebase_admin.App | None = None

_STREAM_TIMEOUT_SECONDS = 15.0
"""Bounds a collection read so a network stall fails fast rather than
blocking indefinitely -- see issue #26, where an equivalent unbounded boto3
call left the whole process (Flask included, since refreshes run
synchronously before it starts serving) stuck for ~36 hours."""


def _get_app(service_account_path: str) -> firebase_admin.App:
    global _app
    if _app is None:
        cred = credentials.Certificate(service_account_path)
        _app = firebase_admin.initialize_app(cred)
    return _app


def fetch_collection(uid: str, collection: str, service_account_path: str) -> list[dict[str, Any]]:
    """Fetch every document in one of a user's per-user Firestore collections.

    Args:
        uid: The Firebase Auth uid whose data to read.
        collection: The collection name, under `users/{uid}/{collection}`.
        service_account_path: Path to the Firebase Admin SDK service-account JSON key.

    Returns:
        Each document as a dict, with its Firestore document id attached as `id`
        (matching the Android app's own `attachId` convention).
    """
    app = _get_app(service_account_path)
    db = firestore.client(app)
    docs = (
        db.collection("users")
        .document(uid)
        .collection(collection)
        .stream(timeout=_STREAM_TIMEOUT_SECONDS)
    )
    results: list[dict[str, Any]] = []
    for doc in docs:
        data = doc.to_dict() or {}
        data["id"] = doc.id
        results.append(data)
    return results
