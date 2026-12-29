"""
Tests for pathways.py — what would have to be true for the reactor to be a sink
==============================================================================

What these pin:

  1. Every pathway states hypotheses and names a falsifying measurement; a
     pathway that does neither cannot be constructed at all.
  2. The break-even electricity and the single-parameter requirements are
     COMPUTED and consistent with reactor_performance.
  3. Geometry does not change the energy per kg -- the claim this module
     makes most strongly, and the one most tempting to get wrong.
  4. The unquantified pathways stay unquantified: UNQUANTIFIED is neither
     truthy nor a number, so it cannot be silently treated as zero.
  5. The substitution factor has no default, so no credit can be taken by
     accident.

Run: pytest physics/cyclo_earth/tests/test_pathways.py -q
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pathways as pw  # noqa: E402
import reactor_performance as rp  # noqa: E402


FR_PRODUCTION = 19.6
FR_LIFECYCLE = 29.0
EU = 210.0
PV = 41.0


# ──────────────────────────────────────────────
# A pathway is an argument
# ──────────────────────────────────────────────

def test_every_pathway_states_its_hypotheses_and_its_falsifier():
    for pathway in pw.all_pathways():
        assert pathway.hypotheses, f"{pathway.name} has no hypotheses"
        assert len(pathway.hypotheses) >= 3, (
            f"{pathway.name} states fewer premises than the argument needs")
        assert len(pathway.validated_by) > 60, (
            f"{pathway.name} names no usable measurement")


def test_a_pathway_without_premises_cannot_be_built():
    with pytest.raises(ValueError, match="no written hypotheses"):
        pw.Pathway(name='wishful', hypotheses=(), metrics={},
                   flips_sign=True, validated_by='something')


def test_a_pathway_without_a_falsifier_cannot_be_built():
    with pytest.raises(ValueError, match="not a proposal, it is a hope"):
        pw.Pathway(name='wishful', hypotheses=('a', 'b', 'c'), metrics={},
                   flips_sign=True, validated_by='')


def test_the_set_keeps_its_failures():
    """Three of the six do not survive, and they stay in the list."""
    names = [p.name for p in pw.all_pathways()]
    assert len(names) == 6
    assert 'grid choice' in names
    assert 'geometry / higher a_light' in names
    surviving = [p.name for p in pw.surviving_pathways()]
    assert surviving == ['lighting efficiency']


# ──────────────────────────────────────────────
# The target
# ──────────────────────────────────────────────

def test_break_even_electricity_matches_reactor_performance():
    """Two routes to the same frontier: from the grid, and from the reactor."""
    allowed = pw.break_even_electricity_kwh_per_kg(FR_PRODUCTION)
    assert allowed == pytest.approx(93.37, abs=0.01)
    # The reactor drawing exactly that much breaks even on exactly that grid.
    scaled = rp.LightingParameters(
        yield_on_light_g_per_mol=1.0,
        photon_efficacy_umol_per_J=3.2,
        auxiliary_load_factor=1.3)
    drawn = rp.specific_electricity_kwh_per_kg(scaled)['total_kwh_per_kg']
    assert pw.required_cut_fraction(FR_PRODUCTION) == pytest.approx(
        (drawn - allowed) / drawn)


def test_the_cut_each_grid_demands():
    assert pw.required_cut_fraction(FR_PRODUCTION) == pytest.approx(0.173, abs=0.002)
    assert pw.required_cut_fraction(FR_LIFECYCLE) == pytest.approx(0.441, abs=0.002)
    assert pw.required_cut_fraction(PV) == pytest.approx(0.604, abs=0.002)
    assert pw.required_cut_fraction(EU) == pytest.approx(0.923, abs=0.002)


def test_a_zero_carbon_grid_has_no_break_even():
    with pytest.raises(ValueError, match="no break-even"):
        pw.break_even_electricity_kwh_per_kg(0.0)


def test_a_reactor_already_a_sink_shows_a_negative_cut():
    """On a grid below break-even the required cut is negative, not clamped."""
    clean = rp.break_even_grid_intensity() / 2.0
    assert pw.required_cut_fraction(clean) < 0.0


# ──────────────────────────────────────────────
# Pathway 1 — the lighting chain
# ──────────────────────────────────────────────

def test_the_energy_sees_only_one_combination_of_the_three_parameters():
    """efficacy * yield / auxiliary. Hold it constant and the kWh/kg is."""
    a = rp.LightingParameters(photon_efficacy_umol_per_J=3.2,
                              yield_on_light_g_per_mol=1.0,
                              auxiliary_load_factor=1.3)
    # Halving the efficacy and compensating with the yield keeps the group;
    # the auxiliary factor is nudged to keep it exact without going below its
    # floor of 1.0.
    b = rp.LightingParameters(photon_efficacy_umol_per_J=1.6,
                              yield_on_light_g_per_mol=1.6,
                              auxiliary_load_factor=1.04)
    assert pw.lighting_group(a) == pytest.approx(pw.lighting_group(b), rel=1e-9)
    assert (rp.specific_electricity_kwh_per_kg(a)['total_kwh_per_kg']
            == pytest.approx(
                rp.specific_electricity_kwh_per_kg(b)['total_kwh_per_kg'],
                rel=1e-9))


def test_each_single_parameter_requirement_actually_breaks_even():
    """Apply the computed requirement and the sign must land on zero."""
    for parameter in ('photon_efficacy_umol_per_J',
                      'yield_on_light_g_per_mol',
                      'auxiliary_load_factor'):
        requirement = pw.required_single_parameter(FR_PRODUCTION, parameter)
        applied = rp.LightingParameters(
            **{parameter: requirement['required']})
        assert rp.net_co2_per_kg_biomass(FR_PRODUCTION, applied) == (
            pytest.approx(0.0, abs=1e-9)), (
            f"the {parameter} requirement does not break even when applied")


def test_the_french_production_grid_is_reachable_on_any_one_parameter():
    for parameter in ('photon_efficacy_umol_per_J',
                      'yield_on_light_g_per_mol',
                      'auxiliary_load_factor'):
        requirement = pw.required_single_parameter(FR_PRODUCTION, parameter)
        assert requirement['achievable_within_ceiling'], (
            f"{parameter} cannot reach the French production grid alone")
        assert not requirement['at_the_limit'], (
            f"{parameter} reaches it only at the physical limit")


def test_the_requirements_on_the_other_grids():
    """FR life-cycle needs the theoretical maximum; PV and the EU are out."""
    yield_lc = pw.required_single_parameter(
        FR_LIFECYCLE, 'yield_on_light_g_per_mol')
    assert yield_lc['required'] == pytest.approx(1.788, abs=0.005)
    assert yield_lc['achievable_within_ceiling']
    # Allowed by the ceiling and AT it: the theoretical maximum of
    # photosynthesis on red light is not an engineering target.
    assert yield_lc['at_the_limit']

    efficacy_lc = pw.required_single_parameter(
        FR_LIFECYCLE, 'photon_efficacy_umol_per_J')
    assert efficacy_lc['required'] == pytest.approx(5.72, abs=0.02)
    assert not efficacy_lc['achievable_within_ceiling']
    # And past the 660 nm thermodynamic limit as well, not merely past what
    # is buildable.
    assert efficacy_lc['required'] > efficacy_lc['physical_limit']

    for parameter in ('photon_efficacy_umol_per_J',
                      'yield_on_light_g_per_mol',
                      'auxiliary_load_factor'):
        assert not pw.required_single_parameter(
            EU, parameter)['achievable_within_ceiling'], (
            f"{parameter} is shown as reaching the EU average, which needs a "
            "92% cut")


def test_a_four_micromole_fixture_alone_flips_the_sign_and_by_how_little():
    pathway = pw.pathway_lighting_efficiency(FR_PRODUCTION)
    assert pathway.flips_sign is True
    balance = pathway.metrics['with_4_umol_per_J']
    assert balance['total_kwh_per_kg'] == pytest.approx(90.28, abs=0.05)
    assert balance['net_co2_kg_per_kg'] == pytest.approx(+0.061, abs=0.002)
    assert balance['is_net_sink']
    # The margin, stated: break-even rises to 20.3 against a grid at 19.6.
    assert balance['break_even_gco2e_per_kwh'] == pytest.approx(20.27, abs=0.05)
    margin = (balance['break_even_gco2e_per_kwh'] - FR_PRODUCTION) / FR_PRODUCTION
    assert margin == pytest.approx(0.034, abs=0.002)


def test_the_four_micromole_fixture_does_not_save_the_other_grids():
    for grid in (FR_LIFECYCLE, PV, EU):
        pathway = pw.pathway_lighting_efficiency(grid)
        assert not pathway.metrics['with_4_umol_per_J']['is_net_sink']
        assert pathway.flips_sign is False


def test_an_unknown_parameter_is_refused():
    with pytest.raises(ValueError, match="not one of the three"):
        pw.required_single_parameter(FR_PRODUCTION, 'climate_sensitivity')


# ──────────────────────────────────────────────
# Pathway 2 — sunlight
# ──────────────────────────────────────────────

def test_the_auxiliary_only_load_is_derived_from_the_factor():
    """0.3 x the lighting load, and the 0.3 falls out of 1.3 - 1."""
    electricity = rp.specific_electricity_kwh_per_kg()
    aux = pw.auxiliary_only_electricity_kwh_per_kg()
    assert aux == pytest.approx(electricity['auxiliary_kwh_per_kg'])
    assert aux == pytest.approx(0.3 * electricity['light_kwh_per_kg'], rel=1e-9)
    assert aux == pytest.approx(26.04, abs=0.05)

    #: and it tracks the factor, rather than being the literal 0.3
    doubled = rp.LightingParameters(auxiliary_load_factor=1.6)
    assert pw.auxiliary_only_electricity_kwh_per_kg(doubled) == pytest.approx(
        0.6 * electricity['light_kwh_per_kg'], rel=1e-9)


def test_sunlight_flips_the_energy_but_not_the_fleet():
    pathway = pw.pathway_sunlight(FR_PRODUCTION)
    assert pathway.metrics['kwh_per_kg'] == pytest.approx(26.04, abs=0.05)
    assert pathway.metrics['net_co2_kg_per_kg'] == pytest.approx(
        1.320, abs=0.005)
    assert pathway.metrics['is_net_sink_on_this_grid'] is True
    assert pathway.metrics['break_even_gco2e_per_kwh'] == pytest.approx(
        70.3, abs=0.2)
    # ...and the fleet outcome is NOT claimed.
    assert not pathway.is_quantified


def test_sunlight_refuses_to_carry_the_led_era_productivity():
    pathway = pw.pathway_sunlight()
    productivity = pathway.metrics['productivity_g_per_l_per_day']
    with pytest.raises(TypeError, match="not a number"):
        float(productivity)
    assert 'irradiance' in productivity.reason
    assert any('NO productivity is claimed' in h for h in pathway.hypotheses)


def test_sunlight_is_a_sink_on_the_french_grid_and_on_pv_but_not_the_eu():
    assert pw.pathway_sunlight(FR_PRODUCTION).metrics[
        'is_net_sink_on_this_grid']
    assert pw.pathway_sunlight(PV).metrics['is_net_sink_on_this_grid']
    assert not pw.pathway_sunlight(EU).metrics['is_net_sink_on_this_grid']


# ──────────────────────────────────────────────
# Pathway 3 — geometry
# ──────────────────────────────────────────────

def test_geometry_does_not_change_the_energy_per_kg():
    """The module's strongest claim, tested rather than asserted."""
    pathway = pw.pathway_geometry(FR_PRODUCTION)
    assert pathway.flips_sign is False
    metrics = pathway.metrics
    assert metrics['a_light_ratio'] == pytest.approx(702.8 / 90.0, rel=1e-6)
    # The specific electricity is a function of the lighting chain only: no
    # geometric quantity appears in it at all.
    assert metrics['kwh_per_kg_any_geometry'] == pytest.approx(
        rp.specific_electricity_kwh_per_kg()['total_kwh_per_kg'])
    assert metrics['net_co2_kg_per_kg_any_geometry'] == pytest.approx(
        rp.net_co2_per_kg_biomass(FR_PRODUCTION))
    # What it does buy: volume per kg per day, inversely.
    assert metrics['volume_per_kg_per_day_ratio'] == pytest.approx(
        90.0 / 702.8, rel=1e-6)


