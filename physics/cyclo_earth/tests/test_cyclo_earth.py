"""
Tests — Cyclo-Earth Planetary Simulator
=========================================

Validates:
  1. PSC flux calculations (F_cyclo, F_char, F_soil)
  2. Climate model step function
  3. Full simulation output structure
  4. Golden Cross detection
  5. Reality Sync module
  6. Scenario system
"""

import sys

import pytest
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cyclo_earth

from cyclo_earth import (
    compute_f_cyclo,
    compute_f_cyclo_gross,
    compute_f_cyclo_electricity,
    compute_f_char,
    compute_f_soil,
    simple_climate_step,
    run_simulation,
    SimulationConfig,
    CycloReactorFleet,
    BiocharParams,
    SoilFeedback,
    ClimateBaseline,
    RealitySync,
    SCENARIOS,
    STOICHIOMETRIC_RATIO,
)
import reactor_performance  # noqa: E402


# ──────────────────────────────────────────────
# F_cyclo Tests
# ──────────────────────────────────────────────

def test_f_cyclo_initial():
    """One module at year 0, and the flux now carries its sign.

    This used to assert `co2_gt > 0`, which was true only because the model
    charged the fleet nothing for its electricity. F_cyclo is now the NET
    flux, so on the default grid -- the French generation average, the
    cleanest real national grid in Europe bar Norway -- it is NEGATIVE: the
    electricity emits more than the culture fixes. The gross figure is still
    positive and is tested separately below.
    """
    fleet = CycloReactorFleet(initial_modules=1)
    co2_gt, n_modules = compute_f_cyclo(fleet, 2025, 2025)
    assert n_modules == 1
    assert abs(co2_gt) < 1e-6  # 1 module is negligible either way

    gross_gt, _ = compute_f_cyclo_gross(fleet, 2025, 2025)
    emitted_gt, _ = compute_f_cyclo_electricity(fleet, 2025, 2025)
    assert gross_gt > 0
    assert emitted_gt > 0
    assert co2_gt == pytest.approx(gross_gt - emitted_gt)
    # The sign of the result, stated rather than implied.
    assert co2_gt < 0, (
        "on the default grid the fleet is a net source; if this ever passes "
        "as positive, check whether the grid intensity or the lighting chain "
        "was changed to make it so")


def test_f_cyclo_is_the_gross_figure_only_on_a_zero_carbon_grid():
    """The old model's capture figure is what you get at 0 gCO2e/kWh.

    That is the assumption the absence of an electricity term was making, and
    no real grid meets it -- nor does dedicated utility PV at 41 gCO2e/kWh
    life-cycle.
    """
    clean = CycloReactorFleet(initial_modules=1, grid_gco2e_per_kwh=0.0)
    net_gt, _ = compute_f_cyclo(clean, 2025, 2025)
    gross_gt, _ = compute_f_cyclo_gross(clean, 2025, 2025)
    assert net_gt == pytest.approx(gross_gt)

    pv = CycloReactorFleet(
        initial_modules=1,
        grid_gco2e_per_kwh=reactor_performance.PV_LIFECYCLE_GCO2E_PER_KWH)
    pv_net, _ = compute_f_cyclo(pv, 2025, 2025)
    assert pv_net < 0, "dedicated PV does not flip the sign either"


def test_f_cyclo_electricity_scales_with_the_grid():
    """Halve the grid intensity and the emission term halves with it."""
    dirty = CycloReactorFleet(initial_modules=1, grid_gco2e_per_kwh=200.0)
    clean = CycloReactorFleet(initial_modules=1, grid_gco2e_per_kwh=100.0)
    e_dirty, _ = compute_f_cyclo_electricity(dirty, 2025, 2025)
    e_clean, _ = compute_f_cyclo_electricity(clean, 2025, 2025)
    assert e_dirty == pytest.approx(2.0 * e_clean)


def test_f_cyclo_growth():
    """Fleet should grow exponentially."""
    fleet = CycloReactorFleet(initial_modules=100, growth_rate_per_year=2.0)
    _, n_y0 = compute_f_cyclo(fleet, 2025, 2025)
    _, n_y5 = compute_f_cyclo(fleet, 2030, 2025)
    assert n_y5 > n_y0
    assert n_y5 == 100 * (2.0 ** 5)  # 3200 modules


def test_f_cyclo_saturation():
    """Fleet should saturate at max_modules."""
    fleet = CycloReactorFleet(
        initial_modules=1_000_000,
        growth_rate_per_year=10.0,
        max_modules=5_000_000,
    )
    _, n = compute_f_cyclo(fleet, 2030, 2025)
    assert n == 5_000_000


