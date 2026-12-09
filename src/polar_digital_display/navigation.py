"""Pure helpers for screen-level navigation/empty-state decisions.

The old project's scheduler.py skipped rendering a screen entirely when it had
no content. This project's screens are always swipeable (see the touchscreen's
UX decision in the project plan), so the equivalent decision here is only
whether a screen should render its empty state, not whether to hide it.
"""

from __future__ import annotations

from polar_digital_display.presentation import GoalViewModel, LearningViewModel


def has_goal_content(goal_view_model: GoalViewModel | None) -> bool:
    """Whether the goal screen has a real goal to show.

    Args:
        goal_view_model: The current goal view model, or None if there are no
            in-progress goals.

    Returns:
        True if there's a goal to render; False if the goal screen should show
        its empty state ("No goals in progress") instead.
    """
    return goal_view_model is not None


def has_learning_content(learning_view_model: LearningViewModel | None) -> bool:
    """Whether the learning-recap screen has a real record to show.

    Args:
        learning_view_model: The current learning view model, or None if there
            are no learning records.

    Returns:
        True if there's a record to render; False if the learning screen should
        show its empty state ("No learning records yet") instead.
    """
    return learning_view_model is not None
