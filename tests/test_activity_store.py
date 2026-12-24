"""The DynamoDB query behind the 7-day activity scores (boto3 faked at the boundary)."""

import unittest
from datetime import date
from decimal import Decimal
from typing import Any
from unittest.mock import patch

from boto3.dynamodb.conditions import ConditionExpressionBuilder

from polar_digital_display.training.activity_store import daily_activity_scores


class _FakeTable:
    def __init__(self) -> None:
        self.query_args: dict[str, Any] = {}

    def query(self, **kwargs: Any) -> dict[str, Any]:
        self.query_args = kwargs
        return {
            "Items": [
                {"sk": "2026-12-20", "activity_score": Decimal("34.6")},
                {"sk": "2026-12-22", "activity_score": Decimal("0")},
                # A day with sleep data only: runplan stores no score for it.
                {"sk": "2026-12-23", "sleep_score": Decimal("80")},
            ]
        }


class _FakeDynamo:
    def __init__(self, table: _FakeTable) -> None:
        self.table = table

    def Table(self, name: str) -> _FakeTable:  # noqa: N802 -- boto3's name
        return self.table


class DailyActivityScoresTests(unittest.TestCase):
    def _fetch(self, table: _FakeTable) -> dict[date, float]:
        with patch("boto3.resource", return_value=_FakeDynamo(table)):
            return daily_activity_scores("user-1", date(2026, 12, 24), "runplan-health-metrics")

    def test_returns_only_days_that_have_a_score(self) -> None:
        self.assertEqual(
            self._fetch(_FakeTable()), {date(2026, 12, 20): 34.6, date(2026, 12, 22): 0.0}
        )

    def test_queries_the_seven_days_ending_today(self) -> None:
        table = _FakeTable()
        self._fetch(table)
        built = ConditionExpressionBuilder().build_expression(
            table.query_args["KeyConditionExpression"], is_key_condition=True
        )
        self.assertEqual(set(built.attribute_name_placeholders.values()), {"uid", "sk"})
        self.assertEqual(
            sorted(built.attribute_value_placeholders.values()),
            ["2026-12-18", "2026-12-24", "user-1"],
        )


if __name__ == "__main__":
    unittest.main()
