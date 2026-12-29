/* ═══════════════════════════════════════════════════════ */
/*  C.Y.C.L.O.S. HUD — Live Telemetry Bridge              */
/*  Connects HUD widgets to the OpenCyclo Telemetry API    */
/* ═══════════════════════════════════════════════════════ */

/**
 * TelemetryBridge
 * ────────────────
 * Establishes a WebSocket connection to the OpenCyclo Telemetry API
 * (telemetry_api.py) and maps incoming sensor data to HUD widget state.
 *
 * Connection: ws://<host>:8420/ws/telemetry
 *
 * The bridge operates in two modes:
 *   1. LIVE  — Connected to telemetry_api.py (real or simulated sensors)
 *   2. LOCAL — Fallback to internal simulation (no API available)
 *
 * Usage:
 *   const bridge = new TelemetryBridge('ws://localhost:8420/ws/telemetry');
 *   bridge.onData = (snapshot) => updateHUD(snapshot);
 *   bridge.connect();
 */

class TelemetryBridge {
    /**
     * Grace period before a LIVE uplink is called STALE, in seconds.
     * The telemetry API pushes at about 1 Hz; this is three missed frames.
     */
    static STALE_AFTER_S = 3.0;

    constructor(wsUrl = null) {
        // Auto-detect WebSocket URL from current location or use provided
        this.wsUrl = wsUrl || this._autoDetectUrl();
        this.ws = null;
        this.connected = false;
        this.reconnectInterval = 3000; // ms
        this.reconnectTimer = null;
        this.maxReconnectAttempts = 100;
        this.reconnectCount = 0;

        // Telemetry state — maps directly to HUD widget state
        this.state = {
            // From telemetry_api.py snapshot
            profile: 'GARAGE',
            operatingState: 'IDLE',
            uptime_s: 0,

            // Sensor metrics
            ph: 6.80,
            density_g_l: 0.50,
            green_ratio: 1.20,
            led_freq_hz: 82.5,
            led_duty_pct: 50.0,
            pump_speed_pct: 65.0,
            pump_freq_hz: 32.5,
            temperature_c: 24.0,
            co2_valve_open: false,

            // Derived metrics (computed by bridge)
            vortexRPM: 3400,
            shearRate: 1240,
            kLa: 135,
            x1: 0.12,
            x2: 0.87,
            x3: 0.01,
            fleEfficiency: 98.7,
            co2Total: 42.853,
            co2Today: 4.28,
            threatDetected: false,

            // Node identity
            node: {
                id: 'CONTES_ALPHA_01',
                lat: 43.8113,
                lon: 7.3167,
                location: 'Contes, France',
            },

            // Connection status
            mode: 'LOCAL', // 'LIVE' or 'LOCAL'
            lastUpdate: null,
        };

        // Callback for data consumers (HUD widgets)
        this.onData = null;
        this.onConnectionChange = null;

        // History buffers for charts
        this.history = {
            ph: [],
            density: [],
            shear: [],
            temperature: [],
        };
        this.maxHistory = 200;
    }

    /**
     * Auto-detect WebSocket URL based on page location
     */
    _autoDetectUrl() {
        // If running from file:// protocol, assume localhost
        if (typeof window !== 'undefined' && window.location.protocol === 'file:') {
            return 'ws://localhost:8420/ws/telemetry';
        }
        // If running from a web server, use same host
        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        return `${proto}//${window.location.hostname}:8420/ws/telemetry`;
    }

    /**
     * Connect to the telemetry WebSocket
     */
    connect() {
        if (this.ws && this.ws.readyState <= WebSocket.OPEN) {
            return; // Already connected or connecting
        }

        console.log(`[BRIDGE] Connecting to ${this.wsUrl}...`);
        this._updateUplink('CONNECTING');

        try {
            this.ws = new WebSocket(this.wsUrl);

            this.ws.onopen = () => {
                console.log('[BRIDGE] WebSocket connected — LIVE mode active');
                this.connected = true;
                this.reconnectCount = 0;
                this.state.mode = 'LIVE';
                this._updateUplink('LIVE');
                if (this.onConnectionChange) this.onConnectionChange('LIVE');

                // Send keep-alive ping every 10s
                this._startKeepAlive();
            };

            this.ws.onmessage = (event) => {
                try {
                    const snapshot = JSON.parse(event.data);
                    this._processSnapshot(snapshot);
                } catch (e) {
                    console.warn('[BRIDGE] Failed to parse telemetry:', e);
                }
            };

            this.ws.onclose = (event) => {
                console.log(`[BRIDGE] WebSocket closed (code: ${event.code})`);
                this.connected = false;
                this.state.mode = 'LOCAL';
                this._updateUplink('LOCAL');
                if (this.onConnectionChange) this.onConnectionChange('LOCAL');
                this._stopKeepAlive();
                this._scheduleReconnect();
            };

            this.ws.onerror = (error) => {
                console.warn('[BRIDGE] WebSocket error — falling back to LOCAL mode');
                this.state.mode = 'LOCAL';
                this._updateUplink('LOCAL');
            };

        } catch (e) {
            console.warn('[BRIDGE] WebSocket construction failed:', e);
            this.state.mode = 'LOCAL';
            this._updateUplink('LOCAL');
            this._scheduleReconnect();
        }
    }

