"""Unit tests for polar_digital_display.presentation (pure, no mocking, no Kivy)."""

import unittest
from datetime import date, timedelta

from polar_digital_display.learning.goal_models import Goal, ProgressUpdate
from polar_digital_display.learning.learning_models import LearningRecord
from polar_digital_display.presentation import (
    build_activity_view_model,
    build_goal_view_model,
    build_learning_view_model,
    build_training_view_model,
    fill_fraction,
    pace_fraction,
)
from polar_digital_display.training.current_week import PlanStatus
from polar_digital_display.training.models import CurrentWeek
from polar_digital_display.training.phase import WeekFocus


class FillAndPaceFractionTests(unittest.TestCase):
    def test_fill_fraction_caps_at_one(self) -> None:
        week = CurrentWeek(date(2026, 1, 19), target_hr=8.0, actual_hr=10.0, days_elapsed=6)
        self.assertEqual(fill_fraction(week), 1.0)

    def test_zero_target_fill_fraction_is_one(self) -> None:
        week = CurrentWeek(date(2026, 1, 19), target_hr=0.0, actual_hr=0.0, days_elapsed=0)
        self.assertEqual(fill_fraction(week), 1.0)

    def test_pace_fraction_scales_with_days_elapsed(self) -> None:
        week = CurrentWeek(date(2026, 1, 19), target_hr=7.0, actual_hr=0.0, days_elapsed=3)
        self.assertAlmostEqual(pace_fraction(week), 3 / 7)


