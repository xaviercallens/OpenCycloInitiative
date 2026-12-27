"""
OpenCyclo OS — Unit Tests: pH Control Direction and CO₂ Interlock
==================================================================

These tests pin the behaviour that the review of 27 December 2026 found
missing or inverted. Each one fails against the previous revision.

What is locked here:

  1. The CO₂ loop is REVERSE ACTING. Demand rises as pH rises above the
     setpoint. The previous revision used positive gains, so `output_limits`
     clamped the demand to zero exactly when CO₂ was needed, and produced a
     positive demand when the culture was already too acidic.

  2. A sensor that cannot be read raises SensorUnavailable. It does not
     return 7.0, and it does not quietly become a simulator.

  3. A simulated reading never authorises actuation.

  4. The interlock latches on a low pH, on a valve left open too long, and on
     a reading that has gone stale, and only an operator clears it.

  5. The pH-shock drive phase is bounded in time.

Run: pytest software/opencyclo_os/tests/test_ph_safety.py -q
"""

import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import GARAGE_PH, INDUSTRIAL_PH  # noqa: E402
from ph_stat_co2 import (  # noqa: E402
    CO2_OPEN_THRESHOLD_PCT,
    CO2Interlock,
    CO2Valve,
    GaragePHSensor,
    IndustrialPHSensor,
    InterlockTrip,
    PHReading,
    PHStatController,
    SensorUnavailable,
    make_co2_pid,
)


# ──────────────────────────────────────────────
# 1. Control direction
# ──────────────────────────────────────────────

class TestControlDirection:
    """Adding CO₂ lowers pH, so demand must rise with pH. Not fall."""

    @pytest.mark.parametrize("cfg", [GARAGE_PH, INDUSTRIAL_PH], ids=["garage", "industrial"])
    def test_demand_is_positive_above_setpoint(self, cfg):
        """Too alkaline is the one condition where CO₂ is wanted."""
        pid = make_co2_pid(cfg)
        assert pid(cfg.setpoint + 0.8) > 0.0

    @pytest.mark.parametrize("cfg", [GARAGE_PH, INDUSTRIAL_PH], ids=["garage", "industrial"])
    def test_demand_is_zero_below_setpoint(self, cfg):
        """Too acidic must never ask for more acid."""
        pid = make_co2_pid(cfg)
        assert pid(cfg.setpoint - 1.5) == 0.0

    def test_demand_increases_with_alkalinity(self):
        """Monotonic in the right direction across the working range."""
        deviations = [0.1, 0.3, 0.6, 1.0, 2.0]
        demands = []
        for dev in deviations:
            pid = make_co2_pid(INDUSTRIAL_PH)
            demands.append(pid(INDUSTRIAL_PH.setpoint + dev))
        assert demands == sorted(demands)
        assert demands[0] < demands[-1]

    def test_the_old_sign_is_gone(self):
        """The specific inversion the review demonstrated.

        With the defective sign, pH 5.00 against a 6.8 setpoint and Kp 5.0
        gave a demand of 9.00% -- past the 5% gate -- while pH 7.60 gave 0.00.
        """
        acidic = make_co2_pid(INDUSTRIAL_PH)(5.00)
        alkaline = make_co2_pid(INDUSTRIAL_PH)(7.60)
        assert acidic == 0.0, "an acidic culture must not call for CO2"
        assert alkaline > acidic
        assert acidic <= CO2_OPEN_THRESHOLD_PCT


# ──────────────────────────────────────────────
# 2. Sensors refuse to invent readings
# ──────────────────────────────────────────────

class TestSensorHonesty:

    @pytest.mark.asyncio
    async def test_garage_sensor_raises_without_hardware(self):
        sensor = GaragePHSensor(simulate=False)
        await sensor.initialize()
        with pytest.raises(SensorUnavailable):
            await sensor.read_ph()

    @pytest.mark.asyncio
    async def test_industrial_sensor_raises_without_hardware(self):
        sensor = IndustrialPHSensor(simulate=False)
        await sensor.initialize()
        with pytest.raises(SensorUnavailable):
            await sensor.read_ph()

    @pytest.mark.asyncio
    async def test_no_sensor_returns_a_plausible_ph(self):
        """The old fallback produced 7.0-7.3, in the middle of the range."""
        for sensor in (GaragePHSensor(simulate=False), IndustrialPHSensor(simulate=False)):
            await sensor.initialize()
            try:
                value = await sensor.read_ph()
            except SensorUnavailable:
                continue
            pytest.fail(f"{type(sensor).__name__} invented pH {value}")

    @pytest.mark.asyncio
    async def test_simulated_reading_is_flagged(self):
        sensor = GaragePHSensor(simulate=True)
        await sensor.initialize()
        reading = await sensor.read()
        assert reading.simulated is True
        assert reading.trustworthy is False

    @pytest.mark.asyncio
    async def test_real_reading_would_be_trustworthy(self):
        """PHReading's own contract, independent of any hardware."""
        assert PHReading(value=7.1, simulated=False, monotonic_s=0.0).trustworthy
        assert not PHReading(value=7.1, simulated=True, monotonic_s=0.0).trustworthy
        assert not PHReading(value=99.0, simulated=False, monotonic_s=0.0).trustworthy