    /**
     * Process incoming telemetry snapshot from the API
     */
    _processSnapshot(snapshot) {
        const metrics = snapshot.metrics || {};

        // Map API metrics to HUD state.
        //
        // A field the frame does NOT carry becomes null, not the previous
        // value. The old code wrote `if (metrics.ph !== undefined)`, so a frame
        // that omitted pH -- which is exactly what the API sends when the probe
        // raises SensorUnavailable -- silently left the last good pH on screen,
        // reading as a current measurement for as long as the probe stayed
        // down. A missing reading must look missing.
        const SENSOR_FIELDS = [
            'ph', 'density_g_l', 'green_ratio', 'led_freq_hz', 'led_duty_pct',
            'pump_speed_pct', 'pump_freq_hz', 'temperature_c',
        ];
        for (const key of SENSOR_FIELDS) {
            const v = metrics[key];
            this.state[key] = (v === undefined || v === null) ? null : v;
        }
        // A valve state we were not told is unknown, not closed. Rendering an
        // unknown valve as shut is the wrong way to be wrong.
        this.state.co2_valve_open = (metrics.co2_valve_open === undefined
            || metrics.co2_valve_open === null)
            ? null : !!metrics.co2_valve_open;

        // Map top-level fields
        if (snapshot.profile) this.state.profile = snapshot.profile;
        if (snapshot.state) this.state.operatingState = snapshot.state;
        if (snapshot.uptime_s) this.state.uptime_s = snapshot.uptime_s;
        if (snapshot.node) this.state.node = snapshot.node;

        // Compute derived metrics
        this._computeDerived();

        // Update history buffers
        this._pushHistory('ph', this.state.ph);
        this._pushHistory('density', this.state.density_g_l);
        this._pushHistory('shear', this.state.shearRate);
        this._pushHistory('temperature', this.state.temperature_c);

        this.state.lastUpdate = Date.now();

        // Notify consumers
        if (this.onData) this.onData(this.state);
    }

