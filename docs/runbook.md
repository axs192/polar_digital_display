# Runbook: set up and run polar_digital_display

Follow Parts 1–7 in order the first time. Parts 8–9 are for afterwards.

**What you're building:** a Raspberry Pi 3B+ with a Waveshare 4.3" touchscreen showing this
week's training (from the active plan in runplan), a goal and a learning recap. In Part 7 the
SD card is made **read-only**, so switching it off at the mains can't corrupt it.

| | |
|---|---|
| AWS account | `runplan-dev`, region `eu-west-2` |
| AWS identity on the Pi | IAM user `rpi-digital-display`, read-only |
| Tables read | `runplan-plans`, `runplan-sessions`, `runplan-exercise-data` |
| Firebase | goals and learning records |
| Pi | SSH alias `polar-digital-display`, user `axs192` |
| Code on the Pi | `~/polar_digital_display` (a clone of this repo) |
| Settings and keys on the Pi | `/etc/polar-digital-display/` (outside the clone) |

Commands marked *(laptop)* run on your laptop from this repo; *(pi)* run on the Pi.
The repo is **public**: never put real keys, account ids or user ids into a commit, an
issue or this file.

---

## Part 1. AWS access *(laptop)*

The `runplan-dev` CLI profile is an assumed admin role, which can't be used on the Pi, so the
Pi gets its own IAM user that can only read the four tables
([`deploy/iam-policy.json`](../deploy/iam-policy.json)).

```bash
aws iam create-user --user-name rpi-digital-display --profile runplan-dev

# The policy file has an <account-id> placeholder; fill it in as it's uploaded.
ACCOUNT_ID=$(aws sts get-caller-identity --profile runplan-dev --query Account --output text)
aws iam put-user-policy --user-name rpi-digital-display --policy-name read-runplan \
  --policy-document "$(sed "s/<account-id>/$ACCOUNT_ID/g" deploy/iam-policy.json)" \
  --profile runplan-dev

# Shows the secret once. Keep it to hand until Part 5.
aws iam create-access-key --user-name rpi-digital-display --profile runplan-dev
```

Find your `RUNPLAN_UID` (the owner of the active plan):

```bash
aws dynamodb scan --table-name runplan-plans \
  --filter-expression 'planId = :p' \
  --expression-attribute-values '{":p":{"S":"#active"}}' \
  --query 'Items[].uid.S' --output text \
  --profile runplan-dev --region eu-west-2
```

If this prints nothing, no plan is active: activate one in runplan.

You also need `FIREBASE_UID` (it's in your laptop's old `.env`) and the Firebase key at
`secrets/firebase-service-account.json`.

## Part 2. Flash the SD card *(laptop)*

Don't trust a card that has been corrupted; use a new one if you can (A1/A2, known brand).

1. In Raspberry Pi Imager choose **Raspberry Pi OS Lite (64-bit)**. In its settings set
   hostname `polar-digital-display`, user `axs192`, your Wi-Fi, and enable SSH.
2. Boot the Pi, then set up key login. Check the `polar-digital-display` alias in
   `~/.ssh/config` points at the Pi's current address.

```bash
ssh-keygen -R <pi-ip>                     # forget the old card's host key
ssh-copy-id polar-digital-display
ssh polar-digital-display
```

## Part 3. Prepare the Pi *(pi)*

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git curl chromium xserver-xorg xinit x11-xserver-utils unclutter
sudo timedatectl set-timezone Europe/London     # decides what "today" and "this week" are
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Tell the Pi about the screen. In `/boot/firmware/config.txt` (`sudoedit`), under `[all]`:

```
dtoverlay=vc4-kms-v3d
dtoverlay=vc4-kms-dsi-waveshare-800x480
```

Without the second line the screen may work but flickers. Then `sudo reboot`.

## Part 4. Install the code *(pi)*

The repo is public, so no GitHub login or key is needed. The Pi runs the `main` branch.

```bash
git clone https://github.com/axs192/polar_digital_display.git ~/polar_digital_display
cd ~/polar_digital_display
uv sync --no-dev --compile-bytecode
```

## Part 5. Settings and keys

