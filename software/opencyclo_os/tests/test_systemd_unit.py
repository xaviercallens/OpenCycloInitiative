"""The unit must not arm a watchdog the daemon cannot feed.

`deploy/setup.sh` wrote a unit with `WatchdogSec=120` under `Type=simple`, and
no part of this repository ever sent a heartbeat. systemd arms the watchdog
regardless of Type, so that unit killed and restarted the reactor control daemon
every two minutes, indefinitely -- and `Restart=on-failure` hid it, because from
the outside each restart looks like a successful recovery from a crash.

These tests pin the three properties that mistake needed: the Type, the
heartbeat, and the condition under which the heartbeat is withheld. The last one
matters most. A heartbeat that fires whenever the process is alive certifies a
daemon whose pH-stat task has died as healthy, which is worse than no watchdog.
"""
import os
import re
import socket
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SETUP_SH = HERE.parent / "deploy" / "setup.sh"


@pytest.fixture(scope="module")
def unit_text():
    """The unit file body as setup.sh writes it."""
    text = SETUP_SH.read_text(encoding="utf-8")
    m = re.search(r'cat > "/etc/systemd/system/\$\{SERVICE_NAME\}" << EOF\n(.*?)\nEOF\n',
                  text, re.DOTALL)
    assert m, "could not find the systemd unit heredoc in setup.sh"
    return m.group(1)


def _directive(unit_text, key):
    """Last value of a directive, ignoring comments -- systemd's own precedence."""
    value = None
    for line in unit_text.split("\n"):
        line = line.strip()
        if line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        if k.strip() == key:
            value = v.strip()
    return value


def test_watchdog_requires_notify_type(unit_text):
    """WatchdogSec is only honest under a Type that notifies."""
    if _directive(unit_text, "WatchdogSec") is None:
        pytest.skip("no watchdog armed, so no notification contract to keep")
    assert _directive(unit_text, "Type") == "notify", (
        "WatchdogSec is armed but Type is not notify. Under Type=simple the "
        "watchdog still fires: systemd kills and restarts the daemon every "
        "WatchdogSec seconds because no heartbeat ever arrives."
    )


def test_watchdog_is_actually_fed_somewhere(unit_text):
    """Something in this repository must send WATCHDOG=1."""
    if _directive(unit_text, "WatchdogSec") is None:
        pytest.skip("no watchdog armed")
    sources = list((HERE.parent).rglob("*.py"))
    assert any("WATCHDOG=1" in p.read_text(encoding="utf-8") for p in sources), (
        "the unit arms a watchdog that no code in this repository feeds"
    )


def test_daemon_does_not_run_as_root(unit_text):
    """The i2c group and the 0660 udev rule exist so root is unnecessary."""
    user = _directive(unit_text, "User")
    assert user is not None, "the unit must state a User explicitly"
    assert user not in ("root", "0"), (
        "the daemon runs as root while setup.sh creates an i2c group and a "
        "0660 udev rule whose whole purpose is to make that unnecessary"
    )


def test_setup_does_not_swallow_core_dependency_failures():
    """A failed install must not leave the service enabled and broken."""
    text = SETUP_SH.read_text(encoding="utf-8")
    offenders = [
        line.strip() for line in text.split("\n")
        if "|| true" in line
        and not line.strip().startswith("#")
        and re.search(r"\bpip install\b|\bapt-get install\b", line)
    ]
    assert not offenders, (
        "an install failure is being discarded; the daemon would be "
        "systemctl-enabled with its dependencies missing:\n  "
        + "\n  ".join(offenders)
    )


def test_setup_script_is_valid_bash():
    import subprocess
    assert subprocess.run(["bash", "-n", str(SETUP_SH)]).returncode == 0


# ── the notification protocol itself ───────────────────────────────────

def test_sd_notify_is_a_noop_off_systemd(monkeypatch):
    """Nothing here may fail, or slow anything down, on a desktop or in CI."""
    from utils import sd_notify
    monkeypatch.delenv("NOTIFY_SOCKET", raising=False)
    assert sd_notify.ready() is False
    assert sd_notify.watchdog() is False
    assert sd_notify.stopping() is False
    assert sd_notify.watchdog_interval_s() is None
    assert sd_notify.watchdog_ping_period_s() is None