def test_f_cyclo_stoichiometry():
    """GROSS capture respects the stoichiometric ratio.

    Asserted against the gross flux, because the net one also carries the
    electricity term and would no longer be a statement about stoichiometry.
    """
    fleet = CycloReactorFleet(initial_modules=1)
    co2_gt, _ = compute_f_cyclo_gross(fleet, 2025, 2025)
    # 1 module: growth rate g/L/day × 1000L × 1.83 × 0.92 × 365.25 days.
    # Read the rate and the ratio from the dataclass rather than repeating
    # them: hard-coding 6.0 here meant the test tracked a literal, not the
    # model.
    expected_g = (fleet.biomass_growth_rate * 1000 * fleet.capture_ratio
                  * fleet.uptime_fraction * 365.25)
    expected_gt = expected_g / 1e15
    assert abs(co2_gt - expected_gt) / expected_gt < 0.01


# ──────────────────────────────────────────────
# F_char Tests
# ──────────────────────────────────────────────

def test_f_char_positive():
    """Biochar sequestration should be positive when biomass is supplied."""
    biochar = BiocharParams()
    f = compute_f_char(biochar, biomass_supply_gt=1.0)
    assert f > 0


def test_f_char_zero_supply():
    """No biomass → no biochar."""
    biochar = BiocharParams()
    f = compute_f_char(biochar, biomass_supply_gt=0.0)
    assert f == 0.0


def test_f_char_yield_sensitivity():
    """Higher pyrolysis yield → more carbon sequestered."""
    lo = BiocharParams(pyrolysis_yield=0.2)
    hi = BiocharParams(pyrolysis_yield=0.5)
    f_lo = compute_f_char(lo, biomass_supply_gt=1.0)
    f_hi = compute_f_char(hi, biomass_supply_gt=1.0)
    assert f_hi > f_lo


# ──────────────────────────────────────────────
# F_soil Tests
# ──────────────────────────────────────────────

def test_f_soil_zero_biochar():
    """No biochar → no soil feedback."""
    soil = SoilFeedback()
    f = compute_f_soil(soil, cumulative_biochar_gt=0.0, biochar=BiocharParams())
    assert f == 0.0


def test_f_soil_positive():
    """Biochar should produce positive soil feedback."""
    soil = SoilFeedback()
    f = compute_f_soil(soil, cumulative_biochar_gt=0.1, biochar=BiocharParams())
    assert f > 0


# ──────────────────────────────────────────────
# Climate Model Tests
# ──────────────────────────────────────────────

def test_climate_step_positive_emissions():
    """Positive net emissions should increase CO2."""
    climate = ClimateBaseline()
    new_co2, _ = simple_climate_step(421.0, 1.2, net_emissions_gtc=5.0, climate=climate)
    assert new_co2 > 421.0


def test_climate_step_negative_emissions():
    """Negative net emissions should decrease CO2."""
    climate = ClimateBaseline()
    new_co2, _ = simple_climate_step(421.0, 1.2, net_emissions_gtc=-5.0, climate=climate)
    assert new_co2 < 421.0


def test_climate_step_zero_emissions():
    """Zero net emissions → CO2 approximately stable."""
    climate = ClimateBaseline()
    new_co2, _ = simple_climate_step(421.0, 1.2, net_emissions_gtc=0.0, climate=climate)
    assert abs(new_co2 - 421.0) < 0.01


def test_climate_floor():
    """CO2 should never go below 200 ppm."""
    climate = ClimateBaseline()
    new_co2, _ = simple_climate_step(210.0, 0.5, net_emissions_gtc=-100.0, climate=climate)
    assert new_co2 >= 200.0


# ──────────────────────────────────────────────
# Full Simulation Tests
# ──────────────────────────────────────────────

def test_simulation_output_structure():
    """Simulation should return all required keys."""
    config = SimulationConfig(start_year=2025, end_year=2030)
    results = run_simulation(config)

    required_keys = [
        "years", "co2_ppm", "co2_ppm_bau", "temperature_c",
        "temperature_bau_c", "net_emissions_gtc", "f_cyclo_gtco2",
        "f_char_gtc", "f_soil_gtc", "n_modules",
        "cumulative_co2_removed_gt", "golden_cross_year", "config",
    ]
    for key in required_keys:
        assert key in results, f"Missing key: {key}"


def test_simulation_length():
    """Result arrays should match the number of simulated years."""
    config = SimulationConfig(start_year=2025, end_year=2030)
    results = run_simulation(config)
    assert len(results["years"]) == 6  # 2025, 2026, 2027, 2028, 2029, 2030