    /**
     * Compute derived HUD metrics from raw sensor data
     */
    _computeDerived() {
        const s = this.state;

        // Vortex RPM: pump speed % -> approximate RPM.
        // Industrial pump: 50Hz -> ~3600 RPM at 100%. A linear scaling of a
        // reported pump speed, so it carries no more error than that reading.
        s.vortexRPM = (s.pump_speed_pct === null)
            ? null : Math.round(s.pump_speed_pct * 52);

        // Shear rate: NOT AVAILABLE.
        //
        // This used to read:
        //     s.shearRate = Math.round(s.vortexRPM * 0.38 + 200 + Math.random() * 50);
        // which is not a measurement and not a correlation. It is a line through
        // pump speed with 50 units of noise stirred in so that it would look
        // like an instrument. Two consequences, both bad:
        //
        //   1. An operator read a fabricated number as a shear measurement.
        //   2. The expression plateaus near 2200 s^-1, so it could never cross
        //      the 3000 s^-1 criterion the HUD displayed it against -- the
        //      threshold was unreachable by construction, and the display
        //      therefore always reassuring.
        //
        // No sourced correlation is substituted here, because there is not one
        // in this project: shear in this geometry needs either CFD on the real
        // rotor or a measurement. Reporting it as unavailable is the only
        // honest option, and the UI renders it as unavailable rather than as
        // zero or a blank.
        s.shearRate = null;

        // kLa: NOT AVAILABLE, for the same reason.
        //
        // This used to read:
        //     s.kLa = Math.round(80 + s.pump_speed_pct * 0.85 + Math.random() * 5);
        // An intercept, a slope and noise. kLa depends on gas flow, bubble size
        // distribution and interfacial area, none of which this reactor
        // instruments. The twin has sourced kLa correlations; the HUD has no
        // input to evaluate them with.
        s.kLa = null;

        // FLE efficiency: a comparison of two reported frequencies against an
        // empirical ratio. Flagged in the PR as unsourced -- the 2.54 has no
        // citation -- but it is arithmetic on real readings, not invention, so
        // it is left as it was.
        if (s.pump_freq_hz === null || s.led_freq_hz === null || !s.pump_freq_hz) {
            s.fleEfficiency = null;
        } else {
            const idealFreq = s.pump_freq_hz * 2.54; // Empirical ratio, unsourced
            const freqDelta = Math.abs(s.led_freq_hz - idealFreq) / idealFreq;
            s.fleEfficiency = Math.max(0, Math.min(100, 100 - freqDelta * 200));
        }

        // Han model states: a presentational mapping from fleEfficiency, not a
        // solution of the Han ODE. Unavailable when its input is.
        if (s.fleEfficiency === null) {
            s.x1 = s.x2 = s.x3 = null;
        } else {
            const fle = s.fleEfficiency / 100;
            s.x2 = Math.min(0.95, 0.50 + fle * 0.45);
            s.x1 = Math.max(0.02, (1 - s.x2) * 0.9);
            s.x3 = Math.max(0.005, 1 - s.x1 - s.x2);
        }

        // CO2 total: density x volume x the project's 1.83 kgCO2/kg ratio.
        const volumeL = s.profile === 'GARAGE' ? 19.0 : 1000.0;
        if (s.density_g_l === null) {
            s.co2Total = null;
            s.co2Today = null;
        } else {
            const biomassKg = s.density_g_l * volumeL / 1000;
            s.co2Total = biomassKg * 1.83;
            // "Rough daily fraction" was a bare 0.1 with nothing behind it.
            // A standing-stock figure cannot yield a daily rate without a
            // growth rate, so there is no daily figure to show.
            s.co2Today = null;
        }
    }

    /**
     * Seconds since the last frame arrived, or null if none ever has.
     *
     * `lastUpdate` was written on every snapshot and read nowhere, so a dead
     * uplink looked exactly like a healthy one: the badge kept saying LIVE
     * UPLINK and the last frame's numbers stayed on screen indefinitely.
     */
    secondsSinceUpdate() {
        if (this.state.lastUpdate === null) return null;
        return (Date.now() - this.state.lastUpdate) / 1000;
    }

    /**
     * True when the uplink has gone quiet for longer than the grace period.
     *
     * The API pushes about once a second. Three times that is long enough to
     * ride out a dropped frame and short enough that an operator is not acting
     * on a stale number for long.
     */
    isStale(gracePeriodS = TelemetryBridge.STALE_AFTER_S) {
        if (!this.connected) return false;   // LOCAL mode is not stale, it is simulated
        const age = this.secondsSinceUpdate();
        if (age === null) return true;        // connected, never delivered a frame
        return age > gracePeriodS;
    }

    /**
     * What the HUD should call itself right now: LIVE, STALE or LOCAL.
     */
    effectiveMode() {
        if (!this.connected) return 'LOCAL';
        return this.isStale() ? 'STALE' : 'LIVE';
    }

    /**
     * Push a value to a history buffer
     */
    _pushHistory(key, value) {
        if (!this.history[key]) this.history[key] = [];
        this.history[key].push(value);
        if (this.history[key].length > this.maxHistory) {
            this.history[key].shift();
        }
    }

    /**
     * Get history buffer for a metric (used by chart widgets)
     */
    getHistory(key) {
        return this.history[key] || [];
    }

    /**
     * Update the uplink indicator in the HUD
     */
    _updateUplink(status) {
        const el = document.getElementById('topbar-uplink');
        if (!el) return;

        const dot = el.querySelector('.uplink-dot');
        const text = el.querySelector('span:last-child');
        if (!text) return;

        switch (status) {
            case 'LIVE':
                text.textContent = 'LIVE UPLINK';
                if (dot) {
                    dot.style.background = '#00FF66';
                    dot.style.boxShadow = '0 0 12px rgba(0,255,102,0.5)';
                }
                break;
            case 'CONNECTING':
                text.textContent = 'CONNECTING...';
                if (dot) {
                    dot.style.background = '#FFC400';
                    dot.style.boxShadow = '0 0 12px rgba(255,196,0,0.5)';
                }
                break;
            case 'LOCAL':
                text.textContent = 'LOCAL SIM';
                if (dot) {
                    dot.style.background = '#00E5FF';
                    dot.style.boxShadow = '0 0 12px rgba(0,229,255,0.5)';
                }
                break;
            case 'STALE':
                // The socket is open but no frame has arrived inside the grace
                // period. The badge must stop claiming LIVE: the numbers on
                // screen are the last frame's, however old that is.
                text.textContent = 'UPLINK STALE — LAST FRAME ' +
                    (this.secondsSinceUpdate() === null
                        ? 'NEVER'
                        : Math.round(this.secondsSinceUpdate()) + 's AGO');
                if (dot) {
                    dot.style.background = '#FFC400';
                    dot.style.boxShadow = '0 0 12px rgba(255,196,0,0.6)';
                }
                break;
            case 'DISCONNECTED':
                text.textContent = 'UPLINK LOST';
                if (dot) {
                    dot.style.background = '#FF3366';
                    dot.style.boxShadow = '0 0 12px rgba(255,51,102,0.6)';
                }
                break;
        }
    }

