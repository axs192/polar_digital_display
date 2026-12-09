"""Pure, button-advanced cursor over the learning records list.

Unlike `goal_cursor.py`'s fixed id order, the recap cycles through the
records in a *shuffled* order: with 37+ records and a fixed newest-first
order, pressing "Next" in practice only ever reached the first handful
before the server restarted (a deploy, a credential refresh, ...) and reset
the cursor back to the top -- the older records were never realistically
seen. A shuffled per-cycle order fixes that while still guaranteeing every
record is shown exactly once before any repeat: the order is only
reshuffled once the cursor completes a full pass, not on every press.
"""

from __future__ import annotations

import random
from datetime import date

from polar_digital_display.learning.learning_models import LearningRecord


def clamp_index(current_index: int, count: int) -> int:
    """Keep an index valid after the order's length changes.

    Args:
        current_index: The cursor's current position.
        count: The (possibly new) number of entries in the order.

    Returns:
        ``current_index`` if still in range, otherwise 0 (or 0 if ``count <= 0``).
    """
    if count <= 0:
        return 0
    if 0 <= current_index < count:
        return current_index
    return 0


def new_order(records: list[LearningRecord], rng: random.Random | None = None) -> list[str]:
    """Build a freshly shuffled traversal order over every record's id.

    Args:
        records: The learning records to order.
        rng: Random source to shuffle with. Defaults to a new `random.Random()`
            (i.e. real randomness); tests pass a seeded instance for determinism.

    Returns:
        Every record's id, in a random order, each appearing exactly once.
    """
    ids = [r.id for r in records]
    (rng or random.Random()).shuffle(ids)  # nosec B311 -- display order, not security-sensitive
    return ids


def reconcile_order(
    order: list[str],
    index: int,
    records: list[LearningRecord],
    rng: random.Random | None = None,
) -> tuple[list[str], int]:
    """Keep `order` a valid shuffled permutation of `records`' current ids.

    Regenerates a fresh shuffle (and resets to index 0) when there's no
    order yet, or when the Firestore-backed record set has changed since the
    order was built (an id was added or removed) -- otherwise leaves the
    in-progress cycle untouched so an unrelated background refresh doesn't
    reshuffle mid-cycle.

    Args:
        order: The cursor's current shuffled id order (possibly stale/empty).
        index: The cursor's current position within `order`.
        records: The current learning records.
        rng: Random source for any reshuffle. See `new_order`.

    Returns:
        A `(order, index)` pair valid for the current `records`.
    """
    if not records:
        return [], 0
    if not order or set(order) != {r.id for r in records}:
        return new_order(records, rng), 0
    return order, clamp_index(index, len(order))


def next_order(
    order: list[str],
    index: int,
    records: list[LearningRecord],
    rng: random.Random | None = None,
) -> tuple[list[str], int]:
    """Advance the cursor by one record, reshuffling into a new cycle once
    every record has been shown.

    Args:
        order: The cursor's current shuffled id order (possibly stale/empty).
        index: The cursor's current position within `order`.
        records: The current learning records.
        rng: Random source for any reshuffle. See `new_order`.

    Returns:
        The `(order, index)` pair to advance to.
    """
    order, index = reconcile_order(order, index, records, rng)
    if not order:
        return order, index
    next_index = index + 1
    if next_index >= len(order):
        return new_order(records, rng), 0
    return order, next_index


def advance_for_new_day(
    order: list[str],
    index: int,
    records: list[LearningRecord],
    last_advanced: date | None,
    today: date,
    rng: random.Random | None = None,
) -> tuple[list[str], int, date]:
    """Advance the cursor once per calendar day, otherwise leave it be.

    A static ambient display shows the same record on every glance until
    "Next" is pressed by hand -- on a desk kiosk that can mean the same
    reflection all day, every day, which is exactly the condition under
    which people stop registering a reminder (habituation). Treating "a new
    day has started" as an automatic single "Next" press gives a fresh
    record on the day's first glance without reintroducing full automatic
    rotation -- a single sitting still stays stable.

    Args:
        order: The cursor's current shuffled id order (possibly stale/empty).
        index: The cursor's current position within `order`.
        records: The current learning records.
        last_advanced: The date this was last called and actually advanced
            (or initialized), or None if it has never run before.
        today: The date to advance for.
        rng: Random source for any reshuffle. See `new_order`.

    Returns:
        A `(order, index, last_advanced)` triple -- `last_advanced` is
        always `today` on return, so callers can store it as-is.
    """
    if last_advanced is not None and last_advanced != today:
        order, index = next_order(order, index, records, rng)
    else:
        order, index = reconcile_order(order, index, records, rng)
    return order, index, today


def learning_position_label(index: int, count: int) -> str:
    """Format a 1-indexed "Record X of Y" position label.

    Args:
        index: The cursor's current (0-indexed) position.
        count: The number of learning records available.

    Returns:
        e.g. "Record 1 of 3", or "" if `count <= 0`.
    """
    if count <= 0:
        return ""
    return f"Record {clamp_index(index, count) + 1} of {count}"


def select_learning_record(
    records: list[LearningRecord], order: list[str], index: int
) -> LearningRecord | None:
    """Pick a learning record by position in the shuffled `order`.

    Args:
        records: The learning records to pick from.
        order: The cursor's shuffled id order -- expected to be a valid
            permutation of `records`' ids (see `reconcile_order`).
        index: The cursor position to select. Clamped internally, so an
            out-of-range value falls back to index 0 rather than raising.

    Returns:
        The selected learning record, or None if there are no records.
    """
    if not records or not order:
        return None
    by_id = {r.id: r for r in records}
    idx = clamp_index(index, len(order))
    return by_id.get(order[idx])
