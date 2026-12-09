# Lessons Learnt: polar_digital_display on a Pi 3B+ + Waveshare DSI touchscreen

Postmortem from building and deploying `polar_digital_display` for the first
time. Grouped by root cause, not chronology.

## Contents
1. [Kivy silently fails to render on this Pi's old Mesa VC4 driver](#1-kivy-silently-fails-to-render-on-this-pis-old-mesa-vc4-driver)
2. [Kivy hijacks `sys.argv` before your own argparse gets it](#2-kivy-hijacks-sysargv-before-your-own-argparse-gets-it)
3. [Cold-boot AWS calls fail: no RTC means the clock isn't synced yet](#3-cold-boot-aws-calls-fail-no-rtc-means-the-clock-isnt-synced-yet)
4. [`--fixtures` mode silently still hit real DynamoDB](#4---fixtures-mode-silently-still-hit-real-dynamodb)
5. [Intermittent backlight flicker: diagnosis method and current status](#5-intermittent-backlight-flicker-diagnosis-method-and-current-status)
6. [The issue #26 timeout fix didn't cover DNS resolution -- a frozen `now` recurred](#6-the-issue-26-timeout-fix-didnt-cover-dns-resolution----a-frozen-now-recurred)
7. [Switching off at the mains corrupted the SD card](#7-switching-off-at-the-mains-corrupted-the-sd-card)

---

## 1. Kivy silently fails to render on this Pi's old Mesa VC4 driver

**What broke:** The original UI was built in Kivy (`Window.fullscreen`, custom
`Screen` subclasses, a `.kv` widget tree). It rendered *perfectly* on an x86
dev machine. On the actual Pi 3B+ (Mesa VC4 driver reporting OpenGL 2.1
compatibility profile / GLSL 1.20, not real GLES2), the screen came up
completely black -- no crash, no exception, no error in the log at any log
level, just nothing drawn.

**Root cause never fully pinned down.** What was conclusively ruled out via a
long on-device bisection (isolated single-widget repros, screenshotted via
`Window.screenshot()` since there was no way to look at the panel remotely):
plain widgets + `canvas.before` + `BoxLayout` + `Label` all rendered fine in
isolation; hardcoded static content rendered fine; a `RoundedRectangle` in
isolation rendered fine; a `BooleanProperty`-driven `opacity` toggle changing
*after* initial render, in isolation, rendered fine. But the *real* app's own
`TrainingScreen` class, populated via its real `apply_view_model()` call --
even reduced to the bare minimum of properties -- reliably went black. The
one thing that reliably reproduced it in isolation was
`Window.fullscreen = "auto"`, which is itself unnecessary under SDL2's
`kmsdrm` backend (there's no windowing system to make "fullscreen"
meaningful there in the first place) -- removing that call fixed some but
not all repros, so there's likely a second contributing factor never
isolated.

**Decision: abandon Kivy, rebuild in HTML/CSS/JS + Chromium instead.** Given
the bug was narrow, driver-specific, and not converging after a long
bisection, and Chromium's rendering stack is far more battle-tested across
quirky embedded GPU drivers, switching UI frameworks was less total effort
than continuing to chase it. This is why the project now runs a local Flask
server + a static HTML/CSS/JS page in `chromium --kiosk`, rather than Kivy.
None of the pure-Python data layer (`training/`, `learning/`,
`presentation.py`, `coaching.py`) needed to change for this switch.

**Rule for next time:** if a Kivy app renders correctly on x86 but goes
silently blank on an old/embedded GPU (especially anything reporting a
desktop-GL compatibility profile rather than real GLES), don't assume it's
fixable by iterating on your own widget code -- budget time to consider a
different rendering stack (a browser, in particular) rather than open-ended
bisection against undocumented driver behavior.

## 2. Kivy hijacks `sys.argv` before your own argparse gets it

**What broke:** `python -m polar_digital_display --fixtures --windowed`
failed with `option --fixtures not recognized`, followed by Kivy's own
`--help` text -- even though the code's own `argparse.ArgumentParser` should
have owned those flags.

**Root cause:** Kivy parses `sys.argv` itself at import time (looking for its
*own* flags like `-w`/`--windowed`, which collided with ours), unless
`KIVY_NO_ARGS=1` is set in the environment *before* `kivy` is first imported.

**Fix:** `os.environ.setdefault("KIVY_NO_ARGS", "1")` at the very top of the
entrypoint, before importing anything that imports Kivy. (Moot now that the
UI is Chromium-based, but worth remembering for any future Kivy work.)

## 3. Cold-boot AWS calls fail: no RTC means the clock isn't synced yet

**What broke:** After a full reboot, the kiosk page loaded fine but showed no
data at all (`/api/state` returned `"training": null"`, `"goal_count": 0`)
until the next scheduled 30-minute refresh, or a manual service restart.

**Root cause:** This Pi has no battery-backed RTC (`timedatectl` shows
`RTC time: n/a`), so the system clock is wrong on every cold boot until
`systemd-timesyncd` completes its first NTP sync. The backend's systemd unit
only declared `After=network-online.target`, so it started -- and made its
first AWS SigV4-signed DynamoDB call -- before the clock had actually synced.
AWS correctly rejected the signature:
`InvalidSignatureException: Signature expired: ... is now earlier than ...`.
That failed fetch got cached as empty state, with nothing scheduled to retry
it for the next 30 minutes.

**Fix:** add `After=time-sync.target` / `Wants=time-sync.target` to the
service's `[Unit]` section, alongside `network-online.target` -- confirmed
fixed by restarting the service once `timedatectl` showed
`System clock synchronized: yes`.

**Rule for next time:** any systemd service on a Pi (or any RTC-less board)
that makes signed API calls (AWS, or anything else time-sensitive) on
startup needs `After=time-sync.target`, not just network -- being on the
network doesn't mean the clock is right yet.

## 4. `--fixtures` mode silently still hit real DynamoDB

**What broke:** Screenshotting the app locally with `--fixtures` produced
real `botocore`/`boto3` debug log lines and a live DynamoDB request in the
verbose output -- `--fixtures` is documented (and was intended) to need no
AWS/Firebase credentials at all.

**Root cause:** the training-data orchestration function faked the season
*plan* fetch (S3) under `--fixtures`, but unconditionally still called
`actuals_store.actual_hours_this_week()` (real DynamoDB) regardless of the
flag -- inherited from copying the equivalent (equally-buggy) logic in
`polar_plan_sign`'s own `cli.py`.

**Fix:** gate the actuals fetch on `use_fixtures` too, returning a small
hardcoded sample value (`_SAMPLE_ACTUAL_HR`) instead. Worth checking the
sibling project for the same bug if it's ever revisited.

## 5. Intermittent backlight flicker: diagnosis method and resolution

**What happened:** the panel intermittently flickers (a white line),
worse at higher backlight brightness and on busier/more-text screens.

**Diagnostic method, in order** (each step ruled something out before moving
to the next):
1. `vcgencmd get_throttled` stayed `0x0` throughout (including under
   sustained load) -- not SoC undervoltage or thermal throttling.
2. `xset q` confirmed screen blanking/DPMS was genuinely disabled, and the
   backlight brightness (`/sys/class/backlight/10-0045/brightness`) was
   stable, not being modulated by anything.
3. Forced Chromium to pure software rendering
   (`--disable-gpu --disable-gpu-compositing`) -- flicker persisted
   identically, ruling out the GPU/compositor/driver as the cause.
4. Pointed the kiosk at a trivial static `data:` URL (solid color, zero JS,
   zero app code running) -- flicker *still* occurred, ruling out the app's
   own code/polling/rendering entirely.
5. Lowering backlight brightness (`echo <n> | tee
   /sys/class/backlight/10-0045/brightness` -- no sudo needed, the user is
   in the `video` group) made it progressively better, though not fully
   gone even at the lowest register value (`0`) -- and the panel is still
   clearly readable at `0`, meaning some current still flows even there.
6. Confirmed no software is actively touching the backlight in real time:
   `systemd-backlight@backlight:10-0045.service` only runs once at boot
   (load) and once at shutdown (save) -- not a live process. No cron/timers
   touch it either.

**Working theory at the time (wrong):** a marginal DSI ribbon cable/connector.
Current draw (from backlight PWM duty cycle, *and* from GPU/memory-bus
activity when rendering more content) scales with both brightness and
content complexity, and a marginal connector's contact resistance shows
worse symptoms under higher current -- this fit every observation above,
but turned out not to be the actual cause. This is a good example of a
plausible-sounding theory that fit all the evidence gathered *so far*
without being right -- ruling out software/GPU/thermal causes narrowed
things to "hardware", but not correctly to *which* piece of hardware.

**Actual root cause:** the Pi 3B+ was never loading the panel's dedicated KMS
overlay. `display_auto_detect=1` in `/boot/firmware/config.txt` is present
in the stock Raspberry Pi OS image but commented out by default -- so
nothing was auto-detecting the panel and applying its correct timings, and
the panel was running on default/fallback timings close enough to work but
not quite right, which manifested as the flicker.

**Fix:** add `dtoverlay=vc4-kms-dsi-waveshare-800x480` to
`/boot/firmware/config.txt` (under `[all]`, alongside the existing
`dtoverlay=vc4-kms-v3d`), then reboot. Confirmed fixed on-device -- flicker
gone, and the backlight-brightness-at-0 workaround is no longer needed.

**Rule for next time:** when a Waveshare (or similarly semi-supported)
DSI/CSI panel misbehaves in a way that looks electrical (flicker, tearing,
wrong colors), check for a panel-specific `dtoverlay=` entry before
suspecting the physical cable/connector -- `display_auto_detect=1` being
commented out by default on stock Raspberry Pi OS means auto-detection
often silently isn't active even when the panel still basically works.

## 6. The issue #26 timeout fix didn't cover DNS resolution -- a frozen `now` recurred

**What broke (issue #46):** after an overnight power outage, a run completed
while the device was off didn't show up in the current week's total once
the device came back online -- even well after boot.

**Root cause:** on-device logs (`journalctl -u polar-digital-display.service`)
showed the service start and reach `NetworkManager` `CONNECTED_GLOBAL` within
seconds of boot, but the season-plan S3 `get_object` call (the first network
call in the startup refresh) didn't actually complete until **~12 hours**
later -- `botocore.credentials: Found credentials...` logged at boot, and
the very next line, `Fetching training plan from s3://...`, not logging
until the next morning. `BOTO3_CONFIG`'s `connect_timeout=5`/`read_timeout=10`
(added for issue #26) never fired, because those bound the TCP connect/read
*after* a socket exists -- not the `getaddrinfo()` DNS resolution that
precedes it, which has no timeout of its own here. Because
`fetch_training_view_model()` captured `now = datetime.now()` once, before
that stalled S3 call, the DynamoDB actuals query that ran a second after the
S3 fetch finally returned reused that ~12-hour-stale `now` as its upper
bound -- silently excluding the entire outage window, offline run included.
Same failure *class* as issue #26 (frozen `now` from a stuck startup network
call); the earlier fix narrowed it but didn't close it, since it addressed a
different stall (an unbounded socket) than this one (unbounded DNS lookup).

**Fix:**
- `now` for the actuals query is now captured immediately before that query
  (`refresh._resolve_current_week`), *after* the S3 plan fetch has already
  returned -- so a stall anywhere upstream can no longer poison it.
- `server._refresh_once` now runs the whole fetch on a daemon thread with a
  hard `_REFRESH_TIMEOUT_SECONDS` (45s) join timeout, so no matter which
  call stalls or why, a refresh either finishes or is abandoned -- it can no
  longer block Flask startup (or a scheduled refresh) indefinitely.
- A failed/timed-out refresh now retries with short backoff (30s, 60s,
  120s, ... capped at `REFRESH_INTERVAL_SECONDS`) instead of waiting the
  full 30-minute steady-state interval -- most relevant right after a
  reboot, when this class of bug is most likely to hit.
- `AWS_EC2_METADATA_DISABLED=true` is now set by `aws_client.py` before any
  boto3 client in this project can be constructed, since credentials here
  are always env-var based -- one less thing that can probe the network
  during credential resolution.

**Rule for next time:** a client library's configured timeout only bounds
what it actually wraps -- `botocore`'s `connect_timeout` does not cover DNS
resolution. Don't trust a "bounded timeout" fix to close an entire stall
class without checking exactly which phase of the call it bounds; when in
doubt, wrap the *whole* call in an external wall-clock deadline (a daemon
thread with a join timeout, here) rather than layering more
library-specific config options. And never let a value captured once at the
top of a multi-network-call function silently age across calls it wasn't
measured for -- capture it fresh immediately before the specific call it bounds.

## 7. Switching off at the mains corrupted the SD card

**What broke:** the Pi was switched off at the mains and its SD card was
corrupted.

**Root cause:** the filesystem was writable, and logs (journald, Docker's
container logs and health-check state) and system housekeeping write to it at
any moment. A power cut mid-write corrupts it. The app itself keeps no state,
so none of those writes were needed.

**Fix:** logs in RAM and a read-only root filesystem (`raspi-config` overlay),
see `docs/runbook.md` Part 7. Docker was dropped for a plain systemd service:
it doesn't run normally on an overlay root, and images pulled into the RAM layer
would vanish at reboot. The cost is that merges no longer deploy by themselves.

**Rule for next time:** an appliance that gets switched off at the mains must
not write to its SD card while running.
