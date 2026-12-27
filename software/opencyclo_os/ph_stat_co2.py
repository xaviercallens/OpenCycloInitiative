"""
OpenCyclo OS — pH-Stat CO₂ Dosing Controller
=============================================

Reads pH from the sensor, runs a PID loop, and controls the CO₂ solenoid
valve to maintain a stable pH setpoint.

Hardware profiles:
  GARAGE:      DF-Robot analog pH sensor via ADS1115 ADC → relay solenoid
  INDUSTRIAL:  Atlas Scientific I2C pH probe → PWM proportional solenoid

Also implements the pH Shock emergency override (SOP-104) for contamination
response: drops pH to 4.5 and holds for 4 hours to kill zooplankton predators
while Chlorella survives.

⚠️ THE INTERLOCKS IN THIS FILE ARE NOT A SAFETY DEVICE. They are firmware. A
process that is killed, a machine that loses power mid-write, a crashed event
loop or a GPIO left in an undefined state all stop enforcing them, and the
solenoid stays wherever it was. A CO2 solenoid must be the normally-closed type
so that losing power closes it, and a vessel being dosed with CO2 wants an
independent pH alarm that answers to no software. Fit both. What follows reduces
the number of ways the controller itself can hurt the culture; it cannot make
the system safe.

Spec reference: technical_specifications.md §2.3
Garage reference: OPENCYCLO V0.1-ALPHA §3 Test A
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from simple_pid import PID

from config import (
    ACTIVE_PROFILE,
    ALLOW_SIMULATED_SENSORS,
    Profile,
    OperatingState,
    get_config,
)
from utils.logger import log_sensor_data

logger = logging.getLogger("opencyclo")

class SensorUnavailable(RuntimeError):
    """The sensor could not produce a trustworthy reading.

    Raised instead of returning a plausible number. Every caller must either
    handle it or let it propagate -- what it must never do is treat the absence
    of a reading as a reading. A controller that doses reagent from an invented
    pH is worse than one that stops.
    """


@dataclass(frozen=True)
class PHReading:
    """A pH measurement and where it came from."""
    value: float
    simulated: bool
    monotonic_s: float

    @property
    def trustworthy(self) -> bool:
        """True only for a real measurement from real hardware."""
        return not self.simulated and 0.0 <= self.value <= 14.0


# ──────────────────────────────────────────────
# Hardware Abstraction Layer
# ──────────────────────────────────────────────

class PHSensorBase:
    """Abstract pH sensor interface."""

    #: True when this instance is returning synthetic data.
    simulated: bool = False

    async def read_ph(self) -> float:
        """Return pH, or raise SensorUnavailable. Never a fallback value."""
        raise NotImplementedError

    async def read(self) -> PHReading:
        """Read with provenance attached."""
        value = await self.read_ph()
        return PHReading(
            value=value,
            simulated=self.simulated,
            monotonic_s=time.monotonic(),
        )


class GaragePHSensor(PHSensorBase):
    """
    DF-Robot analog pH sensor read via ADS1115 ADC on I2C.

    Calibration:
      - pH 7.0 buffer → record voltage (V_neutral)
      - pH 4.0 buffer → record voltage (V_acid)
      - Linear interpolation: pH = slope * voltage + offset
    """

    def __init__(self, simulate: Optional[bool] = None):
        self._adc = None
        self._channel = None
        # Default calibration — MUST be calibrated with buffer solutions.
        # NOTE on units: `voltage` from AnalogIn is in VOLTS, so the slope here
        # is pH per volt despite the comment that used to read "mV/pH". The
        # two-point calibration promised in the class docstring is implemented
        # in deploy/calibration.py; these defaults are a starting point only.
        self._slope = -5.7       # pH per volt (DF-Robot V2, uncalibrated)
        self._offset = 21.34     # pH at 0 V (intercept)
        # Simulation is opt-in. It is NOT a fallback for broken hardware.
        self.simulated = ALLOW_SIMULATED_SENSORS if simulate is None else simulate
        self._init_error: Optional[str] = None

    async def initialize(self):
        """Initialize the ADS1115 ADC. Runs in executor to avoid blocking."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._init_hardware)

    def _init_hardware(self):
        if self.simulated:
            logger.warning(
                "pH sensor running in SIMULATION mode: readings are synthetic "
                "and the CO2 valve will NOT be actuated from them."
            )
            return
        try:
            import board
            import busio
            import adafruit_ads1x15.ads1115 as ADS
            from adafruit_ads1x15.analog_in import AnalogIn

            i2c = busio.I2C(board.SCL, board.SDA)
            ads = ADS.ADS1115(i2c)
            self._channel = AnalogIn(ads, ADS.P0)
            logger.info("Garage pH sensor (ADS1115) initialized on I2C")
        except Exception as exc:
            # Record the failure; do NOT quietly become a simulator.
            self._init_error = str(exc)
            self._channel = None
            logger.error(
                f"ADS1115 init FAILED ({exc}). pH readings are unavailable and "
                f"the CO2 valve stays shut. Set OPENCYCLO_SIMULATE=1 to run "
                f"without hardware."
            )

    async def read_ph(self) -> float:
        if self.simulated:
            # Synthetic drift upward (algae consuming CO₂). Flagged as
            # simulated by PHSensorBase.read(); never actuated from.
            return round(7.0 + 0.3 * (time.monotonic() % 60) / 60.0, 2)

        if self._channel is None:
            raise SensorUnavailable(
                f"ADS1115 pH sensor not initialized"
                + (f": {self._init_error}" if self._init_error else "")
            )

        loop = asyncio.get_running_loop()
        try:
            voltage = await loop.run_in_executor(None, lambda: self._channel.voltage)
        except Exception as exc:
            raise SensorUnavailable(f"ADS1115 read failed: {exc}") from exc

        ph = self._slope * voltage + self._offset
        if not (0.0 <= ph <= 14.0):
            # Out of range means the probe, the board gain or the wiring is
            # wrong. Clamping would hide that behind a usable-looking number.
            raise SensorUnavailable(
                f"pH {ph:.2f} from {voltage:.3f} V is outside 0-14; "
                f"check the probe, the board gain and the calibration"
            )
        return round(ph, 2)


