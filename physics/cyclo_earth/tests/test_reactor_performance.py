"""
Tests for reactor_performance.py — the reactor figures the climate model uses
=============================================================================

What these pin:

  1. The productivity is the Chlorella figure and sits inside its own band.
  2. The specific electricity is COMPUTED from the three lighting parameters,
     and the number falls where the published chain puts it.
  3. The net CO2 per kg carries its sign, on every grid in the table.
  4. The Arthrospira ceiling cannot be used as a Chlorella rate.
  5. The two 0.20 g/mol figures this project's notes circulated are not in
     here, and the module says what they would have required.

Run: pytest physics/cyclo_earth/tests/test_reactor_performance.py -q
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import reactor_performance as rp  # noqa: E402


# ──────────────────────────────────────────────
# Productivity
# ──────────────────────────────────────────────

def test_productivity_is_the_chlorella_figure():
    assert rp.PRODUCTIVITY_G_PER_L_PER_DAY == 0.70
    assert rp.ORGANISM == 'Chlorella vulgaris'


def test_productivity_sits_inside_its_declared_band():
    assert (rp.PRODUCTIVITY_BAND_MIN_G_PER_L_PER_DAY
            <= rp.PRODUCTIVITY_G_PER_L_PER_DAY
            <= rp.PRODUCTIVITY_BAND_MAX_G_PER_L_PER_DAY)


def test_the_two_figures_this_replaces_are_outside_the_band_or_at_its_edge():
    """1.5 is at the band's top; 6.0 is three times beyond it.

    Capture is linear in this number, so the record of what was replaced is
    worth keeping as an assertion rather than a comment.
    """
    assert 1.5 < rp.PRODUCTIVITY_BAND_MAX_G_PER_L_PER_DAY
    assert 6.0 > rp.PRODUCTIVITY_BAND_MAX_G_PER_L_PER_DAY
    assert rp.PRODUCTIVITY_G_PER_L_PER_DAY < 1.5


# ──────────────────────────────────────────────
# Specific electricity
# ──────────────────────────────────────────────

def test_specific_electricity_is_computed_not_asserted():
    """Change a lighting parameter and the kWh/kg must move with it."""
    base = rp.specific_electricity_kwh_per_kg()
    halved_yield = rp.specific_electricity_kwh_per_kg(
        rp.LightingParameters(yield_on_light_g_per_mol=0.5))
    assert halved_yield['total_kwh_per_kg'] == pytest.approx(
        2.0 * base['total_kwh_per_kg'])

    better_fixture = rp.specific_electricity_kwh_per_kg(
        rp.LightingParameters(photon_efficacy_umol_per_J=4.0))
    assert (better_fixture['total_kwh_per_kg']
            < base['total_kwh_per_kg'])

    lighting_only = rp.specific_electricity_kwh_per_kg(
        rp.LightingParameters(auxiliary_load_factor=1.0))
    assert lighting_only['total_kwh_per_kg'] == pytest.approx(
        lighting_only['light_kwh_per_kg'])
    assert lighting_only['auxiliary_kwh_per_kg'] == pytest.approx(0.0)


def test_the_published_chain_lands_near_its_anchor():
    """3.2 umol/J, 1.0 g/mol, x1.3 -> ~113 kWh/kg.

    The anchor is 102.71 kWh/kg for a 1 m3 renewable-energy-driven
    light-guiding cultivation system. The chain here is 9.9% above it, which
    is inside 10% but only just -- so the test pins the figure to the tenth
    rather than waving at it.
    """
    electricity = rp.specific_electricity_kwh_per_kg()
    assert electricity['photons_mol_per_kg'] == pytest.approx(1000.0)
    assert electricity['light_kwh_per_kg'] == pytest.approx(86.8, abs=0.1)
    assert electricity['total_kwh_per_kg'] == pytest.approx(112.8, abs=0.1)
    anchor = 102.71
    assert abs(electricity['total_kwh_per_kg'] - anchor) / anchor < 0.10


def test_the_569_kwh_per_kg_figure_is_not_what_this_module_uses():
    """The notes' 569 kWh/kg corresponds to ~0.20 g/mol, a fifth of the
    default. That parameter is on no branch of either repository and a test in
    the Symbiotic Factory twin pins the default at 1.0 g/mol, so adopting it
    would be inventing a parameter. This records the arithmetic rather than
    the belief.
    """
    assert rp.LightingParameters().yield_on_light_g_per_mol == 1.0
    assert rp.specific_electricity_kwh_per_kg()['total_kwh_per_kg'] < 200.0

    what_569_would_need = rp.specific_electricity_kwh_per_kg(
        rp.LightingParameters(yield_on_light_g_per_mol=0.20))
    assert what_569_would_need['total_kwh_per_kg'] == pytest.approx(
        564.2, abs=1.0)
    # And what that would have done to the balance on the French grid.
    assert rp.net_co2_per_kg_biomass(
        19.6, rp.LightingParameters(yield_on_light_g_per_mol=0.20)
    ) == pytest.approx(-9.23, abs=0.05)


# ──────────────────────────────────────────────
# Lighting parameter bounds
# ──────────────────────────────────────────────

def test_photon_efficacy_above_the_buildable_ceiling_is_rejected():
    rp.LightingParameters(photon_efficacy_umol_per_J=4.5)     # at the limit
    with pytest.raises(ValueError, match="buildable ceiling"):
        rp.LightingParameters(photon_efficacy_umol_per_J=4.6)


def test_yield_on_light_above_the_theoretical_maximum_is_rejected():
    rp.LightingParameters(yield_on_light_g_per_mol=1.8)       # at the limit
    with pytest.raises(ValueError, match="theoretical maximum"):
        rp.LightingParameters(yield_on_light_g_per_mol=1.81)


def test_auxiliary_load_below_one_is_rejected():
    """It is a MULTIPLE of the lighting load, so below 1.0 is nonsense."""
    rp.LightingParameters(auxiliary_load_factor=1.0)
    with pytest.raises(ValueError, match="MULTIPLE"):
        rp.LightingParameters(auxiliary_load_factor=0.9)


def test_non_positive_parameters_are_rejected():
    with pytest.raises(ValueError):
        rp.LightingParameters(photon_efficacy_umol_per_J=0.0)
    with pytest.raises(ValueError):
        rp.LightingParameters(yield_on_light_g_per_mol=0.0)


# ──────────────────────────────────────────────
# Carbon balance
# ──────────────────────────────────────────────

def test_net_co2_keeps_its_sign_and_is_a_source_on_every_real_grid():
    for name, intensity in rp.GRID_SCENARIOS.items():
        net = rp.net_co2_per_kg_biomass(intensity)
        assert net < 0.0, (
            f"{name} at {intensity} gCO2e/kWh came out a sink; the module's "
            "whole claim is that it does not")


def test_dedicated_pv_does_not_flip_the_sign_either():
    assert rp.PV_LIFECYCLE_GCO2E_PER_KWH > rp.break_even_grid_intensity()
    assert rp.net_co2_per_kg_biomass(rp.PV_LIFECYCLE_GCO2E_PER_KWH) < 0.0


def test_a_zero_carbon_grid_recovers_the_gross_figure():
    """This is the assumption the model made before the electricity term
    existed, stated explicitly."""
    assert rp.net_co2_per_kg_biomass(0.0) == pytest.approx(
        rp.CO2_FIXED_PER_KG_DRY_BIOMASS)


def test_break_even_is_where_the_sign_actually_turns():
    break_even = rp.break_even_grid_intensity()
    assert rp.net_co2_per_kg_biomass(break_even) == pytest.approx(0.0, abs=1e-9)
    assert rp.net_co2_per_kg_biomass(break_even * 0.99) > 0.0
    assert rp.net_co2_per_kg_biomass(break_even * 1.01) < 0.0
    assert break_even == pytest.approx(16.2, abs=0.1)


def test_break_even_is_below_every_grid_in_the_table():
    for intensity in rp.GRID_SCENARIOS.values():
        assert rp.break_even_grid_intensity() < intensity


def test_a_negative_grid_intensity_is_refused():
    with pytest.raises(ValueError, match="cannot be negative"):
        rp.co2_emitted_per_kg_biomass(-1.0)


def test_every_grid_scenario_carries_its_source():
    assert set(rp.GRID_SCENARIOS) == set(rp.GRID_SCENARIO_SOURCES)
    for name, source in rp.GRID_SCENARIO_SOURCES.items():
        assert len(source) > 40, f"{name} has no usable citation"
    assert 'RTE' in rp.GRID_SCENARIO_SOURCES['FR_RTE_2025_PRODUCTION']
    assert 'Ember' in rp.GRID_SCENARIO_SOURCES['EU_EMBER_2025']


def test_the_default_grid_is_the_french_generation_figure():
    assert rp.DEFAULT_GRID_GCO2E_PER_KWH == 19.6
    assert (rp.DEFAULT_GRID_GCO2E_PER_KWH
            == rp.GRID_SCENARIOS['FR_RTE_2025_PRODUCTION'])


def test_carbon_balance_is_internally_consistent():
    balance = rp.carbon_balance(29.0)
    assert balance['net_co2_kg_per_kg'] == pytest.approx(
        balance['co2_fixed_kg_per_kg'] - balance['co2_emitted_kg_per_kg'])
    assert balance['is_net_sink'] is (balance['net_co2_kg_per_kg'] > 0.0)


# ──────────────────────────────────────────────
# Per-module figures
# ──────────────────────────────────────────────

def test_annual_biomass_per_module():
    kg = rp.annual_biomass_per_module_kg(1000, 0.92)
    expected = 0.70 * 1000 * 0.92 * 365.25 / 1000.0
    assert kg == pytest.approx(expected)


def test_annual_net_co2_per_module_is_negative_on_the_default_grid():
    net = rp.annual_net_co2_per_module_kg(1000, 0.92)
    assert net < 0.0
    biomass = rp.annual_biomass_per_module_kg(1000, 0.92)
    assert net == pytest.approx(
        biomass * rp.net_co2_per_kg_biomass(rp.DEFAULT_GRID_GCO2E_PER_KWH))


# ──────────────────────────────────────────────
# The Arthrospira ceiling, which must not become a Chlorella rate
# ──────────────────────────────────────────────

def test_the_ceiling_refuses_to_be_a_number():
    """float() on it raises, so it cannot be dropped into a rate by accident."""
    with pytest.raises(TypeError, match="not a Chlorella growth rate"):
        float(rp.WALL_LIT_VESSEL_CEILING)
    with pytest.raises(TypeError):
        float(rp.TUBE_90MM_CEILING)


def test_the_ceiling_says_which_organism_it_is_for():
    for ceiling in (rp.WALL_LIT_VESSEL_CEILING, rp.TUBE_90MM_CEILING):
        assert ceiling.organism == 'Arthrospira platensis'
        assert ceiling.organism != rp.ORGANISM
        assert 'Cornet' in ceiling.source


def test_the_wall_lit_vessel_is_light_limited_below_the_assumed_rate():
    ratio = rp.WALL_LIT_VESSEL_CEILING.ratio_to(
        rp.PRODUCTIVITY_G_PER_L_PER_DAY)
    assert ratio == pytest.approx(3.6, abs=0.1)


def test_the_geometry_alone_moves_the_ceiling_by_the_diameter_ratio():
    """a_light = 4/D, so a 90 mm tube beats a 702.8 mm vessel 7.8-fold."""
    geometric = (rp.TUBE_90MM_CEILING.specific_illuminated_area_per_m
                 / rp.WALL_LIT_VESSEL_CEILING.specific_illuminated_area_per_m)
    productivity = (rp.TUBE_90MM_CEILING.ceiling_g_per_l_per_day
                    / rp.WALL_LIT_VESSEL_CEILING.ceiling_g_per_l_per_day)
    assert geometric == pytest.approx(702.8 / 90.0, rel=1e-6)
    assert productivity == pytest.approx(7.8, abs=0.1)


def test_the_advisory_names_both_organisms_and_refuses_the_transfer():
    text = rp.geometric_light_limitation_advisory()
    assert 'Arthrospira platensis' in text
    assert 'Chlorella vulgaris' in text
    assert 'NOT a Chlorella vulgaris rate' in text
    assert 'respires in the dark' in text


# ──────────────────────────────────────────────
# Stoichiometry
# ──────────────────────────────────────────────

def test_stoichiometry_is_the_figure_cyclo_earth_already_used():
    """1.83, not 1.8504 and not 1.7631.

    Three values for this one quantity exist across the two repositories.
    This module does not pick between them and does not add a fourth; it
    keeps the one already in cyclo_earth.py so that nothing downstream moves
    for a reason unrelated to the reactor.
    """
    import cyclo_earth
    assert rp.CO2_FIXED_PER_KG_DRY_BIOMASS == 1.83
    assert rp.CO2_FIXED_PER_KG_DRY_BIOMASS == cyclo_earth.STOICHIOMETRIC_RATIO


def test_the_report_states_the_sign_rather_than_burying_it():
    text = rp.format_report()
    assert 'net SOURCE' in text
    assert 'Chlorella vulgaris' in text
    assert '112.8' in text
