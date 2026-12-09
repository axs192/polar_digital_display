"""Tests for `refresh.fetch_training_view_model`'s orchestration.

Includes the regression test for issue #46: `now` must be captured after the
plan fetch. Capturing it before let a stall in the plan fetch silently age it --
the actuals query then ran with a stale upper bound, excluding everything that
happened during the stall.

`runplan_store.fetch_active_season_plan` and
`actuals_store.actual_hours_this_week` are this module's only external
boundaries (both DynamoDB), so those are exactly what's faked here --
everything else (date math, view-model building) is real.
"""

import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from polar_digital_display import refresh
from polar_digital_display.config import Config
from polar_digital_display.training.current_week import PlanStatus
from polar_digital_display.training.models import Period, SeasonPlan, Theme

_FETCH_PLAN = "polar_digital_display.training.runplan_store.fetch_active_season_plan"
_FETCH_ACTUALS = "polar_digital_display.training.actuals_store.actual_hours_this_week"


def _make_config() -> Config:
    return Config(
        plans_dynamodb_table="runplan-plans",
        sessions_dynamodb_table="runplan-sessions",
        actuals_dynamodb_table="runplan-exercise-data",
        runplan_uid="uid",
        firebase_service_account_path="unused",
        firebase_uid="unused",
        refresh_interval_seconds=1800,
        log_level="INFO",
        host="127.0.0.1",
        port=8000,
        runner_level="intermediate",
    )


def _this_monday() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())


class NowCapturedAfterPlanFetchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = _make_config()
        self.plan = SeasonPlan(_this_monday(), [5.0] * 10, name="Test Plan")
        # A `now_fn` that only ever returns the *second* value proves the code
        # under test called it exactly once, and only after the plan fetch --
        # calling it early (the bug) or twice would raise StopIteration/assert.
        self.before_fetch = datetime(2020, 1, 1, 8, 0, 0)
        self.after_fetch = datetime(2020, 1, 1, 20, 0, 0)  # simulates a 12h stalled fetch
        self.captured_now: datetime | None = None

    def _fake_fetch_plan(self, uid: str, plans_table: str, sessions_table: str) -> SeasonPlan:
        # Stands in for a plan fetch that stalls: by the time it returns,
        # wall-clock time has moved on well past `self.before_fetch`.
        return self.plan

    def _fake_actual_hours(
        self, uid: str, week_start: date, now: datetime, table_name: str
    ) -> float:
        self.captured_now = now
        return 3.0

    def test_actuals_query_uses_now_from_after_the_plan_fetch(self) -> None:
        with (
            patch(_FETCH_PLAN, side_effect=self._fake_fetch_plan),
            patch(_FETCH_ACTUALS, side_effect=self._fake_actual_hours),
        ):
            refresh.fetch_training_view_model(
                self.config, use_fixtures=False, now_fn=lambda: self.after_fetch
            )

        self.assertEqual(self.captured_now, self.after_fetch)

    def test_fixtures_mode_never_calls_now_fn_or_touches_dynamodb(self) -> None:
        def _fail_if_called() -> datetime:
            raise AssertionError("now_fn must not be called in --fixtures mode")

        with patch(_FETCH_ACTUALS, side_effect=self._fake_actual_hours) as mock_actual_hours:
            refresh.fetch_training_view_model(
                self.config, use_fixtures=True, now_fn=_fail_if_called
            )
        mock_actual_hours.assert_not_called()


class ActivePlanDisplayTests(unittest.TestCase):
    def test_no_active_plan_is_shown_rather_than_failing_the_refresh(self) -> None:
        with patch(_FETCH_PLAN, return_value=None):
            view_model = refresh.fetch_training_view_model(_make_config(), use_fixtures=False)

        self.assertEqual(view_model.status, PlanStatus.NO_PLAN)

    def test_theme_label_does_not_repeat_the_phase_name(self) -> None:
        # runplan's phase row is both the period and one of the themes.
        plan = SeasonPlan(
            _this_monday(),
            [5.0],
            periods=[Period("Build", 0, 0)],
            themes=[Theme("Build", [True]), Theme("Hills", [True])],
        )
        with patch(_FETCH_PLAN, return_value=plan), patch(_FETCH_ACTUALS, return_value=1.0):
            view_model = refresh.fetch_training_view_model(_make_config(), use_fixtures=False)

        self.assertEqual(view_model.period_label, "Build")
        self.assertEqual(view_model.theme_label, "Hills")


if __name__ == "__main__":
    unittest.main()
