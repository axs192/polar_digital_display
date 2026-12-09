"""Pure, button-advanced cursor over the in-progress goals list.

Replaces polar_plan_sign's date-seeded `pick_goal_of_the_day` -- this project
loads a new goal on an explicit "New Goal" button press rather than
automatically once a day, so the pick needs to be an advanceable cursor
instead of a deterministic function of `today`.
"""

from __future__ import annotations

from polar_digital_display.learning.goal_models import Goal


def next_index(current_index: int, count: int) -> int:
    """Advance the cursor by one, wrapping around.

    Args:
        current_index: The cursor's current position.
        count: Number of goals available.

    Returns:
        The next index in ``[0, count)``, or 0 if ``count <= 0``.
    """
    if count <= 0:
        return 0
    return (current_index + 1) % count


def clamp_index(current_index: int, count: int) -> int:
    """Keep an index valid after the goal list's length changes.

    Args:
        current_index: The cursor's current position.
        count: The (possibly new) number of goals available.

    Returns:
        ``current_index`` if still in range, otherwise 0 (or 0 if ``count <= 0``).
    """
    if count <= 0:
        return 0
    if 0 <= current_index < count:
        return current_index
    return 0


def goal_position_label(index: int, count: int) -> str:
    """Format a 1-indexed "Goal X of Y" position label.

    Args:
        index: The cursor's current (0-indexed) position.
        count: The number of goals available.

    Returns:
        e.g. "Goal 1 of 3", or "" if `count <= 0`.
    """
    if count <= 0:
        return ""
    return f"Goal {clamp_index(index, count) + 1} of {count}"


def select_goal(goals: list[Goal], index: int) -> Goal | None:
    """Pick a goal by index from a stable, id-sorted ordering.

    Args:
        goals: In-progress goals only -- filtering by status is `goals_store.py`'s
            job, not this function's.
        index: The cursor position to select. Clamped internally, so an
            out-of-range value falls back to index 0 rather than raising.

    Returns:
        The selected goal, or None if there are no goals.
    """
    if not goals:
        return None
    stable = sorted(goals, key=lambda g: g.id)
    return stable[clamp_index(index, len(stable))]
