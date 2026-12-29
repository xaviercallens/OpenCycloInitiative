"""
Cyclo-Earth — carbon cycle and temperature response, on published models
=======================================================================
Module: physics/cyclo_earth/carbon_cycle.py

WHY THIS MODULE EXISTS
----------------------
`cyclo_earth.py` represents the natural carbon sinks as two CONSTANTS:

    ocean_sink_gtc_yr      = 2.5
    terrestrial_sink_gtc_yr = 3.1
    natural_sink = ocean + terrestrial          # 5.6 GtC/yr, forever

and subtracts that fixed 5.6 GtC/yr from emissions at every timestep, in
every scenario, no matter what the atmospheric concentration has become.

For a model whose entire purpose is to evaluate CARBON DIOXIDE REMOVAL, that
assumption is not a simplification -- it inverts the central result. The land
and ocean sinks exist BECAUSE the atmosphere is perturbed above its
pre-industrial equilibrium: the ocean takes up carbon because the surface
ocean is undersaturated with respect to a 420 ppm atmosphere. Remove CO2 from
the air and that gradient shrinks; remove enough and it reverses, and the
ocean gives carbon back. A constant sink makes every tonne removed look
permanently removed, and it keeps crediting 5.6 GtC/yr of free drawdown even
in a scenario that has already returned the atmosphere to 280 ppm.

This module replaces that bookkeeping with the standard published response
functions. The sinks are not a parameter here: they are the DECAY of the
impulse-response function, so sink weakening and sink reversal come out of the
model instead of being assumed away.

THE TWO EXTERNAL MODELS, BOTH CITED
-----------------------------------
1. Carbon cycle -- Joos et al. (2013), "Carbon dioxide and climate impulse
   response functions for the computation of greenhouse gas metrics: a
   multi-model analysis", Atmos. Chem. Phys. 13, 2793-2825,
   doi:10.5194/acp-13-2793-2013.

   The PD100 standard case: a 100 GtC pulse added to a present-day background
   of 389 ppm, fitted as a sum of exponentials over 15 Earth system models.
   This is the fit adopted for IPCC greenhouse-gas metric calculations.

       IRF(t) = a0 + a1*exp(-t/tau1) + a2*exp(-t/tau2) + a3*exp(-t/tau3)

   The paper's own headline partitioning is a consistency check on the
   coefficients below: 1000 years after the pulse, 25 +/- 9 % remains airborne,
   the ocean has taken 59 +/- 12 % and the land the remainder, 16 +/- 14 %.
   IRF(1000) from these coefficients is 0.2173 + a1*exp(-1000/394.4) = 0.2357,
   i.e. 23.6 % airborne, inside that range.

   PD100 is the right case for this project: cyclo_earth.py starts from a
   421 ppm present-day background, close to the 389 ppm the fit was made at.
   The preindustrial-background case (PI100) has a different, stronger
   response and must NOT be substituted here.

2. Temperature -- IPCC AR6 WG1 Chapter 5, the Transient Climate Response to
   cumulative CO2 Emissions (TCRE):

       best estimate 1.65 degC per 1000 GtC   (likely range 1.0 to 2.3)
       equivalently  0.45 degC per 1000 GtCO2 (likely range 0.27 to 0.63)

   TCRE is used rather than an equilibrium climate sensitivity because it is
   the quantity AR6 assesses for exactly this question -- warming per tonne
   of carbon emitted -- and because it is near-linear and close to
   path-independent, which an ECS-with-a-single-time-constant is not.

   The previous code applied an EQUILIBRIUM sensitivity (3.0 degC per
   doubling) through a single 15-year ocean time constant. Equilibrium
   sensitivity is reached over centuries to millennia; relaxing to it with a
   15-year e-folding overstates near-term warming and understates the
   long-term commitment. It also computed a radiative forcing and then never
   used it.

WHAT THIS MODULE DELIBERATELY DOES NOT REPORT
---------------------------------------------
AR6 and the literature since establish that warming is NOT perfectly
symmetric between emission and removal: at a given cumulative total,
temperature during a negative-emissions phase differs from the value on the
way up, an offset governed by the Zero Emissions Commitment. AR6 assesses
ZEC50 for 1000 PgC as slightly negative, absolute magnitude below 0.3 degC
with more than 66 % probability.

The SIZE of that asymmetry under negative emissions is model-dependent and
not a settled quantity. No defensible single value exists to put in a
correction term, so this module applies NONE, and
``NEGATIVE_EMISSIONS_ASYMMETRY_CAVEAT`` states what that means: the cooling
this module reports for a removal scenario is an UPPER BOUND on the cooling,
not a prediction of it. Inventing a correction factor here would convert a
known unknown into a false precision, which is worse than the gap.

LINEARITY, WHICH IS A REAL LIMIT AND NOT A DETAIL
-------------------------------------------------
An impulse-response function is a LINEARISATION about the background it was
fitted at. Convolving it with an arbitrary emission path -- which is what this
module does, and what metric calculations do -- assumes responses superpose.
That holds well for perturbations of the size the fit covers. It does NOT
capture carbon-cycle feedbacks that depend on the state itself: permafrost,
vegetation dieback, or the saturation of the Southern Ocean sink under a very
large drawdown. ``check_perturbation_within_calibration`` reports when a
scenario has left the range the fit was made for, rather than returning a
confident number from outside it.
"""

