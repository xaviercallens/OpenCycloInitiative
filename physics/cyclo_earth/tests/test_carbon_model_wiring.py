"""
Tests for which carbon model run_simulation uses, and what changes with it.

The substance of the two models is tested in test_carbon_cycle.py. These cases
cover the wiring: that the published model is the default, that the sinks are
not counted twice, and that the results say which physics produced them.
"""

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cyclo_earth as ce


def aggressive(model):
    config = copy.deepcopy(ce.SCENARIOS["psc_aggressive"])
    config.climate.carbon_model = model
    return ce.run_simulation(config)


# ──────────────────────────────────────────────
# Which model runs
# ──────────────────────────────────────────────

def test_the_published_model_is_the_default():
    assert ce.ClimateBaseline().carbon_model == ce.CARBON_MODEL_IMPULSE_RESPONSE
    assert ce.run_simulation()["config"]["carbon_model"] == \
        ce.CARBON_MODEL_IMPULSE_RESPONSE


def test_an_unknown_model_is_rejected_rather_than_defaulted():
    """A typo must not silently select the unsourced one-box model."""
    config = copy.deepcopy(ce.SCENARIOS["psc_aggressive"])
    config.climate.carbon_model = "impulse-response"      # hyphen, not underscore
    with pytest.raises(ValueError, match="unknown carbon_model"):
        ce.run_simulation(config)


# ──────────────────────────────────────────────
# The sinks are not counted twice
# ──────────────────────────────────────────────

def test_the_impulse_response_subtracts_no_explicit_sink():
    """Net emissions must start at the gross fossil figure.

    Subtracting a sink here AND letting the response function decay would
    repeat the double-count that the 0.45 airborne fraction made before #2.
    """
    results = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)
    fossil = ce.SCENARIOS["psc_aggressive"].climate.fossil_emissions_gtc_yr
    assert results["net_emissions_gtc"][0] == pytest.approx(fossil, abs=0.01)


def test_the_one_box_model_still_subtracts_its_constant_sink():
    """The legacy path is unchanged, so the two can be compared."""
    scenario = ce.SCENARIOS["psc_aggressive"].climate
    results = aggressive(ce.CARBON_MODEL_ONE_BOX)
    expected = (scenario.fossil_emissions_gtc_yr
                - scenario.ocean_sink_gtc_yr
                - scenario.terrestrial_sink_gtc_yr)
    assert results["net_emissions_gtc"][0] == pytest.approx(expected, abs=0.01)


def test_the_difference_between_the_models_is_exactly_the_old_sink():
    """5.6 GtC/yr, the constant that was being credited to the fleet."""
    irf = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)["net_emissions_gtc"][0]
    one_box = aggressive(ce.CARBON_MODEL_ONE_BOX)["net_emissions_gtc"][0]
    scenario = ce.SCENARIOS["psc_aggressive"].climate
    assert irf - one_box == pytest.approx(
        scenario.ocean_sink_gtc_yr + scenario.terrestrial_sink_gtc_yr, abs=0.01)


# ──────────────────────────────────────────────
# What the change does to the answer
# ──────────────────────────────────────────────

def test_the_constant_sink_was_manufacturing_a_drawdown():
    """The old model had CO2 falling below the present day; the published
    response has it rising on the same emission pathway."""
    irf = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)
    one_box = aggressive(ce.CARBON_MODEL_ONE_BOX)
    start = ce.CURRENT_CO2
    assert one_box["co2_ppm"][-1] < start, "the one-box model declines"
    assert irf["co2_ppm"][-1] > start, "the published model rises"


def test_the_published_model_warms_more_on_the_same_pathway():
    irf = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)
    one_box = aggressive(ce.CARBON_MODEL_ONE_BOX)
    assert irf["temperature_c"][-1] > one_box["temperature_c"][-1]


def test_the_fleet_still_reduces_co2_against_its_own_baseline():
    """The comparison that remains valid under either model."""
    for model in (ce.CARBON_MODEL_IMPULSE_RESPONSE, ce.CARBON_MODEL_ONE_BOX):
        results = aggressive(model)
        assert results["co2_ppm"][-1] < results["co2_ppm_bau"][-1], model


# ──────────────────────────────────────────────
# The results carry their own provenance
# ──────────────────────────────────────────────

def test_the_results_name_the_sources():
    model = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)["carbon_model"]
    assert "doi:10.5194/acp-13-2793-2013" in model["carbon_cycle_source"]
    assert "1.65" in model["temperature_source"]


def test_the_results_carry_the_caveats_with_the_numbers():
    """A consumer cannot read the temperature series without these."""
    model = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)["carbon_model"]
    assert "UPPER BOUND" in model["reversibility_caveat"]
    assert "permafrost" in model["linearity_caveat"]


def test_the_one_box_results_say_they_rest_on_nothing_published():
    model = aggressive(ce.CARBON_MODEL_ONE_BOX)["carbon_model"]
    assert "Not a published model" in model["carbon_cycle_source"]
    assert "overstates near-term warming" in model["temperature_source"]


def test_the_calibration_range_is_checked_and_reported():
    model = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)["carbon_model"]
    assert model["peak_perturbation_gtc"] > 0
    assert isinstance(model["within_calibration"], bool)
    assert "Joos" in model["calibration_note"] or \
        "fit was made for" in model["calibration_note"]


def test_the_temperature_interval_brackets_the_central_estimate():
    """One number to three decimals was the old model's overclaim."""
    results = aggressive(ce.CARBON_MODEL_IMPULSE_RESPONSE)
    low = results["temperature_c_likely_low"]
    high = results["temperature_c_likely_high"]
    central = results["temperature_c"][-1]
    assert low < central < high
    assert high - low > 0.2


def test_the_one_box_path_reports_no_interval():
    """It has no uncertainty range to report, and must not invent one."""
    results = aggressive(ce.CARBON_MODEL_ONE_BOX)
    assert "temperature_c_likely_low" not in results