    /**
     * Reconnect with exponential backoff
     */
    _scheduleReconnect() {
        if (this.reconnectCount >= this.maxReconnectAttempts) {
            console.log('[BRIDGE] Max reconnect attempts reached. Staying in LOCAL mode.');
            return;
        }

        const delay = Math.min(
            this.reconnectInterval * Math.pow(1.5, this.reconnectCount),
            30000 // max 30s
        );

        this.reconnectCount++;
        console.log(`[BRIDGE] Reconnecting in ${(delay / 1000).toFixed(1)}s (attempt ${this.reconnectCount})`);

        this.reconnectTimer = setTimeout(() => this.connect(), delay);
    }

    /**
     * Keep-alive pings
     */
    _startKeepAlive() {
        this._keepAliveId = setInterval(() => {
            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                this.ws.send('ping');
            }
        }, 10000);
    }

    _stopKeepAlive() {
        if (this._keepAliveId) {
            clearInterval(this._keepAliveId);
            this._keepAliveId = null;
        }
    }

    /**
     * Disconnect and clean up
     */
    disconnect() {
        this._stopKeepAlive();
        if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
        if (this.ws) {
            this.ws.onclose = null; // Prevent reconnect
            this.ws.close();
        }
        this.connected = false;
        this.state.mode = 'LOCAL';
    }

    /**
     * Fetch a one-shot REST status (for initial load)
     */
    async fetchStatus() {
        const httpUrl = this.wsUrl
            .replace('ws://', 'http://')
            .replace('wss://', 'https://')
            .replace('/ws/telemetry', '/api/v1/status');

        try {
            const resp = await fetch(httpUrl);
            if (resp.ok) {
                const snapshot = await resp.json();
                this._processSnapshot(snapshot);
                return true;
            }
        } catch (e) {
            console.warn('[BRIDGE] REST fetch failed:', e.message);
        }
        return false;
    }

    /**
     * Fetch CO₂ accumulation stats
     */
    async fetchCO2Stats() {
        const httpUrl = this.wsUrl
            .replace('ws://', 'http://')
            .replace('wss://', 'https://')
            .replace('/ws/telemetry', '/api/v1/co2');

        try {
            const resp = await fetch(httpUrl);
            if (resp.ok) {
                const data = await resp.json();
                this.state.co2Total = data.co2_kg_total || 0;
                this.state.co2Today = data.co2_kg_today || 0;
                return data;
            }
        } catch (e) {
            // Silent fallback
        }
        return null;
    }
}


// ═══════════════════════════════════════════════════════
//  HUD INTEGRATION HOOKS
//  These functions map TelemetryBridge state → DOM elements
// ═══════════════════════════════════════════════════════

/**
 * Apply live telemetry state to HUD DOM elements.
 * Called every time new data arrives from the bridge.
 */
//: What an unavailable reading looks like. Not a blank (which reads as "the
//: widget is broken") and emphatically not a zero (which reads as a
//: measurement of zero).
const UNAVAILABLE = '—';

/**
 * Format a number for display, or UNAVAILABLE if there is no number.
 *
 * Every call site here used to be `state.x.toFixed(2)` unguarded, which both
 * threw on a null and, before nulls existed, printed whatever fabricated or
 * stale value happened to be in the field. One formatter means a missing
 * reading cannot be rendered as a present one by accident.
 */
function _fmt(value, digits = 1, { suffix = '', thousands = false } = {}) {
    if (value === null || value === undefined || Number.isNaN(value)) {
        return UNAVAILABLE;
    }
    const n = Number(value);
    if (!Number.isFinite(n)) return UNAVAILABLE;
    const body = thousands
        ? Math.round(n).toLocaleString()
        : n.toFixed(digits);
    return body + suffix;
}

