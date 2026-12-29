"""
Tests for the temperature response and the hydrodynamic diagnostic.

The temperature tests check the CTMI against its defining properties rather
than against values this module itself produced: gamma is exactly 1 at the
optimum, exactly 0 at both cardinals, single-peaked, and never negative or
above 1. Those four hold for the published model and would fail for an
algebraic slip, which is the point of testing them instead of a golden table.
"""

import importlib.util
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))

import growth_limits as gl                                  # noqa: E402


# ──────────────────────────────────────────────
# CTMI: the defining properties
# ──────────────────────────────────────────────

def test_gamma_is_exactly_one_at_the_optimum():
    """Not approximately: mu_opt must mean the rate AT the optimum."""
    c = gl.CardinalTemperatures()
    assert gl.temperature_factor(c.t_opt, c) == pytest.approx(1.0, abs=1e-12)


def test_gamma_is_zero_at_and_beyond_both_cardinals():
    c = gl.CardinalTemperatures()
    assert gl.temperature_factor(c.t_min, c) == 0.0
    assert gl.temperature_factor(c.t_max, c) == 0.0
    assert gl.temperature_factor(c.t_min - 5.0, c) == 0.0
    assert gl.temperature_factor(c.t_max + 5.0, c) == 0.0
    assert gl.temperature_factor(-40.0, c) == 0.0
    assert gl.temperature_factor(100.0, c) == 0.0


def test_gamma_never_leaves_the_unit_interval():
    """A growth FACTOR above 1 would mean growing faster than the optimum."""
    c = gl.CardinalTemperatures()
    for i in range(2001):
        t = -20.0 + i * 0.05
        g = gl.temperature_factor(t, c)
        assert 0.0 <= g <= 1.0, f"gamma({t}) = {g}"


def test_gamma_is_single_peaked():
    """Rises to the optimum and falls after it, with no second maximum."""
    c = gl.CardinalTemperatures()
    step = (c.t_max - c.t_min) / 4000.0
    values = [gl.temperature_factor(c.t_min + i * step, c)
              for i in range(1, 4000)]
    peak = values.index(max(values))
    assert all(values[i] <= values[i + 1] for i in range(peak))
    assert all(values[i] >= values[i + 1] for i in range(peak, len(values) - 1))


def test_the_peak_sits_at_the_optimum():
    c = gl.CardinalTemperatures()
    step = (c.t_max - c.t_min) / 4000.0
    values = [gl.temperature_factor(c.t_min + i * step, c)
              for i in range(1, 4000)]
    peak_t = c.t_min + (values.index(max(values)) + 1) * step
    assert peak_t == pytest.approx(c.t_opt, abs=0.02)


def test_growth_does_not_go_negative_outside_the_window():
    """CTMI describes growth, not death; a dying culture is another process.

    An implementation that dropped the zero-clamp would return large negative
    values above t_max, which would read as the culture dying at a rate the
    model has no basis for.
    """
    c = gl.CardinalTemperatures()
    for t in (39.0, 45.0, 60.0, 3.0, -10.0):
        assert gl.temperature_factor(t, c) == 0.0


def test_cardinal_temperatures_must_be_ordered():
    with pytest.raises(ValueError, match="t_min < t_opt < t_max"):
        gl.CardinalTemperatures(t_min=30.0, t_opt=20.0, t_max=38.0)
    with pytest.raises(ValueError, match="t_min < t_opt < t_max"):
        gl.CardinalTemperatures(t_min=4.0, t_opt=38.0, t_max=38.0)


def test_the_published_cardinal_temperatures_are_the_defaults():
    c = gl.CardinalTemperatures()
    assert (c.t_min, c.t_opt, c.t_max) == (4.0, 25.0, 38.0)


