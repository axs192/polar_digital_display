"""Reads daily activity scores from runplan's health-metrics DynamoDB table.

The table is keyed ``uid`` + ``sk``, where ``sk`` is an ISO date (or
``reference``, which sorts after every date). runplan works each day's
``activity_score`` out from heart rate; this project only reads it.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

import boto3
from boto3.dynamodb.conditions import Key

from polar_digital_display.training.aws_client import BOTO3_CONFIG

logger = logging.getLogger(__name__)


def daily_activity_scores(uid: str, today: date, table_name: str) -> dict[date, float]:
    """Query the activity scores of the seven days ending `today`.

    Args:
        uid: The runplan user id whose days to query.
        today: The last day wanted (included).
        table_name: The DynamoDB table holding daily health metrics.

    Returns:
        The score of each day that has one. A day runplan has no score for (no
        heart rate, or not synced yet) is absent, not zero.

    Raises:
        botocore.exceptions.BotoCoreError: On a connection or credential problem.
        botocore.exceptions.ClientError: If AWS rejects the call (e.g. access denied).
    """
    table = boto3.resource("dynamodb", config=BOTO3_CONFIG).Table(table_name)
    start = today - timedelta(days=6)
    logger.info("Querying %s for uid=%s from %s to %s", table_name, uid, start, today)
    response = table.query(
        KeyConditionExpression=Key("uid").eq(uid)
        & Key("sk").between(start.isoformat(), today.isoformat())
    )
    return {
        date.fromisoformat(item["sk"]): float(item["activity_score"])
        for item in response.get("Items", [])
        if "activity_score" in item
    }
