"""Unit tests for polar_digital_display.navigation (pure, no mocking)."""

import unittest

from polar_digital_display.navigation import has_goal_content, has_learning_content
from polar_digital_display.presentation import GoalViewModel, LearningViewModel


class HasGoalContentTests(unittest.TestCase):
    def test_none_is_falsy(self) -> None:
        self.assertFalse(has_goal_content(None))

    def test_a_view_model_is_truthy(self) -> None:
        view_model = GoalViewModel(title="Run")
        self.assertTrue(has_goal_content(view_model))


class HasLearningContentTests(unittest.TestCase):
    def test_none_is_falsy(self) -> None:
        self.assertFalse(has_learning_content(None))

    def test_a_view_model_is_truthy(self) -> None:
        view_model = LearningViewModel(title="Lesson", category_label="", date_label="")
        self.assertTrue(has_learning_content(view_model))


if __name__ == "__main__":
    unittest.main()