# ──────────────────────────────────────────────
# 3. The interlock
# ──────────────────────────────────────────────

def _reading(ph: float, simulated: bool = False) -> PHReading:
    return PHReading(value=ph, simulated=simulated, monotonic_s=0.0)


class TestInterlock:

    def test_permits_a_normal_reading(self):
        lock = CO2Interlock(GARAGE_PH)
        assert lock.permit(_reading(7.4), valve_open_s=0.0) is True
        assert lock.tripped is False

    def test_trips_below_the_cutoff(self):
        lock = CO2Interlock(GARAGE_PH)
        assert lock.permit(_reading(GARAGE_PH.hard_low_ph_cutoff - 0.1), 0.0) is False
        assert lock.tripped is True
        assert lock.reason is InterlockTrip.LOW_PH

    def test_trip_latches(self):
        lock = CO2Interlock(GARAGE_PH)
        lock.permit(_reading(3.0), 0.0)
        # A healthy reading afterwards must not re-arm it.
        assert lock.permit(_reading(7.4), 0.0) is False
        assert lock.tripped is True

    def test_operator_reset_clears_it(self):
        lock = CO2Interlock(GARAGE_PH)
        lock.permit(_reading(3.0), 0.0)
        lock.reset()
        assert lock.tripped is False
        assert lock.reason is InterlockTrip.NONE
        assert lock.permit(_reading(7.4), 0.0) is True

    def test_trips_when_the_valve_has_been_open_too_long(self):
        lock = CO2Interlock(GARAGE_PH)
        assert lock.permit(_reading(7.4), GARAGE_PH.max_valve_open_s + 1.0) is False
        assert lock.reason is InterlockTrip.VALVE_OPEN_TOO_LONG

    def test_a_missing_reading_permits_nothing(self):
        lock = CO2Interlock(GARAGE_PH)
        assert lock.permit(None, 0.0) is False
        # One dropped sample is not yet a fault.
        assert lock.tripped is False

    def test_a_missing_reading_eventually_trips(self):
        lock = CO2Interlock(GARAGE_PH)
        lock._last_good_s = -GARAGE_PH.reading_stale_s * 2  # age it
        assert lock.permit(None, 0.0) is False
        assert lock.reason is InterlockTrip.READING_STALE

    def test_a_simulated_reading_permits_nothing(self):
        lock = CO2Interlock(GARAGE_PH)
        assert lock.permit(_reading(7.9, simulated=True), 0.0) is False

    def test_an_out_of_range_reading_trips(self):
        lock = CO2Interlock(GARAGE_PH)
        assert lock.permit(_reading(-1.0), 0.0) is False
        assert lock.reason is InterlockTrip.SENSOR_UNAVAILABLE

    def test_shock_lowers_the_cutoff_but_keeps_one(self):
        lock = CO2Interlock(GARAGE_PH)
        # A deliberate shock to 4.5 must be allowed to pass the normal cutoff,
        # while an overshoot well past it still trips.
        assert lock.permit(_reading(4.2), 0.0, low_ph_cutoff=3.5) is True
        assert lock.permit(_reading(3.4), 0.0, low_ph_cutoff=3.5) is False
        assert lock.reason is InterlockTrip.LOW_PH


# ──────────────────────────────────────────────
# 4. The valve
# ──────────────────────────────────────────────