from __future__ import annotations

import math
from typing import Sequence

# ──────────────────────────────────────────────
# Unit conversions
# ──────────────────────────────────────────────

#: Mass of carbon in the atmosphere per ppm of CO2. IPCC AR6 / AR5 value.
GTC_PER_PPM: float = 2.124
PPM_PER_GTC: float = 1.0 / GTC_PER_PPM          # 0.4708 ppm per GtC

#: Molar-mass ratio CO2/C = 44.01/12.011.
C_TO_CO2: float = 44.01 / 12.011                # 3.664

PRE_INDUSTRIAL_CO2_PPM: float = 280.0

# ──────────────────────────────────────────────
# 1. Carbon cycle: Joos et al. (2013) PD100 impulse response
# ──────────────────────────────────────────────

JOOS_2013_SOURCE: str = (
    "Joos et al. (2013), Atmos. Chem. Phys. 13, 2793-2825, "
    "doi:10.5194/acp-13-2793-2013, PD100 standard case: 100 GtC pulse on a "
    "389 ppm present-day background, multi-model mean fit."
)

#: Fraction remaining in the atmosphere as t -> infinity.
JOOS_A0: float = 0.2173
#: (amplitude, time constant in years) for the three decaying modes.
JOOS_MODES: tuple[tuple[float, float], ...] = (
    (0.2240, 394.4),
    (0.2824, 36.54),
    (0.2763, 4.304),
)

#: The pulse size the fit was made for, GtC.
JOOS_PULSE_GTC: float = 100.0


def irf_co2(years: float) -> float:
    """Fraction of a CO2 pulse still airborne `years` after emission.

    This is the Joos et al. (2013) PD100 fit. At t=0 it returns 1.0 by
    construction (the coefficients sum to one); as t grows it decays to
    ``JOOS_A0``, the fraction that stays airborne effectively indefinitely.

    The DECAY of this function is the natural sink. There is no separate sink
    parameter, which is the point of the module.
    """
    if years < 0:
        raise ValueError("years must be non-negative")
    total = JOOS_A0
    for amplitude, tau in JOOS_MODES:
        total += amplitude * math.exp(-years / tau)
    return total


def airborne_fraction_after(years: float) -> float:
    """Alias of ``irf_co2`` named for what it is, for readability in callers.

    Note that the familiar "45 % airborne fraction" is an OBSERVED ratio of
    atmospheric growth to contemporary emissions under a rising emission
    path. It is not a property of a pulse and it is not constant. Reading it
    as a per-pulse coefficient -- and then also subtracting explicit sinks --
    counts the sinks twice.
    """
    return irf_co2(years)


def implied_sink_gtc_per_year(perturbation_gtc: float, years: float) -> float:
    """Instantaneous sink uptake, GtC/yr, for a pulse of `perturbation_gtc`.

    Provided so the contrast with the constant 5.6 GtC/yr can be measured
    rather than argued. Returns a POSITIVE number when carbon is leaving the
    atmosphere and a NEGATIVE one when it is returning -- which is what a
    constant sink can never express.
    """
    derivative = 0.0
    for amplitude, tau in JOOS_MODES:
        derivative += -(amplitude / tau) * math.exp(-years / tau)
    return -perturbation_gtc * derivative


def atmospheric_co2_ppm(
    emissions_gtc_per_year: Sequence[float],
    co2_initial_ppm: float,
    dt: float = 1.0,
) -> list[float]:
    """Atmospheric CO2 path, ppm, by convolving emissions with the IRF.

    Each year's emission (or removal, if negative) decays according to
    ``irf_co2``, and the atmospheric perturbation is the sum of what remains
    of every past year's contribution. Removals are handled by the same
    convolution with a negative sign: the model therefore reproduces, without
    being told to, the fact that drawing CO2 down causes the sinks to give
    some of it back.

    Args:
        emissions_gtc_per_year: net emissions each step, GtC/yr. Negative
            values are removals.
        co2_initial_ppm: starting concentration.
        dt: timestep, years.

    Returns:
        The concentration after each step; same length as the input.
    """
    if dt <= 0:
        raise ValueError("dt must be positive")
    path: list[float] = []
    for step in range(len(emissions_gtc_per_year)):
        perturbation_gtc = 0.0
        for past in range(step + 1):
            age = (step - past) * dt
            perturbation_gtc += (
                emissions_gtc_per_year[past] * dt * irf_co2(age)
            )
        path.append(co2_initial_ppm + perturbation_gtc * PPM_PER_GTC)
    return path


