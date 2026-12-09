"""Command-line entrypoint: parses args, loads config, and runs the Flask server."""

from __future__ import annotations

import argparse
import logging

from polar_digital_display.config import load_config
from polar_digital_display.server import create_app


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="polar_digital_display")
    parser.add_argument(
        "--fixtures", action="store_true", help="Use built-in sample data instead of AWS/Firebase"
    )
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint: `python -m polar_digital_display [--fixtures]`.

    Serves the kiosk page over HTTP; point a browser (e.g. `chromium --kiosk`)
    at ``http://<host>:<port>/`` to display it.
    """
    args = _parse_args(argv)
    logging.basicConfig(
        level=args.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    config = load_config(use_fixtures=args.fixtures)
    app = create_app(config, use_fixtures=args.fixtures)
    app.run(host=config.host, port=config.port)
