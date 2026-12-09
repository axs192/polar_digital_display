"""Unit tests for polar_digital_display.formatting (pure, no mocking)."""

import unittest
from datetime import date

from polar_digital_display.formatting import (
    abbreviate_timeframe,
    days_since,
    estimate_completion,
    format_date_set,
    format_estimated_completion,
    format_hours,
    format_recency,
    format_theme_names,
    format_title,
    format_why,
)


class FormatHoursTests(unittest.TestCase):
    def test_hours_and_minutes(self) -> None:
        self.assertEqual(format_hours(3.2), "3h 12m")

    def test_whole_hours_only(self) -> None:
        self.assertEqual(format_hours(3.0), "3h")

    def test_minutes_only(self) -> None:
        self.assertEqual(format_hours(0.75), "45m")


class FormatDateSetTests(unittest.TestCase):
    def test_formats_iso_date(self) -> None:
        self.assertEqual(format_date_set("2026-08-20"), "Aug 20")

    def test_empty_string_is_empty(self) -> None:
        self.assertEqual(format_date_set(""), "")

    def test_invalid_date_is_empty(self) -> None:
        self.assertEqual(format_date_set("not-a-date"), "")


class AbbreviateTimeframeTests(unittest.TestCase):
    def test_abbreviates_known_units(self) -> None:
        self.assertEqual(abbreviate_timeframe("1 month - 1 year"), "1mo-1yr")

    def test_unrecognized_text_passes_through(self) -> None:
        self.assertEqual(abbreviate_timeframe("someday"), "someday")


class DaysSinceTests(unittest.TestCase):
    def test_computes_elapsed_days(self) -> None:
        self.assertEqual(days_since("2026-09-10", date(2026, 9, 13)), 3)

    def test_empty_string_is_none(self) -> None:
        self.assertIsNone(days_since("", date(2026, 9, 13)))

    def test_invalid_date_is_none(self) -> None:
        self.assertIsNone(days_since("not-a-date", date(2026, 9, 13)))


class FormatRecencyTests(unittest.TestCase):
    def test_zero_days_is_today(self) -> None:
        self.assertEqual(format_recency(0), "Today")

    def test_future_date_is_today(self) -> None:
        self.assertEqual(format_recency(-2), "Today")

    def test_one_day_is_yesterday(self) -> None:
        self.assertEqual(format_recency(1), "Yesterday")

    def test_single_digit_days(self) -> None:
        self.assertEqual(format_recency(5), "5 days ago")

    def test_just_under_a_week_is_still_days(self) -> None:
        self.assertEqual(format_recency(6), "6 days ago")

    def test_one_week_switches_to_weeks(self) -> None:
        self.assertEqual(format_recency(7), "1 week ago")

    def test_two_weeks(self) -> None:
        self.assertEqual(format_recency(14), "2 weeks ago")

    def test_just_under_a_month_is_still_weeks(self) -> None:
        self.assertEqual(format_recency(29), "4 weeks ago")

    def test_one_month_switches_to_months(self) -> None:
        self.assertEqual(format_recency(30), "1 month ago")

    def test_two_months(self) -> None:
        self.assertEqual(format_recency(60), "2 months ago")


class EstimateCompletionTests(unittest.TestCase):
    def test_uses_the_bucket_upper_bound(self) -> None:
        self.assertEqual(estimate_completion("2026-08-20", "1 month - 1 year"), date(2027, 8, 20))

    def test_single_value_bucket(self) -> None:
        self.assertEqual(estimate_completion("2026-01-15", "1 year"), date(2027, 1, 15))

    def test_weeks_and_days_buckets(self) -> None:
        self.assertEqual(estimate_completion("2026-01-01", "2 weeks"), date(2026, 1, 15))
        self.assertEqual(estimate_completion("2026-01-01", "10 days"), date(2026, 1, 11))

    def test_clamps_day_for_shorter_months(self) -> None:
        # Jan 31 + 1 month -> Feb 28 (2026 isn't a leap year), not an invalid Feb 31.
        self.assertEqual(estimate_completion("2026-01-31", "1 month"), date(2026, 2, 28))

    def test_missing_date_set_is_none(self) -> None:
        self.assertIsNone(estimate_completion("", "1 year"))

    def test_missing_timeframe_is_none(self) -> None:
        self.assertIsNone(estimate_completion("2026-08-20", ""))

    def test_unparseable_timeframe_is_none(self) -> None:
        self.assertIsNone(estimate_completion("2026-08-20", "someday"))

    def test_invalid_date_set_is_none(self) -> None:
        self.assertIsNone(estimate_completion("not-a-date", "1 year"))


