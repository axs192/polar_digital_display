"""Environment-variable configuration, os.getenv-with-defaults style.

Matches polar_plan_sign's plain config pattern -- no new configuration
framework introduced for this hardware swap.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _get_float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


@dataclass(frozen=True)
class Config:
    """All runtime configuration for the display, loaded once at startup."""

    plans_dynamodb_table: str
    sessions_dynamodb_table: str
    actuals_dynamodb_table: str
    runplan_uid: str

    firebase_service_account_path: str
    firebase_uid: str

    refresh_interval_seconds: float
    log_level: str

    host: str
    port: int

    runner_level: str

    # How long the kiosk stays on one screen before rotating to the next
    # (counted from the last swipe/tap). 0 turns automatic rotation off.
    rotation_interval_minutes: float = 40.0

    health_dynamodb_table: str = "runplan-health-metrics"


def load_config(use_fixtures: bool = False) -> Config:
    """Load configuration from environment variables.

    Args:
        use_fixtures: When True (the CLI's `--fixtures` flag), the fields that
            only matter for real AWS/Firebase calls (runplan user id,
            Firebase identifiers) fall back to harmless placeholders
            instead of being required -- fixtures mode never reads them.

    Returns:
        The loaded Config.

    Raises:
        KeyError: If a required environment variable is not set and
            `use_fixtures` is False.
    """
    identity_default = "unused-in-fixtures-mode" if use_fixtures else None

    def _required(name: str) -> str:
        if identity_default is not None:
            return os.getenv(name, identity_default)
        return os.environ[name]

    return Config(
        plans_dynamodb_table=os.getenv("PLANS_DYNAMODB_TABLE", "runplan-plans"),
        sessions_dynamodb_table=os.getenv("SESSIONS_DYNAMODB_TABLE", "runplan-sessions"),
        actuals_dynamodb_table=os.getenv("ACTUALS_DYNAMODB_TABLE", "runplan-exercise-data"),
        runplan_uid=_required("RUNPLAN_UID"),
        firebase_service_account_path=_required("FIREBASE_SERVICE_ACCOUNT_PATH"),
        firebase_uid=_required("FIREBASE_UID"),
        refresh_interval_seconds=_get_float("REFRESH_INTERVAL_SECONDS", 1800),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        host=os.getenv("SERVER_HOST", "127.0.0.1"),
        port=int(os.getenv("SERVER_PORT", "8000")),
        health_dynamodb_table=os.getenv("HEALTH_DYNAMODB_TABLE", "runplan-health-metrics"),
        runner_level=os.getenv("RUNNER_LEVEL", "intermediate"),
        rotation_interval_minutes=_get_float("ROTATION_INTERVAL_MINUTES", 40),
    )
