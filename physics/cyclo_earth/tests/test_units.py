"""
Cyclo-Earth — Unit and Dimensional Consistency Tests
=====================================================

These pin the three unit errors the review of 27 December 2026 found in the
planetary simulator. Each fails against the previous revision.

The symptom that led to them: with no reactors deployed at all, the model's
own counterfactual had atmospheric CO₂ FALLING from 421 ppm to 414 ppm by
2100. No emissions pathway produces that, so something in the bookkeeping had
to be wrong. Three things were.

Run: pytest physics/cyclo_earth/tests/test_units.py -q
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo_earth import (  # noqa: E402
    C_TO_CO2,
    CURRENT_CO2,
    GLOBAL_VEGETATED_HECTARES,
    GTC_PER_PPM,
    PPM_PER_GTC,
    PPM_PER_GTCO2,
    PRE_INDUSTRIAL_CO2,
    BiocharParams,
    ClimateBaseline,
    SimulationConfig,
    SoilFeedback,
    compute_f_soil,
    run_simulation,
    simple_climate_step,
)


# ──────────────────────────────────────────────
# 1. ppm per gigatonne
# ──────────────────────────────────────────────

class TestAtmosphericConversion:

    def test_ppm_per_gtc_matches_atmospheric_mass(self):
        """1 ppm by volume of CO₂ is 2.131 Gt of carbon."""
        assert PPM_PER_GTC == pytest.approx(0.4692, abs=0.001)
        assert PPM_PER_GTC * GTC_PER_PPM == pytest.approx(1.0)

    def test_the_old_constant_was_the_co2_figure(self):
        """0.128 ppm/Gt is correct for CO₂, not for carbon.

        It is the one the previous revision used, labelled "1 GtC". The ratio
        between the two constants is the molar mass ratio, which is exactly
        how the error arose.
        """
        assert PPM_PER_GTCO2 == pytest.approx(0.128, abs=0.001)
        assert PPM_PER_GTC / PPM_PER_GTCO2 == pytest.approx(C_TO_CO2, abs=0.01)
        assert C_TO_CO2 == pytest.approx(3.664, abs=0.01)

    def test_present_day_growth_rate_is_plausible(self):
        """~4.4 GtC/yr of net atmospheric input gives ~2 ppm/yr.

        Observed growth is about 2.4 ppm/yr. The previous revision's
        combination of the wrong factor and a double-counted airborne fraction
        gave 0.25 ppm/yr, an order of magnitude low.
        """
        climate = ClimateBaseline()
        net = climate.fossil_emissions_gtc_yr - (
            climate.ocean_sink_gtc_yr + climate.terrestrial_sink_gtc_yr
        )
        new_co2, _ = simple_climate_step(CURRENT_CO2, 1.2, net, climate, dt=1.0)
        growth = new_co2 - CURRENT_CO2
        assert 1.5 < growth < 3.0, f"{growth:.3f} ppm/yr is not a plausible rate"


# ──────────────────────────────────────────────
# 2. The sinks are not counted twice
# ──────────────────────────────────────────────

class TestNoDoubleCountedSinks:

    def test_step_converts_net_flux_directly(self):
        """Whatever is passed in has already had the sinks removed.

        An airborne fraction applied on top would remove a further 55% of it.
        """
        climate = ClimateBaseline()
        new_co2, _ = simple_climate_step(400.0, 1.2, 10.0, climate, dt=1.0)
        assert new_co2 - 400.0 == pytest.approx(10.0 * PPM_PER_GTC, abs=1e-6)

    def test_step_is_linear_in_dt(self):
        climate = ClimateBaseline()
        one, _ = simple_climate_step(400.0, 1.2, 4.0, climate, dt=1.0)
        two, _ = simple_climate_step(400.0, 1.2, 4.0, climate, dt=2.0)
        assert (two - 400.0) == pytest.approx(2.0 * (one - 400.0), abs=1e-9)

    def test_sinks_vanish_at_pre_industrial(self):
        """Held constant, the sinks drove CO₂ down without limit.

        A no-policy run must show CO₂ rising, and no run may fall below
        pre-industrial from a 421 ppm start.
        """
        cfg = SimulationConfig()
        cfg.climate.emissions_reduction_rate = 0.0
        results = run_simulation(cfg)
        assert results["co2_ppm_bau"][-1] > results["co2_ppm_bau"][0]
        assert min(results["co2_ppm"]) >= PRE_INDUSTRIAL_CO2

    def test_no_policy_trajectory_is_in_a_sane_range(self):
        """421 ppm now, no mitigation: somewhere between 450 and 700 by 2100."""
        cfg = SimulationConfig()
        cfg.climate.emissions_reduction_rate = 0.0
        results = run_simulation(cfg)
        final = results["co2_ppm_bau"][-1]
        assert 450.0 < final < 700.0, f"{final:.1f} ppm in 2100 is not credible"


# ──────────────────────────────────────────────
# 3. The soil feedback is a per-hectare intensity
# ──────────────────────────────────────────────

class TestSoilFeedbackUnits:

    def test_response_scales_with_area_amended(self):
        """Twice the biochar amends twice the land, so twice the sink.

        The previous revision multiplied a global tonnage by a per-hectare
        intensity, hit its 5pp SOC cap after 2,500 tonnes, and then returned a
        constant 2.325 GtC/yr regardless of how much biochar existed.
        """
        soil, biochar = SoilFeedback(), BiocharParams()
        one = compute_f_soil(soil, 0.001, biochar)
        two = compute_f_soil(soil, 0.002, biochar)
        assert two == pytest.approx(2.0 * one, rel=1e-6)

    def test_response_is_not_constant(self):
        soil, biochar = SoilFeedback(), BiocharParams()
        values = [compute_f_soil(soil, gt, biochar) for gt in (0.01, 0.1, 1.0)]
        assert len(set(values)) == 3

    def test_cannot_exceed_the_whole_terrestrial_sink(self):
        """Amending every hectare on Earth still only boosts the sink."""
        soil, biochar = SoilFeedback(), BiocharParams()
        absurd = GLOBAL_VEGETATED_HECTARES * biochar.application_rate_t_per_ha / 1e9
        f = compute_f_soil(soil, absurd * 10, biochar)
        assert f <= soil.base_terrestrial_sink_gtc

    def test_soc_intensity_matches_field_trials(self):
        """10 t/ha should give a few tenths of a percentage point of SOC."""
        soil, biochar = SoilFeedback(), BiocharParams()
        soc_pp = biochar.application_rate_t_per_ha * soil.soc_increase_per_biochar_t
        assert 0.1 <= soc_pp <= 0.6, f"{soc_pp} pp SOC from 10 t/ha"

    def test_zero_application_rate_is_not_a_division_by_zero(self):
        soil = SoilFeedback()
        assert compute_f_soil(soil, 1.0, BiocharParams(application_rate_t_per_ha=0.0)) == 0.0


# ──────────────────────────────────────────────
# 4. The fleet's own assumptions
# ──────────────────────────────────────────────

class TestFleetAssumptions:

    def test_growth_rate_is_within_reported_productivity(self):
        """Chlorella in a closed PBR: ~0.5-1.5 g/L/day sustained.

        The previous revision assumed 6.0 "(AI-optimized)", four times the
        optimistic end, with nothing behind it.
        """
        from cyclo_earth import CycloReactorFleet
        rate = CycloReactorFleet().biomass_growth_rate
        assert 0.3 <= rate <= 2.0, f"{rate} g/L/day is outside reported range"

    def test_module_volume_matches_the_cad(self):
        """1000 L per module, and hardware/cad must agree.

        These disagreed by a factor of twelve: the CAD drew a 79 L vessel and
        the BOM called it 1000 L on the same line.
        """
        import importlib.util
        from cyclo_earth import CycloReactorFleet

        cad = os.path.join(
            os.path.dirname(__file__), "..", "..", "..",
            "hardware", "cad", "01_Polycarbonate_Vessel.py",
        )
        spec = importlib.util.spec_from_file_location("vessel", cad)
        vessel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vessel)

        drawn = vessel.internal_volume_l(vessel.ID, vessel.LENGTH)
        assert drawn == pytest.approx(CycloReactorFleet().volume_per_module_l, rel=0.02)