class IndustrialPHSensor(PHSensorBase):
    """
    Atlas Scientific EZO-pH sensor via I2C (smbus2).

    Default I2C address: 0x63
    Command: 'R' → returns pH as ASCII float
    """

    I2C_ADDRESS = 0x63

    def __init__(self, bus_number: int = 1, simulate: Optional[bool] = None):
        self._bus_number = bus_number
        self._bus = None
        self.simulated = ALLOW_SIMULATED_SENSORS if simulate is None else simulate
        self._init_error: Optional[str] = None

    async def initialize(self):
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._init_hardware)

    def _init_hardware(self):
        if self.simulated:
            logger.warning(
                "pH sensor running in SIMULATION mode: readings are synthetic "
                "and the CO2 valve will NOT be actuated from them."
            )
            return
        try:
            import smbus2
            self._bus = smbus2.SMBus(self._bus_number)
            logger.info(f"Atlas Scientific pH sensor initialized on I2C bus {self._bus_number}")
        except Exception as exc:
            self._init_error = str(exc)
            self._bus = None
            logger.error(
                f"smbus2 init FAILED ({exc}). pH readings are unavailable and "
                f"the CO2 valve stays shut. Set OPENCYCLO_SIMULATE=1 to run "
                f"without hardware."
            )

    async def read_ph(self) -> float:
        if self.simulated:
            return round(6.8 + 0.2 * (time.monotonic() % 30) / 30.0, 2)

        if self._bus is None:
            raise SensorUnavailable(
                "Atlas Scientific pH sensor not initialized"
                + (f": {self._init_error}" if self._init_error else "")
            )

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._read_atlas)

    def _read_atlas(self) -> float:
        """Read the EZO-pH circuit.

        Every failure path raises. This used to `return 7.0` on both an error
        response code and an exception -- an in-band value in the middle of the
        working range, which the PID then treated as a real measurement and
        dosed CO2 against. A probe that falls out of the vessel must stop the
        loop, not re-centre it.
        """
        try:
            # Send 'R' (read) command
            self._bus.write_byte(self.I2C_ADDRESS, ord('R'))
            time.sleep(0.9)  # Atlas EZO needs ~900ms for pH reading
            # Read response (max 31 bytes)
            raw = self._bus.read_i2c_block_data(self.I2C_ADDRESS, 0x00, 31)
        except Exception as exc:
            raise SensorUnavailable(f"Atlas pH I2C transfer failed: {exc}") from exc

        if raw[0] != 1:  # 1 = success; 2 = syntax error, 254 = pending, 255 = no data
            raise SensorUnavailable(
                f"Atlas EZO-pH returned status {raw[0]} (1 = success)"
            )

        ph_str = "".join(chr(b) for b in raw[1:] if b != 0).strip()
        try:
            ph = float(ph_str)
        except ValueError as exc:
            raise SensorUnavailable(
                f"Atlas EZO-pH returned unparseable payload {ph_str!r}"
            ) from exc

        if not (0.0 <= ph <= 14.0):
            raise SensorUnavailable(f"Atlas EZO-pH returned {ph}, outside 0-14")
        return round(ph, 2)


