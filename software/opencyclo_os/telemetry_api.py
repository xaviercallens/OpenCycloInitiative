"""
OpenCyclo OS — Telemetry API Server
=====================================

FastAPI-based REST + WebSocket server that exposes real-time bioreactor
telemetry to external consumers:

  1. C.Y.C.L.O.S. HUD (WebSocket at 60Hz)
  2. Cyclo-Earth Planetary Simulator (MQTT bridge)
  3. Third-party dashboards

Endpoints:
  GET  /api/v1/status          — Current reactor state snapshot
  GET  /api/v1/history/{metric} — Time-series history (last N readings)
  WS   /ws/telemetry           — Real-time WebSocket stream (JSON)

Usage:
  uvicorn telemetry_api:app --host 0.0.0.0 --port 8420

Spec reference: Cyclo-Earth §4 (FastAPI Backend)
"""

import asyncio
import json
import os
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import vision_density
from config import ACTIVE_PROFILE, OperatingState, get_config


# ──────────────────────────────────────────────
# In-Memory Telemetry Store
# ──────────────────────────────────────────────

class TelemetryStore:
    """
    Thread-safe in-memory ring buffer for telemetry data.
    Stores the last N readings per metric for the history API.
    """

    def __init__(self, max_history: int = 3600):
        self._max = max_history
        self._data: dict[str, deque] = {
            "ph": deque(maxlen=max_history),
            "density_g_l": deque(maxlen=max_history),
            "green_ratio": deque(maxlen=max_history),
            "led_freq_hz": deque(maxlen=max_history),
            "led_duty_pct": deque(maxlen=max_history),
            "pump_speed_pct": deque(maxlen=max_history),
            "pump_freq_hz": deque(maxlen=max_history),
            "temperature_c": deque(maxlen=max_history),
            "co2_valve_open": deque(maxlen=max_history),
        }
        self._state = OperatingState.IDLE
        self._state_since: float = time.time()
        self._latest: dict = {}

    def push(self, metric: str, value: float, timestamp: Optional[float] = None):
        ts = timestamp or time.time()
        entry = {"ts": ts, "value": value}
        if metric in self._data:
            self._data[metric].append(entry)
        self._latest[metric] = value

    def set_state(self, state: OperatingState):
        self._state = state
        self._state_since = time.time()

    def get_history(self, metric: str, limit: int = 100) -> list[dict]:
        if metric not in self._data:
            return []
        items = list(self._data[metric])
        return items[-limit:]

    def get_snapshot(self) -> dict:
        return {
            "profile": ACTIVE_PROFILE.name,
            "state": self._state.name,
            "state_since": self._state_since,
            "uptime_s": time.time() - self._state_since,
            "metrics": {k: v for k, v in self._latest.items()},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "node": {
                "id": "CONTES_ALPHA_01",
                "lat": 43.8113,
                "lon": 7.3167,
                "location": "Contes, France",
            },
        }


telemetry = TelemetryStore()

# Connected WebSocket clients.
#
# The annotation is QUOTED deliberately. Module-level annotations are
# evaluated at import, and WebSocket is only bound inside the try: above, so
# an unquoted annotation raised
#
#     NameError: name 'WebSocket' is not defined
#
# whenever FastAPI was absent -- before the `except ImportError` branch below
# could set FASTAPI_AVAILABLE = False. That fallback, and the "Telemetry API
# disabled" message at the end of this file, were therefore unreachable: the
# module could not be imported at all without FastAPI, which is exactly what
# the fallback exists to allow. Quoting it defers evaluation without
# `from __future__ import annotations`, which would make every annotation in
# the file lazy and can disturb FastAPI's own signature introspection.
ws_clients: "set[WebSocket]" = set()


# ──────────────────────────────────────────────
# Simulated Telemetry Producer
# ──────────────────────────────────────────────

async def simulate_telemetry():
    """
    Produces fake telemetry data for development/demo.
    In production, this is replaced by main_loop.py pushing real data.
    """
    import math
    t0 = time.time()
    telemetry.set_state(OperatingState.LOGARITHMIC_GROWTH)

    while True:
        t = time.time() - t0

        # Simulated pH: oscillates around 6.8
        ph = 6.8 + 0.15 * math.sin(t * 0.1) + 0.02 * math.sin(t * 0.7)
        telemetry.push("ph", round(ph, 3))

        # Simulated density: slowly growing
        density = 0.5 + 3.0 * (1 - math.exp(-t / 600))
        telemetry.push("density_g_l", round(density, 3))

        # Green ratio
        ratio = 1.0 + density * 0.4
        telemetry.push("green_ratio", round(ratio, 3))

        # LED
        telemetry.push("led_freq_hz", 82.5)
        telemetry.push("led_duty_pct", 50.0)

        # Pump
        telemetry.push("pump_speed_pct", 65.0)
        telemetry.push("pump_freq_hz", 32.5)

        # Temperature
        temp = 24.0 + 1.5 * math.sin(t * 0.05)
        telemetry.push("temperature_c", round(temp, 1))

        # CO2 valve
        telemetry.push("co2_valve_open", 1.0 if ph > 6.85 else 0.0)

        # Broadcast to WebSocket clients
        snapshot = telemetry.get_snapshot()
        dead = set()
        for ws in ws_clients:
            try:
                await ws.send_json(snapshot)
            except Exception:
                dead.add(ws)
        ws_clients -= dead

        await asyncio.sleep(0.5)  # 2Hz update rate


