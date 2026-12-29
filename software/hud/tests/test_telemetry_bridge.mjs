/**
 * The HUD must never show a fabricated or stale number as a measurement.
 *
 * Three defects motivated these tests, all of which an operator would have read
 * as instrument output:
 *
 *   1. hud.js called updateSimulation(dt) unconditionally on every frame, so
 *      live pH, temperature and vortex RPM were overwritten with sine waves
 *      within 16 ms of arriving, while the badge read LIVE UPLINK. During a
 *      real pH excursion the HUD would have shown a calm sine between 6.5
 *      and 7.5.
 *   2. _computeDerived() invented shearRate and kLa from pump speed plus
 *      Math.random(). The shear expression plateaued near 2200 s^-1, so it
 *      could never cross the 3000 s^-1 criterion it was displayed against --
 *      the threshold was unreachable by construction.
 *   3. lastUpdate was written on every frame and read nowhere, so a dead
 *      uplink looked exactly like a healthy one, indefinitely.
 *
 * Run: node --test software/hud/tests/
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const HUD_DIR = join(HERE, '..');

/** Load telemetry_bridge.js into a scope with a minimal DOM. */
function loadBridge() {
    const src = readFileSync(join(HUD_DIR, 'telemetry_bridge.js'), 'utf8');
    const elements = new Map();
    const makeEl = (id) => ({
        id, textContent: '', innerHTML: '', style: {},
        _classes: new Set(), _attrs: new Map(),
        classList: {
            add(c) { elements.get(id)._classes.add(c); },
            remove(c) { elements.get(id)._classes.delete(c); },
            toggle(c, on) { on ? this.add(c) : this.remove(c); },
            contains(c) { return elements.get(id)._classes.has(c); },
        },
        setAttribute(k, v) { elements.get(id)._attrs.set(k, v); },
        removeAttribute(k) { elements.get(id)._attrs.delete(k); },
        querySelector() { return null; },
    });
    for (const id of ['stat-rpm', 'stat-density', 'stat-ph', 'stat-temp',
                      'fle-value', 'shear-value', 'kla-value', 'growth-density',
                      'han-x1', 'han-x2', 'han-x3', 'co2-ticker',
                      'vision-status', 'topbar-uplink']) {
        elements.set(id, makeEl(id));
    }
    const win = { location: { protocol: 'http:', hostname: 'localhost' } };
    const document = {
        getElementById: (id) => elements.get(id) || null,
        querySelector: () => null,
        querySelectorAll: () => [],
    };
    const fn = new Function('window', 'document', 'WebSocket', 'console',
        src + '\n;return {TelemetryBridge: window.TelemetryBridge, apply: window.applyTelemetryToHUD, fmt: window.formatReading, GLYPH: window.UNAVAILABLE_GLYPH};');
    const api = fn(win, document, class FakeWS { constructor() {} }, console);
    return { ...api, elements, document };
}

const snapshot = (metrics = {}, extra = {}) => ({
    metrics: {
        ph: 7.02, density_g_l: 1.85, temperature_c: 24.3,
        pump_speed_pct: 65, pump_freq_hz: 32, led_freq_hz: 81,
        led_duty_pct: 80, green_ratio: 0.91, co2_valve_open: false,
        ...metrics,
    },
    profile: 'GARAGE', state: 'PRODUCTION', uptime_s: 1000,
    node: { id: 'TEST_01' }, ...extra,
});

// ── 2. fabricated derived metrics ──────────────────────────────────────

test('shearRate is reported as unavailable, never fabricated', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    b._processSnapshot(snapshot());
    assert.equal(b.state.shearRate, null,
        'shear must be null: it is not instrumented and no sourced correlation exists');
});

test('kLa is reported as unavailable, never fabricated', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    b._processSnapshot(snapshot());
    assert.equal(b.state.kLa, null);
});

test('no derived metric uses Math.random', () => {
    const src = readFileSync(join(HUD_DIR, 'telemetry_bridge.js'), 'utf8');
    const body = src.slice(src.indexOf('_computeDerived()'),
                           src.indexOf('_pushHistory'));
    const live = body.split('\n').filter((l) => !l.trim().startsWith('//'));
    assert.ok(!live.join('\n').includes('Math.random'),
        'a reading with noise stirred into it is a fabrication, not a measurement');
});

test('derived values are deterministic across identical frames', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    b._processSnapshot(snapshot());
    const first = { ...b.state };
    b._processSnapshot(snapshot());
    for (const k of ['vortexRPM', 'shearRate', 'kLa', 'fleEfficiency', 'co2Total']) {
        assert.deepEqual(b.state[k], first[k], `${k} changed between identical frames`);
    }
});

// ── 3. a missing field reads as missing ────────────────────────────────

test('a frame omitting pH clears pH rather than keeping the last value', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    b._processSnapshot(snapshot());
    assert.equal(b.state.ph, 7.02);
    const partial = snapshot();
    delete partial.metrics.ph;          // what the API sends on SensorUnavailable
    b._processSnapshot(partial);
    assert.equal(b.state.ph, null,
        'a stale pH presented as current is the defect this fixes');
});

test('an unreported valve state is unknown, not closed', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    const partial = snapshot();
    delete partial.metrics.co2_valve_open;
    b._processSnapshot(partial);
    assert.equal(b.state.co2_valve_open, null,
        'rendering an unknown valve as shut is the wrong way to be wrong');
});

// ── staleness ──────────────────────────────────────────────────────────

test('lastUpdate is now actually read', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    b.connected = true;
    assert.equal(b.isStale(), true, 'connected but no frame yet is stale');
    b._processSnapshot(snapshot());
    assert.equal(b.isStale(), false);
    assert.equal(b.effectiveMode(), 'LIVE');
    b.state.lastUpdate = Date.now() - 10_000;
    assert.equal(b.isStale(), true);
    assert.equal(b.effectiveMode(), 'STALE', 'the badge must stop saying LIVE');
    assert.ok(b.secondsSinceUpdate() >= 9);
});