class BuildTrainingViewModelTests(unittest.TestCase):
    def test_not_started_has_no_bar_data(self) -> None:
        view_model = build_training_view_model(PlanStatus.NOT_STARTED, None, date(2026, 9, 7))
        self.assertEqual(view_model.status, PlanStatus.NOT_STARTED)
        self.assertEqual(view_model.done_label, "")
        self.assertFalse(view_model.is_active)
        self.assertIn("Sep 07, 2026", view_model.plan_message)

    def test_exhausted_has_an_upload_message(self) -> None:
        view_model = build_training_view_model(PlanStatus.EXHAUSTED, None, date(2026, 9, 7))
        self.assertFalse(view_model.is_active)
        self.assertTrue(view_model.plan_message)

    def test_no_plan_says_to_activate_one(self) -> None:
        view_model = build_training_view_model(PlanStatus.NO_PLAN, None, None)
        self.assertFalse(view_model.is_active)
        self.assertIn("No active plan", view_model.plan_message)

    def test_active_without_current_week_raises(self) -> None:
        with self.assertRaises(ValueError):
            build_training_view_model(PlanStatus.ACTIVE, None, date(2026, 9, 7))

    def test_active_formats_hours_and_fractions(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertEqual(view_model.done_label, "3h 12m")
        self.assertEqual(view_model.target_label, "8h")
        self.assertEqual(view_model.remaining_label, "4h 48m")
        self.assertFalse(view_model.goal_met)

    def test_goal_met_is_reflected(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=8.0, days_elapsed=6)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertTrue(view_model.goal_met)

    def test_season_name_and_week_label_are_passed_through(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(
            PlanStatus.ACTIVE, week, date(2026, 9, 7), season_name="My Running Year", week_number=3
        )
        self.assertEqual(view_model.season_name, "My Running Year")
        self.assertEqual(view_model.week_label, "Week 3")

    def test_days_left_label_reflects_days_remaining(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertEqual(view_model.days_left_label, "5 days left this week")

    def test_sunday_still_shows_one_day_left(self) -> None:
        # Regression test for issue #28: Sunday (days_elapsed=6) shouldn't
        # read as "0 days left" -- Sunday itself is still a training day.
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=6)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertEqual(view_model.days_left_label, "1 day left this week")

    def test_coaching_message_and_status_label_are_populated(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertTrue(view_model.status_label)
        self.assertTrue(view_model.coaching_headline)
        self.assertTrue(view_model.coaching_body)

    def test_period_name_is_passed_through_as_period_label(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(
            PlanStatus.ACTIVE, week, date(2026, 9, 7), period_name="Prep for Spring Race"
        )
        self.assertEqual(view_model.period_label, "Prep for Spring Race")

    def test_theme_names_are_formatted_into_theme_label(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(
            PlanStatus.ACTIVE,
            week,
            date(2026, 9, 7),
            theme_names=["Mobility Work", "Endurance Running"],
        )
        self.assertEqual(view_model.theme_label, "Mobility Work +1 more")

    def test_period_and_theme_default_to_empty_when_not_provided(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=3.2, days_elapsed=2)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertEqual(view_model.period_label, "")
        self.assertEqual(view_model.theme_label, "")

    def test_race_focus_produces_race_week_status_label(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=7.0, actual_hr=0.0, days_elapsed=0)
        view_model = build_training_view_model(
            PlanStatus.ACTIVE, week, date(2026, 9, 7), focus=WeekFocus.RACE
        )
        self.assertEqual(view_model.status_label, "Race week")

    def test_normal_focus_keeps_pace_based_status_label(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=8.0, days_elapsed=6)
        view_model = build_training_view_model(PlanStatus.ACTIVE, week, date(2026, 9, 7))
        self.assertEqual(view_model.status_label, "Goal met")

    def test_focus_and_runner_level_reach_coaching_body(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=7.0, actual_hr=0.0, days_elapsed=0)
        view_model = build_training_view_model(
            PlanStatus.ACTIVE,
            week,
            date(2026, 9, 7),
            focus=WeekFocus.TEMPO,
            runner_level="advanced",
        )
        self.assertIn("4 x 15min", view_model.coaching_body)

    def test_not_started_and_exhausted_leave_period_and_theme_labels_empty(self) -> None:
        not_started = build_training_view_model(
            PlanStatus.NOT_STARTED, None, date(2026, 9, 7), period_name="Prep", theme_names=["X"]
        )
        exhausted = build_training_view_model(
            PlanStatus.EXHAUSTED, None, date(2026, 9, 7), period_name="Prep", theme_names=["X"]
        )
        self.assertEqual(not_started.period_label, "")
        self.assertEqual(not_started.theme_label, "")
        self.assertEqual(exhausted.period_label, "")
        self.assertEqual(exhausted.theme_label, "")


class BuildGoalViewModelTests(unittest.TestCase):
    def test_estimates_completion_from_date_set_and_timeframe(self) -> None:
        goal = Goal(
            id="g1",
            title="Read 12 books",
            obstacle="",
            date_set="2026-08-20",
            timeframe="1 month - 1 year",
        )
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(view_model.title, "Read 12 books")
        self.assertEqual(view_model.estimated_completion_label, "Aug 2027")

    def test_missing_date_set_falls_back_to_abbreviated_timeframe(self) -> None:
        goal = Goal(id="g1", title="Run", obstacle="", timeframe="1 month - 1 year")
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(view_model.estimated_completion_label, "1mo-1yr")

    def test_missing_timeframe_is_empty(self) -> None:
        goal = Goal(id="g1", title="Run", obstacle="", date_set="2026-08-20")
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(view_model.estimated_completion_label, "")

    def test_explicit_estimated_completion_date_takes_priority(self) -> None:
        goal = Goal(
            id="g1",
            title="Read 12 books",
            obstacle="",
            date_set="2026-08-20",
            timeframe="1 month - 1 year",
            estimated_completion_date="2026-11-05",
        )
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(view_model.estimated_completion_label, "Nov 2026")

    def test_no_progress_history_has_no_update_and_needs_attention(self) -> None:
        goal = Goal(id="g1", title="Run", obstacle="")
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertFalse(view_model.has_update)
        self.assertEqual(view_model.last_check_in_label, "")
        self.assertTrue(view_model.check_in_needs_attention)
        self.assertEqual(view_model.check_in_encouragement_label, "")

    def test_picks_the_most_recently_dated_update_regardless_of_order(self) -> None:
        goal = Goal(
            id="g1",
            title="Run",
            obstacle="",
            progress_history=(
                ProgressUpdate(date="2026-09-12", note="Latest note"),
                ProgressUpdate(date="2026-08-01", note="Older note"),
            ),
        )
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertTrue(view_model.has_update)
        self.assertEqual(view_model.last_check_in_label, "Yesterday")

    def test_recent_update_does_not_need_attention_and_is_encouraged(self) -> None:
        goal = Goal(
            id="g1",
            title="Run",
            obstacle="",
            progress_history=(ProgressUpdate(date="2026-09-06", note="On it"),),
        )
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertFalse(view_model.check_in_needs_attention)
        self.assertTrue(view_model.check_in_encouragement_label)

    def test_two_week_old_update_needs_attention_and_is_not_encouraged(self) -> None:
        goal = Goal(
            id="g1",
            title="Run",
            obstacle="",
            progress_history=(ProgressUpdate(date="2026-08-30", note="Started"),),
        )
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertTrue(view_model.check_in_needs_attention)
        self.assertEqual(view_model.check_in_encouragement_label, "")

    def test_why_is_passed_through(self) -> None:
        goal = Goal(id="g1", title="Run", obstacle="", why="To prove I can finish what I start")
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(view_model.why_label, "To prove I can finish what I start")

    def test_missing_why_is_empty(self) -> None:
        goal = Goal(id="g1", title="Run", obstacle="")
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(view_model.why_label, "")

    def test_long_why_is_truncated(self) -> None:
        goal = Goal(id="g1", title="Run", obstacle="", why="a" * 200)
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(len(view_model.why_label), 130)
        self.assertTrue(view_model.why_label.endswith("…"))

    def test_long_title_is_truncated(self) -> None:
        goal = Goal(id="g1", title="a" * 200, obstacle="")
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertEqual(len(view_model.title), 90)
        self.assertTrue(view_model.title.endswith("…"))

    def test_entries_with_unparseable_dates_fall_back_to_last_entry(self) -> None:
        goal = Goal(
            id="g1",
            title="Run",
            obstacle="",
            progress_history=(
                ProgressUpdate(date="", note="First"),
                ProgressUpdate(date="not-a-date", note="Second"),
            ),
        )
        view_model = build_goal_view_model(goal, date(2026, 9, 13))
        self.assertTrue(view_model.has_update)
        self.assertEqual(view_model.last_check_in_label, "")


class BuildLearningViewModelTests(unittest.TestCase):
    def test_formats_title_category_and_date(self) -> None:
        record = LearningRecord(
            id="l1",
            title="Negative splits felt easier",
            category="Race strategy",
            date_set="2026-08-20",
            now_what="Start slower and build into it.",
        )
        view_model = build_learning_view_model(record)
        self.assertEqual(view_model.title, "Negative splits felt easier")
        self.assertEqual(view_model.category_label, "Race strategy")
        self.assertEqual(view_model.date_label, "Aug 20")
        self.assertEqual(view_model.now_what_label, "Start slower and build into it.")
        self.assertTrue(view_model.has_now_what)

    def test_missing_date_is_empty(self) -> None:
        record = LearningRecord(id="l1", title="Lesson", category="Gear")
        view_model = build_learning_view_model(record)
        self.assertEqual(view_model.date_label, "")

    def test_missing_now_what_is_not_has_now_what(self) -> None:
        record = LearningRecord(id="l1", title="Lesson", category="Gear")
        view_model = build_learning_view_model(record)
        self.assertEqual(view_model.now_what_label, "")
        self.assertFalse(view_model.has_now_what)

    def test_long_title_is_truncated(self) -> None:
        record = LearningRecord(id="l1", title="a" * 200, category="Gear")
        view_model = build_learning_view_model(record)
        self.assertEqual(len(view_model.title), 90)
        self.assertTrue(view_model.title.endswith("…"))


class BuildActivityViewModelTests(unittest.TestCase):
    TODAY = date(2026, 12, 24)  # a Thursday

    def _days_ago(self, days: int) -> date:
        return self.TODAY - timedelta(days=days)

    def test_shows_the_last_seven_days_with_today_last(self) -> None:
        view_model = build_activity_view_model({}, self.TODAY)
        self.assertEqual(
            [day.label for day in view_model.days], ["F", "S", "S", "M", "T", "W", "Today"]
        )
        self.assertEqual([day.is_today for day in view_model.days], [False] * 6 + [True])

    def test_thursday_is_distinguished_from_tuesday(self) -> None:
        view_model = build_activity_view_model({}, date(2026, 12, 25))
        self.assertEqual(view_model.days[-2].label, "Th")

    def test_a_missing_day_is_a_dash_and_a_zero_day_is_a_zero(self) -> None:
        view_model = build_activity_view_model({self._days_ago(1): 0.0}, self.TODAY)
        missing, zero = view_model.days[0], view_model.days[5]
        self.assertEqual((missing.score_label, missing.has_score), ("–", False))
        self.assertEqual((zero.score_label, zero.has_score), ("0", False))

    def test_total_is_the_sum_of_the_shown_days(self) -> None:
        scores = {self._days_ago(2): 10.5, self._days_ago(1): 20.5, self.TODAY: 30.4}
        view_model = build_activity_view_model(scores, self.TODAY)
        self.assertEqual([day.score_label for day in view_model.days[4:]], ["11", "21", "30"])
        self.assertEqual(view_model.total_label, "62")
        self.assertAlmostEqual(view_model.fill_fraction, 0.62)
        self.assertFalse(view_model.goal_met)

    def test_days_outside_the_window_are_ignored(self) -> None:
        view_model = build_activity_view_model({self._days_ago(7): 65.0}, self.TODAY)
        self.assertEqual(view_model.total_label, "0")

    def test_ring_is_full_from_100_while_the_total_keeps_counting(self) -> None:
        scores = {self._days_ago(1): 65.0, self.TODAY: 65.0}
        view_model = build_activity_view_model(scores, self.TODAY)
        self.assertEqual(view_model.total_label, "130")
        self.assertEqual(view_model.fill_fraction, 1.0)
        self.assertTrue(view_model.goal_met)


if __name__ == "__main__":
    unittest.main()
