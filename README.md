# polar_digital_display

A desk touchscreen display showing this week's training progress and a
goal-of-the-day, on a Waveshare 4.3" DSI capacitive-touch LCD (800x480)
attached to a Raspberry Pi.

Sibling project to `polar_plan_sign` (an RGB LED matrix sign with the same two
screens), rebuilt for a real color touchscreen: swipe between screens, and
press an on-screen "Next" button to cycle through goals/learning records.

## Architecture

A small local Flask server (`server.py`) fetches training/goal data on a
background timer and serves a single-page HTML/CSS/JS kiosk UI over HTTP. A
browser (`chromium --kiosk` on the Pi) points at that local server. This
replaced an initial Kivy-based UI, which hit an unresolved rendering bug
specific to this Pi 3B+'s old Mesa VC4 driver (widgets simply failed to draw
under certain property-update patterns, confirmed via a long on-device
bisection) -- Chromium's far more battle-tested rendering stack sidesteps
that whole class of problem. All the data-layer code (`training/`,
`learning/`, `presentation.py`, `coaching.py`, `config.py`) is unchanged by
that switch; only the UI layer was rebuilt.

- `refresh.py` -- fetches the season plan/actuals/goals and builds view
  models (ported straight from the old Kivy app's orchestration layer).
- `server.py` -- Flask app; a background thread refreshes an in-memory cache
  every `REFRESH_INTERVAL_SECONDS`, and two endpoints (`/api/state`,
  `POST /api/goal/next`) serve/mutate it. Binds to `127.0.0.1` by default
  -- it's for the local kiosk browser, not exposed on the network.
- `templates/index.html`, `static/style.css`, `static/app.js` -- the kiosk
  page itself: swipe handling, the live clock, and polling `/api/state`
  are all plain client-side JS, no build step/framework.
- Slow automatic rotation: after `ROTATION_INTERVAL_MINUTES` (default 40,
  to match a concentration block; `0` turns it off) without a swipe or tap,
  the page moves to the next screen. Landing on the goal or learning screen
  this way also shows the next goal/record (manual swipes don't advance
  them). The small round button in the bottom-left corner pauses/resumes
  rotation; the choice is remembered in the browser across reloads.

## Screens

- **This week** -- target hours, hours actually run, a progress bar, hours
  remaining (or "GOAL MET"), and a short rule-based coaching message
  (`coaching.py`) classifying pace as ahead/on-track/behind.
- **Activity score** -- the last seven days' scores (today included) above a
  ring showing their total, full at 100. A day with no data shows a dash and
  counts as 0. runplan works the scores out; this screen only reads them. The
  layout is modelled on the Mia Health app (see
  [`THIRD-PARTY.md`](THIRD-PARTY.md)).
- **Goal of the day** -- one in-progress goal's title, its stated *why*, how
  long ago it was last updated (flagged as stale past two weeks) with the
  latest progress note, date set, abbreviated timeframe, and an obstacle
  callout, with a **New Goal** button that cycles to the next in-progress
  goal (stable order, wraps around) and a dot indicator showing position
  among all goals.
- **Learning recap** -- one learning record's title, category, date set, and
  (if present) its "Now What" takeaway -- not the full What/So What/Now What
  write-up, which is too long for the screen. A **Next** button cycles through
  records (newest-first, wraps around) with a dot indicator showing position.

Swipe left/right anywhere on screen to switch between them. Any screen taller
than the panel scrolls vertically, so a long goal/record is never stuck
out of reach below the fold.

## Data sources

- **runplan** (DynamoDB, AWS account `runplan-dev`, `eu-west-2`) -- the active
  training plan and its sessions (weekly target hours are added up from the
  planned running sessions), completed-run hours, and daily activity scores. Activating a different
  plan in runplan switches the display on its next refresh.
- **Firestore** -- in-progress goals from `users/{uid}/goals`, and learning
  records from `users/{uid}/learning`.

## Third-party notices

See [`THIRD-PARTY.md`](THIRD-PARTY.md).

## Setting up and running it

**[`docs/runbook.md`](docs/runbook.md)** covers AWS access, setting up the Pi,
making it safe to switch off at the mains, updating it, and troubleshooting.
`lessons_learnt.md` records the problems behind those choices.

The Pi's SD card runs read-only, so merging to `main` does not deploy: updates
are pulled on the Pi in maintenance mode (runbook, Part 8).

## Making changes

Two long-lived branches, both protected: changes only arrive by pull request,
and only once the `test` check has passed.

- `dev` -- where work lands. Branch from it (`feat/...`, `fix/...`,
  `chore/...`), open a PR into `dev`, and squash-merge.
- `main` -- what the Pi runs. To release, open a PR from `dev` into `main` and
  merge it with a **merge commit** (squashing would make the two branches
  drift apart).

## Development

```bash
uv sync
cp .env.example .env   # fill in real values, or skip entirely for --fixtures
uv run python -m unittest discover -s tests
uv run ruff check
uv run ruff format --check
uv run mypy
uv run bandit -c pyproject.toml -r src
```

Run against sample data (no AWS/Firebase credentials needed) and open
`http://127.0.0.1:8000/` in any browser -- resize the window to ~800x480 to
match the real panel, mouse-drag acts as a swipe:

```bash
uv run python -m polar_digital_display --fixtures
```
