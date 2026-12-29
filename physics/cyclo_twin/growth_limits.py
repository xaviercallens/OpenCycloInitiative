"""
OpenCyclo — temperature and hydrodynamic limits on algal growth
================================================================

The SITL twin in sitl/ros2_hardware_bridge.py integrates a reactor
temperature every step, clamps it to 10-40 degC, and then grows biomass at a
rate that does not depend on it. A reactor sitting at 35 degC grows exactly as
fast as one at the optimum. This module supplies the missing term.

It also supplies a hydrodynamic DIAGNOSTIC, and deliberately not a damage
rate. See the shear section for why.

WHAT IS SOURCED HERE AND WHAT IS NOT
------------------------------------
Sourced: the functional form of the temperature response, its cardinal
temperatures, and the Kolmogorov length and the size criterion applied to it.

NOT sourced, and marked so in the code: the value of mu_opt for this reactor,
and any coefficient that would convert hydrodynamic stress into a death rate
for Chlorella vulgaris. Those are declared uncalibrated rather than guessed.

ORGANISM
--------
Chlorella vulgaris (UTEX 2714), per docs/SOP-102_Inoculation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# ──────────────────────────────────────────────────────────────
# Sources
# ──────────────────────────────────────────────────────────────

CTMI_SOURCE = (
    "Rosso, L., Lobry, J.R. & Flandrois, J.P. (1993), 'An unexpected "
    "correlation between cardinal temperatures of microbial growth "
    "highlighted by a new model', Journal of Theoretical Biology 162(4): "
    "447-463. The Cardinal Temperature Model with Inflection (CTMI): four "
    "parameters, the three cardinal temperatures and the growth rate at the "
    "optimum, with the cardinal temperatures independent of that rate."
)

CARDINAL_TEMPERATURE_SOURCE = (
    "Cardinal temperatures for Chlorella vulgaris, T_min 4 degC, T_opt 25 "
    "degC, T_max 38 degC. Taken from Shareefdeen, Z. & Mansour, S. (2026), "
    "'Modeling of Light Intensity and Temperature Effects on Algae Growth in "
    "Batch and Continuous Bioreactors', ChemEngineering 10(7), article 80, "
    "doi:10.3390/chemengineering10070080, which attributes the three values "
    "to Zalizniak et al. (2025). The primary source is therefore Zalizniak "
    "et al., cited here at one remove because that reference list was not "
    "read; these are model parameters and NOT values measured in a "
    "photobioreactor of this geometry."
)

MU_OPT_UNCALIBRATED = (
    "UNCALIBRATED. Published specific growth rates for Chlorella vulgaris "
    "near the optimum do not agree, and none was measured on this reactor:\n"
    "  0.14 /day   Shareefdeen & Mansour (2026), measured in their own lab\n"
    "  0.63 /day   column photobioreactor at 35 degC\n"
    "  0.75 /day   column photobioreactor at 25 degC\n"
    "  0.76 /day   the same, at 30 degC\n"
    "  0.94 /day   Munoz & Bernard (2021), at an optimal light of 142\n"
    "              umol/(m^2 s), as cited by Shareefdeen & Mansour (2026)\n"
    "  1.44 /day   the value the SITL twin used, as 0.06 per hour\n"
    "The spread is a factor of ten, so no single figure here is defensible "
    "without measuring this reactor. The twin's 1.44 /day sits at the top of "
    "the range, about twice the measured column figures. It is also, exactly, "
    "a doublings-per-day figure reported for C. vulgaris at a 29 degC "
    "optimum; a doubling rate of 1.44 /day is a specific growth rate of "
    "1.44 * ln(2) = 1.0 /day, so the coincidence is consistent with a unit "
    "slip. That is a HYPOTHESIS about where the number came from, not a "
    "finding: the provenance of 0.06 is not recorded anywhere in the "
    "repository, and this note does not claim to have established it."
)

KOLMOGOROV_SOURCE = (
    "The Kolmogorov length eta = (nu^3 / epsilon)^(1/4), with nu the "
    "kinematic viscosity and epsilon the turbulent energy dissipation rate "
    "per unit mass. Applied to cell damage via the size criterion: eddies "
    "far larger than a cell convect it rather than deform it, so damage "
    "becomes plausible only once eta approaches the cell diameter. See "
    "Wang, C. & Lan, C.Q. (2018), 'Effects of shear stress on microalgae - "
    "A review', Biotechnology Advances 36(4): 986-1002, "
    "doi:10.1016/j.biotechadv.2018.03.001 (PubMed 29524464), which identifies "
    "turbulence, eddy size and viscosity as the most prominent parameters "
    "governing shear stress on cells in cultivation."
)

SHEAR_TOLERANCE_IS_STRAIN_SPECIFIC = (
    "Hydrodynamic tolerance varies between strains by orders of magnitude. "
    "Reported damage onset ranges from a shear rate of 0.1 /s for the "
    "dinoflagellate Protoceratium reticulatum to shear stresses of 88 Pa "
    "tolerated without loss of viability by Tetraselmis suecica. Wang & Lan "
    "(2018) rank the groups: green algae tolerate shear best, then "
    "cyanobacteria, haptophytes, red algae and diatoms, with dinoflagellates "
    "the most sensitive; tolerance is set primarily by cell wall strength, "
    "cell morphology and whether the cell is flagellated. Chlorella vulgaris "
    "is a green alga with a rigid wall and no flagellum, which places it in "
    "the MOST tolerant group. A threshold transferred from another organism "
    "therefore means nothing here, in either direction -- and a figure "
    "borrowed from a sensitive species would be conservative to the point of "
    "constraining the pump design for no measured reason."
)

UNSOURCED_PROJECT_THRESHOLD = (
    "The project's own documents treat a shear rate of 3,000 /s as the limit "
    "for Chlorella cell wall integrity -- TODO.md records it as the "
    "resolution of OQ-5 and HARDWARE/design notes size the pumps to stay "
    "under it. No citation is given for it anywhere in the repository, and "
    "this module could not find one. It is NOT implemented here and NOT "
    "treated as a fact. physics/openfoam/VALIDATION_REPORT.md already flags "
    "the same figure as needing a citation, and additionally notes that it "
    "is quoted in units of 1/s while being described as a stress."
)

NO_DAMAGE_RATE_IS_MODELLED = (
    "This module reports whether the flow is in the regime where damage is "
    "physically plausible. It does NOT reduce the growth rate, because that "
    "needs a coefficient relating dissipation to cell death for THIS "
    "organism in THIS geometry, and no such measurement exists here. "
    "Inventing one would put a number with no source behind a gate, which is "
    "the defect this module was written to avoid repeating."
)

# ──────────────────────────────────────────────────────────────
# Temperature
# ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CardinalTemperatures:
    """The three cardinal temperatures, in degrees Celsius."""

    t_min: float = 4.0
    t_opt: float = 25.0
    t_max: float = 38.0

    def __post_init__(self) -> None:
        if not self.t_min < self.t_opt < self.t_max:
            raise ValueError(
                f"cardinal temperatures must satisfy t_min < t_opt < t_max, "
                f"got {self.t_min}, {self.t_opt}, {self.t_max}")


def temperature_factor(temperature_c: float,
                       cardinals: Optional[CardinalTemperatures] = None) -> float:
    """The CTMI growth factor gamma(T), dimensionless, in [0, 1].

    gamma(t_opt) is exactly 1 and gamma is exactly 0 at or beyond either
    cardinal, so multiplying a rate at the optimum by this value gives the
    rate at T. Outside the cardinals growth stops; it does not go negative,
    because CTMI describes growth and not death, and a dying culture is a
    separate process this does not model.
    """
    c = cardinals or CardinalTemperatures()
    t = float(temperature_c)
    if t <= c.t_min or t >= c.t_max:
        return 0.0
    numerator = (t - c.t_max) * (t - c.t_min) ** 2
    denominator = (c.t_opt - c.t_min) * (
        (c.t_opt - c.t_min) * (t - c.t_opt)
        - (c.t_opt - c.t_max) * (c.t_opt + c.t_min - 2.0 * t))
    if denominator == 0.0:
        return 0.0
    return numerator / denominator


# ──────────────────────────────────────────────────────────────
# Hydrodynamics
# ──────────────────────────────────────────────────────────────

#: Kinematic viscosity of the culture, m^2/s. Water at 22 degC; the twin
#: carries a dynamic viscosity of 8.9e-4 Pa.s in pinn/train_fno.py, which at
#: 997 kg/m^3 is 8.93e-7 m^2/s, so the two are consistent.
KINEMATIC_VISCOSITY_M2_S: float = 8.93e-7

#: Chlorella vulgaris cell diameter, metres. The species is reported at
#: roughly 2-10 micrometres; 5 um is taken as a representative figure and the
#: criterion below is reported against the whole range rather than this point.
CELL_DIAMETER_M: float = 5.0e-6
CELL_DIAMETER_RANGE_M: tuple = (2.0e-6, 10.0e-6)


def kolmogorov_length_m(dissipation_rate_w_per_kg: float,
                        kinematic_viscosity_m2_s: float = KINEMATIC_VISCOSITY_M2_S
                        ) -> float:
    """eta = (nu^3 / epsilon)^(1/4), in metres.

    dissipation_rate_w_per_kg is epsilon, the turbulent kinetic energy
    dissipated per unit mass, W/kg equivalently m^2/s^3.
    """
    if dissipation_rate_w_per_kg <= 0.0:
        raise ValueError(
            "dissipation rate must be positive; eta is undefined in the "
            "absence of turbulence rather than infinite")
    if kinematic_viscosity_m2_s <= 0.0:
        raise ValueError("kinematic viscosity must be positive")
    return (kinematic_viscosity_m2_s ** 3 / dissipation_rate_w_per_kg) ** 0.25


def shear_regime(dissipation_rate_w_per_kg: float,
                 cell_diameter_m: float = CELL_DIAMETER_M,
                 kinematic_viscosity_m2_s: float = KINEMATIC_VISCOSITY_M2_S
                 ) -> dict:
    """Report whether the flow is in the regime where damage is plausible.

    Returns the Kolmogorov length, its ratio to the cell diameter, and a
    verdict. The verdict is about PLAUSIBILITY, not about damage: see
    NO_DAMAGE_RATE_IS_MODELLED.
    """
    eta = kolmogorov_length_m(dissipation_rate_w_per_kg,
                              kinematic_viscosity_m2_s)
    ratio = eta / cell_diameter_m
    low, high = CELL_DIAMETER_RANGE_M
    return {
        "dissipation_rate_w_per_kg": dissipation_rate_w_per_kg,
        "kolmogorov_length_m": eta,
        "cell_diameter_m": cell_diameter_m,
        "eta_over_cell_diameter": ratio,
        # The criterion, stated as a regime rather than a threshold.
        "damage_plausible": ratio <= 1.0,
        "within_an_order_of_magnitude": ratio <= 10.0,
        "eta_over_largest_cells": eta / high,
        "eta_over_smallest_cells": eta / low,
        "criterion_source": KOLMOGOROV_SOURCE,
        "strain_caveat": SHEAR_TOLERANCE_IS_STRAIN_SPECIFIC,
        "no_damage_rate": NO_DAMAGE_RATE_IS_MODELLED,
        "project_threshold_is_unsourced": UNSOURCED_PROJECT_THRESHOLD,
    }


def dissipation_from_pump_power(power_w: float, volume_m3: float,
                                density_kg_m3: float = 997.0) -> float:
    """epsilon from power dissipated into a volume of culture, W/kg.

    This is the VOLUME-AVERAGED dissipation. Local dissipation in an impeller
    or a hydrocyclone is higher than the average by a large and
    geometry-dependent factor, so eta computed from this is an UPPER bound on
    the true smallest eddy, and a verdict of "not plausible" from it is
    therefore weaker evidence than a verdict of "plausible". Resolving the
    local field needs the CFD that physics/openfoam/VALIDATION_REPORT.md
    records as unbuilt.
    """
    if volume_m3 <= 0.0 or density_kg_m3 <= 0.0:
        raise ValueError("volume and density must be positive")
    if power_w < 0.0:
        raise ValueError("power must not be negative")
    return power_w / (volume_m3 * density_kg_m3)
