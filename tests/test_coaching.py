"""Unit tests for polar_digital_display.coaching (pure, no mocking)."""

import unittest
from datetime import date

from polar_digital_display.coaching import (
    PaceStatus,
    build_coaching_message,
    classify_pace_status,
    focus_badge_label,
    status_label,
)
from polar_digital_display.training.models import CurrentWeek
from polar_digital_display.training.phase import WeekFocus


class ClassifyPaceStatusTests(unittest.TestCase):
    def test_goal_already_met_is_goal_met(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=8.0, days_elapsed=3)
        self.assertEqual(classify_pace_status(week), PaceStatus.GOAL_MET)

    def test_well_ahead_of_expected_pace_is_ahead(self) -> None:
        # Expected by day 2 of 8h/week is 8*2/7 = 2.29h; 5h is well past that.
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=5.0, days_elapsed=2)
        self.assertEqual(classify_pace_status(week), PaceStatus.AHEAD)

    def test_well_below_expected_pace_is_behind(self) -> None:
        # Expected by day 5 of 8h/week is 8*5/7 = 5.71h; 1h is well below that.
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=1.0, days_elapsed=5)
        self.assertEqual(classify_pace_status(week), PaceStatus.BEHIND)

    def test_close_to_expected_pace_is_on_track(self) -> None:
        # Expected by day 3 of 7h/week is 7*3/7 = 3.0h; 3.1h is right on pace.
        week = CurrentWeek(date(2026, 9, 7), target_hr=7.0, actual_hr=3.1, days_elapsed=3)
        self.assertEqual(classify_pace_status(week), PaceStatus.ON_TRACK)

    def test_zero_target_rest_week_is_goal_met(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=0.0, actual_hr=0.0, days_elapsed=0)
        self.assertEqual(classify_pace_status(week), PaceStatus.GOAL_MET)


class StatusLabelTests(unittest.TestCase):
    def test_every_status_has_a_label(self) -> None:
        for status in PaceStatus:
            self.assertTrue(status_label(status))


class BuildCoachingMessageTests(unittest.TestCase):
    def test_goal_met_message_has_no_shame_or_to_go_language(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=8.0, days_elapsed=6)
        message = build_coaching_message(week, days_left=0)
        self.assertNotIn("BEHIND", message.headline.upper())
        self.assertTrue(message.headline)
        self.assertTrue(message.body)

    def test_behind_message_mentions_remaining_hours(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=1.0, days_elapsed=5)
        message = build_coaching_message(week, days_left=1)
        self.assertIn("h", message.body.lower())

    def test_on_track_with_zero_days_left_does_not_divide_by_zero(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=7.0, actual_hr=6.9, days_elapsed=6)
        message = build_coaching_message(week, days_left=0)
        self.assertTrue(message.body)

    def test_behind_with_zero_days_left_does_not_divide_by_zero(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=1.0, days_elapsed=6)
        message = build_coaching_message(week, days_left=0)
        self.assertTrue(message.body)

    def test_never_uses_judgmental_behind_wording(self) -> None:
        # Same "no shame" framing principle as the old project -- avoid
        # language that reads as a scold.
        for actual, elapsed, left in [(1.0, 5, 1), (0.0, 6, 0), (2.0, 3, 3)]:
            week = CurrentWeek(
                date(2026, 9, 7), target_hr=8.0, actual_hr=actual, days_elapsed=elapsed
            )
            message = build_coaching_message(week, days_left=left)
            with self.subTest(actual=actual, elapsed=elapsed):
                self.assertNotIn("FAIL", message.headline.upper())
                self.assertNotIn("BEHIND SCHEDULE", message.headline.upper())


class BuildCoachingMessageFocusTests(unittest.TestCase):
    def _week(self) -> CurrentWeek:
        return CurrentWeek(date(2026, 9, 7), target_hr=7.0, actual_hr=0.0, days_elapsed=0)

    def test_default_focus_preserves_existing_pace_based_behavior(self) -> None:
        week = CurrentWeek(date(2026, 9, 7), target_hr=8.0, actual_hr=1.0, days_elapsed=5)
        message = build_coaching_message(week, days_left=1)
        self.assertIn("h", message.body.lower())

    def test_race_message_has_no_per_day_arithmetic(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.RACE)
        self.assertEqual(message.headline, "Race week.")
        self.assertNotIn("a day", message.body)

    def test_taper_message_has_no_per_day_arithmetic(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.TAPER)
        self.assertNotIn("a day", message.body)

    def test_recovery_message_has_no_per_day_arithmetic(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.RECOVERY)
        self.assertNotIn("a day", message.body)

    def test_tempo_message_mentions_rpe_and_intermediate_figures(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.TEMPO)
        self.assertIn("RPE", message.body)
        self.assertIn("4 x 12min", message.body)

    def test_intervals_message_mentions_rpe_and_intermediate_figures(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.INTERVALS)
        self.assertIn("RPE", message.body)
        self.assertIn("5 x 3min", message.body)

    def test_steady_state_message_mentions_rpe_and_intermediate_figures(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.STEADY_STATE)
        self.assertIn("RPE", message.body)
        self.assertIn("2 x 25min", message.body)

    def test_hills_message_mentions_rpe(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.HILLS)
        self.assertIn("RPE", message.body)

    def test_endurance_message_mentions_rpe(self) -> None:
        message = build_coaching_message(self._week(), days_left=7, focus=WeekFocus.ENDURANCE)
        self.assertIn("RPE", message.body)

    def test_tempo_tier_scales_with_runner_level(self) -> None:
        message = build_coaching_message(
            self._week(), days_left=7, focus=WeekFocus.TEMPO, runner_level="advanced"
        )
        self.assertIn("4 x 15min", message.body)

    def test_unrecognized_runner_level_falls_back_to_intermediate(self) -> None:
        message = build_coaching_message(
            self._week(), days_left=7, focus=WeekFocus.TEMPO, runner_level="expert-ish"
        )
        self.assertIn("4 x 12min", message.body)

    def test_every_non_normal_focus_has_a_distinct_headline(self) -> None:
        headlines = {
            focus: build_coaching_message(self._week(), days_left=7, focus=focus).headline
            for focus in WeekFocus
            if focus is not WeekFocus.NORMAL
        }
        self.assertEqual(len(headlines), len(set(headlines.values())))


class FocusBadgeLabelTests(unittest.TestCase):
    def test_normal_has_no_badge_label(self) -> None:
        self.assertIsNone(focus_badge_label(WeekFocus.NORMAL))

    def test_every_other_focus_has_a_badge_label(self) -> None:
        for focus in WeekFocus:
            if focus is WeekFocus.NORMAL:
                continue
            with self.subTest(focus=focus):
                self.assertTrue(focus_badge_label(focus))


if __name__ == "__main__":
    unittest.main()
