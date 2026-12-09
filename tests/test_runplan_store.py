"""Tests for reading the active runplan plan from DynamoDB.

Everything goes through `fetch_active_season_plan`; only the boto3 DynamoDB
resource (the external boundary) is faked.
"""

import unittest
from datetime import date
from decimal import Decimal
from typing import Any
from unittest.mock import patch

from boto3.dynamodb.conditions import ConditionExpressionBuilder

from polar_digital_display.training.models import Period, SeasonPlan, Theme
from polar_digital_display.training.runplan_store import fetch_active_season_plan

_UID = "user-1"
_PLAN_ID = "plan-abc"


class _FakePlansTable:
    def __init__(self, items: dict[str, dict[str, Any]]) -> None:
        self.items = items

    def get_item(self, Key: dict[str, str]) -> dict[str, Any]:  # noqa: N803 -- boto3's name
        item = self.items.get(Key["planId"]) if Key["uid"] == _UID else None
        return {"Item": item} if item is not None else {}


class _FakeSessionsTable:
    def __init__(self, pages: list[list[dict[str, Any]]]) -> None:
        self.pages = pages
        self.queries: list[dict[str, Any]] = []

    def query(self, **kwargs: Any) -> dict[str, Any]:
        self.queries.append(dict(kwargs))
        page = len(self.queries) - 1
        response: dict[str, Any] = {"Items": [{"session": s} for s in self.pages[page]]}
        if page + 1 < len(self.pages):
            response["LastEvaluatedKey"] = {"page": page}
        return response


class _FakeDynamo:
    def __init__(self, tables: dict[str, Any]) -> None:
        self.tables = tables

    def Table(self, name: str) -> Any:  # noqa: N802 -- boto3's name
        return self.tables[name]


def _segment(seconds: int) -> dict[str, Any]:
    return {"kind": "segment", "name": "Run", "seconds": Decimal(seconds)}


def _session(
    day: str,
    seconds: int = 3600,
    sport: str = "running",
    status: str = "planned",
    steps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "date": day,
        "sport": sport,
        "status": status,
        "steps": steps if steps is not None else [_segment(seconds)],
    }


def _plan_record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "planId": _PLAN_ID,
        "name": "Half marathon plan",
        "meta": {"startDate": "2026-11-16", "weeks": Decimal(3)},
    }
    record.update(overrides)
    return record


def _pointer() -> dict[str, Any]:
    return {"planId": "#active", "activePlanId": _PLAN_ID}


def _fetch(
    sessions: list[dict[str, Any]],
    record: dict[str, Any] | None = None,
) -> SeasonPlan | None:
    plans = _FakePlansTable({"#active": _pointer(), _PLAN_ID: record or _plan_record()})
    dynamo = _FakeDynamo({"plans": plans, "sessions": _FakeSessionsTable([sessions])})
    with patch("boto3.resource", return_value=dynamo):
        return fetch_active_season_plan(_UID, "plans", "sessions")


class NoActivePlanTests(unittest.TestCase):
    def _fetch_with_plan_items(self, items: dict[str, dict[str, Any]]) -> SeasonPlan | None:
        dynamo = _FakeDynamo(
            {"plans": _FakePlansTable(items), "sessions": _FakeSessionsTable([[]])}
        )
        with patch("boto3.resource", return_value=dynamo):
            return fetch_active_season_plan(_UID, "plans", "sessions")

    def test_no_pointer_item(self) -> None:
        self.assertIsNone(self._fetch_with_plan_items({}))

    def test_pointer_left_without_a_plan_id_after_deactivation(self) -> None:
        self.assertIsNone(self._fetch_with_plan_items({"#active": {"planId": "#active"}}))

    def test_pointer_to_a_plan_that_no_longer_exists(self) -> None:
        self.assertIsNone(self._fetch_with_plan_items({"#active": _pointer()}))


