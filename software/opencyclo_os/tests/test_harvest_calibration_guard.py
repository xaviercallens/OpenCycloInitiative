"""
The vision density sensor actuates a valve. These tests cover whether it may.

With the coefficients both profiles ship, the density polynomial is the
IDENTITY, so "biomass density in g/L" is the raw green/red colour ratio. The
turbidostat compares that against density_trigger_g_l = 2.0 and, on the
industrial profile, opens a 3-way motorised ball valve that diverts 15% of the
reactor -- 150 L of 1000 L -- through the hydrocyclone.

A green/red ratio of 2.0 is reachable by a dense culture, so this is not a
hypothetical: the valve can open at a true density nobody has measured.
"""

import logging
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import vision_density                                        # noqa: E402
from vision_density import (                                 # noqa: E402
    PLACEHOLDER_DENSITY_POLY_COEFFS,
    CALIBRATION_REQUIRED_NOTE,
)
from config import GARAGE_VISION, INDUSTRIAL_VISION, INDUSTRIAL_HARVEST  # noqa: E402
from main_loop import OpenCycloOrchestrator                  # noqa: E402


def polynomial(coeffs, ratio):
    """The conversion exactly as vision_density performs it."""
    return max(0.0, sum(c * (ratio ** (len(coeffs) - 1 - i))
                        for i, c in enumerate(coeffs)))


# ──────────────────────────────────────────────
# What the shipped coefficients actually do
# ──────────────────────────────────────────────

def test_the_shipped_coefficients_are_the_identity():
    """density = 0*r^2 + 1*r + 0 = r, so the g/L label is unearned."""
    for ratio in (0.1, 0.5, 1.0, 1.73, 2.0, 3.5):
        assert polynomial(PLACEHOLDER_DENSITY_POLY_COEFFS, ratio) == \
            pytest.approx(ratio, abs=1e-12)


def test_both_profiles_ship_the_placeholder():
    """If either is ever calibrated for real, this test should be updated --
    deliberately, and with the fitted coefficients in the diff."""
    assert tuple(GARAGE_VISION.density_poly_coeffs) == \
        PLACEHOLDER_DENSITY_POLY_COEFFS
    assert tuple(INDUSTRIAL_VISION.density_poly_coeffs) == \
        PLACEHOLDER_DENSITY_POLY_COEFFS


def test_a_reachable_colour_ratio_crosses_the_harvest_trigger():
    """The core of the hazard, stated as a number.

    A dense green culture can show a green/red ratio of 2.0, and the trigger
    is 2.0 g/L, so the identity polynomial lets a colour open the valve.
    """
    trigger = INDUSTRIAL_HARVEST.density_trigger_g_l
    assert trigger == 2.0
    assert polynomial(PLACEHOLDER_DENSITY_POLY_COEFFS, 2.0) >= trigger
    assert polynomial(PLACEHOLDER_DENSITY_POLY_COEFFS, 1.9) < trigger


def test_the_harvest_volume_is_large_enough_to_matter():
    assert INDUSTRIAL_HARVEST.harvest_volume_fraction == 0.15
    assert 1000.0 * INDUSTRIAL_HARVEST.harvest_volume_fraction == 150.0


# ──────────────────────────────────────────────
# is_calibrated
# ──────────────────────────────────────────────

class _Sensor:
    """Just the calibration surface of VisionDensitySensor, without a camera."""

    def __init__(self, coeffs):
        self._vcfg = type("cfg", (), {"density_poly_coeffs": coeffs})()
        self._warned_uncalibrated = False

    is_calibrated = vision_density.VisionDensitySensor.is_calibrated
    calibration_state = vision_density.VisionDensitySensor.calibration_state


def test_placeholder_coefficients_read_as_uncalibrated():
    assert _Sensor(PLACEHOLDER_DENSITY_POLY_COEFFS).is_calibrated is False


def test_fitted_coefficients_read_as_calibrated():
    assert _Sensor((0.31, 1.84, -0.42)).is_calibrated is True


def test_calibration_is_judged_by_value_not_by_identity():
    """A tuple equal to the placeholder is the placeholder, however built."""
    assert _Sensor((0.0, 1.0, 0.0)).is_calibrated is False
    assert _Sensor([0.0, 1.0, 0.0]).is_calibrated is False
    # A different polynomial of the same degree is calibrated.
    assert _Sensor((0.0, 1.0, 0.1)).is_calibrated is True


def test_the_state_report_names_the_units_honestly():
    uncal = _Sensor(PLACEHOLDER_DENSITY_POLY_COEFFS).calibration_state
    assert uncal["calibrated"] is False
    assert "green/red ratio" in uncal["units"]
    assert uncal["note"] is CALIBRATION_REQUIRED_NOTE or \
        "UNCALIBRATED" in uncal["note"]

    cal = _Sensor((0.31, 1.84, -0.42)).calibration_state
    assert cal["calibrated"] is True
    assert cal["units"] == "g/L"
    assert cal["note"] is None