```bash
# (pi)
sudo install -d -m 0750 -o root -g "$USER" /etc/polar-digital-display
sudo install -m 0640 -o root -g "$USER" ~/polar_digital_display/.env.example \
  /etc/polar-digital-display/env
sudoedit /etc/polar-digital-display/env
```

Set these (the rest can stay as they are):

| Variable | Value |
|---|---|
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | The key from Part 1 |
| `RUNPLAN_UID` | From Part 1 |
| `FIREBASE_UID` | Your Firebase uid |
| `FIREBASE_SERVICE_ACCOUNT_PATH` | `/etc/polar-digital-display/firebase-service-account.json` |

Copy the Firebase key across:

```bash
# (laptop)
scp secrets/firebase-service-account.json polar-digital-display:/tmp/
ssh -t polar-digital-display 'sudo install -m 0640 -o root -g axs192 \
  /tmp/firebase-service-account.json /etc/polar-digital-display/ \
  && rm /tmp/firebase-service-account.json'
```

## Part 6. Start the app and the kiosk *(pi)*

```bash
cd ~/polar_digital_display

# Backend service. time-wait-sync makes it wait for the correct time after boot.
sudo cp deploy/polar-digital-display.service /etc/systemd/system/
sudo systemctl enable systemd-time-wait-sync.service
sudo systemctl daemon-reload
sudo systemctl enable --now polar-digital-display

journalctl -u polar-digital-display -f      # expect "Using active plan ...", no tracebacks
```

```bash
# Kiosk: log in automatically on the screen and open Chromium full-screen.
install -m 0644 deploy/xinitrc ~/.xinitrc
install -m 0644 deploy/bash_profile ~/.bash_profile
sudo install -D -m 0644 deploy/autologin.conf \
  /etc/systemd/system/getty@tty1.service.d/autologin.conf
sudo reboot
```

The screen should come up showing this week's training. Check the planned hours against the
runplan Planner, and swipe through all four screens. **Don't start Part 7 until this works.**

## Part 7. Make it safe to switch off at the mains *(pi)*

A power cut while the SD card is being written can corrupt it. So: keep logs in RAM, then make
the whole card read-only, with any writes going to a temporary layer in RAM.

```bash
cd ~/polar_digital_display
sudo install -D -m 0644 deploy/journald-volatile.conf /etc/systemd/journald.conf.d/volatile.conf
sudo systemctl restart systemd-journald
sudo rm -rf /var/log/journal

sudo raspi-config nonint do_overlayfs 0     # root filesystem read-only (takes a few minutes)
sudo raspi-config nonint do_boot_ro 0       # boot partition read-only
sudo reboot
```

(`raspi-config nonint`: `0` turns a setting on, `1` turns it off.)

Check after the reboot:

```bash
findmnt /                                   # FSTYPE must be "overlay"
findmnt /boot/firmware                      # OPTIONS must start with "ro"
swapon --show                               # nothing, or only zram (never a file on the card)
systemctl status polar-digital-display      # active (running)
```

Then test it: pull the plug and plug it back in several times, including during the first
minute of boot. It should come back by itself every time.

### If `/` still says `ext4`

Compare `uname -r` with the versions in `ls /boot/initrd.img-*`. If the running kernel isn't
one of them (for example it ends `-v8+`, which is what `rpi-update` installs), the read-only
layer can't load and the Pi quietly starts up writable. Put the standard kernel back, using
the `-v8` version from that `ls` as `<version>`:

```bash
sudo mount -o remount,rw /boot/firmware
sudo apt update
sudo apt install --reinstall -y raspi-firmware linux-image-<version>
cmp /boot/firmware/kernel8.img /boot/vmlinuz-<version> && echo "kernel OK"
sudo reboot                                  # only if it printed "kernel OK"
```

Never run `rpi-update` on this Pi.

---

## Part 8. Day-to-day

| Task | Command *(pi)* |
|---|---|
| Is it running? | `systemctl status polar-digital-display` |
| Logs | `journalctl -u polar-digital-display -f` |
| Fetch fresh data now | `sudo systemctl restart polar-digital-display` |
| Restart the browser | `sudo systemctl restart getty@tty1` |
| Is the card protected? | `findmnt /` (`overlay` = yes) |

