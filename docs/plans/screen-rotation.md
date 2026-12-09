# Timed screen rotation with an on/off toggle

Status: implemented (October 2026).

## Context
Automatic rotation had been removed because it was distracting, so in
practice the kiosk sat on one screen all day. The goal: slow rotation tied to
concentration periods (every 40 minutes by default), an on-screen button to
turn it off, and a different goal / learning record each time rotation lands
on the Goal or Learning screen.

Decisions:
- Default interval 40 minutes, configurable without code changes.
- The timer counts from the last interaction (page load, swipe, button tap),
  not aligned to the wall clock, so a manual swipe isn't immediately undone.
- Only rotation-driven arrivals advance the goal/record; manual swipes keep
  the current one, so swiping back and forth doesn't burn through the list.

## Design (client-side; the server only supplies the interval)

### Config — `src/polar_digital_display/config.py`
- `Config.rotation_interval_minutes: float = 40.0`, loaded from
  `ROTATION_INTERVAL_MINUTES`. `0` disables rotation entirely and hides the
  toggle.

### Page — `server.py`, `templates/index.html`
- `index()` passes `rotation_interval_minutes` to the template, which puts it
  on `<body data-rotation-minutes="...">`.
- A small round toggle button (`#rotation-toggle`, ↻) sits in `#viewport`,
  outside the sliding `#track`, so it appears on every screen.

### Rotation logic — `static/app.js`
- `rotationEnabled` is persisted in `localStorage` (wrapped in try/catch,
  default on) so the choice survives the kiosk's page reloads and reboots.
- `scheduleRotation()` clears and re-arms a `setTimeout` for the interval.
  It runs on load, after a swipe that changes screen, after either Next
  button press, and when the toggle is switched on. Switching off clears it.
- `rotate()` moves to `(current + 1) % screens.length`; landing on the goal
  screen calls `advanceGoal()` (`POST /api/goal/next`), landing on the
  learning screen calls `advanceLearning()` (`POST /api/learning/next`). The
  Next buttons reuse the same two functions.
- Touch/mouse events on the toggle stop propagation so a tap is never read
  as a swipe.

### Styles — `static/style.css`
- `.rotation-toggle`: absolutely positioned bottom-left (clear of the
  top-right clock and the full-width Next buttons), 40px, semi-transparent
  in the button colour; `.off` greys it out with a strike-through.

### Docs/tests
- README documents `ROTATION_INTERVAL_MINUTES` and the toggle.
- `tests/test_config.py` covers the default (40), an override (60), and `0`.

## Verification
- `PYTHONPATH=src uv run python -m unittest discover -s tests` — all pass;
  `ruff check` / `ruff format --check` clean.
- Ran `ROTATION_INTERVAL_MINUTES=0.05` with `--fixtures` and drove it in
  headless Chromium (800x480): screens advanced every ~3s, the goal/record
  position label changed on each arrival, the toggle stopped rotation and
  stayed off across a reload, and re-enabling resumed it. Screenshots
  confirmed the toggle doesn't overlap content on any screen.