class FormatEstimatedCompletionTests(unittest.TestCase):
    def test_formats_as_month_and_year(self) -> None:
        self.assertEqual(format_estimated_completion("2026-08-20", "1 month - 1 year"), "Aug 2027")

    def test_falls_back_to_abbreviated_timeframe_without_a_date_set(self) -> None:
        self.assertEqual(format_estimated_completion("", "1 month - 1 year"), "1mo-1yr")

    def test_empty_without_a_timeframe(self) -> None:
        self.assertEqual(format_estimated_completion("2026-08-20", ""), "")

    def test_prefers_explicit_estimated_completion_date_when_populated(self) -> None:
        self.assertEqual(
            format_estimated_completion("2026-08-20", "1 month - 1 year", "2026-11-05"),
            "Nov 2026",
        )

    def test_falls_back_to_calculation_when_estimated_completion_date_empty(self) -> None:
        self.assertEqual(
            format_estimated_completion("2026-08-20", "1 month - 1 year", ""), "Aug 2027"
        )

    def test_falls_back_to_calculation_when_estimated_completion_date_unparseable(self) -> None:
        self.assertEqual(
            format_estimated_completion("2026-08-20", "1 month - 1 year", "not-a-date"),
            "Aug 2027",
        )


class FormatThemeNamesTests(unittest.TestCase):
    def test_empty_list_is_empty_string(self) -> None:
        self.assertEqual(format_theme_names([]), "")

    def test_single_theme_shown_in_full(self) -> None:
        self.assertEqual(format_theme_names(["Tapering"]), "Tapering")

    def test_two_or_more_themes_summarizes_the_remainder(self) -> None:
        names = ["Preparation Peak Challenge", "Endurance Running", "Tempo Running"]
        self.assertEqual(format_theme_names(names), "Preparation Peak Challenge +2 more")

    def test_order_is_preserved_not_sorted(self) -> None:
        self.assertEqual(format_theme_names(["Zebra", "Alpha"]), "Zebra +1 more")


class FormatWhyTests(unittest.TestCase):
    def test_empty_string_stays_empty(self) -> None:
        self.assertEqual(format_why(""), "")

    def test_short_why_passes_through_unchanged(self) -> None:
        self.assertEqual(format_why("To feel strong again"), "To feel strong again")

    def test_why_at_exactly_the_limit_is_unchanged(self) -> None:
        why = "a" * 130
        self.assertEqual(format_why(why), why)

    def test_why_over_the_limit_is_truncated_with_ellipsis(self) -> None:
        why = "a" * 131
        result = format_why(why)
        self.assertEqual(len(result), 130)
        self.assertTrue(result.endswith("…"))

    def test_custom_max_chars_is_respected(self) -> None:
        self.assertEqual(format_why("hello world", max_chars=5), "hell…")


class FormatTitleTests(unittest.TestCase):
    def test_empty_string_stays_empty(self) -> None:
        self.assertEqual(format_title(""), "")

    def test_short_title_passes_through_unchanged(self) -> None:
        self.assertEqual(format_title("Run a marathon"), "Run a marathon")

    def test_title_at_exactly_the_limit_is_unchanged(self) -> None:
        title = "a" * 90
        self.assertEqual(format_title(title), title)

    def test_title_over_the_limit_is_truncated_with_ellipsis(self) -> None:
        title = "a" * 91
        result = format_title(title)
        self.assertEqual(len(result), 90)
        self.assertTrue(result.endswith("…"))

    def test_custom_max_chars_is_respected(self) -> None:
        self.assertEqual(format_title("hello world", max_chars=5), "hell…")


if __name__ == "__main__":
    unittest.main()
