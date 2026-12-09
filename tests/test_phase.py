"""Unit tests for polar_digital_display.training.phase (pure logic, no mocking)."""

import unittest

from polar_digital_display.training.models import Period, Theme
from polar_digital_display.training.phase import WeekFocus, classify_week_focus


class ClassifyWeekFocusTests(unittest.TestCase):
    def test_no_themes_is_normal(self) -> None:
        self.assertEqual(classify_week_focus([], [], 0), WeekFocus.NORMAL)

    def test_taper_theme_is_taper(self) -> None:
        themes = [Theme(name="Tapering", weekly=[False, True])]
        self.assertEqual(classify_week_focus([], themes, 1), WeekFocus.TAPER)

    def test_taper_with_matching_race_ending_period_is_race(self) -> None:
        themes = [Theme(name="Tapering", weekly=[False, True])]
        periods = [Period(name="Ready, Set, Race", start_week=0, end_week=1)]
        self.assertEqual(classify_week_focus(periods, themes, 1), WeekFocus.RACE)

    def test_taper_with_non_matching_period_stays_taper(self) -> None:
        themes = [Theme(name="Tapering", weekly=[False, True])]
        periods = [Period(name="Raise the Roof", start_week=0, end_week=1)]
        self.assertEqual(classify_week_focus(periods, themes, 1), WeekFocus.TAPER)

    def test_taper_with_race_period_ending_a_different_week_stays_taper(self) -> None:
        themes = [Theme(name="Tapering", weekly=[True, True])]
        periods = [Period(name="Ready, Set, Race", start_week=0, end_week=1)]
        self.assertEqual(classify_week_focus(periods, themes, 0), WeekFocus.TAPER)

    def test_recovery_theme_is_recovery(self) -> None:
        themes = [Theme(name="Recovery (60% Load)", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.RECOVERY)

    def test_hill_theme_is_hills(self) -> None:
        themes = [Theme(name="Hill Repeats", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.HILLS)

    def test_hill_wins_over_intervals_when_both_keywords_present(self) -> None:
        # Real Polar export case: "Hill Training / Intervals" contains both
        # keywords -- hill is the more specific signal and should win.
        themes = [Theme(name="Hill Training / Intervals", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.HILLS)

    def test_interval_theme_is_intervals(self) -> None:
        themes = [Theme(name="Running Intervals", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.INTERVALS)

    def test_steady_theme_is_steady_state(self) -> None:
        themes = [Theme(name="SteadyStateRun", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.STEADY_STATE)

    def test_tempo_theme_is_tempo(self) -> None:
        themes = [Theme(name="Tempo Running", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.TEMPO)

    def test_tempo_wins_over_endurance_when_both_active_same_week(self) -> None:
        # Real Polar export case: some weeks have both "Endurance Running" and
        # "Tempo Running" true -- tempo is the more specific/actionable signal.
        themes = [
            Theme(name="Endurance Running", weekly=[True]),
            Theme(name="Tempo Running", weekly=[True]),
        ]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.TEMPO)

    def test_endurance_theme_alone_is_endurance(self) -> None:
        themes = [Theme(name="Endurance Running", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.ENDURANCE)

    def test_keyword_matching_is_case_insensitive(self) -> None:
        themes = [Theme(name="TAPERING", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 0), WeekFocus.TAPER)

    def test_week_index_out_of_range_is_normal(self) -> None:
        themes = [Theme(name="Tapering", weekly=[True])]
        self.assertEqual(classify_week_focus([], themes, 5), WeekFocus.NORMAL)

    def test_real_fixture_final_taper_week_is_race(self) -> None:
        # tests/fixtures/sample_polar_export.json: "Tapering" is true at 0-indexed
        # weeks [13, 35, 36, 37]; period "Ready, Set, Race" spans weeks 35-37.
        themes = [Theme(name="Tapering", weekly=[False] * 35 + [True, True, True])]
        periods = [Period(name="Ready, Set, Race", start_week=35, end_week=37)]
        self.assertEqual(classify_week_focus(periods, themes, 37), WeekFocus.RACE)
        self.assertEqual(classify_week_focus(periods, themes, 35), WeekFocus.TAPER)


if __name__ == "__main__":
    unittest.main()