def test_psc_reduces_co2():
    """PSC scenario should result in lower CO2 than BAU."""
    config = SimulationConfig(
        start_year=2025,
        end_year=2060,
        fleet=CycloReactorFleet(initial_modules=1000, growth_rate_per_year=3.0),
    )
    results = run_simulation(config)
    final = len(results["years"]) - 1
    assert results["co2_ppm"][final] < results["co2_ppm_bau"][final]


def test_golden_cross_detected():
    """Aggressive scenario should find a Golden Cross.

    PRESERVED EXACTLY, including its 2060 threshold, but now pinned to the
    carbon model it was written against. run_simulation defaults to the
    published impulse response; this scenario reaches no crossing under it,
    and that is recorded in its own test below rather than by relaxing this
    assertion.
    """
    import copy
    config = copy.deepcopy(SCENARIOS["psc_aggressive"])
    config.climate.carbon_model = cyclo_earth.CARBON_MODEL_ONE_BOX
    results = run_simulation(config)
    assert results["golden_cross_year"] is not None
    assert results["golden_cross_year"] < 2060


def test_the_golden_cross_was_the_biosphere_sink_credited_to_the_fleet():
    """Under the published carbon cycle the aggressive scenario never crosses.

    This is not a softening of the test above: it measures a DIFFERENT
    quantity, and the difference is the point.

      one_box          net_emissions = fossil - natural_sink - psc_removal
      impulse_response net_emissions = fossil - psc_removal

    Under the one-box model the series starts at 4.400 GtC/yr; under the
    impulse response it starts at 10.000. The gap is exactly the 5.6 GtC/yr
    constant that was being subtracted -- so the crossing in 2041 was reached
    by counting the ocean and land sinks as though the reactor fleet had
    caused them. With the sinks where they belong, as the decay of the
    response function, the fleet's own removals must outweigh fossil
    emissions unaided, and they do not.

    What the fleet does achieve is still substantial and is asserted here:
    net emissions fall from 10.0 to about 1.0 GtC/yr, a reduction of roughly
    90%. It is simply not net-negative.
    """
    results = run_simulation(SCENARIOS["psc_aggressive"])
    assert results["config"]["carbon_model"] == \
        cyclo_earth.CARBON_MODEL_IMPULSE_RESPONSE

    net = results["net_emissions_gtc"]
    assert net[0] == pytest.approx(10.0, abs=0.01)
    assert min(net) > 0.0, "no year reaches net-negative emissions"
    assert results["golden_cross_year"] is None

    # The achievement that remains, stated rather than lost.
    assert 0.5 < min(net) < 1.5
    assert min(net) < 0.15 * net[0]


def test_alpha_node_single_module():
    """Alpha node scenario should have exactly 1 module throughout."""
    results = run_simulation(SCENARIOS["alpha_node"])
    for n in results["n_modules"]:
        assert n == 1


# ──────────────────────────────────────────────
# Reality Sync Tests
# ──────────────────────────────────────────────

def test_reality_sync_initial():
    """Fresh RealitySync should have zero values."""
    rs = RealitySync()
    assert rs.verified_co2_kg == 0.0
    assert rs.simulated_co2_kg == 0.0
    assert rs.get_svr_index() == 0.0


def test_reality_sync_update():
    """Updating Reality Sync should accumulate values."""
    rs = RealitySync()
    rs.update_from_telemetry(density_g_l=5.0, volume_l=1000, dt_hours=24)
    assert rs.verified_co2_kg > 0


def test_reality_sync_svr():
    """SvR index should reflect simulation vs. reality ratio."""
    rs = RealitySync()
    rs.verified_co2_kg = 45.0
    rs.simulated_co2_kg = 50.0
    svr = rs.get_svr_index()
    assert abs(svr - 0.9) < 0.01


def test_reality_sync_snapshot():
    """Snapshot should contain all required fields."""
    rs = RealitySync(node_id="TEST_NODE")
    snap = rs.get_snapshot()
    assert snap["node_id"] == "TEST_NODE"
    assert "verified_co2_kg" in snap
    assert "svr_index" in snap


# ──────────────────────────────────────────────
# Run all tests
# ──────────────────────────────────────────────

if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            print(f"  ✅ {test.__name__}")
            passed += 1
        except Exception as e:
            print(f"  ❌ {test.__name__}: {e}")
            failed += 1

    print(f"\n  Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    sys.exit(1 if failed > 0 else 0)
