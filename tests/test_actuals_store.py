"""The DynamoDB query behind this week's actual hours (boto3 faked at the boundary)."""

import unittest
from datetime import date, datetime
from typing import Any
from unittest.mock import patch

from boto3.dynamodb.conditions import ConditionExpressionBuilder

from polar_digital_display.training.actuals_store import actual_hours_this_week


class _FakeTable:
    def __init__(self) -> None:
        self.query_args: dict[str, Any] = {}

    def query(self, **kwargs: Any) -> dict[str, Any]:
        self.query_args = kwargs
        return {"Items": [{"sport": "RUNNING", "durationSec": 5400}]}


class _FakeDynamo:
    def __init__(self, table: _FakeTable) -> None:
        self.table = table

    def Table(self, name: str) -> _FakeTable:  # noqa: N802 -- boto3's name
        return self.table


class ActualHoursQueryTests(unittest.TestCase):
    def test_queries_runplans_sort_key_from_monday_to_now(self) -> None:
        table = _FakeTable()
        with patch("boto3.resource", return_value=_FakeDynamo(table)):
            hours = actual_hours_this_week(
                "user-1", date(2026, 12, 7), datetime(2026, 12, 9, 18, 30), "runplan-exercise-data"
            )

        self.assertEqual(hours, 1.5)
        built = ConditionExpressionBuilder().build_expression(
            table.query_args["KeyConditionExpression"], is_key_condition=True
        )
        self.assertEqual(set(built.attribute_name_placeholders.values()), {"uid", "sk"})
        self.assertEqual(
            sorted(built.attribute_value_placeholders.values()),
            ["2026-12-07T00:00:00", "2026-12-09T18:30:00", "user-1"],
        )


if __name__ == "__main__":
    unittest.main()
