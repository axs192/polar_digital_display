"""Reads the active training plan from the runplan DynamoDB tables.

runplan keeps a plan as a record in a *plans* table and its dated sessions in a
*sessions* table. A pointer item (``planId == "#active"``) names the one active
plan. Nothing stores weekly hours, so they are added up from each session's
steps. ``fetch_active_season_plan`` hides all of that and returns the same
``SeasonPlan`` the rest of the display works with.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr, Key

from polar_digital_display.training.aws_client import BOTO3_CONFIG
from polar_digital_display.training.models import Period, SeasonPlan, Theme

logger = logging.getLogger(__name__)

_ACTIVE_POINTER = "#active"
# The theme row runplan uses for training blocks (Base, Build, Peak, Taper).
_PHASE_ROW = "phase"
_SECONDS_PER_HOUR = 3600


def fetch_active_season_plan(uid: str, plans_table: str, sessions_table: str) -> SeasonPlan | None:
    """Fetch the user's active runplan plan.

    Weekly hours count planned running sessions only: the display compares them
    with hours actually run, and skipped sessions aren't going to happen. The
    plan's ``phase`` theme row becomes the periods; every theme row (that one
    included) becomes themes.

    Args:
        uid: The runplan user id (Cognito ``sub``) that owns the plan.
        plans_table: Name of the DynamoDB plans table.
        sessions_table: Name of the DynamoDB sessions table.

    Returns:
        The active plan, or None if there is nothing to show: no plan is active,
        or it has neither a start date and length nor any session to infer
        them from.

    Raises:
        botocore.exceptions.BotoCoreError: On a connection or credential problem.
        botocore.exceptions.ClientError: If AWS rejects a call (e.g. access denied).
    """
    dynamo = boto3.resource("dynamodb", config=BOTO3_CONFIG)
    plans = dynamo.Table(plans_table)
    pointer = plans.get_item(Key={"uid": uid, "planId": _ACTIVE_POINTER}).get("Item", {})
    plan_id = pointer.get("activePlanId")
    record = plans.get_item(Key={"uid": uid, "planId": plan_id}).get("Item") if plan_id else None
    if record is None:
        logger.info("No active plan in %s", plans_table)
        return None
    logger.info("Using active plan %s (%s)", plan_id, record.get("name", ""))
    sessions = _plan_sessions(dynamo.Table(sessions_table), uid, str(plan_id))
    return _season_plan(record, sessions)


def _plan_sessions(table: Any, uid: str, plan_id: str) -> list[dict[str, Any]]:
    """Every session of the plan that hasn't been deleted, across all query pages."""
    query: dict[str, Any] = {
        "KeyConditionExpression": Key("uid").eq(uid),
        # Deleted sessions linger as tombstones until their TTL expires.
        "FilterExpression": Attr("planId").eq(plan_id)
        & (Attr("deleted").not_exists() | Attr("deleted").eq(False)),
    }
    sessions: list[dict[str, Any]] = []
    while True:
        response = table.query(**query)
        sessions.extend(item["session"] for item in response.get("Items", []))
        if "LastEvaluatedKey" not in response:
            return sessions
        query["ExclusiveStartKey"] = response["LastEvaluatedKey"]


def _steps_seconds(steps: Sequence[Mapping[str, Any]]) -> float:
    """Total seconds of a step list; a repeat's ``between`` runs only between passes."""
    total = 0.0
    for step in steps:
        if step["kind"] == "segment":
            total += float(step["seconds"])
        else:
            count = int(step["count"])
            total += count * _steps_seconds(step["steps"])
            total += (count - 1) * _steps_seconds(step.get("between", []))
    return total


def _monday(day: str) -> date:
    """The Monday of the week containing the ``YYYY-MM-DD`` date."""
    parsed = date.fromisoformat(day)
    return parsed - timedelta(days=parsed.weekday())


def _season_plan(
    record: Mapping[str, Any], sessions: Sequence[Mapping[str, Any]]
) -> SeasonPlan | None:
    runs = [
        (_monday(session["date"]), _steps_seconds(session["steps"]) / _SECONDS_PER_HOUR)
        for session in sessions
        if session["sport"] == "running" and session["status"] == "planned"
    ]
    # Both meta fields are optional in runplan; the sessions fill in whatever's missing.
    meta = record.get("meta", {})
    if "startDate" in meta:
        start = _monday(meta["startDate"])
    elif runs:
        start = min(week for week, _ in runs)
    else:
        return None
    if "weeks" in meta:
        num_weeks = int(meta["weeks"])
    else:
        num_weeks = max(((week - start).days // 7 + 1 for week, _ in runs), default=0)
    if num_weeks <= 0:
        return None

    weekly_hours = [0.0] * num_weeks
    for week, hours in runs:
        index = (week - start).days // 7
        if 0 <= index < num_weeks:
            weekly_hours[index] += hours

    periods: list[Period] = []
    themes: list[Theme] = []
    for row in record.get("themes", []):
        for segment in row.get("segments", []):
            # runplan counts weeks from 1, SeasonPlan from 0.
            first, last = int(segment["fromWeek"]) - 1, int(segment["toWeek"]) - 1
            if row["id"] == _PHASE_ROW:
                periods.append(Period(segment["name"], start_week=first, end_week=last))
            themes.append(Theme(segment["name"], [first <= i <= last for i in range(num_weeks)]))

    return SeasonPlan(
        start_date=start,
        weekly_hours=weekly_hours,
        name=record.get("name", ""),
        periods=periods,
        themes=themes,
    )