test('LOCAL mode is simulated, not stale', () => {
    const { TelemetryBridge } = loadBridge();
    const b = new TelemetryBridge();
    b.connected = false;
    assert.equal(b.isStale(), false);
    assert.equal(b.effectiveMode(), 'LOCAL');
});

// ── the UI renders unavailable as unavailable ──────────────────────────

test('unavailable renders as a glyph, never as zero or a blank', () => {
    const { fmt, GLYPH } = loadBridge();
    assert.equal(fmt(null, 2), GLYPH);
    assert.equal(fmt(undefined, 2), GLYPH);
    assert.equal(fmt(NaN, 2), GLYPH);
    assert.equal(fmt(Infinity, 2), GLYPH);
    assert.notEqual(GLYPH, '');
    assert.notEqual(GLYPH, '0');
    assert.equal(fmt(7.25, 2), '7.25');
    assert.equal(fmt(7.0, 2), '7.00');
    assert.equal(fmt(3380, 0, { thousands: true }), (3380).toLocaleString());
});

test('applyTelemetryToHUD writes the glyph for null readings and does not throw', () => {
    const { TelemetryBridge, apply, elements, GLYPH } = loadBridge();
    const b = new TelemetryBridge();
    const partial = snapshot();
    delete partial.metrics.ph;
    delete partial.metrics.temperature_c;
    b._processSnapshot(partial);
    apply(b.state);                                  // would throw on .toFixed(null)
    assert.equal(elements.get('stat-ph').textContent, GLYPH);
    assert.equal(elements.get('stat-temp').textContent, GLYPH);
    assert.equal(elements.get('shear-value').textContent, GLYPH);
    assert.equal(elements.get('kla-value').textContent, GLYPH);
    assert.ok(elements.get('stat-ph').classList.contains('reading-unavailable'));
    // and a reading that IS present still renders
    assert.equal(elements.get('stat-density').textContent, '1.85');
    assert.ok(!elements.get('stat-density').classList.contains('reading-unavailable'));
});

test('an unreported threat flag does not read as ALL CLEAR', () => {
    const { TelemetryBridge, apply, elements } = loadBridge();
    const b = new TelemetryBridge();
    b._processSnapshot(snapshot());
    b.state.threatDetected = null;
    apply(b.state);
    const html = elements.get('vision-status').innerHTML;
    assert.ok(!/ALL CLEAR/.test(html), 'an unmonitored culture is not a clear culture');
    assert.ok(/UNAVAILABLE/.test(html));
});

// ── 1. the simulation must not run while live ──────────────────────────

test('hud.js gates the simulation on LOCAL mode', () => {
    const src = readFileSync(join(HUD_DIR, 'hud.js'), 'utf8');
    const m = src.match(/function render\(timestamp\)[\s\S]{0,1200}/);
    assert.ok(m, 'render() not found');
    const body = m[0];
    const call = body.indexOf('updateSimulation(dt)');
    assert.ok(call > 0, 'updateSimulation call not found in render()');
    const before = body.slice(0, call);
    assert.ok(/dataMode\(\)\s*===\s*'LOCAL'/.test(before),
        'updateSimulation must be guarded by a LOCAL-mode check, or live '
        + 'readings get overwritten by sine waves on the next frame');
});

test('the markup does not ship a number for an uninstrumented reading', () => {
    const html = readFileSync(join(HUD_DIR, 'index.html'), 'utf8');
    for (const id of ['shear-value', 'kla-value']) {
        const m = html.match(new RegExp(`id="${id}"[^>]*>([^<]*)<`));
        assert.ok(m, `${id} not found in index.html`);
        assert.ok(!/\d/.test(m[1]),
            `${id} ships "${m[1].trim()}" as its initial value, which reads as a `
            + 'measurement before any frame arrives');
    }
});

// ── the pH clamp, which fixing (1) resolved on its own ─────────────────

test('a real pH shock is displayable: the 6.5-7.5 clamp is simulation-only', () => {
    // config.py sets shock_target=4.5, and hud.js clamped displayed pH to
    // [6.5, 7.5] -- so the one event the pH-shock machinery exists to perform
    // could not be shown. The clamp turns out to be the LOCAL simulation's own
    // drift limiter: it sits inside updateSimulation(), which no longer runs
    // while a live uplink is up. Nothing had to be removed. This test pins
    // that, so the clamp cannot migrate onto the display path later.
    const { TelemetryBridge, apply, elements } = loadBridge();
    const b = new TelemetryBridge();
    b._processSnapshot(snapshot({ ph: 4.5 }, { state: 'PH_SHOCK' }));
    assert.equal(b.state.ph, 4.5, 'the bridge must not clamp a real reading');
    apply(b.state);
    assert.equal(elements.get('stat-ph').textContent, '4.50',
        'a pH shock at the configured target must be displayable');

    const src = readFileSync(join(HUD_DIR, 'hud.js'), 'utf8');
    const clamps = src.split('\n')
        .map((l, i) => [i + 1, l])
        .filter(([, l]) => /state\.ph\s*=\s*Math\.(max|min)/.test(l));
    assert.equal(clamps.length, 1, 'expected exactly one pH clamp');
    // and it must be inside updateSimulation, not on the display path
    const simStart = src.indexOf('function updateSimulation');
    const simEnd = src.indexOf('function render(');
    const clampAt = src.indexOf('state.ph = Math.max');
    assert.ok(clampAt > simStart && clampAt < simEnd,
        'the pH clamp has moved out of the simulation and onto the display path');
});
