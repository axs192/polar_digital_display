"""Config loading for settings with defaults (no AWS/Firebase involved)."""

import os
import unittest
from unittest.mock import patch

from polar_digital_display.config import load_config


class RotationIntervalTests(unittest.TestCase):
    def test_defaults_to_forty_minutes(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ROTATION_INTERVAL_MINUTES", None)
            self.assertEqual(load_config(use_fixtures=True).rotation_interval_minutes, 40.0)

    def test_reads_env_var(self) -> None:
        with patch.dict(os.environ, {"ROTATION_INTERVAL_MINUTES": "60"}):
            self.assertEqual(load_config(use_fixtures=True).rotation_interval_minutes, 60.0)

    def test_zero_disables_rotation(self) -> None:
        with patch.dict(os.environ, {"ROTATION_INTERVAL_MINUTES": "0"}):
            self.assertEqual(load_config(use_fixtures=True).rotation_interval_minutes, 0.0)


class RunplanSettingsTests(unittest.TestCase):
    _REQUIRED = {
        "RUNPLAN_UID": "user-1",
        "FIREBASE_SERVICE_ACCOUNT_PATH": "key.json",
        "FIREBASE_UID": "fb-1",
    }

    def test_table_names_default_to_runplans(self) -> None:
        with patch.dict(os.environ, self._REQUIRED, clear=True):
            config = load_config()
        self.assertEqual(config.runplan_uid, "user-1")
        self.assertEqual(config.plans_dynamodb_table, "runplan-plans")
        self.assertEqual(config.sessions_dynamodb_table, "runplan-sessions")
        self.assertEqual(config.actuals_dynamodb_table, "runplan-exercise-data")

    def test_runplan_uid_is_required(self) -> None:
        env = {k: v for k, v in self._REQUIRED.items() if k != "RUNPLAN_UID"}
        with patch.dict(os.environ, env, clear=True), self.assertRaises(KeyError):
            load_config()
