"""Server startup behaviour, with only the AWS/Firebase reads faked."""

import unittest
from unittest.mock import patch

from polar_digital_display.config import load_config
from polar_digital_display.server import create_app

_FETCH_PLAN = "polar_digital_display.training.runplan_store.fetch_active_season_plan"
_FETCH_GOALS = "polar_digital_display.learning.goals_store.fetch_in_progress_goals"
_FETCH_LEARNING = "polar_digital_display.learning.learning_store.fetch_learning_records"


class PartialRefreshFailureTests(unittest.TestCase):
    def _state_status_when_failing(self, failing: str) -> int:
        fakes = {_FETCH_PLAN: None, _FETCH_GOALS: [], _FETCH_LEARNING: []}
        patches = [
            patch(target, side_effect=FileNotFoundError("no key file"))
            if target == failing
            else patch(target, return_value=value)
            for target, value in fakes.items()
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        # Real config loading; use_fixtures=False so the (faked) real reads are used.
        app = create_app(load_config(use_fixtures=True), use_fixtures=False)
        return app.test_client().get("/api/state").status_code

    def test_server_still_starts_when_goals_cannot_be_read(self) -> None:
        self.assertEqual(self._state_status_when_failing(_FETCH_GOALS), 503)

    def test_server_still_starts_when_learning_records_cannot_be_read(self) -> None:
        self.assertEqual(self._state_status_when_failing(_FETCH_LEARNING), 503)


if __name__ == "__main__":
    unittest.main()