class TestValveOpenDuration:

    @pytest.mark.asyncio
    async def test_duration_is_zero_when_shut(self):
        valve = CO2Valve(relay_pin=27)
        await valve.initialize()
        assert valve.open_duration_s == 0.0

    @pytest.mark.asyncio
    async def test_duration_grows_while_open(self):
        valve = CO2Valve(relay_pin=27)
        await valve.initialize()
        valve.open()
        await asyncio.sleep(0.05)
        assert valve.open_duration_s >= 0.04

    @pytest.mark.asyncio
    async def test_duration_resets_on_close(self):
        valve = CO2Valve(relay_pin=27)
        await valve.initialize()
        valve.open()
        await asyncio.sleep(0.02)
        valve.close()
        assert valve.open_duration_s == 0.0

    @pytest.mark.asyncio
    async def test_close_is_unconditional(self):
        """A stale _is_open must not leave the pin energized."""
        valve = CO2Valve(relay_pin=27)
        await valve.initialize()
        valve.open()
        valve._is_open = False  # simulate a desynchronised view
        valve.close()
        assert valve.is_open is False


# ──────────────────────────────────────────────
# 5. The controller refuses to dose on bad data
# ──────────────────────────────────────────────

class TestControllerRefusesBadData:

    @pytest.mark.asyncio
    async def test_latest_ph_is_none_before_any_reading(self):
        controller = PHStatController()
        assert controller.latest_ph is None

    @pytest.mark.asyncio
    async def test_valve_stays_shut_when_the_sensor_fails(self, monkeypatch):
        controller = PHStatController()
        await controller.initialize()

        async def always_fails():
            raise SensorUnavailable("probe disconnected")

        monkeypatch.setattr(controller._sensor, "read_ph", always_fails)

        task = asyncio.create_task(controller.run())
        await asyncio.sleep(0.3)
        controller.stop()
        await asyncio.sleep(0.1)
        task.cancel()

        assert controller.valve_is_open is False
        assert controller.latest_ph is None
        assert controller.sensor_fault is not None
        controller.cleanup()

    @pytest.mark.asyncio
    async def test_valve_stays_shut_on_simulated_readings(self, monkeypatch):
        """Even a high pH from a simulated probe must not open the valve."""
        controller = PHStatController()
        await controller.initialize()
        monkeypatch.setattr(controller._sensor, "simulated", True)

        async def alkaline():
            return 9.0  # far above every threshold

        monkeypatch.setattr(controller._sensor, "read_ph", alkaline)

        task = asyncio.create_task(controller.run())
        await asyncio.sleep(0.3)
        controller.stop()
        await asyncio.sleep(0.1)
        task.cancel()

        assert controller.valve_is_open is False
        controller.cleanup()


# ──────────────────────────────────────────────
# 6. The pH shock is bounded
# ──────────────────────────────────────────────

class TestPHShockIsBounded:

    @pytest.mark.asyncio
    async def test_drive_phase_times_out(self, monkeypatch):
        """A probe stuck high used to hold the valve open forever."""
        controller = PHStatController()
        await controller.initialize()
        monkeypatch.setattr(controller._sensor, "simulated", False)

        async def stuck_high():
            return 7.4  # never reaches the 4.5 shock target

        monkeypatch.setattr(controller._sensor, "read_ph", stuck_high)
        # Shrink the timeout so the test does not take an hour.
        object.__setattr__(controller._ph_cfg, "shock_drive_timeout_s", 0.3)
        object.__setattr__(controller._ph_cfg, "sample_interval_s", 0.05)

        with pytest.raises(TimeoutError):
            await controller.override_ph_shock()

        assert controller.valve_is_open is False
        controller.cleanup()

    @pytest.mark.asyncio
    async def test_shock_aborts_when_the_sensor_dies_mid_run(self, monkeypatch):
        controller = PHStatController()
        await controller.initialize()
        monkeypatch.setattr(controller._sensor, "simulated", False)
        object.__setattr__(controller._ph_cfg, "sample_interval_s", 0.02)
        object.__setattr__(controller._ph_cfg, "reading_stale_s", 0.05)
        object.__setattr__(controller._ph_cfg, "shock_drive_timeout_s", 5.0)

        async def dies():
            raise SensorUnavailable("probe fell out of the vessel")

        monkeypatch.setattr(controller._sensor, "read_ph", dies)

        with pytest.raises(RuntimeError):
            await controller.override_ph_shock()

        assert controller.valve_is_open is False
        controller.cleanup()

    @pytest.mark.asyncio
    async def test_shock_closes_the_valve_when_cancelled(self, monkeypatch):
        controller = PHStatController()
        await controller.initialize()
        monkeypatch.setattr(controller._sensor, "simulated", False)
        object.__setattr__(controller._ph_cfg, "sample_interval_s", 0.02)

        async def stuck_high():
            return 7.4

        monkeypatch.setattr(controller._sensor, "read_ph", stuck_high)

        task = asyncio.create_task(controller.override_ph_shock())
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert controller.valve_is_open is False
        controller.cleanup()
