"""
Tests for the published carbon-cycle and temperature response.

These pin the EXTERNAL models, not this project's preferences: where a number
here comes from Joos et al. (2013) or AR6, the test cites it. Several cases
cover boundaries the previous constant-sink sweeps could not express at all --
in particular that a removal is partly given back, which a fixed 5.6 GtC/yr
sink makes structurally impossible to show.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import carbon_cycle as cc


# ──────────────────────────────────────────────
# The fit's own closure and published checkpoints
# ──────────────────────────────────────────────

def test_coefficients_sum_to_one():
    """At t=0 the whole pulse is airborne; the fit must close exactly."""
    total = cc.JOOS_A0 + sum(a for a, _ in cc.JOOS_MODES)
    assert total == pytest.approx(1.0, abs=1e-12)


def test_irf_at_zero_is_unity():
    assert cc.irf_co2(0.0) == pytest.approx(1.0, abs=1e-12)


def test_irf_matches_the_published_thousand_year_partitioning():
    """Joos et al. (2013): 25 +/- 9 % still airborne after 1000 years.

    This is the paper's headline figure for the PD100 case, so it is the
    strongest available check that the coefficients were transcribed right.
    """
    airborne = cc.irf_co2(1000.0)
    assert 0.16 <= airborne <= 0.34, f"got {airborne:.4f}, outside 25 +/- 9 %"


def test_irf_decays_monotonically():
    previous = cc.irf_co2(0.0)
    for years in (0.5, 1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, 5000):
        current = cc.irf_co2(years)
        assert current < previous, f"IRF rose between {previous} and {current}"
        previous = current


def test_irf_never_falls_below_the_permanent_fraction():
    """a0 is the fraction that stays airborne indefinitely: a hard floor."""
    for years in (0.0, 10.0, 1000.0, 10_000.0, 1e6):
        assert cc.irf_co2(years) >= cc.JOOS_A0 - 1e-12


def test_irf_approaches_a0_at_long_time():
    assert cc.irf_co2(1e6) == pytest.approx(cc.JOOS_A0, abs=1e-9)


def test_irf_rejects_negative_time():
    with pytest.raises(ValueError):
        cc.irf_co2(-1.0)


def test_the_discarded_45_percent_airborne_fraction_is_not_reproduced():
    """Guard: 0.45 was the old per-pulse coefficient and must not return.

    The observed airborne fraction is a ratio of atmospheric growth to
    CONTEMPORARY emissions under a rising path, not a property of a pulse.
    The IRF passes through 0.45 only transiently, around 60-70 years in, and
    is nowhere near it in the first decades that a scenario model cares about.
    """
    assert cc.irf_co2(1.0) > 0.9
    assert cc.irf_co2(10.0) > 0.6


# ──────────────────────────────────────────────
# Sinks: the defect this module exists to fix
# ──────────────────────────────────────────────

def test_the_implied_sink_is_not_constant():
    """The old model used 5.6 GtC/yr at every step of every scenario."""
    early = cc.implied_sink_gtc_per_year(100.0, 0.5)
    late = cc.implied_sink_gtc_per_year(100.0, 50.0)
    assert early > 10 * late, (
        f"uptake should collapse with time: {early:.3f} then {late:.3f}")


def test_the_implied_sink_falls_far_below_the_old_constant():
    """Fifty years after a pulse the uptake is a fraction of 5.6 GtC/yr."""
    assert cc.implied_sink_gtc_per_year(100.0, 50.0) < 1.0


def test_a_removal_reverses_the_sink():
    """Remove carbon and the sinks RETURN carbon. A constant sink cannot.

    This is the single behavioural difference that matters for a CDR model,
    and the one the previous parameterisation made unrepresentable.
    """
    uptake = cc.implied_sink_gtc_per_year(100.0, 5.0)
    release = cc.implied_sink_gtc_per_year(-100.0, 5.0)
    assert uptake > 0
    assert release < 0
    assert release == pytest.approx(-uptake)


def test_most_of_a_removal_is_given_back_within_a_century():
    """The result a constant sink hides: a removal is not permanent.

    A 100 GtC removal draws the atmosphere down by about 47 ppm at once; a
    century later only about 19 ppm of that remains, the sinks having returned
    the rest. Bands are wide enough to pin the behaviour, not the digits.
    """
    emissions = [-100.0] + [0.0] * 200
    path = cc.atmospheric_co2_ppm(emissions, 421.0)
    immediate = 421.0 - path[0]
    after_century = 421.0 - path[100]
    assert 40.0 < immediate < 50.0
    assert 15.0 < after_century < 25.0
    retained = after_century / immediate
    assert 0.30 < retained < 0.50, (
        f"only {retained:.0%} of the removal should still be held")


# ──────────────────────────────────────────────
# Convolution, including its boundaries
# ──────────────────────────────────────────────

def test_zero_emissions_leave_the_concentration_flat():
    path = cc.atmospheric_co2_ppm([0.0] * 10, 421.0)
    assert all(p == pytest.approx(421.0) for p in path)


def test_empty_emission_series_gives_an_empty_path():
    assert cc.atmospheric_co2_ppm([], 421.0) == []


def test_single_step_matches_a_hand_computed_value():
    """One year of 10 GtC, read at the moment of emission: IRF(0) = 1."""
    path = cc.atmospheric_co2_ppm([10.0], 400.0)
    assert path[0] == pytest.approx(400.0 + 10.0 * cc.PPM_PER_GTC)


def test_the_response_superposes():
    """Explicit test of the linearisation, so the assumption is visible."""
    one = cc.atmospheric_co2_ppm([50.0] + [0.0] * 20, 0.0)
    two = cc.atmospheric_co2_ppm([100.0] + [0.0] * 20, 0.0)
    for a, b in zip(one, two):
        assert b == pytest.approx(2.0 * a)


def test_emission_then_equal_removal_does_not_return_to_baseline():
    """Net-zero CUMULATIVE emissions are not a net-zero CONCENTRATION.

    Emit 100 GtC, then remove 100 GtC ten years later. The cumulative total
    is zero, but the concentration is not back at baseline: it sits BELOW it.
    The older pulse has already shed part of itself to the sinks, while the
    fresher removal is still almost fully felt, so the two do not cancel.

    The sign is worth stating plainly, because it is the opposite of the
    intuition that a delayed removal must leave a residue above baseline. The
    offset then closes monotonically as both terms decay to the same permanent
    fraction -- over millennia, not decades.

    A constant 5.6 GtC/yr sink cannot produce any of this: under it, equal
    emission and removal cancel exactly and instantly, whenever they occur.
    """
    emissions = [100.0] + [0.0] * 9 + [-100.0] + [0.0] * 3000
    path = cc.atmospheric_co2_ppm(emissions, 421.0)

    # Below baseline, not above, and by a substantial margin at first.
    assert path[10] < 421.0
    assert -20.0 < path[10] - 421.0 < -10.0

    # The gap closes, and is still not quite shut after a millennium.
    assert abs(path[1000] - 421.0) < abs(path[60] - 421.0)
    assert path[1000] < 421.0
    assert abs(path[3000] - 421.0) < 0.01

    # Monotone approach once the removal has been made.
    offsets = [abs(path[i] - 421.0) for i in range(11, 500)]
    assert all(a >= b for a, b in zip(offsets, offsets[1:]))


def test_convolution_rejects_a_non_positive_timestep():
    for bad in (0.0, -1.0):
        with pytest.raises(ValueError):
            cc.atmospheric_co2_ppm([1.0], 421.0, dt=bad)


def test_unit_conversions_are_self_consistent():
    assert cc.PPM_PER_GTC * cc.GTC_PER_PPM == pytest.approx(1.0)
    assert cc.GTC_PER_PPM == pytest.approx(2.124)
    assert cc.C_TO_CO2 == pytest.approx(3.664, abs=1e-3)


# ──────────────────────────────────────────────
# Temperature
# ──────────────────────────────────────────────

def test_tcre_best_estimate_matches_ar6():
    assert cc.temperature_from_cumulative(1000.0) == pytest.approx(1.65)


def test_tcre_is_linear_and_signed():
    assert cc.temperature_from_cumulative(0.0) == 0.0
    assert cc.temperature_from_cumulative(-100.0) < 0.0
    assert cc.temperature_from_cumulative(2000.0) == pytest.approx(
        2.0 * cc.temperature_from_cumulative(1000.0))


def test_the_likely_range_is_ordered_and_brackets_the_best_estimate():
    low, high = cc.temperature_likely_range(1000.0)
    assert low < cc.temperature_from_cumulative(1000.0) < high
    assert low == pytest.approx(1.0)
    assert high == pytest.approx(2.3)


def test_the_likely_range_spans_more_than_a_degree_at_1000_gtc():
    """Reporting one number to three decimals was the old model's overclaim."""
    low, high = cc.temperature_likely_range(1000.0)
    assert high - low > 1.0


