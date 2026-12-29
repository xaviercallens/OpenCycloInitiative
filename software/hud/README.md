# 🤖 C.Y.C.L.O.S. Holographic HUD

The Heads-Up Display for the OpenCyclo OS running on edge nodes. Provides an industrial "Mission Control" or "Stark-Tech" aesthetic designed entirely in vanilla HTML/CSS/JS without React payloads.

## 🌐 Features
1. **Live WebSocket Bridges** `telemetry_bridge.js`: High-speed local binding to the Jetson Nano controller to stream live $\text{pH}, OD, k_L a, \text{and} \text{ RPM}$ updates straight to the UI.
2. **Dynamic Canvas Visualizations**:
    - Particle-based 2D Hologram.
    - Growth-curved plot tracing.
    - YOLOv8 bounding-box stream overlay.
3. **Web Audio SFX**: Synthesized UI feedback loops (`audio_sfx.js`):
    - Pump RPM mapping to frequency-oscillated background hums.
    - Blips and thuds for state transitions.

## 🔌 Running Locally
Open `index.html` in your browser and the HUD runs fully in **SIMULATION**
mode.

For a **LIVE** connection to the Edge Daemon, serve it over
`http://localhost:8080` rather than opening it from disk:

```bash
cd software/hud && python3 -m http.server 8080
```

A page opened from disk sends `Origin: null`, which `telemetry_api.py` refuses
on both its HTTP endpoints and its WebSocket. That is deliberate: every
sandboxed iframe also sends `Origin: null`, so allowing it would let any site
able to embed one read the reactor's telemetry through your browser. Serving
the HUD on `localhost:8080` or `localhost:5173` — both in the default
allowlist — costs one command and closes that door. Other origins go in
`OPENCYCLO_ALLOWED_ORIGINS`.

Opening it from disk is not broken; it simply stays in SIMULATION mode.