# ──────────────────────────────────────────────
# FastAPI Application
# ──────────────────────────────────────────────

#: Origins permitted to read this API from a browser.
#:
#: Overridable for a real deployment with OPENCYCLO_ALLOWED_ORIGINS, a
#: comma-separated list. The default covers the HUD in software/hud/ served
#: locally. Note that "null" is deliberately NOT included: a page opened
#: straight from disk sends Origin: null, but so does every sandboxed iframe,
#: so allowing it would re-open this to any site that can embed one. Serve the
#: HUD over http://localhost instead.
ALLOWED_ORIGINS: list = [
    origin.strip() for origin in os.environ.get(
        "OPENCYCLO_ALLOWED_ORIGINS",
        "http://localhost:8080,http://127.0.0.1:8080,"
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",") if origin.strip()
]

WHY_NOT_STAR = """
allow_origins=["*"] with allow_credentials=True was not the harmless
misconfiguration it looks like.

The usual reassurance is that browsers reject Access-Control-Allow-Origin: *
alongside Access-Control-Allow-Credentials: true, so the pair fails safe.
Starlette does not emit that pair. Measured against this version:

    allow_origins=["*"], allow_credentials=True
        Origin: https://evil.example
        -> Access-Control-Allow-Origin: https://evil.example
           Access-Control-Allow-Credentials: true

It REFLECTS the requesting origin, and browsers accept that. The effect is
"any origin, with credentials" -- which is what the specification forbids
spelling as "*" in the first place.

What that allowed: this API binds 0.0.0.0:8420 with no authentication, so any
page the operator visited could read every endpoint from inside their network
and send the contents anywhere. CORS is the only thing standing between a
public web page and a private device's API, and it was switched off.

WHAT THIS IS NOT. CORS is enforced by the BROWSER, not here. The server still
answers a disallowed origin with 200 and the full body -- verified. So this is
not access control and it does not protect the port:

  * anything that can reach 0.0.0.0:8420 reads everything, there being no
    authentication of any kind;
  * WebSockets are not subject to CORS at all, which is why /ws/telemetry
    checks Origin itself below.

Binding to a loopback address, or putting the port behind authentication, is a
deployment decision and is not made here. SAFETY.md is the place for it.
"""