# ──────────────────────────────────────────────
# CO₂ Valve Control
# ──────────────────────────────────────────────

class CO2Valve:
    """Controls the CO₂ solenoid valve via GPIO relay."""

    def __init__(self, relay_pin: int):
        self._pin = relay_pin
        self._gpio = None
        self._is_open = False
        self._opened_at: Optional[float] = None

    async def initialize(self):
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._init_gpio)

    def _init_gpio(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self._pin, GPIO.OUT, initial=GPIO.LOW)
            self._gpio = GPIO
            logger.info(f"CO₂ solenoid valve initialized on GPIO {self._pin}")
        except Exception as exc:
            logger.warning(f"GPIO init failed ({exc}), using simulated CO₂ valve")
            self._gpio = None

    @property
    def open_duration_s(self) -> float:
        """How long the valve has been continuously open; 0.0 when shut."""
        if not self._is_open or self._opened_at is None:
            return 0.0
        return time.monotonic() - self._opened_at

    def open(self):
        """Open the CO₂ valve (energize solenoid)."""
        if not self._is_open:
            self._opened_at = time.monotonic()
            if self._gpio:
                self._gpio.output(self._pin, self._gpio.HIGH)
            self._is_open = True
            logger.debug("CO₂ valve OPENED")

    def close(self):
        """Close the CO₂ valve (de-energize solenoid).

        Unconditional: it writes the pin LOW whatever this object believes the
        current state to be, so a stale `_is_open` cannot leave a physically
        open valve behind.
        """
        if self._gpio:
            self._gpio.output(self._pin, self._gpio.LOW)
        if self._is_open:
            logger.debug("CO₂ valve CLOSED")
        self._is_open = False
        self._opened_at = None

    @property
    def is_open(self) -> bool:
        return self._is_open

    def cleanup(self):
        """Release GPIO resources."""
        self.close()
        if self._gpio:
            self._gpio.cleanup(self._pin)


# ──────────────────────────────────────────────
# CO₂ Interlock
# ──────────────────────────────────────────────

class InterlockTrip(Enum):
    """Why the interlock latched."""
    NONE = "NONE"
    LOW_PH = "LOW_PH"
    VALVE_OPEN_TOO_LONG = "VALVE_OPEN_TOO_LONG"
    READING_STALE = "READING_STALE"
    SENSOR_UNAVAILABLE = "SENSOR_UNAVAILABLE"
    SIMULATED_SENSOR = "SIMULATED_SENSOR"


