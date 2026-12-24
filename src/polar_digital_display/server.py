"""Flask server: serves the kiosk page and a small JSON API over cached state.

Data refreshes on a background thread on a timer (`REFRESH_INTERVAL_SECONDS`);
Flask's request handlers only ever read/write the small in-memory cache
below (guarded by a lock) -- they never block on a network call themselves.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template
from flask.typing import ResponseReturnValue

from polar_digital_display import navigation, refresh
from polar_digital_display.config import Config
from polar_digital_display.learning import goal_cursor, learning_cursor
from polar_digital_display.learning.goal_models import Goal
from polar_digital_display.learning.learning_models import LearningRecord
from polar_digital_display.presentation import (
    ActivityViewModel,
    GoalViewModel,
    LearningViewModel,
    TrainingViewModel,
    build_goal_view_model,
    build_learning_view_model,
)

logger = logging.getLogger(__name__)

_STATIC_DIR = Path(__file__).parent / "static"
_TEMPLATES_DIR = Path(__file__).parent / "templates"

_REFRESH_TIMEOUT_SECONDS = 45.0
"""Wall-clock cap on one refresh attempt -- see issue #46: BOTO3_CONFIG's
socket timeouts don't bound DNS resolution, so a refresh could still stall
for hours. Run on a daemon thread and give up after this long instead."""

_RETRY_BASE_SECONDS = 30.0
"""First retry delay after a failed/timed-out refresh; doubles each further
consecutive failure, capped at `config.refresh_interval_seconds`. Without
this, a refresh that fails right after a reboot -- the moment issue #46's
class of bug is most likely -- would otherwise wait the full steady-state
interval (30 minutes by default) before trying again."""

_EMPTY_GOAL_VIEW: dict[str, Any] = {
    "title": "",
    "why_label": "",
    "has_update": False,
    "last_check_in_label": "",
    "check_in_needs_attention": False,
    "check_in_encouragement_label": "",
    "estimated_completion_label": "",
}

_EMPTY_LEARNING_VIEW: dict[str, Any] = {
    "title": "",
    "category_label": "",
    "date_label": "",
    "now_what_label": "",
    "has_now_what": False,
}


class _State:
    """In-memory cache shared between the background refresh thread and requests."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.training_view_model: TrainingViewModel | None = None
        self.activity_view_model: ActivityViewModel | None = None
        self.goals: list[Goal] = []
        self.goal_index: int = 0
        self.learning_records: list[LearningRecord] = []
        self.learning_order: list[str] = []
        self.learning_index: int = 0
        self.learning_last_advanced: date | None = None


def _training_dict(view_model: TrainingViewModel) -> dict[str, Any]:
    data = asdict(view_model)
    data["status"] = view_model.status.value
    start = view_model.plan_start_date
    data["plan_start_date"] = start.isoformat() if start is not None else None
    return data


def _goal_dict(state: _State) -> dict[str, Any]:
    """Build the goal screen's JSON payload from the current cache and cursor.

    Must be called with `state.lock` already held.
    """
    goal = goal_cursor.select_goal(state.goals, state.goal_index)
    view_model: GoalViewModel | None = (
        build_goal_view_model(goal, date.today()) if goal is not None else None
    )
    data: dict[str, Any] = asdict(view_model) if view_model is not None else dict(_EMPTY_GOAL_VIEW)
    data["has_goal"] = navigation.has_goal_content(view_model)
    data["goal_index"] = state.goal_index
    data["goal_count"] = len(state.goals)
    data["goal_position_label"] = goal_cursor.goal_position_label(
        state.goal_index, len(state.goals)
    )
    return data


def _learning_dict(state: _State) -> dict[str, Any]:
    """Build the learning screen's JSON payload from the current cache and cursor.

    Must be called with `state.lock` already held.
    """
    record = learning_cursor.select_learning_record(
        state.learning_records, state.learning_order, state.learning_index
    )
    view_model: LearningViewModel | None = (
        build_learning_view_model(record) if record is not None else None
    )
    data: dict[str, Any] = (
        asdict(view_model) if view_model is not None else dict(_EMPTY_LEARNING_VIEW)
    )
    data["has_learning"] = navigation.has_learning_content(view_model)
    data["learning_index"] = state.learning_index
    data["learning_count"] = len(state.learning_records)
    data["learning_position_label"] = learning_cursor.learning_position_label(
        state.learning_index, len(state.learning_records)
    )
    return data