if FASTAPI_AVAILABLE:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Start simulated telemetry producer in background
        task = asyncio.create_task(simulate_telemetry())
        yield
        task.cancel()

    app = FastAPI(
        title="OpenCyclo Telemetry API",
        description="Real-time bioreactor telemetry for the OpenCyclo Initiative",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS for HUD frontend
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        # False, and not merely tidier: see WHY_NOT_STAR above. With
        # credentials enabled Starlette does not send "*" at all -- it
        # REFLECTS the requesting origin, which browsers accept.
        allow_credentials=False,
        # Every endpoint on this app is a GET. There is nothing to POST.
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/status")
    async def get_status():
        """Current reactor state snapshot."""
        return JSONResponse(content=telemetry.get_snapshot())

    @app.get("/api/v1/history/{metric}")
    async def get_history(
        metric: str,
        limit: int = Query(default=100, ge=1, le=3600),
    ):
        """Time-series history for a specific metric."""
        data = telemetry.get_history(metric, limit)
        if not data:
            return JSONResponse(
                status_code=404,
                content={"error": f"Unknown metric: {metric}"},
            )
        return JSONResponse(content={
            "metric": metric,
            "count": len(data),
            "data": data,
        })

    @app.get("/api/v1/metrics")
    async def list_metrics():
        """List all available telemetry metrics."""
        return JSONResponse(content={
            "metrics": list(telemetry._data.keys()),
        })

    def websocket_origin_is_allowed(origin: Optional[str]) -> bool:
        """Whether a WebSocket handshake from this Origin may proceed.

        WebSockets are NOT subject to CORS, so CORSMiddleware above does
        nothing for this route: without this check any web page the operator
        visited could open ws://<reactor>:8420/ws/telemetry and stream the
        reactor's telemetry for as long as the tab stayed open.

        A handshake with no Origin at all is allowed: non-browser clients --
        the Cyclo-Earth reality-sync module, a script, `websocat` -- send
        none, and they are not the threat this addresses, which is a browser
        acting on another site's behalf. The port itself is unauthenticated
        either way; see WHY_NOT_STAR.
        """
        if origin is None:
            return True
        return origin in ALLOWED_ORIGINS

    @app.websocket("/ws/telemetry")
    async def websocket_telemetry(ws: WebSocket):
        """Real-time WebSocket telemetry stream."""
        origin = ws.headers.get("origin")
        if not websocket_origin_is_allowed(origin):
            # Close before accepting: 1008 is the policy-violation code.
            await ws.close(code=1008)
            return
        await ws.accept()
        ws_clients.add(ws)
        try:
            while True:
                # Keep connection alive; client doesn't need to send anything
                await ws.receive_text()
        except WebSocketDisconnect:
            ws_clients.discard(ws)

    @app.get("/api/v1/co2")
    async def get_co2_stats():
        """
        Cumulative CO₂ sequestration estimate.
        Used by Cyclo-Earth Reality Sync module.
        """
        density_history = telemetry.get_history("density_g_l", limit=3600)
        if not density_history:
            return JSONResponse(content={
                "co2_kg_total": 0.0,
                "co2_kg_today": 0.0,
            })

        # Three things were wrong with the figure this endpoint published,
        # and it is a CARBON SEQUESTRATION claim, so each matters:
        #
        #  1. It was computed from the vision density sensor, whose
        #     polynomial is still the placeholder identity -- so the "g/L"
        #     was a green/red colour ratio. See
        #     vision_density.CALIBRATION_REQUIRED_NOTE.
        #  2. "co2_kg_total" was the INSTANTANEOUS standing stock, density
        #     times volume. That is not a total: it counts no harvested
        #     biomass and falls when the culture is harvested, which a
        #     cumulative figure cannot do.
        #  3. "co2_kg_today" was the same number times 0.1, a fraction with
        #     no derivation behind it.
        #
        # The stoichiometric ratio itself is sound -- CH2O + O2 from CO2 puts
        # 44 g of CO2 behind 24 g of carbon, about 1.83 g per g of biomass --
        # so what is reported now is the standing stock under its own name,
        # and nothing at all while the sensor cannot measure it.
        cfg = get_config()
        reactor_volume_l = 19.0 if ACTIVE_PROFILE.name == "GARAGE" else 1000.0
        latest_density = density_history[-1]["value"]

        vision_cfg = cfg["vision"]
        calibrated = (
            tuple(float(c) for c in vision_cfg.density_poly_coeffs)
            != vision_density.PLACEHOLDER_DENSITY_POLY_COEFFS)

        caveats = [
            "co2_kg_standing is the carbon in the biomass present RIGHT NOW. "
            "It is not cumulative sequestration: it counts nothing already "
            "harvested and it falls when the reactor is harvested.",
        ]
        if not calibrated:
            caveats.insert(0, vision_density.CALIBRATION_REQUIRED_NOTE)

        if calibrated:
            biomass_kg = latest_density * reactor_volume_l / 1000.0
            co2_standing = round(biomass_kg * 1.83, 3)
            biomass_out = round(biomass_kg, 4)
            density_out = latest_density
        else:
            # Publishing kilograms of CO2 derived from a colour ratio is the
            # defect. A dashboard showing nothing here is correct; one
            # showing a number is not.
            co2_standing = None
            biomass_out = None
            density_out = None

        return JSONResponse(content={
            "density_sensor_calibrated": calibrated,
            "biomass_density_g_l": density_out,
            "biomass_kg_standing": biomass_out,
            "co2_kg_standing": co2_standing,
            "reactor_volume_l": reactor_volume_l,
            "stoichiometric_ratio": 1.83,
            "cumulative_sequestration_kg": None,
            "cumulative_sequestration_note":
                "NOT MEASURED. A cumulative figure needs the mass of every "
                "harvest logged, which this system does not record. It is "
                "reported as null rather than approximated from the standing "
                "stock, which would double-count every cycle.",
            "caveats": caveats,
            # Retained so existing consumers see an explicit null instead of
            # silently reading a stale key. Both were wrong; see above.
            "co2_kg_total": None,
            "co2_kg_today": None,
        })

else:
    # Stub when FastAPI is not installed
    app = None
    print("WARNING: FastAPI not installed. Telemetry API disabled.")
    print("Install with: pip install fastapi uvicorn")


if __name__ == "__main__":
    if FASTAPI_AVAILABLE:
        import uvicorn
        uvicorn.run(app, host="0.0.0.0", port=8420, log_level="info")
    else:
        print("FastAPI is required. Install: pip install fastapi uvicorn")