# ──────────────────────────────────────────────
# Stated limits
# ──────────────────────────────────────────────

def test_calibration_check_passes_exactly_at_the_declared_limit():
    """Boundary: ten times the 100 GtC fitted pulse is inside, not outside."""
    within, message = cc.check_perturbation_within_calibration(1000.0)
    assert within is True
    assert "within" in message


def test_calibration_check_fails_just_past_the_limit():
    within, message = cc.check_perturbation_within_calibration(1000.1)
    assert within is False
    assert "EXCEEDS" in message


def test_calibration_check_is_symmetric_for_removals():
    """A 1500 GtC drawdown extrapolates exactly as far as a 1500 GtC pulse."""
    assert cc.check_perturbation_within_calibration(-1500.0)[0] is False
    assert cc.check_perturbation_within_calibration(-500.0)[0] is True


def test_the_caveats_name_what_is_missing_and_stay_present():
    """These strings are the module's honesty; a silent deletion is a defect."""
    assert "UPPER BOUND" in cc.NEGATIVE_EMISSIONS_ASYMMETRY_CAVEAT
    assert "Zero Emissions Commitment" in cc.NEGATIVE_EMISSIONS_ASYMMETRY_CAVEAT
    assert "permafrost" in cc.LINEARITY_CAVEAT
    assert "doi:10.5194/acp-13-2793-2013" in cc.JOOS_2013_SOURCE
    assert "1.65" in cc.TCRE_SOURCE