# ──────────────────────────────────────────────
# 2. Temperature: AR6 TCRE
# ──────────────────────────────────────────────

TCRE_SOURCE: str = (
    "IPCC AR6 WG1 Chapter 5: Transient Climate Response to cumulative CO2 "
    "Emissions, best estimate 1.65 degC per 1000 GtC, likely range 1.0-2.3 "
    "(0.45 degC per 1000 GtCO2, likely range 0.27-0.63)."
)

TCRE_C_PER_1000_GTC: float = 1.65
TCRE_LIKELY_LOW: float = 1.0
TCRE_LIKELY_HIGH: float = 2.3


def temperature_from_cumulative(
    cumulative_gtc: float,
    tcre: float = TCRE_C_PER_1000_GTC,
) -> float:
    """Warming, degC, from cumulative CO2 emissions in GtC.

    Measured from the same zero point as the cumulative total. To advance a
    scenario that already starts at an observed anomaly, pass the CHANGE in
    cumulative emissions and add the result to that starting anomaly; doing so
    assumes the starting anomaly is itself consistent with the emissions to
    date, which for the present day it approximately is.
    """
    return tcre * cumulative_gtc / 1000.0


def temperature_likely_range(cumulative_gtc: float) -> tuple[float, float]:
    """(low, high) warming across the AR6 likely TCRE range.

    The old model reported temperature to three decimal places from a single
    sensitivity. The honest output of a TCRE calculation is an interval: at
    1000 GtC the likely range alone spans 1.3 degC.
    """
    return (
        temperature_from_cumulative(cumulative_gtc, TCRE_LIKELY_LOW),
        temperature_from_cumulative(cumulative_gtc, TCRE_LIKELY_HIGH),
    )


# ──────────────────────────────────────────────
# 3. Stated limits
# ──────────────────────────────────────────────

NEGATIVE_EMISSIONS_ASYMMETRY_CAVEAT: str = (
    "Warming is not perfectly reversible against cumulative emissions. At a "
    "given cumulative total, temperature during a negative-emissions phase "
    "differs from its value on the way up, an offset governed by the Zero "
    "Emissions Commitment; AR6 assesses ZEC50 for 1000 PgC as slightly "
    "negative, magnitude below 0.3 degC with >66% probability. The size of "
    "that asymmetry under removal is model-dependent and not settled, so NO "
    "correction is applied here. Consequence: the cooling this module reports "
    "for a removal scenario is an UPPER BOUND on the cooling achievable, not "
    "a prediction. Closing this gap needs a model that resolves the ocean "
    "heat and carbon reservoirs, not a coefficient."
)

LINEARITY_CAVEAT: str = (
    "An impulse-response function is a linearisation about the background it "
    "was fitted at (389 ppm, 100 GtC pulse). Convolution assumes responses "
    "superpose, which omits state-dependent carbon-cycle feedbacks: "
    "permafrost carbon, vegetation dieback, and saturation of the Southern "
    "Ocean sink under a large drawdown. Scenarios far outside the calibration "
    "range are reported by check_perturbation_within_calibration rather than "
    "silently returning a confident number."
)


def check_perturbation_within_calibration(
    peak_perturbation_gtc: float,
) -> tuple[bool, str]:
    """Report whether a scenario stays near the fit's calibration range.

    Returns (within, message). The threshold is a factor of ten on the 100 GtC
    pulse the fit was made for -- a declared convention for flagging
    extrapolation, not a published limit, and labelled as such in the message.
    """
    limit = 10.0 * JOOS_PULSE_GTC
    magnitude = abs(peak_perturbation_gtc)
    if magnitude <= limit:
        return True, (
            f"peak perturbation {magnitude:.1f} GtC is within {limit:.0f} GtC, "
            f"ten times the {JOOS_PULSE_GTC:.0f} GtC pulse the Joos et al. "
            f"(2013) fit was made for."
        )
    return False, (
        f"peak perturbation {magnitude:.1f} GtC EXCEEDS {limit:.0f} GtC, ten "
        f"times the {JOOS_PULSE_GTC:.0f} GtC pulse the fit was made for. The "
        f"linear response is being extrapolated and the result should not be "
        f"reported as a prediction. {LINEARITY_CAVEAT}"
    )