def test_a_custom_window_still_obeys_the_properties():
    """The algebra must not be specialised to one set of cardinals."""
    c = gl.CardinalTemperatures(t_min=10.0, t_opt=30.0, t_max=42.0)
    assert gl.temperature_factor(30.0, c) == pytest.approx(1.0, abs=1e-12)
    assert gl.temperature_factor(10.0, c) == 0.0
    assert gl.temperature_factor(42.0, c) == 0.0
    assert 0.0 < gl.temperature_factor(20.0, c) < 1.0


# ──────────────────────────────────────────────
# Kolmogorov length
# ──────────────────────────────────────────────

def test_kolmogorov_length_matches_the_formula():
    """Checked against the fourth root computed independently."""
    nu, eps = 8.93e-7, 1.0
    expected = (nu ** 3 / eps) ** 0.25
    assert gl.kolmogorov_length_m(eps, nu) == pytest.approx(expected, rel=1e-12)
    # A hand figure: nu^3 = 7.12e-19, so eta ~ 29 um at eps = 1 W/kg.
    assert gl.kolmogorov_length_m(1.0, nu) == pytest.approx(29.0e-6, rel=0.05)


def test_eta_shrinks_as_the_quarter_power_of_dissipation():
    """A 10,000-fold rise in epsilon must shorten eta exactly tenfold."""
    a = gl.kolmogorov_length_m(1.0)
    b = gl.kolmogorov_length_m(10_000.0)
    assert a / b == pytest.approx(10.0, rel=1e-9)


def test_zero_or_negative_dissipation_is_rejected():
    """eta is undefined without turbulence, not infinite."""
    with pytest.raises(ValueError, match="undefined in the absence"):
        gl.kolmogorov_length_m(0.0)
    with pytest.raises(ValueError):
        gl.kolmogorov_length_m(-1.0)


def test_negative_viscosity_is_rejected():
    with pytest.raises(ValueError, match="viscosity must be positive"):
        gl.kolmogorov_length_m(1.0, -1.0)


# ──────────────────────────────────────────────
# The shear verdict, and what it refuses to claim
# ──────────────────────────────────────────────

def test_gentle_mixing_leaves_eddies_far_larger_than_the_cells():
    r = gl.shear_regime(1.0)
    assert r["eta_over_cell_diameter"] > 1.0
    assert r["damage_plausible"] is False


def test_damage_becomes_plausible_only_at_extreme_dissipation():
    """It takes an enormous epsilon to bring eta down to a 5 um cell.

    eta = d when epsilon = nu^3 / d^4, which for 5 um and water is about
    1,140 W/kg. A stirred photobioreactor dissipates of the order of 1 W/kg
    volume-averaged, so this criterion puts the cells three orders of
    magnitude clear of the regime where eddies could deform them. Verified
    against the closed form rather than against a table from this module.
    """
    crossover = gl.KINEMATIC_VISCOSITY_M2_S ** 3 / gl.CELL_DIAMETER_M ** 4
    assert crossover == pytest.approx(1139.9, rel=0.01)

    assert gl.shear_regime(1.0)["damage_plausible"] is False
    assert gl.shear_regime(crossover * 0.9)["damage_plausible"] is False
    assert gl.shear_regime(crossover * 1.1)["damage_plausible"] is True


def test_the_crossover_is_where_the_closed_form_puts_it():
    """Boundary, from both sides, at the exact equality eta = d."""
    eps = gl.KINEMATIC_VISCOSITY_M2_S ** 3 / gl.CELL_DIAMETER_M ** 4
    assert gl.kolmogorov_length_m(eps) == pytest.approx(gl.CELL_DIAMETER_M,
                                                        rel=1e-9)
    assert gl.shear_regime(eps)["eta_over_cell_diameter"] == \
        pytest.approx(1.0, rel=1e-9)