class CO2Interlock:
    """Bounds the CO₂ valve independently of whatever the controller wants.

    The controller asks; this says yes or no. It latches: once tripped it keeps
    refusing until a human calls reset(), because every condition it trips on
    means something is wrong with the probe, the gas supply or the setpoint, and
    re-arming automatically would simply repeat the event.

    It exists because the previous revision had nothing of the kind. The only
    thing standing between the culture and a solenoid stuck open was the control
    loop's own arithmetic -- and in the industrial profile that arithmetic had
    the wrong sign (see PHStatController).

    ⚠️ Not a safety device. See the module docstring.
    """

    def __init__(self, ph_cfg):
        self._cfg = ph_cfg
        self.tripped = False
        self.reason = InterlockTrip.NONE
        self._tripped_at: Optional[float] = None
        self._last_good_s: Optional[float] = None

    def _trip(self, reason: InterlockTrip, detail: str):
        if not self.tripped:
            self.tripped = True
            self.reason = reason
            self._tripped_at = time.monotonic()
            logger.critical(
                f"🚨 CO₂ INTERLOCK TRIPPED [{reason.value}]: {detail}. "
                f"The valve is latched shut until an operator resets it."
            )

    def reset(self):
        """Clear a latched trip. Operator action only."""
        if self.tripped:
            logger.warning(
                f"CO₂ interlock reset (was {self.reason.value}). Find out why it "
                f"tripped before trusting this."
            )
        self.tripped = False
        self.reason = InterlockTrip.NONE
        self._tripped_at = None
        self._last_good_s = time.monotonic()

    def permit(
        self,
        reading: Optional[PHReading],
        valve_open_s: float,
        *,
        low_ph_cutoff: Optional[float] = None,
    ) -> bool:
        """May the CO₂ valve be open right now?

        Pass `reading=None` when the sensor could not be read. Call this on
        every control iteration, before the controller runs, and apply the
        answer to the valve after it.

        `low_ph_cutoff` overrides the configured cutoff for the duration of a
        deliberate pH shock, which drives the culture below normal limits on
        purpose.
        """
        now = time.monotonic()
        cutoff = self._cfg.hard_low_ph_cutoff if low_ph_cutoff is None else low_ph_cutoff

        # 1. A valve that has been open too long is a stuck valve or a dead
        #    probe until proven otherwise. Checked first: it holds whether or
        #    not a reading arrived.
        if valve_open_s > self._cfg.max_valve_open_s:
            self._trip(
                InterlockTrip.VALVE_OPEN_TOO_LONG,
                f"open for {valve_open_s:.0f}s, limit {self._cfg.max_valve_open_s:.0f}s",
            )

        # 2. No reading at all.
        if reading is None:
            if self._last_good_s is None:
                self._last_good_s = now
            stale_for = now - self._last_good_s
            if stale_for >= self._cfg.reading_stale_s:
                self._trip(
                    InterlockTrip.READING_STALE,
                    f"no valid pH for {stale_for:.0f}s",
                )
            # One dropped reading is not a fault, but it is not a licence to
            # dose either: hold the valve shut until a good one returns.
            return False

        # 3. A synthetic reading never authorises actuation.
        if reading.simulated:
            return False

        if not reading.trustworthy:
            self._trip(
                InterlockTrip.SENSOR_UNAVAILABLE,
                f"reading {reading.value} is not usable",
            )
            return False

        self._last_good_s = now

        # 4. Hard low-pH cutoff.
        if reading.value <= cutoff:
            self._trip(
                InterlockTrip.LOW_PH,
                f"pH {reading.value:.2f} at or below the cutoff {cutoff:.2f}",
            )

        return not self.tripped


# ──────────────────────────────────────────────
# pH-Stat Controller
# ──────────────────────────────────────────────

#: Valve opening (%) above which a PROPORTIONAL valve would be energized.
#: Not used to actuate: neither profile has a proportional valve wired up, so
#: both run hysteresis on pH. Kept for when PWM lands (OQ-3).
#:
#: It used to gate the industrial profile directly, as `output > 5.0`. With
#: Kp = 5.0 that is a 1.0 pH deadband -- the valve would not have opened until
#: pH 7.8 against a 6.8 setpoint -- while the profile's own high_threshold
#: calls for action at 6.9. The two were never consistent.
CO2_OPEN_THRESHOLD_PCT = 5.0


def make_co2_pid(ph_cfg) -> PID:
    """Build the CO₂ demand PID, wired the right way round.

    `simple_pid` computes error = setpoint − measured, so with positive gains
    a pH ABOVE the setpoint gives a NEGATIVE output, which `output_limits`
    then clamps to 0. Adding CO₂ to water lowers pH, so "pH above setpoint"
    is exactly when the valve must open. Positive gains therefore produce a
    controller that shuts the valve when CO₂ is needed and opens it when the
    culture is already too acidic -- positive feedback into acidification.

    Measured on the industrial profile (setpoint 6.8, Kp 5.0) before this fix:

        pH 7.60 -> output  0.00  (valve CLOSED; culture needs CO2)
        pH 5.00 -> output  9.00  (valve OPEN;   culture needs none)

    CO₂ dosing is reverse acting, so the gains are negated here. The gains in
    config.py stay positive and keep their usual meaning; this function is the
    single place that knows the loop's direction.
    """
    return PID(
        Kp=-ph_cfg.kp,
        Ki=-ph_cfg.ki,
        Kd=-ph_cfg.kd,
        setpoint=ph_cfg.setpoint,
        output_limits=(0, 100),  # 0-100% valve opening
    )


