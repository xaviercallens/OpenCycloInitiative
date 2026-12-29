"""systemd service-notification, with no dependency and no pretence.

The unit this repository installs asked for `WatchdogSec=120` under
`Type=simple`, and nothing in the daemon ever sent a heartbeat. Under
`Type=simple` systemd does not wait for a notification before considering the
service started, but `WatchdogSec` still arms the watchdog: a service that never
calls `sd_notify(WATCHDOG=1)` is killed and restarted every two minutes. On a
bioreactor that is not a safety net, it is a scheduled outage -- and `Restart=`
would hide it, because every restart looks like a successful recovery.

The honest options were to delete the watchdog or to earn it. This module earns
it. It speaks the systemd notification protocol directly over the AF_UNIX
datagram socket named by $NOTIFY_SOCKET, which is a documented, stable interface
-- so no package needs installing on a Jetson or a Pi, and nothing here can fail
to import.

Outside systemd, $NOTIFY_SOCKET is unset and every call is a no-op that returns
False. Tests and desktop runs are unaffected.

Reference: sd_notify(3), and systemd.service(5) under WatchdogSec= and
WATCHDOG_USEC=.
"""
from __future__ import annotations

import logging
import os
import socket
from typing import Optional

logger = logging.getLogger(__name__)

#: systemd sets this to the notification socket path. Absent => not under
#: systemd, or Type= does not use notifications.
_ENV_SOCKET = "NOTIFY_SOCKET"

#: systemd sets this to the watchdog interval in microseconds, and only when a
#: watchdog is armed for this service. The documented contract is to ping at
#: half this interval or better.
_ENV_WATCHDOG_USEC = "WATCHDOG_USEC"
_ENV_WATCHDOG_PID = "WATCHDOG_PID"


def _socket_path() -> Optional[str]:
    path = os.environ.get(_ENV_SOCKET)
    if not path:
        return None
    # A leading '@' means the abstract namespace; the kernel wants a NUL there.
    if path.startswith("@"):
        return "\0" + path[1:]
    return path


def notify(state: str) -> bool:
    """Send one notification to systemd. Returns False when not under systemd.

    Never raises: a supervision channel that can crash the thing it supervises
    is worse than no channel.
    """
    path = _socket_path()
    if path is None:
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_CLOEXEC) as sock:
            sock.connect(path)
            sock.sendall(state.encode("utf-8"))
        return True
    except OSError as exc:  # pragma: no cover - needs a broken socket to reach
        logger.warning("sd_notify(%r) failed: %s", state, exc)
        return False


def ready() -> bool:
    """Tell systemd the daemon has finished initialising and is serving."""
    return notify("READY=1")


def watchdog() -> bool:
    """Send one heartbeat. Call only when the loop is actually healthy."""
    return notify("WATCHDOG=1")


def stopping() -> bool:
    """Tell systemd a clean shutdown is under way, so it stops counting."""
    return notify("STOPPING=1")


def status(text: str) -> bool:
    """Set the one-line status `systemctl status` shows."""
    return notify(f"STATUS={text}")


def watchdog_interval_s() -> Optional[float]:
    """The armed watchdog interval in seconds, or None if no watchdog is armed.

    systemd exports WATCHDOG_USEC to the service it armed. WATCHDOG_PID, when
    set, names the only process allowed to ping -- a forked child must not
    inherit the duty silently.
    """
    raw = os.environ.get(_ENV_WATCHDOG_USEC)
    if not raw:
        return None
    pid = os.environ.get(_ENV_WATCHDOG_PID)
    if pid and pid.strip().isdigit() and int(pid) != os.getpid():
        return None
    try:
        usec = int(raw)
    except ValueError:
        logger.warning("WATCHDOG_USEC=%r is not an integer; ignoring", raw)
        return None
    if usec <= 0:
        return None
    return usec / 1_000_000.0


def watchdog_ping_period_s(safety_factor: float = 2.0) -> Optional[float]:
    """How often to ping: the interval divided by `safety_factor`.

    systemd's own documentation asks for half the interval. Pinging at exactly
    the interval races the deadline on any loop that is merely slow.
    """
    interval = watchdog_interval_s()
    if interval is None:
        return None
    if safety_factor < 1.0:
        raise ValueError("safety_factor must be >= 1.0")
    return interval / safety_factor