def test_sd_notify_sends_the_documented_payload(monkeypatch):
    """Talk to a real AF_UNIX datagram socket and read back what arrives."""
    from utils import sd_notify
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "notify.sock")
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        srv.bind(path)
        try:
            monkeypatch.setenv("NOTIFY_SOCKET", path)
            assert sd_notify.watchdog() is True
            assert srv.recv(64) == b"WATCHDOG=1"
            assert sd_notify.ready() is True
            assert srv.recv(64) == b"READY=1"
            assert sd_notify.status("Running: NURSERY") is True
            assert srv.recv(64) == b"STATUS=Running: NURSERY"
        finally:
            srv.close()


def test_ping_period_is_half_the_armed_interval(monkeypatch):
    """systemd documents half the interval; pinging at the interval races it."""
    from utils import sd_notify
    monkeypatch.setenv("NOTIFY_SOCKET", "/nonexistent")
    monkeypatch.setenv("WATCHDOG_USEC", "120000000")
    monkeypatch.delenv("WATCHDOG_PID", raising=False)
    assert sd_notify.watchdog_interval_s() == pytest.approx(120.0)
    assert sd_notify.watchdog_ping_period_s() == pytest.approx(60.0)


def test_watchdog_duty_is_not_inherited_by_another_pid(monkeypatch):
    """WATCHDOG_PID names the only process systemd will accept pings from."""
    from utils import sd_notify
    monkeypatch.setenv("WATCHDOG_USEC", "120000000")
    monkeypatch.setenv("WATCHDOG_PID", str(os.getpid() + 1))
    assert sd_notify.watchdog_interval_s() is None


def test_malformed_watchdog_usec_does_not_raise(monkeypatch):
    from utils import sd_notify
    monkeypatch.delenv("WATCHDOG_PID", raising=False)
    for bad in ("", "abc", "-5", "0"):
        monkeypatch.setenv("WATCHDOG_USEC", bad)
        assert sd_notify.watchdog_interval_s() is None


# ── the condition the whole thing turns on ─────────────────────────────

@pytest.mark.asyncio
async def test_heartbeat_is_withheld_when_a_subsystem_dies(monkeypatch):
    """A dead pH-stat must NOT be certified healthy.

    This is the failure a naive heartbeat makes worse. The orchestrator's loop
    keeps ticking after a subsystem task raises; the process stays alive; the
    reactor stops being regulated. If the heartbeat fired on liveness alone,
    systemd would hold the daemon up as healthy for as long as it kept ticking.
    """
    import asyncio
    import main_loop as ml

    sent = []
    monkeypatch.setattr(ml.sd_notify, "watchdog", lambda: sent.append("WATCHDOG=1") or True)
    monkeypatch.setattr(ml.sd_notify, "status", lambda t: sent.append(f"STATUS={t}") or True)
    if ml.logger is None:
        import logging
        monkeypatch.setattr(ml, "logger", logging.getLogger("test"))

    orch = ml.OpenCycloOrchestrator.__new__(ml.OpenCycloOrchestrator)

    async def healthy():
        await asyncio.sleep(3600)

    async def dies():
        raise RuntimeError("CO2 valve driver gone")

    # Healthy: every task still running -> one heartbeat per tick.
    alive = [asyncio.create_task(healthy(), name="ph_stat")]
    orch._tasks = alive
    orch._heartbeat()
    assert sent == ["WATCHDOG=1"], sent
    assert orch.dead_subsystem_tasks() == []

    # One task dies -> no heartbeat, and a status saying why.
    sent.clear()
    dead = asyncio.create_task(dies(), name="ph_stat")
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    orch._tasks = [dead] + alive
    assert orch.dead_subsystem_tasks() == ["ph_stat"]
    orch._heartbeat()
    assert "WATCHDOG=1" not in sent, (
        "the heartbeat fired while the pH-stat task was dead: systemd would "
        "certify an unregulated reactor as healthy"
    )
    assert any(s.startswith("STATUS=DEGRADED") for s in sent), sent

    # A cancelled task is a deliberate shutdown, not a fault.
    sent.clear()
    for t in alive:
        t.cancel()
    await asyncio.gather(*alive, return_exceptions=True)
    orch._tasks = alive
    assert orch.dead_subsystem_tasks() == []
