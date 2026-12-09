"""Shared boto3 client config for this project's AWS-boundary modules.

Bounds connect/read time so a network stall (unreachable endpoint, DNS hang,
IMDS probe with no route, etc.) fails fast instead of blocking indefinitely.

See issue #26: on-device logs showed the one-time startup refresh's `now`
(captured immediately before `boto3.client("s3")` was constructed) frozen at
the exact moment that construction call began, with the very next line of
code -- an unrelated `logger.info` with no network I/O of its own -- not
executing until ~36 hours later. With no client timeout configured, a single
stuck network call blocked `_refresh_once()` (and therefore Flask startup
itself, since it's called synchronously before `app.run()`) for the entire
outage; the refresh that eventually succeeded then queried DynamoDB with a
`now` from *before* the stall, silently excluding everything that happened
during it. A bounded timeout turns that into a fast, loggable failure that
the existing broad `except Exception` in `server._refresh_once` already
handles correctly.

See issue #46 for why that fix was incomplete: on a real overnight-outage
reboot, the plan fetch (then an S3 `get_object`) still stalled
for ~12 hours despite this Config, because `connect_timeout`/`read_timeout`
bound the TCP connect/read once a socket exists -- not the `getaddrinfo()`
DNS resolution that precedes it, which has no client-side deadline here.
`now` being captured downstream of that stall (fixed in `refresh.py`) and a
hard wall-clock watchdog around the whole refresh (`server._refresh_once`)
are the actual fixes for the unbounded-stall class; this Config still helps
once a socket exists, so it stays.

`AWS_EC2_METADATA_DISABLED` is set here (before any boto3 client anywhere in
this project can be constructed, since every AWS-boundary module imports
this one first) because this project only ever authenticates with env-var
credentials -- there's no reason for botocore's credential chain to ever
probe the EC2 instance-metadata endpoint, which is itself a possible source
of exactly this kind of unbounded stall on a non-EC2 host with no route to
169.254.169.254.
"""

from __future__ import annotations

import os

from botocore.config import Config

os.environ.setdefault("AWS_EC2_METADATA_DISABLED", "true")

BOTO3_CONFIG = Config(connect_timeout=5, read_timeout=10, retries={"max_attempts": 2})