class WeeklyHoursTests(unittest.TestCase):
    def test_name_start_date_and_hours_per_week(self) -> None:
        plan = _fetch(
            [
                _session("2026-11-17", 3600),
                _session("2026-11-19", 1800),
                _session("2026-12-01", 7200),
            ]
        )
        assert plan is not None
        self.assertEqual(plan.name, "Half marathon plan")
        self.assertEqual(plan.start_date, date(2026, 11, 16))
        self.assertEqual(plan.weekly_hours, [1.5, 0.0, 2.0])

    def test_repeats_expand_with_between_steps_only_between_passes(self) -> None:
        # 4 x 240s work with 180s between = 960 + 540, plus 900 warm-up and 600 cool-down.
        intervals = [
            _segment(900),
            {
                "kind": "repeat",
                "count": Decimal(4),
                "steps": [_segment(240)],
                "between": [_segment(180)],
            },
            _segment(600),
        ]
        plan = _fetch([_session("2026-11-16", steps=intervals)])
        assert plan is not None
        self.assertAlmostEqual(plan.weekly_hours[0], 3000 / 3600)

    def test_nested_repeats(self) -> None:
        inner = {"kind": "repeat", "count": 6, "steps": [_segment(30), _segment(30)]}
        outer = {"kind": "repeat", "count": 2, "steps": [inner], "between": [_segment(180)]}
        plan = _fetch([_session("2026-11-16", steps=[outer])])
        assert plan is not None
        self.assertAlmostEqual(plan.weekly_hours[0], 900 / 3600)

    def test_only_planned_running_sessions_count(self) -> None:
        plan = _fetch(
            [
                _session("2026-11-16", 3600),
                _session("2026-11-17", 3600, sport="strength"),
                _session("2026-11-18", 3600, status="skipped"),
            ]
        )
        assert plan is not None
        self.assertEqual(plan.weekly_hours[0], 1.0)

    def test_sessions_outside_the_plans_weeks_are_ignored(self) -> None:
        plan = _fetch([_session("2026-11-15"), _session("2026-12-07")])
        assert plan is not None
        self.assertEqual(plan.weekly_hours, [0.0, 0.0, 0.0])

    def test_midweek_start_date_snaps_to_its_monday(self) -> None:
        record = _plan_record(meta={"startDate": "2026-11-19", "weeks": 1})
        plan = _fetch([_session("2026-11-16")], record)
        assert plan is not None
        self.assertEqual(plan.start_date, date(2026, 11, 16))
        self.assertEqual(plan.weekly_hours, [1.0])

    def test_without_meta_the_sessions_set_the_week_range(self) -> None:
        plan = _fetch([_session("2026-11-25"), _session("2026-12-09")], _plan_record(meta={}))
        assert plan is not None
        self.assertEqual(plan.start_date, date(2026, 11, 23))
        self.assertEqual(plan.weekly_hours, [1.0, 0.0, 1.0])

    def test_without_meta_or_sessions_there_is_no_plan_to_show(self) -> None:
        self.assertIsNone(_fetch([], _plan_record(meta={})))


class PeriodsAndThemesTests(unittest.TestCase):
    def test_phase_row_becomes_periods_and_every_row_becomes_themes(self) -> None:
        record = _plan_record(
            themes=[
                {
                    "id": "phase",
                    "segments": [
                        {"name": "Base", "fromWeek": Decimal(1), "toWeek": Decimal(2)},
                        {"name": "Taper", "fromWeek": Decimal(3), "toWeek": Decimal(3)},
                    ],
                },
                {"id": "focus", "segments": [{"name": "Hills", "fromWeek": 2, "toWeek": 3}]},
            ]
        )
        plan = _fetch([], record)
        assert plan is not None
        self.assertEqual(
            plan.periods,
            [Period("Base", start_week=0, end_week=1), Period("Taper", start_week=2, end_week=2)],
        )
        self.assertEqual(
            plan.themes,
            [
                Theme("Base", [True, True, False]),
                Theme("Taper", [False, False, True]),
                Theme("Hills", [False, True, True]),
            ],
        )

    def test_plan_without_themes(self) -> None:
        plan = _fetch([])
        assert plan is not None
        self.assertEqual(plan.periods, [])
        self.assertEqual(plan.themes, [])


class SessionQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sessions = _FakeSessionsTable([[_session("2026-11-16")], [_session("2026-11-17")]])
        plans = _FakePlansTable({"#active": _pointer(), _PLAN_ID: _plan_record()})
        dynamo = _FakeDynamo({"plans": plans, "sessions": self.sessions})
        with patch("boto3.resource", return_value=dynamo):
            self.plan = fetch_active_season_plan(_UID, "plans", "sessions")

    def test_reads_every_page(self) -> None:
        assert self.plan is not None
        self.assertEqual(self.plan.weekly_hours[0], 2.0)
        self.assertEqual(self.sessions.queries[1]["ExclusiveStartKey"], {"page": 0})

    def test_asks_only_for_this_plans_undeleted_sessions(self) -> None:
        built = ConditionExpressionBuilder().build_expression(
            self.sessions.queries[0]["FilterExpression"]
        )
        self.assertEqual(set(built.attribute_name_placeholders.values()), {"planId", "deleted"})
        self.assertIn(_PLAN_ID, built.attribute_value_placeholders.values())


if __name__ == "__main__":
    unittest.main()
