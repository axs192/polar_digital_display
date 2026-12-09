"""Unit tests for polar_digital_display.training.current_week (pure logic, no mocking)."""

import unittest
from datetime import date, timedelta

from polar_digital_display.training.current_week import (
    PlanStatus,
    active_theme_names,
    current_week_index,
    days_elapsed_in_week,
    days_remaining_in_week,
    resolve_period_name,
    resolve_plan_status,
    week_start_for_index,
)
from polar_digital_display.training.models import Period, Theme


class CurrentWeekIndexTests(unittest.TestCase):
    def test_returns_correct_index_partway_through_plan(self) -> None:
        start = date(2025, 12, 29)
        today = start + timedelta(weeks=3)
        self.assertEqual(current_week_index(start, today, num_weeks=10), 3)

    def test_today_before_start_returns_none(self) -> None:
        start = date(2025, 12, 29)
        today = start - timedelta(days=1)
        self.assertIsNone(current_week_index(start, today, num_weeks=10))

    def test_index_past_last_week_returns_none(self) -> None:
        start = date(2025, 12, 29)
        today = start + timedelta(weeks=10)
        self.assertIsNone(current_week_index(start, today, num_weeks=10))

    def test_last_day_of_final_week_is_still_in_range(self) -> None:
        start = date(2025, 12, 29)
        today = start + timedelta(weeks=10) - timedelta(days=1)
        self.assertEqual(current_week_index(start, today, num_weeks=10), 9)

    def test_exact_start_date_is_week_zero(self) -> None:
        start = date(2025, 12, 29)
        self.assertEqual(current_week_index(start, start, num_weeks=1), 0)


class WeekStartForIndexTests(unittest.TestCase):
    def test_computes_the_right_monday(self) -> None:
        start = date(2025, 12, 29)
        self.assertEqual(week_start_for_index(start, 3), start + timedelta(weeks=3))


class DaysElapsedInWeekTests(unittest.TestCase):
    def test_monday_is_zero_days_elapsed(self) -> None:
        week_start = date(2026, 1, 19)
        self.assertEqual(days_elapsed_in_week(week_start, week_start), 0)

    def test_sunday_is_six_days_elapsed(self) -> None:
        week_start = date(2026, 1, 19)
        self.assertEqual(days_elapsed_in_week(week_start, week_start + timedelta(days=6)), 6)


class DaysRemainingInWeekTests(unittest.TestCase):
    def test_monday_has_seven_days_remaining(self) -> None:
        self.assertEqual(days_remaining_in_week(0), 7)

    def test_sunday_has_one_day_remaining(self) -> None:
        # Sunday itself is still a training day -- see issue #28.
        self.assertEqual(days_remaining_in_week(6), 1)


class ResolvePlanStatusTests(unittest.TestCase):
    def test_before_start_is_not_started(self) -> None:
        start = date(2025, 12, 29)
        today = start - timedelta(days=1)
        self.assertEqual(resolve_plan_status(start, today, num_weeks=10), PlanStatus.NOT_STARTED)

    def test_past_last_week_is_exhausted(self) -> None:
        start = date(2025, 12, 29)
        today = start + timedelta(weeks=10)
        self.assertEqual(resolve_plan_status(start, today, num_weeks=10), PlanStatus.EXHAUSTED)

    def test_within_range_is_active(self) -> None:
        start = date(2025, 12, 29)
        today = start + timedelta(weeks=3)
        self.assertEqual(resolve_plan_status(start, today, num_weeks=10), PlanStatus.ACTIVE)

    def test_exact_start_date_is_active(self) -> None:
        start = date(2025, 12, 29)
        self.assertEqual(resolve_plan_status(start, start, num_weeks=1), PlanStatus.ACTIVE)


class ResolvePeriodNameTests(unittest.TestCase):
    def test_returns_the_period_containing_the_week_number(self) -> None:
        periods = [
            Period(name="Prep for Spring Race", start_week=1, end_week=11),
            Period(name="Recovery", start_week=12, end_week=17),
        ]
        self.assertEqual(resolve_period_name(periods, 15), "Recovery")

    def test_returns_empty_string_when_no_period_covers_the_week(self) -> None:
        periods = [Period(name="Prep for Spring Race", start_week=1, end_week=11)]
        self.assertEqual(resolve_period_name(periods, 39), "")

    def test_empty_periods_list_returns_empty_string(self) -> None:
        self.assertEqual(resolve_period_name([], 1), "")

    def test_regression_boundary_week_index_is_inclusive(self) -> None:
        # Real device regression: a 1-indexed (week_number) reading of a
        # period's boundary left the season's last named period one week
        # short of its actual end. start_week/end_week are 0-indexed,
        # aligned with week_index, same as Theme.weekly.
        periods = [Period(name="Ready, Set, Race", start_week=35, end_week=37)]
        self.assertEqual(resolve_period_name(periods, 37), "Ready, Set, Race")


class ActiveThemeNamesTests(unittest.TestCase):
    def test_returns_empty_list_when_no_theme_is_active(self) -> None:
        themes = [Theme(name="Tapering", weekly=[False, False, False])]
        self.assertEqual(active_theme_names(themes, 0), [])

    def test_returns_single_active_theme_name(self) -> None:
        themes = [Theme(name="Tapering", weekly=[False, True, False])]
        self.assertEqual(active_theme_names(themes, 1), ["Tapering"])

    def test_returns_multiple_active_theme_names_for_an_overlapping_week(self) -> None:
        themes = [
            Theme(name="Mobility Work", weekly=[True, True]),
            Theme(name="Endurance Running", weekly=[True, False]),
            Theme(name="Recovery", weekly=[False, True]),
        ]
        self.assertEqual(active_theme_names(themes, 0), ["Mobility Work", "Endurance Running"])

    def test_week_index_out_of_range_is_treated_as_inactive(self) -> None:
        themes = [Theme(name="Tapering", weekly=[True])]
        self.assertEqual(active_theme_names(themes, 5), [])


if __name__ == "__main__":
    unittest.main()