def test_larger_cells_enter_the_damage_regime_sooner():
    """A 10 um cell is reached by eddies a 2 um cell never meets."""
    eps = 100.0
    r = gl.shear_regime(eps)
    assert r["eta_over_largest_cells"] < r["eta_over_smallest_cells"]
    big = gl.shear_regime(eps, cell_diameter_m=10.0e-6)
    small = gl.shear_regime(eps, cell_diameter_m=2.0e-6)
    assert big["eta_over_cell_diameter"] < small["eta_over_cell_diameter"]


def test_the_regime_report_refuses_to_supply_a_damage_rate():
    """The absence is the design, so it is asserted, not left implicit."""
    r = gl.shear_regime(1.0e4)
    assert "growth" not in r
    assert "mortality" not in r
    assert "death_rate" not in r
    assert "does NOT reduce the growth rate" in r["no_damage_rate"]


def test_the_report_carries_the_strain_caveat_and_the_criterion():
    r = gl.shear_regime(10.0)
    assert "10.1016/j.biotechadv.2018.03.001" in r["criterion_source"]
    assert "green algae tolerate shear best" in r["strain_caveat"]


def test_the_report_says_the_projects_own_threshold_is_unsourced():
    """3,000 /s was recorded in TODO.md as the resolution of OQ-5, which this
    branch reopened. The figure is now withdrawn in the two documents that
    asserted it as well -- uncited, and quoted in s-1 (a rate) while being
    described as a stress. The module must keep saying so: a reader who meets
    the number in an older document needs this note to find out it was never
    sourced."""
    r = gl.shear_regime(10.0)
    note = r["project_threshold_is_unsourced"]
    assert "3,000" in note
    assert "No citation" in note


def test_the_cell_size_range_brackets_the_representative_diameter():
    low, high = gl.CELL_DIAMETER_RANGE_M
    assert low < gl.CELL_DIAMETER_M < high
    r = gl.shear_regime(100.0)
    assert r["eta_over_largest_cells"] < r["eta_over_cell_diameter"] \
        < r["eta_over_smallest_cells"]


# ──────────────────────────────────────────────
# Dissipation from pump power
# ──────────────────────────────────────────────

def test_dissipation_is_power_per_unit_mass():
    """1 kW into 1 m^3 of water is about 1 W/kg."""
    eps = gl.dissipation_from_pump_power(1000.0, 1.0)
    assert eps == pytest.approx(1000.0 / 997.0, rel=1e-9)


def test_the_volume_average_is_declared_an_upper_bound_on_eta():
    """Local dissipation in an impeller exceeds the average, so a verdict of
    'not plausible' from the average is the weaker of the two directions."""
    assert "UPPER bound" in gl.dissipation_from_pump_power.__doc__
    assert "unbuilt" in gl.dissipation_from_pump_power.__doc__


def test_bad_geometry_is_rejected():
    with pytest.raises(ValueError):
        gl.dissipation_from_pump_power(100.0, 0.0)
    with pytest.raises(ValueError):
        gl.dissipation_from_pump_power(-100.0, 1.0)


# ──────────────────────────────────────────────
# Provenance
# ──────────────────────────────────────────────

def test_every_source_names_a_findable_reference():
    assert "Rosso" in gl.CTMI_SOURCE and "1993" in gl.CTMI_SOURCE
    assert "Zalizniak" in gl.CARDINAL_TEMPERATURE_SOURCE
    assert "10.3390/chemengineering10070080" in gl.CARDINAL_TEMPERATURE_SOURCE
    assert "10.1016/j.biotechadv.2018.03.001" in gl.KOLMOGOROV_SOURCE


def test_mu_opt_is_declared_uncalibrated_with_the_spread():
    """The figure the twin uses must not look sourced when it is not."""
    note = gl.MU_OPT_UNCALIBRATED
    assert note.startswith("UNCALIBRATED")
    for value in ("0.14", "0.63", "0.75", "0.94", "1.44"):
        assert value in note
    # The unit-slip explanation must be marked as a hypothesis, not a finding.
    assert "HYPOTHESIS" in note
    assert "not claim to have established it" in note