def test_geometry_keeps_the_arthrospira_refusal_intact():
    """1.5232 g/L/day stays an advisory for the wrong organism."""
    assert rp.TUBE_90MM_CEILING.organism == 'Arthrospira platensis'
    with pytest.raises(TypeError, match="not a Chlorella growth rate"):
        float(rp.TUBE_90MM_CEILING)
    pathway = pw.pathway_geometry()
    assert any('never as Chlorella rates' in h for h in pathway.hypotheses)


# ──────────────────────────────────────────────
# Pathway 4 — the grid
# ──────────────────────────────────────────────

def test_no_grid_in_the_table_is_below_break_even():
    pathway = pw.pathway_grid_choice()
    assert pathway.flips_sign is False
    assert pathway.metrics['any_row_below_break_even'] is False
    for name, row in pathway.metrics['rows'].items():
        assert not row['is_net_sink'], f"{name} is shown as a sink"


def test_dedicated_pv_is_worse_than_the_french_grid():
    """Counter-intuitive, and it matters: France runs on nuclear and hydro."""
    pathway = pw.pathway_grid_choice()
    assert pathway.metrics['pv_is_worse_than_french_grid'] is True
    rows = pathway.metrics['rows']
    assert (rows['PV_IPCC_AR5_LIFECYCLE']['net_co2_kg_per_kg']
            < rows['FR_RTE_2025_PRODUCTION']['net_co2_kg_per_kg'])