# ──────────────────────────────────────────────
# The actuation guard
# ──────────────────────────────────────────────

class _Orchestrator:
    """The guard's dependencies only."""

    def __init__(self, calibrated, allow_override=False):
        self._vision = _Sensor(
            (0.31, 1.84, -0.42) if calibrated
            else PLACEHOLDER_DENSITY_POLY_COEFFS)
        self._allow_uncalibrated_actuation = allow_override
        self._warned_uncalibrated_actuation = False

    _density_may_actuate = OpenCycloOrchestrator._density_may_actuate


def test_an_uncalibrated_sensor_may_not_actuate():
    assert _Orchestrator(calibrated=False)._density_may_actuate(
        "automated harvest") is False


def test_a_calibrated_sensor_may_actuate():
    assert _Orchestrator(calibrated=True)._density_may_actuate(
        "automated harvest") is True


def test_the_override_is_honoured_but_must_be_explicit():
    """An operator can still choose to run on a colour ratio -- knowingly."""
    assert _Orchestrator(calibrated=False, allow_override=True
                         )._density_may_actuate("automated harvest") is True


def test_the_block_is_logged_as_an_error_naming_the_cause(caplog):
    orch = _Orchestrator(calibrated=False)
    with caplog.at_level(logging.ERROR, logger="opencyclo"):
        orch._density_may_actuate("automated harvest")
    text = caplog.text
    assert "BLOCKED" in text
    assert "colour ratio" in text
    assert "automated harvest" in text


def test_the_override_warns_rather_than_passing_silently(caplog):
    orch = _Orchestrator(calibrated=False, allow_override=True)
    with caplog.at_level(logging.WARNING, logger="opencyclo"):
        orch._density_may_actuate("automated harvest")
    assert "UNCALIBRATED" in caplog.text


def test_the_warning_is_not_repeated_every_cycle(caplog):
    """The loop runs continuously; one line per run, not one per tick."""
    orch = _Orchestrator(calibrated=False)
    with caplog.at_level(logging.ERROR, logger="opencyclo"):
        for _ in range(50):
            orch._density_may_actuate("automated harvest")
    assert caplog.text.count("BLOCKED") == 1


def test_a_calibrated_sensor_logs_nothing(caplog):
    orch = _Orchestrator(calibrated=True)
    with caplog.at_level(logging.WARNING, logger="opencyclo"):
        orch._density_may_actuate("automated harvest")
    assert caplog.text == ""


def test_the_guard_default_is_to_refuse():
    """The default must be the safe one, so nothing has to opt out."""
    assert _Orchestrator(calibrated=False)._allow_uncalibrated_actuation is False


# ──────────────────────────────────────────────
# What the guard deliberately does not do
# ──────────────────────────────────────────────

def test_the_reading_is_still_available_when_blocked():
    """Only actuation is withheld. Blinding the operator as well would be a
    worse failure than the one being prevented."""
    sensor = _Sensor(PLACEHOLDER_DENSITY_POLY_COEFFS)
    assert sensor.is_calibrated is False
    assert sensor.calibration_state["coefficients"] == \
        PLACEHOLDER_DENSITY_POLY_COEFFS


def test_no_calibration_is_invented():
    """The guard must not supply coefficients of its own."""
    source = (Path(__file__).resolve().parent.parent / "vision_density.py"
              ).read_text()
    assert "CALIBRATION_REQUIRED_NOTE" in source
    # No fitted-looking default smuggled in beside the placeholder.
    assert source.count("density_poly_coeffs=") == 0


# ──────────────────────────────────────────────
# The carbon endpoint, /api/v1/co2
#
# It published kilograms of sequestered CO2 derived from the same colour
# ratio, called the instantaneous standing stock a "total", and reported a
# daily figure that was that number times 0.1.
# ──────────────────────────────────────────────

import telemetry_api as _api                                  # noqa: E402

#: The telemetry API disables itself without FastAPI, which is a declared
#: dependency (requirements.txt) and installed in CI, so these run there.
#: Skipped only on a machine that genuinely lacks it -- never to hide a
#: failure.
needs_fastapi = pytest.mark.skipif(
    not _api.FASTAPI_AVAILABLE,
    reason="FastAPI is not installed, so telemetry_api disables its app")


