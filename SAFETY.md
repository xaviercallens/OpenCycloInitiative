# Safety

**Read this before connecting OpenCyclo OS to anything that can move.**

Nothing in this repository has been run on hardware. No part of it has been
reviewed by a safety engineer, tested against a standard, or certified for
anything. It is a prototype control system published so that other people can
look at it.

## The interlocks in this software are not a safety device

`ph_stat_co2.py` contains a `CO2Interlock` that latches the CO₂ valve shut on
a low pH, on a valve left open too long, and on a pH reading that has gone
stale or cannot be trusted. Those checks are worth having. They are not
protection, for one reason: **they only work while the software is running.**

A process that is killed, a Python exception on a path nobody tested, a board
that loses power mid-write, an event loop blocked by a slow I²C read, an
operator who stops the service with the valve energised — in every one of those
cases the interlock stops being enforced and the solenoid stays exactly where
it was. Software can only close a valve while it is alive to close it.

Protection has to come from parts that fail in the right direction whether or
not any code is running.

## What a wet run needs that this software cannot provide

- **A normally-closed CO₂ solenoid.** Losing power must close the gas, not
  leave it open. Check the valve you actually bought: "normally closed" is a
  catalogue field people get wrong.
- **A mechanical pressure regulator with its own relief**, set so that a
  failure cannot deliver more gas than the vessel can vent, regardless of how
  long the valve is held open.
- **An independent pH alarm** on a second probe, wired to cut power to the
  solenoid directly. Not through the Raspberry Pi, not through this code, and
  not sharing a probe, an ADC or a power rail with it.
- **A manual shut-off valve** the operator can reach without a terminal.
- **Vessel pressure relief.** A sealed polycarbonate vessel being fed
  compressed gas is a pressure vessel. Treat it as one.
- **CO₂ monitoring in the room.** CO₂ is an asphyxiant, it is heavier than
  air, and it collects at floor level in exactly the kind of basement or garage
  where a prototype photobioreactor tends to live. A fixed CO₂ alarm costs less
  than the gas regulator.
- **A pressure-tested vessel.** Polycarbonate crazes with age, with UV and with
  the wrong cleaning agents. The CAD in this repository is unbuilt and
  unverified; see `hardware/cad/README.md`.

## Known hazards in this control system

| Hazard | Mitigation here | What it does not cover |
|---|---|---|
| CO₂ dosed in the wrong direction | Fixed; `make_co2_pid` is reverse acting, and `tests/test_ph_safety.py` pins the direction | Nothing checks the physical direction of the valve wiring |
| pH probe fails, controller doses from an invented reading | Fixed; the sensor raises `SensorUnavailable` and the interlock refuses to actuate without a trustworthy reading | A probe that reads *plausibly but wrongly* (fouled, drifted, uncalibrated) is indistinguishable from a good one |
| pH shock holds the valve open indefinitely | Bounded by `shock_drive_timeout_s`, and aborted if the probe dies | Only while the process lives |
| Valve stuck open mechanically | `max_valve_open_s` trips the interlock | The interlock cannot close a valve that is mechanically stuck |
| Automated harvest on an uncalibrated density figure | **Not fixed.** `density_poly_coeffs` is still a placeholder identity polynomial | Do not enable automated harvest before calibrating it |
| Culture temperature, LED heat, pump dry-run | **Not addressed in this software at all** | — |

## Calibration

A two-point calibration against pH 4.00 and pH 7.00 buffers is required before
any reading means anything. `deploy/calibration.py` holds the procedure. Until
it has been done, `config.py`'s defaults are a guess at a generic probe's slope
and will be wrong for yours.

## 🌐 The telemetry port is open and unauthenticated

`telemetry_api.py` binds **0.0.0.0:8420** and has **no authentication of any
kind**. Anything that can reach that port — any device on the same network,
anything on the other side of a forwarded port — can read every endpoint and
open the telemetry WebSocket. Treat the reactor's network as trusted, or do
not expose the port.

The browser-facing half of this has been tightened: the API previously sent
`allow_origins=["*"]` with `allow_credentials=True`, which Starlette does not
turn into `*` but into a **reflection of whatever origin asked**, with
credentials permitted — so any page an operator visited could read the API
from inside their network. Origins are now an explicit allowlist
(`OPENCYCLO_ALLOWED_ORIGINS`), credentials are off, and the WebSocket checks
`Origin` itself because WebSockets are not subject to CORS at all.

**None of that is access control.** CORS is enforced by the browser; the
server still answers a disallowed origin with the full body. It stops other
*websites* reading the API through an operator's browser. It does nothing
about the open port. If this reactor is reachable from a network you do not
control, bind it to `127.0.0.1` and put a reverse proxy with authentication in
front of it — neither is done here, because both are deployment decisions.

## If you are reading this because something went wrong

The CO₂ interlock latches deliberately, and `CO2Interlock.reset()` is the only
way to clear it. Before you call it, find out which condition tripped — the log
line names it — and why. Every one of them means the probe, the gas supply or
the setpoint is wrong, and re-arming without an answer just repeats the event.