/**
 * Mark or unmark a widget as showing an unavailable reading, so CSS can grey
 * it out rather than leaving it looking like a live figure.
 */
function _markUnavailable(id, isUnavailable) {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.toggle('reading-unavailable', !!isUnavailable);
    if (isUnavailable) {
        el.setAttribute('title', 'No measurement available — see SAFETY.md');
        el.setAttribute('aria-label', 'unavailable');
    } else {
        el.removeAttribute('title');
        el.removeAttribute('aria-label');
    }
}

function applyTelemetryToHUD(state) {
    // Stat displays. Null-safe throughout: a frame that omitted pH renders as
    // UNAVAILABLE, not as the last good pH.
    _setText('stat-rpm', _fmt(state.vortexRPM, 0, { thousands: true }));
    _setText('stat-density', _fmt(state.density_g_l, 2));
    _setText('stat-ph', _fmt(state.ph, 2));
    _setText('stat-temp', _fmt(state.temperature_c, 1));
    for (const [id, v] of [['stat-rpm', state.vortexRPM],
                           ['stat-density', state.density_g_l],
                           ['stat-ph', state.ph],
                           ['stat-temp', state.temperature_c]]) {
        _markUnavailable(id, v === null || v === undefined);
    }

    // Phase lock efficiency
    _setText('fle-value', _fmt(state.fleEfficiency, 1, { suffix: '%' }));
    _markUnavailable('fle-value', state.fleEfficiency === null);

    // Shear: structurally unavailable on a live frame. See _computeDerived --
    // the figure that used to appear here was a line through pump speed with
    // noise added, and it could never reach the 3000 s^-1 criterion it was
    // displayed against.
    _setText('shear-value', _fmt(state.shearRate, 0, { thousands: true }));
    _markUnavailable('shear-value', state.shearRate === null);

    // kLa: likewise.
    _setText('kla-value', _fmt(state.kLa, 0));
    _markUnavailable('kla-value', state.kLa === null);

    // Growth
    _setText('growth-density', _fmt(state.density_g_l, 2));
    _markUnavailable('growth-density', state.density_g_l === null);

    // Han states
    const _pct = (x) => (x === null || x === undefined)
        ? UNAVAILABLE : Math.round(x * 100) + '%';
    _setText('han-x1', _pct(state.x1), '.han-value');
    _setText('han-x2', _pct(state.x2), '.han-value');
    _setText('han-x3', _pct(state.x3), '.han-value');

    // CO2 ticker
    _setText('co2-ticker', state.co2Total === null
        ? UNAVAILABLE
        : state.co2Total.toFixed(3).replace(/^(\d)/, '0,$1'));
    _markUnavailable('co2-ticker', state.co2Total === null);

    // Vision threat. A threat flag we were not sent is unknown, not "all clear"
    // -- reporting an unmonitored culture as clear is the wrong way to be wrong.
    const visionStatus = document.getElementById('vision-status');
    if (visionStatus) {
        if (state.threatDetected === null || state.threatDetected === undefined) {
            visionStatus.innerHTML =
                '<span class="val-amber">\u25a0</span> VISION UNAVAILABLE — NO DETECTION RUNNING';
        } else if (state.threatDetected) {
            visionStatus.innerHTML =
                '<span class="val-crimson">\u25a0 THREAT DETECTED: BRACHIONUS // INITIATING pH SHOCK</span>';
        } else {
            visionStatus.innerHTML =
                '<span class="val-emerald">\u25a0</span> ALL CLEAR — NO THREATS DETECTED';
        }
    }

    // Operating state badge
    const nodeEl = document.querySelector('.topbar-node');
    if (nodeEl && state.node) {
        nodeEl.textContent = `NODE: ${state.node.id} | ${state.operatingState}`;
    }
}

function _setText(id, value, childSelector) {
    const el = document.getElementById(id);
    if (!el) return;
    if (childSelector) {
        const child = el.querySelector(childSelector);
        if (child) child.textContent = value;
    } else {
        el.textContent = value;
    }
}


// ═══════════════════════════════════════════════════════
//  EXPORT / INIT
// ═══════════════════════════════════════════════════════

// Make available globally for hud.js to use
window.TelemetryBridge = TelemetryBridge;
window.applyTelemetryToHUD = applyTelemetryToHUD;
window.formatReading = _fmt;
window.UNAVAILABLE_GLYPH = UNAVAILABLE;
