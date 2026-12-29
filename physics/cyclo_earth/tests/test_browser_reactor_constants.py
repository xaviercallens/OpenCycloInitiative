"""
The browser model's reactor constants must match the Python ones
================================================================

software/cyclo_earth_web/genesis.js carries its own copy of the reactor
figures, because it runs in a browser with no Python available. Two copies of
a number drift: genesis.js was still on 6.0 g/L/day -- four times the
optimistic end of the literature, labelled "AI-optimized" -- long after the
Python model had come down to 1.5, and nothing noticed.

This test reads the values back out of the JavaScript source and compares
them to reactor_performance.py, so that changing one without the other fails
here rather than in a presentation.

It parses the file as text on purpose. Executing it would need a JavaScript
runtime in CI, and the thing being guarded is the literal in the source.

Run: pytest physics/cyclo_earth/tests/test_browser_reactor_constants.py -q
"""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import reactor_performance as rp  # noqa: E402

GENESIS_JS = (Path(__file__).resolve().parents[3]
              / 'software' / 'cyclo_earth_web' / 'genesis.js')


@pytest.fixture(scope='module')
def source():
    assert GENESIS_JS.is_file(), f"{GENESIS_JS} is missing"
    return GENESIS_JS.read_text(encoding='utf-8')


def _number(source, key):
    """The numeric literal assigned to `key:` in the REACTOR object."""
    match = re.search(
        rf"^\s*{re.escape(key)}:\s*([0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?)\s*,",
        source, re.M)
    assert match, f"genesis.js has no numeric `{key}:` -- was it renamed?"
    return float(match.group(1))


def _string(source, key):
    match = re.search(rf"^\s*{re.escape(key)}:\s*'([^']*)'\s*,", source, re.M)
    assert match, f"genesis.js has no string `{key}:`"
    return match.group(1)


# ──────────────────────────────────────────────
# The constants themselves
# ──────────────────────────────────────────────

def test_productivity_matches(source):
    assert _number(source, 'productivity_g_per_l_per_day') == pytest.approx(
        rp.PRODUCTIVITY_G_PER_L_PER_DAY)


def test_the_six_point_zero_figure_is_gone(source):
    """The exact literal the browser model used to multiply by.

    `6.0 * 1000 * 1.83 * 0.92 * 365.25` was the whole per-module capture
    expression. If it comes back, so does a fourfold overstatement.
    """
    assert '6.0 * 1000 * 1.83' not in source
    # The word survives in the comment that records what was replaced; what
    # must not survive is a line that USES the figure.
    assert not re.search(r"^\s*[^/\n]*\b6\.0\s*\*", source, re.M)


def test_productivity_band_matches(source):
    assert _number(source, 'productivity_band_min') == pytest.approx(
        rp.PRODUCTIVITY_BAND_MIN_G_PER_L_PER_DAY)
    assert _number(source, 'productivity_band_max') == pytest.approx(
        rp.PRODUCTIVITY_BAND_MAX_G_PER_L_PER_DAY)


def test_organism_matches(source):
    assert _string(source, 'organism') == rp.ORGANISM


def test_stoichiometry_matches(source):
    assert _number(source, 'co2_fixed_per_kg_biomass') == pytest.approx(
        rp.CO2_FIXED_PER_KG_DRY_BIOMASS)


def test_lighting_chain_matches(source):
    params = rp.LightingParameters()
    assert _number(source, 'photon_efficacy_umol_per_J') == pytest.approx(
        params.photon_efficacy_umol_per_J)
    assert _number(source, 'yield_on_light_g_per_mol') == pytest.approx(
        params.yield_on_light_g_per_mol)
    assert _number(source, 'auxiliary_load_factor') == pytest.approx(
        params.auxiliary_load_factor)


def test_default_grid_matches(source):
    assert _number(source, 'grid_gco2e_per_kwh') == pytest.approx(
        rp.DEFAULT_GRID_GCO2E_PER_KWH)


def test_pv_lifecycle_matches(source):
    assert _number(source, 'pv_lifecycle_gco2e_per_kwh') == pytest.approx(
        rp.PV_LIFECYCLE_GCO2E_PER_KWH)


def test_every_grid_scenario_is_mirrored(source):
    for name, intensity in rp.GRID_SCENARIOS.items():
        match = re.search(
            rf"^\s*{re.escape(name)}:\s*([0-9]+(?:\.[0-9]+)?)\s*,",
            source, re.M)
        assert match, f"genesis.js is missing the {name} grid scenario"
        assert float(match.group(1)) == pytest.approx(intensity)


# ──────────────────────────────────────────────
# The computation, not just the inputs
# ──────────────────────────────────────────────

def test_the_browser_computes_its_electricity_rather_than_writing_it_down(
        source):
    """112.8 must not appear as a literal: it has to fall out of the three
    parameters, as it does in Python."""
    assert 'function specificElectricityKwhPerKg' in source
    assert '112.8' not in source
    # the three factors of the computation, in the function body
    body = source.split('function specificElectricityKwhPerKg', 1)[1][:600]
    assert 'yield_on_light_g_per_mol' in body
    assert 'photon_efficacy_umol_per_J' in body
    assert 'auxiliary_load_factor' in body


def test_the_browser_subtracts_the_electrical_term(source):
    """The net flux must be gross minus the emission, with its sign kept."""
    assert 'fCycloGross' in source
    assert 'fCycloElec' in source
    assert re.search(r"const fCyclo\s*=\s*fCycloGross\s*-\s*fCycloElec", source)
    # and nothing clamps it back up to zero
    assert not re.search(r"Math\.max\(\s*0[.,]?\d*\s*,\s*fCyclo", source)


def test_the_browser_drives_biochar_from_the_gross_biomass(source):
    """Charging the emission against the flux and again against the char
    would count it twice."""
    assert re.search(
        r"const biomassFromCyclo\s*=\s*fCycloGross", source)


def test_the_browser_mirrors_the_python_net_balance(source):
    """Recompute the JavaScript's own arithmetic from its own literals and
    check it lands on the Python figure."""
    photons = 1000.0 / _number(source, 'yield_on_light_g_per_mol')
    light_kwh = (photons * 1e6
                 / _number(source, 'photon_efficacy_umol_per_J')) / 3.6e6
    total_kwh = light_kwh * _number(source, 'auxiliary_load_factor')
    grid = _number(source, 'grid_gco2e_per_kwh')
    net = _number(source, 'co2_fixed_per_kg_biomass') - total_kwh * grid / 1000.0

    assert total_kwh == pytest.approx(
        rp.specific_electricity_kwh_per_kg()['total_kwh_per_kg'])
    assert net == pytest.approx(rp.net_co2_per_kg_biomass(grid))
    assert net < 0.0