def test_the_module_imports_without_fastapi_at_all():
    """Regression: it could not.

    `ws_clients: set[WebSocket] = set()` was annotated unquoted at module
    level. Module-level annotations are evaluated at import and WebSocket is
    bound only inside the try:, so the module raised NameError before its own
    `except ImportError` branch could set FASTAPI_AVAILABLE = False. That
    fallback, and the "Telemetry API disabled" message, were unreachable --
    the module could not be imported without FastAPI, which is precisely what
    the fallback exists to permit. CI installs no FastAPI by default and this
    is what turned its control-system job red.
    """
    source = (Path(__file__).resolve().parent.parent / "telemetry_api.py"
              ).read_text()
    assert 'ws_clients: "set[WebSocket]"' in source, \
        "the annotation must stay quoted, or import breaks without FastAPI"
    # And the fallback it unblocks is still there to be reached.
    assert "FASTAPI_AVAILABLE = False" in source
    assert "app = None" in source


def test_the_api_declares_its_own_dependency():
    """fastapi was imported, documented and polled, but never declared."""
    reqs = (Path(__file__).resolve().parent.parent / "requirements.txt"
            ).read_text()
    assert "fastapi>=" in reqs
    assert "uvicorn>=" in reqs


def _carbon_payload(monkeypatch, calibrated):
    """Call the /api/v1/co2 handler with a seeded history.

    Awaits the route handler directly rather than going through starlette's
    TestClient, which would pull an HTTP client into the test dependencies for
    no gain.
    """
    import telemetry_api as api

    coeffs = (0.31, 1.84, -0.42) if calibrated \
        else PLACEHOLDER_DENSITY_POLY_COEFFS
    real_get_config = api.get_config

    def fake_get_config():
        cfg = dict(real_get_config())
        cfg["vision"] = type("v", (), {"density_poly_coeffs": coeffs})()
        return cfg

    monkeypatch.setattr(api, "get_config", fake_get_config)
    monkeypatch.setattr(api.telemetry, "get_history",
                        lambda key, limit=0: [{"value": 2.4}])

    import asyncio
    import json
    for route in api.app.routes:
        if getattr(route, "path", None) == "/api/v1/co2":
            response = asyncio.run(route.endpoint())
            return json.loads(response.body)
    raise AssertionError("/api/v1/co2 route not found")


@needs_fastapi
def test_the_carbon_endpoint_publishes_nothing_while_uncalibrated(monkeypatch):
    body = _carbon_payload(monkeypatch, calibrated=False)
    assert body["density_sensor_calibrated"] is False
    assert body["co2_kg_standing"] is None
    assert body["biomass_kg_standing"] is None
    assert body["biomass_density_g_l"] is None


@needs_fastapi
def test_the_carbon_endpoint_reports_the_standing_stock_once_calibrated(monkeypatch):
    body = _carbon_payload(monkeypatch, calibrated=True)
    assert body["density_sensor_calibrated"] is True
    # 2.4 g/L in 1000 L is 2.4 kg of biomass, times 1.83 is 4.392 kg CO2.
    # Garage profile uses 19 L, so accept either reactor.
    volume = body["reactor_volume_l"]
    # The endpoint rounds to 3 decimals, so the test rounds too rather than
    # loosening the tolerance until it passes.
    expected = round(2.4 * volume / 1000.0 * 1.83, 3)
    assert body["co2_kg_standing"] == expected
    assert body["biomass_kg_standing"] == round(2.4 * volume / 1000.0, 4)


@needs_fastapi
def test_the_misleading_keys_are_explicitly_null(monkeypatch):
    """Not removed: a consumer reading a deleted key gets no signal, while a
    null is visibly 'this was wrong and is not being replaced'."""
    for calibrated in (True, False):
        body = _carbon_payload(monkeypatch, calibrated=calibrated)
        assert body["co2_kg_total"] is None
        assert body["co2_kg_today"] is None


@needs_fastapi
def test_cumulative_sequestration_is_declared_unmeasured(monkeypatch):
    """It cannot be derived from the standing stock without double-counting
    every harvest, so it is null and says why."""
    body = _carbon_payload(monkeypatch, calibrated=True)
    assert body["cumulative_sequestration_kg"] is None
    assert "NOT MEASURED" in body["cumulative_sequestration_note"]
    assert "double-count" in body["cumulative_sequestration_note"]


@needs_fastapi
def test_the_standing_stock_caveat_always_travels_with_the_number(monkeypatch):
    for calibrated in (True, False):
        body = _carbon_payload(monkeypatch, calibrated=calibrated)
        joined = " ".join(body["caveats"])
        assert "not cumulative sequestration" in joined


@needs_fastapi
def test_the_calibration_caveat_leads_when_uncalibrated(monkeypatch):
    body = _carbon_payload(monkeypatch, calibrated=False)
    assert "UNCALIBRATED" in body["caveats"][0]


@needs_fastapi
def test_the_stoichiometric_ratio_is_unchanged(monkeypatch):
    """44 g CO2 per 24 g C is about 1.83 g per g of biomass; that part was
    never wrong and is not being touched."""
    body = _carbon_payload(monkeypatch, calibrated=True)
    assert body["stoichiometric_ratio"] == 1.83
    assert 44.0 / 24.0 == pytest.approx(1.83, abs=0.02)