def create_app(config: Config, use_fixtures: bool) -> Flask:
    """Build the Flask app: the static kiosk page, plus a small JSON API.

    Args:
        config: Runtime configuration.
        use_fixtures: When True, serve built-in sample data instead of AWS/Firebase.

    Returns:
        The configured Flask app, ready for `app.run(...)`.
    """
    app = Flask(__name__, static_folder=str(_STATIC_DIR), template_folder=str(_TEMPLATES_DIR))
    state = _State()

    def _fetch_all(result: dict[str, Any]) -> None:
        try:
            # One update, so `result` holds everything or (if any fetch raises) nothing.
            result.update(
                training=refresh.fetch_training_view_model(config, use_fixtures),
                activity=refresh.fetch_activity_view_model(config, use_fixtures),
                goals=refresh.fetch_goals(config, use_fixtures),
                learning=refresh.fetch_learning_records(config, use_fixtures),
            )
        except Exception:
            # Broad on purpose: this is a background refresh boundary talking to
            # DynamoDB/Firestore -- any failure there should be logged and
            # skipped, not crash the refresh thread or leave the server unusable.
            logger.exception("Data refresh failed; keeping the last-fetched state as-is")

    def _refresh_once() -> bool:
        """Run one refresh, bounded by `_REFRESH_TIMEOUT_SECONDS`.

        Returns:
            True if fresh state was fetched and applied, False otherwise.
        """
        result: dict[str, Any] = {}
        # A plain (daemon) thread, not a pool -- see issue #46: some stalls here
        # (DNS resolution ahead of a socket connect) have no client-side timeout
        # at all, so this thread may never finish. A daemon thread can be
        # abandoned for good without blocking process shutdown or future
        # refresh attempts, unlike a reused executor's worker.
        thread = threading.Thread(target=_fetch_all, args=(result,), daemon=True)
        thread.start()
        thread.join(timeout=_REFRESH_TIMEOUT_SECONDS)
        if thread.is_alive():
            logger.error(
                "Data refresh still running after %.0fs (likely a stuck network "
                "call); abandoning it and keeping the last-fetched state as-is",
                _REFRESH_TIMEOUT_SECONDS,
            )
            return False
        if "training" not in result:
            return False
        with state.lock:
            state.training_view_model = result["training"]
            state.activity_view_model = result["activity"]
            state.goals = result["goals"]
            state.goal_index = goal_cursor.clamp_index(state.goal_index, len(result["goals"]))
            state.learning_records = result["learning"]
            (
                state.learning_order,
                state.learning_index,
                state.learning_last_advanced,
            ) = learning_cursor.advance_for_new_day(
                state.learning_order,
                state.learning_index,
                result["learning"],
                state.learning_last_advanced,
                date.today(),
            )
        return True

    def _refresh_loop(consecutive_failures: int) -> None:
        while True:
            if consecutive_failures:
                delay = min(
                    _RETRY_BASE_SECONDS * (2 ** (consecutive_failures - 1)),
                    config.refresh_interval_seconds,
                )
            else:
                delay = config.refresh_interval_seconds
            time.sleep(delay)
            if _refresh_once():
                consecutive_failures = 0
            else:
                consecutive_failures += 1

    initial_failures = 0 if _refresh_once() else 1
    threading.Thread(target=_refresh_loop, args=(initial_failures,), daemon=True).start()

    @app.get("/")
    def index() -> ResponseReturnValue:
        return render_template(
            "index.html", rotation_interval_minutes=config.rotation_interval_minutes
        )

    @app.get("/api/state")
    def api_state() -> ResponseReturnValue:
        with state.lock:
            training_view_model = state.training_view_model
            activity_view_model = state.activity_view_model
            goal_data = _goal_dict(state)
            learning_data = _learning_dict(state)
        # A refresh fills every field or none, so these two are missing together.
        ready = training_view_model is not None and activity_view_model is not None
        payload = {
            "training": _training_dict(training_view_model) if training_view_model else None,
            "activity": asdict(activity_view_model) if activity_view_model else None,
            "goal": goal_data,
            "learning": learning_data,
        }
        return jsonify(payload), 200 if ready else 503

    @app.post("/api/goal/next")
    def api_goal_next() -> ResponseReturnValue:
        with state.lock:
            state.goal_index = goal_cursor.next_index(state.goal_index, len(state.goals))
            goal_data = _goal_dict(state)
        return jsonify(goal_data)

    @app.post("/api/learning/next")
    def api_learning_next() -> ResponseReturnValue:
        with state.lock:
            state.learning_order, state.learning_index = learning_cursor.next_order(
                state.learning_order, state.learning_index, state.learning_records
            )
            learning_data = _learning_dict(state)
        return jsonify(learning_data)

    return app