class PHStatController:
    """
    Asynchronous pH-stat loop with PID control and pH Shock override.

    In GARAGE mode the PID output drives a relay through a hysteresis band
    (open above high_threshold, close below low_threshold) so the solenoid is
    not chattered. In INDUSTRIAL mode the output is thresholded at
    CO2_OPEN_THRESHOLD_PCT; proportional PWM is not implemented, so the
    "proportional solenoid" is still on/off -- see README.

    Every actuation passes through CO2Interlock, which can refuse it. A
    reading that is missing, out of range or simulated authorises nothing.
    """

    def __init__(self):
        cfg = get_config()
        self._ph_cfg = cfg["ph"]
        self._co2_cfg = cfg["co2_valve"]

        # Instantiate hardware
        if ACTIVE_PROFILE == Profile.GARAGE:
            self._sensor = GaragePHSensor()
        else:
            self._sensor = IndustrialPHSensor()

        self._valve = CO2Valve(self._co2_cfg.relay_pin)
        self._pid = make_co2_pid(self._ph_cfg)
        self.interlock = CO2Interlock(self._ph_cfg)

        # State
        self._running = False
        self._shock_active = False
        self._shock_task: Optional[asyncio.Task] = None
        self._latest_ph: Optional[float] = None
        self._latest_reading: Optional[PHReading] = None
        self._sensor_fault: Optional[str] = None
        self._demand_pct: float = 0.0

    async def initialize(self):
        """Initialize sensor and valve hardware."""
        await self._sensor.initialize()
        await self._valve.initialize()
        logger.info(
            f"pH-Stat initialized: setpoint={self._ph_cfg.setpoint}, "
            f"PID=({self._ph_cfg.kp}, {self._ph_cfg.ki}, {self._ph_cfg.kd})"
        )

    @property
    def latest_ph(self) -> Optional[float]:
        """Most recent pH reading, or None if there isn't a usable one.

        None means "unknown", and callers must render it as unknown rather
        than as a number. It is deliberately not 7.0: a pH-stat that reports
        a plausible neutral value when its probe is dead is worse than one
        that reports nothing.
        """
        return self._latest_ph

    @property
    def latest_reading(self) -> Optional[PHReading]:
        """Most recent reading with its provenance (simulated or real)."""
        return self._latest_reading

    @property
    def sensor_fault(self) -> Optional[str]:
        """Why the last read failed, or None if it succeeded."""
        return self._sensor_fault

    @property
    def demand_pct(self) -> float:
        """Latest PID demand, 0-100%. Telemetry only; see CO2_OPEN_THRESHOLD_PCT."""
        return self._demand_pct

    @property
    def valve_is_open(self) -> bool:
        return self._valve.is_open

    async def _read(self) -> Optional[PHReading]:
        """Read the sensor. Returns None on failure instead of a fallback."""
        try:
            reading = await self._sensor.read()
        except SensorUnavailable as exc:
            self._sensor_fault = str(exc)
            self._latest_ph = None
            self._latest_reading = None
            logger.error(f"pH unavailable: {exc}")
            return None
        self._sensor_fault = None
        self._latest_reading = reading
        self._latest_ph = reading.value
        return reading

    async def run(self):
        """
        Main pH-stat control loop. Call this as an asyncio task.

        The loop reads pH at the configured interval, computes PID output,
        and controls the CO₂ solenoid accordingly.
        """
        self._running = True
        logger.info("pH-Stat control loop STARTED")

        try:
            while self._running:
                # Skip PID during pH Shock override
                if self._shock_active:
                    await asyncio.sleep(self._ph_cfg.sample_interval_s)
                    continue

                reading = await self._read()

                # The interlock decides before the controller does. A missing,
                # simulated or out-of-range reading permits nothing, and a
                # latched trip keeps the valve shut until an operator resets it.
                permitted = self.interlock.permit(
                    reading, self._valve.open_duration_s
                )
                if not permitted:
                    self._valve.close()
                    # Stop the integral winding up while the valve cannot move.
                    self._pid.reset()
                    await asyncio.sleep(self._ph_cfg.sample_interval_s)
                    continue

                assert reading is not None  # permit() returns False without one
                ph = reading.value
                log_sensor_data(logger, "ph", ph, "pH")

                # Reverse acting: output rises as pH rises above the setpoint,
                # which is when CO₂ is wanted. See make_co2_pid().
                output = self._pid(ph)
                self._demand_pct = output

                # Both profiles: hysteresis on pH. Open above the high
                # threshold, close below the low one, hold in between so the
                # solenoid does not chatter around the setpoint.
                #
                # The industrial profile is on/off as well. The 24 V
                # proportional valve is specified but PWM is not implemented
                # (OQ-3), so `output` is published for telemetry and for the
                # future PWM path, and does not actuate anything today. Saying
                # that plainly is better than a threshold that pretends to be
                # proportional control.
                if ph > self._ph_cfg.high_threshold:
                    self._valve.open()
                elif ph < self._ph_cfg.low_threshold:
                    self._valve.close()

                await asyncio.sleep(self._ph_cfg.sample_interval_s)

        except asyncio.CancelledError:
            logger.info("pH-Stat control loop cancelled")
        finally:
            self._valve.close()
            self._running = False

    def stop(self):
        """Signal the control loop to stop."""
        self._running = False

    # ── pH Shock Override (SOP-104) ──────────

    async def override_ph_shock(
        self,
        target_ph: Optional[float] = None,
        hold_hours: Optional[float] = None,
    ):
        """
        Emergency contamination response.

        Floods CO₂ to drop pH to target (default 4.5), holds for the specified
        duration, then restores normal PID operation.

        Chlorella's rigid cell wall survives this; soft-bodied zooplankton
        predators undergo osmotic stress and lyse.
        """
        target = target_ph or self._ph_cfg.shock_target
        hours = hold_hours or self._ph_cfg.shock_hold_hours

        logger.warning(
            f"⚠️  pH SHOCK OVERRIDE ACTIVATED: target pH {target}, hold {hours}h"
        )
        self._shock_active = True

        # A shock drives the culture below its normal operating band on
        # purpose, so the interlock's cutoff is lowered for the duration --
        # but not removed. Overshoot past this kills the Chlorella too.
        shock_cutoff = min(self._ph_cfg.hard_low_ph_cutoff, target - 0.5)

        try:
            # Phase 1: drive pH down with the CO₂ valve fully open.
            #
            # BOUNDED. This was `while True:` with the valve held open and the
            # only exit a reading at or below the target. A probe reading high
            # -- or the old simulated fallback, which never went below 7.0 --
            # left CO₂ flowing into the vessel for as long as the process ran.
            drive_deadline = time.monotonic() + self._ph_cfg.shock_drive_timeout_s
            reached = False
            while time.monotonic() < drive_deadline:
                reading = await self._read()
                if not self.interlock.permit(
                    reading,
                    self._valve.open_duration_s,
                    low_ph_cutoff=shock_cutoff,
                ):
                    self._valve.close()
                    raise RuntimeError(
                        f"pH Shock aborted: interlock "
                        f"[{self.interlock.reason.value}] refused the valve"
                    )
                self._valve.open()
                ph = reading.value
                log_sensor_data(logger, "ph", ph, "pH", mode="shock_drive")
                if ph <= target:
                    reached = True
                    break
                await asyncio.sleep(self._ph_cfg.sample_interval_s)

            if not reached:
                self._valve.close()
                raise TimeoutError(
                    f"pH Shock aborted: pH did not reach {target} within "
                    f"{self._ph_cfg.shock_drive_timeout_s:.0f}s with the valve "
                    f"open. Check the probe, the gas supply and the regulator."
                )

            # Phase 2: Hold at target pH
            logger.warning(f"pH Shock: reached {target}, holding for {hours} hours")
            hold_seconds = hours * 3600
            start = time.monotonic()
            while (time.monotonic() - start) < hold_seconds:
                reading = await self._read()
                if not self.interlock.permit(
                    reading,
                    self._valve.open_duration_s,
                    low_ph_cutoff=shock_cutoff,
                ):
                    self._valve.close()
                    raise RuntimeError(
                        f"pH Shock hold aborted: interlock "
                        f"[{self.interlock.reason.value}] refused the valve"
                    )
                ph = reading.value
                log_sensor_data(logger, "ph", ph, "pH", mode="shock_hold")

                # Simple bang-bang to maintain target during hold
                if ph > target + 0.2:
                    self._valve.open()
                elif ph < target - 0.2:
                    self._valve.close()

                await asyncio.sleep(self._ph_cfg.sample_interval_s)

            # Phase 3: Restore normal operation
            self._valve.close()
            logger.info("pH Shock: hold complete, restoring normal pH-stat operation")

        except asyncio.CancelledError:
            self._valve.close()
            logger.warning("pH Shock override was cancelled")
            raise
        except Exception:
            self._valve.close()
            logger.critical("pH Shock FAILED; CO₂ valve closed", exc_info=True)
            raise
        finally:
            self._valve.close()
            self._shock_active = False
            # Reset PID integrator to avoid windup
            self._pid.reset()

    def cleanup(self):
        """Release hardware resources."""
        self.stop()
        self._valve.cleanup()