**Changing your training plan needs nothing on the Pi.** Activate it in runplan; the display
picks it up within 30 minutes.

### Maintenance mode: update the code, settings or keys

While the card is read-only, any change you make is lost at the next reboot. Merging to `main`
does **not** update the Pi. Code changes go through `dev` into `main` on GitHub first (see the
README), then:

```bash
# 1. Make the card writable (pi)
sudo mount -o remount,rw /boot/firmware
sudo raspi-config nonint do_overlayfs 1
sudo reboot
```

```bash
# 2. Make the change (pi)
findmnt /                                   # must NOT say overlay
cd ~/polar_digital_display && git pull --ff-only && uv sync --no-dev --compile-bytecode
#    settings or keys:  sudoedit /etc/polar-digital-display/env
#    changed files in deploy/:  redo the matching install command from Part 6 or 7
sudo systemctl restart polar-digital-display
journalctl -u polar-digital-display -n 50
```

```bash
# 3. Protect the card again (pi)
sudo mount -o remount,rw /boot/firmware
sudo raspi-config nonint do_overlayfs 0
sudo raspi-config nonint do_boot_ro 0
sudo reboot
```

Don't leave it in maintenance mode: until step 3, switching off at the mains can corrupt the
card.

### Rotate the AWS key

Create a new key (`aws iam create-access-key`, as in Part 1), put it in the env file using
maintenance mode, check the display updates, then remove the old one:
`aws iam delete-access-key --user-name rpi-digital-display --access-key-id <old-id> --profile runplan-dev`.

## Part 9. Troubleshooting

Logs are in RAM, so read them **before** you power-cycle.

| Symptom | Likely cause | What to do |
|---|---|---|
| "No active plan" | No plan is active in runplan, or wrong `RUNPLAN_UID` | Activate a plan; check the uid (Part 1) |
| No data at all | AWS or Firebase refused or unreachable | `journalctl -u polar-digital-display -n 100`. `AccessDenied`: IAM policy (Part 1). `UnrecognizedClient`: wrong key. It retries by itself after network faults. |
| `Signature expired` in the log, or the service never starts | Clock not synced (no battery clock, and a read-only card can't save the time) | `timedatectl` should say `System clock synchronized: yes`. Check Wi-Fi. |
| Hours done is 0 but you've run | The run hasn't reached runplan | Check it appears in runplan; sync your watch there |
| Screen lit but empty | Chromium started but never loaded the page | `sudo systemctl restart getty@tty1` |
| Touch does nothing | Touch controller wedged | Full power cycle (restarting software doesn't fix it) |
| Screen flickers | Screen overlay missing | Part 3, `config.txt` |
| A change you made has vanished | The card is read-only | Use maintenance mode (Part 8) |
| SD card corrupted again | Left in maintenance mode, or a bad card | Reflash (Part 2) and redo Parts 3–7 |

## Settings reference

All in `/etc/polar-digital-display/env`.

| Variable | Default | Purpose |
|---|---|---|
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | required | The `rpi-digital-display` key |
| `AWS_DEFAULT_REGION` | required | `eu-west-2` |
| `RUNPLAN_UID` | required | Your runplan user id |
| `PLANS_DYNAMODB_TABLE` | `runplan-plans` | Plans and the active-plan pointer |
| `SESSIONS_DYNAMODB_TABLE` | `runplan-sessions` | The plan's sessions |
| `ACTUALS_DYNAMODB_TABLE` | `runplan-exercise-data` | Completed exercises |
| `HEALTH_DYNAMODB_TABLE` | `runplan-health-metrics` | Daily activity scores |
| `FIREBASE_SERVICE_ACCOUNT_PATH`, `FIREBASE_UID` | required | Goals and learning records |
| `REFRESH_INTERVAL_SECONDS` | `1800` | How often data is re-fetched |
| `ROTATION_INTERVAL_MINUTES` | `40` | Minutes before moving to the next screen; `0` = off |
| `RUNNER_LEVEL` | `intermediate` | `beginner`, `intermediate`, `advanced` or `pro` |
| `SERVER_HOST`, `SERVER_PORT` | `127.0.0.1`, `8000` | Leave as is |