def test_no_nuclear_figure_is_invented():
    pathway = pw.pathway_grid_choice()
    nuclear = pathway.metrics['nuclear_only_gco2e_per_kwh']
    with pytest.raises(TypeError, match="not a number"):
        float(nuclear)
    assert 'neither this repository nor symbioticfactory' in nuclear.reason
    assert any('inventing one' in h for h in pathway.hypotheses)


# ──────────────────────────────────────────────
# Pathway 5 — substitution
# ──────────────────────────────────────────────

def test_the_displacement_factor_has_no_default():
    """It cannot be omitted, so no credit can be taken by accident."""
    with pytest.raises(TypeError):
        pw.net_co2_with_displacement(FR_PRODUCTION)   # noqa -- missing arg


def test_displacement_enters_the_balance_additively():
    base = rp.net_co2_per_kg_biomass(FR_PRODUCTION)
    assert pw.net_co2_with_displacement(FR_PRODUCTION, 0.0) == pytest.approx(
        base)
    assert pw.net_co2_with_displacement(FR_PRODUCTION, 1.0) == pytest.approx(
        base + 1.0)


def test_a_negative_displacement_factor_is_refused():
    with pytest.raises(ValueError, match="cannot be negative"):
        pw.net_co2_with_displacement(FR_PRODUCTION, -0.5)


