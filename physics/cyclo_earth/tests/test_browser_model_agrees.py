"""
The browser model and the Python model must not drift apart.

software/cyclo_earth_web/genesis.js carries its own copy of the Joos et al.
(2013) response and the AR6 TCRE, because it runs in a browser with no build
step and cannot import the Python. Two copies of a constant is the kind of
duplication that rots quietly: these tests read the constants back out of the
JavaScript and compare them against this package's, so the copies cannot
diverge without a test failing.

They parse the JavaScript textually and deliberately do not execute it. A test
suite that needed node to pass would not run in this repository's CI, which
installs Python only.
"""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import carbon_cycle as cc                                     # noqa: E402

GENESIS = (Path(__file__).resolve().parents[3]
           / "software" / "cyclo_earth_web" / "genesis.js")


@pytest.fixture(scope="module")
def js():
    if not GENESIS.exists():
        pytest.skip(f"{GENESIS} not present")
    return GENESIS.read_text()


def number_after(js_text, name):
    """Read `const NAME = <number>;` out of the JavaScript."""
    match = re.search(rf"const\s+{re.escape(name)}\s*=\s*([0-9.eE+-]+)\s*;",
                      js_text)
    assert match, f"{name} not found in genesis.js"
    return float(match.group(1))


# ──────────────────────────────────────────────
# The constants must be the same numbers
# ──────────────────────────────────────────────

def test_the_airborne_floor_matches(js):
    assert number_after(js, "JOOS_A0") == cc.JOOS_A0


def test_every_mode_amplitude_and_timescale_matches(js):
    block = re.search(r"const\s+JOOS_MODES\s*=\s*\[(.*?)\];", js, re.S)
    assert block, "JOOS_MODES not found in genesis.js"
    pairs = re.findall(r"\[\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\]", block.group(1))
    assert len(pairs) == len(cc.JOOS_MODES), \
        f"genesis.js has {len(pairs)} modes, carbon_cycle.py has " \
        f"{len(cc.JOOS_MODES)}"
    for (amp_js, tau_js), (amp_py, tau_py) in zip(pairs, cc.JOOS_MODES):
        assert float(amp_js) == amp_py
        assert float(tau_js) == tau_py


def test_the_tcre_matches(js):
    assert number_after(js, "TCRE_C_PER_1000_GTC") == cc.TCRE_C_PER_1000_GTC


def test_the_calibration_pulse_matches(js):
    assert number_after(js, "JOOS_PULSE_GTC") == cc.JOOS_PULSE_GTC


def test_the_gtc_per_ppm_conversion_matches(js):
    """The old `ppm_per_gtc: 2.12 / 1000 * 1e3` evaluated to 2.12 -- GtC per
    ppm, the inverse of its own name -- while its comment said 0.47. It was
    also dead: both dCO2 lines hardcoded 0.47 instead."""
    match = re.search(r"gtc_per_ppm:\s*([0-9.]+)", js)
    assert match, "gtc_per_ppm not found in genesis.js"
    assert float(match.group(1)) == cc.GTC_PER_PPM


def test_the_coefficients_in_the_javascript_sum_to_one(js):
    """Checked on the JS numbers themselves, not on the Python's."""
    block = re.search(r"const\s+JOOS_MODES\s*=\s*\[(.*?)\];", js, re.S)
    amplitudes = [float(a) for a, _ in
                  re.findall(r"\[\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\]",
                             block.group(1))]
    total = number_after(js, "JOOS_A0") + sum(amplitudes)
    assert total == pytest.approx(1.0, abs=1e-12), \
        "the JavaScript coefficients do not sum to 1, so irfCO2(0) != 1"


# ──────────────────────────────────────────────
# The defects must not come back
# ──────────────────────────────────────────────

def test_the_constant_airborne_fraction_is_gone(js):
    """`dCO2 = netGtC * 0.44 * 0.47` treated a tonne removed in 2030 and one
    removed in 2090 alike. It is the defect #2 removed from the Python model,
    which survived on this side."""
    assert "airborne_fraction" not in js


def test_the_equilibrium_temperature_is_gone(js):
    """`temp = rf * ecs / (5.35 * ln2)` reached equilibrium instantly, so the
    anomaly jumped +0.565 degC on the first step: the file declared 1.2 and
    its own formula returned 1.765 at 421 ppm."""
    assert "CLIMATE.ecs" not in js
    assert re.search(r"5\.35\s*\*\s*Math\.log\(2\)", js) is None


def test_the_dashboard_sink_is_derived_not_decorative(js):
    """`5.5 + (co2 - 280) * 0.01` was pushed to kpi-ocean and kpi-land and
    never entered netGtC, so the figure a viewer read played no part in the
    simulation beside it."""
    # Checked on the ASSIGNMENT, not on the string: the old expression still
    # appears in two comments that explain what was removed, and a test that
    # forbade the words would forbid documenting the fix.
    assignment = re.search(r"const\s+sink_c\s*=\s*([^;]+);", js)
    assert assignment, "sink_c is no longer assigned in one place"
    assert "impliedSinkGtC" in assignment.group(1), \
        f"sink_c is not derived from the response function: {assignment.group(1)!r}"
    assert "5.5" not in assignment.group(1)


def test_the_golden_cross_still_credits_no_natural_sink(js):
    """It triggers on netGtC < 0 -- gross anthropogenic flux. That was already
    the honest definition and the stricter of the two, and the carbon-model
    port left it alone on purpose. A later change that subtracts a sink here
    would reintroduce the Python model's old 2041 crossing, which was the
    biosphere's work credited to the reactors."""
    assert re.search(r"netGtC\s*<\s*0", js), \
        "the golden-cross trigger has changed; it must stay on gross flux"
    budget = re.search(r"const\s+netGtC\s*=\s*([^;]+);", js)
    assert budget, "netGtC is no longer computed in one place"
    assert "sink" not in budget.group(1).lower(), \
        "a sink term has entered the net-emissions budget. The golden cross " \
        "would then credit the biosphere to the fleet, which is what the " \
        "Python model did when it reported a crossing in 2041"
