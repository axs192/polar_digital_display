"""Unit tests for polar_digital_display.learning.goal_cursor (pure, no mocking)."""

import unittest

from polar_digital_display.learning.goal_cursor import (
    clamp_index,
    goal_position_label,
    next_index,
    select_goal,
)
from polar_digital_display.learning.goal_models import Goal


def _goal(goal_id: str) -> Goal:
    return Goal(id=goal_id, title=f"Goal {goal_id}", obstacle="")


class NextIndexTests(unittest.TestCase):
    def test_advances_by_one(self) -> None:
        self.assertEqual(next_index(0, 3), 1)

    def test_wraps_around_at_the_end(self) -> None:
        self.assertEqual(next_index(2, 3), 0)

    def test_zero_count_returns_zero(self) -> None:
        self.assertEqual(next_index(5, 0), 0)

    def test_single_goal_stays_at_zero(self) -> None:
        self.assertEqual(next_index(0, 1), 0)


class ClampIndexTests(unittest.TestCase):
    def test_in_range_index_is_unchanged(self) -> None:
        self.assertEqual(clamp_index(2, 5), 2)

    def test_out_of_range_index_resets_to_zero(self) -> None:
        self.assertEqual(clamp_index(4, 2), 0)

    def test_zero_count_returns_zero(self) -> None:
        self.assertEqual(clamp_index(0, 0), 0)

    def test_negative_index_resets_to_zero(self) -> None:
        self.assertEqual(clamp_index(-1, 3), 0)


class SelectGoalTests(unittest.TestCase):
    def test_selects_by_stable_id_sorted_order(self) -> None:
        goals = [_goal("c"), _goal("a"), _goal("b")]
        first = select_goal(goals, 0)
        second = select_goal(goals, 1)
        third = select_goal(goals, 2)
        assert first is not None and second is not None and third is not None
        self.assertEqual(first.id, "a")
        self.assertEqual(second.id, "b")
        self.assertEqual(third.id, "c")

    def test_empty_list_returns_none(self) -> None:
        self.assertIsNone(select_goal([], 0))

    def test_out_of_range_index_clamps_rather_than_raising(self) -> None:
        goals = [_goal("a"), _goal("b")]
        picked = select_goal(goals, 99)
        assert picked is not None
        self.assertEqual(picked.id, "a")


class GoalPositionLabelTests(unittest.TestCase):
    def test_formats_one_indexed_position(self) -> None:
        self.assertEqual(goal_position_label(0, 3), "Goal 1 of 3")
        self.assertEqual(goal_position_label(2, 3), "Goal 3 of 3")

    def test_zero_count_is_empty(self) -> None:
        self.assertEqual(goal_position_label(0, 0), "")

    def test_out_of_range_index_clamps(self) -> None:
        self.assertEqual(goal_position_label(99, 2), "Goal 1 of 2")


if __name__ == "__main__":
    unittest.main()