def test_the_required_displacement_is_exactly_what_flips_each_grid():
    for grid in (FR_PRODUCTION, FR_LIFECYCLE, PV, EU):
        required = pw.required_displacement_to_flip(grid)
        assert pw.net_co2_with_displacement(grid, required) == pytest.approx(
            0.0, abs=1e-9)


def test_the_required_displacement_figures():
    assert pw.required_displacement_to_flip(FR_PRODUCTION) == pytest.approx(
        0.382, abs=0.002)
    assert pw.required_displacement_to_flip(FR_LIFECYCLE) == pytest.approx(
        1.443, abs=0.002)
    assert pw.required_displacement_to_flip(PV) == pytest.approx(
        2.797, abs=0.002)
    assert pw.required_displacement_to_flip(EU) == pytest.approx(
        21.868, abs=0.005)


def test_the_substitution_pathway_supplies_no_factor():
    pathway = pw.pathway_substitution()
    assert not pathway.is_quantified
    with pytest.raises(TypeError, match="not a number"):
        float(pathway.metrics['displacement_factor_used'])


def test_a_reactor_already_a_sink_needs_no_displacement():
    clean = rp.break_even_grid_intensity() / 2.0
    assert pw.required_displacement_to_flip(clean) == 0.0


# ──────────────────────────────────────────────
# Pathway 6 — biochar permanence
# ──────────────────────────────────────────────

def test_biochar_permanence_is_refused_with_its_reason():
    pathway = pw.pathway_biochar_permanence()
    assert not pathway.is_quantified
    fraction = pathway.metrics['permanence_fraction']
    with pytest.raises(TypeError, match="not a number"):
        float(fraction)
    assert 'H:C' in fraction.reason
    assert any('European Biochar Certificate' in h for h in pathway.hypotheses)
    assert any('1.012' in h for h in pathway.hypotheses)


# ──────────────────────────────────────────────
# UNQUANTIFIED itself
# ──────────────────────────────────────────────

def test_unquantified_is_neither_true_nor_false_nor_zero():
    """It must not be silently read as "no effect"."""
    unknown = pw.UNQUANTIFIED('because nobody measured it')
    with pytest.raises(TypeError, match="no truth value"):
        bool(unknown)
    with pytest.raises(TypeError, match="not a number"):
        float(unknown)
    assert 'nobody measured it' in repr(unknown)


# ──────────────────────────────────────────────
# The report
# ──────────────────────────────────────────────

def test_the_report_states_each_verdict():
    text = pw.format_report(FR_PRODUCTION)
    assert 'FLIPS THE SIGN' in text
    assert 'does not flip' in text
    assert 'UNQUANTIFIED' in text
    assert '93.4 kWh/kg' in text
    assert 'net SINK' in text
