"""
Cyclo-Earth — What would have to be true for the reactor to be a carbon sink
============================================================================

reactor_performance.py establishes that at published parameters the
cycloreactor is a net carbon SOURCE on every real grid, dedicated utility PV
included. That is a measurement of the design, not a verdict on it: the gap
on the French production grid is 17%, which is an engineering target.

This module takes each lever that could close the gap and COMPUTES what it
demands, from the constants reactor_performance.py already holds. Nothing
here is a number someone typed in: every figure falls out of the same three
lighting parameters, the same stoichiometry and the same grid intensities.

Each pathway carries four things, in the code and not only in prose:

  * its HYPOTHESES, written out, because a pathway is an argument and an
    argument has premises;
  * its COMPUTED effect on the net CO2 per kg of dry biomass;
  * whether the sign FLIPS, or UNQUANTIFIED where the model cannot say;
  * the ONE measurement or datum that would validate or kill it.

Three of the six do not survive, and they are kept here with their failure
rather than dropped, because "we tried the obvious thing and it does not
work" is the most useful output a model of this kind produces.

WHAT SURVIVES, IN ONE LINE EACH
-------------------------------
  1. LIGHTING EFFICIENCY. Survives, and is the only lever that flips the sign
     with hardware on the market today. A 4.0 umol/J fixture alone does it on
     the French production grid -- by 3.4%, which is a margin and not a
     comfort.
  2. SUNLIGHT. Flips the sign easily on the energy side, because the lighting
     load disappears and only the auxiliaries remain. But it takes the
     productivity with it: 0.70 g/L/day was a figure for an LED-lit reactor,
     and under sunlight the rate is set by a_light, local irradiance and day
     length. This module refuses to credit sunlight with free photons AND the
     LED-era productivity.
  3. GEOMETRY. Does NOT flip the sign under electric light, and the
     arithmetic says why: the energy per kg is set by the photon yield, which
     geometry does not touch. Geometry changes volume and footprint per kg,
     and it is decisive under sunlight -- where it sets the rate -- but under
     LEDs it is not an energy lever at all.
  4. GRID CHOICE. Does not survive. Nothing in either repository is below the
     break-even intensity, and dedicated PV is WORSE than the French grid, not
     better.
  5. SUBSTITUTION. The mechanism is built; the number is not supplied, on
     purpose. A displacement factor is a published figure neither repository
     holds, so it is a required input with no default, and what this module
     reports is the value it would have to take.
  6. BIOCHAR PERMANENCE. Cannot be quantified at all until an upstream
     question is settled, and this module says so rather than guessing.

Spec reference: Cyclo-Earth Specification §2
"""

from dataclasses import dataclass, field
from typing import Optional

import reactor_performance as rp


#: Returned where the model cannot put a number on a pathway. It is a value
#: rather than None so that "we do not know" survives being passed around,
#: and so that arithmetic on it fails loudly instead of silently treating it
#: as zero.
class _Unquantified:
    """Not a number, and not zero either."""

    __slots__ = ('reason',)

    def __init__(self, reason: str = ''):
        self.reason = reason

    def __repr__(self):
        return f"UNQUANTIFIED({self.reason!r})" if self.reason else "UNQUANTIFIED"

    def __bool__(self):
        raise TypeError(
            "an unquantified pathway has no truth value: it is neither a "
            "sink nor a source until the datum it is waiting for exists. "
            f"Reason: {self.reason}")

    def __float__(self):
        raise TypeError(
            "an unquantified pathway is not a number. Supply the datum it "
            f"names instead. Reason: {self.reason}")


UNQUANTIFIED = _Unquantified


@dataclass
class Pathway:
    """One lever, with its premises, its arithmetic and its falsifier."""

    name: str
    hypotheses: tuple
    metrics: dict
    #: True, False, or an _Unquantified carrying the reason.
    flips_sign: object
    #: The single measurement or datum that would settle this pathway.
    validated_by: str
    notes: str = ''

    def __post_init__(self):
        if not self.hypotheses:
            raise ValueError(
                f"pathway {self.name!r} has no written hypotheses; a pathway "
                "is an argument and an argument has premises")
        if not self.validated_by:
            raise ValueError(
                f"pathway {self.name!r} names no measurement that would "
                "validate or kill it, so it is not a proposal, it is a hope")

    @property
    def is_quantified(self) -> bool:
        return not isinstance(self.flips_sign, _Unquantified)


# ──────────────────────────────────────────────
# The target
# ──────────────────────────────────────────────

def break_even_electricity_kwh_per_kg(grid_gco2e_per_kwh: float) -> float:
    """The most electricity a kg of biomass may cost and still be a sink.

        kWh/kg = CO2 fixed per kg / (grid intensity in kg per kWh)

    On the French production grid: 1.83 / 0.0196 = 93.4 kWh/kg, against the
    112.8 the published chain draws.
    """
    if grid_gco2e_per_kwh <= 0.0:
        raise ValueError(
            "a grid intensity of zero or less has no break-even: every "
            f"reactor is a sink on it. Got {grid_gco2e_per_kwh}")
    return (rp.CO2_FIXED_PER_KG_DRY_BIOMASS * 1000.0) / grid_gco2e_per_kwh


def required_cut_fraction(grid_gco2e_per_kwh: float, params=None) -> float:
    """Fraction of the specific electricity that must go, to break even.

    Negative where the reactor is already a sink on that grid.
    """
    drawn = rp.specific_electricity_kwh_per_kg(params)['total_kwh_per_kg']
    allowed = break_even_electricity_kwh_per_kg(grid_gco2e_per_kwh)
    return (drawn - allowed) / drawn


# ──────────────────────────────────────────────
# Pathway 1 — the lighting chain
# ──────────────────────────────────────────────

#: The product of the three parameters that sets the specific electricity.
#: total_kWh/kg = 1e9 / (3.6e6) / (efficacy * yield / auxiliary), so a target
#: electricity fixes efficacy*yield/auxiliary and nothing else. Anything that
#: holds that group constant leaves the energy per kg untouched -- which is
#: why geometry is not an energy lever (pathway 3).
_KWH_NUMERATOR = 1000.0 * 1e6 / 3.6e6   # = 277.78, kWh/kg at efficacy*yield/aux = 1


def lighting_group(params=None) -> float:
    """efficacy * yield / auxiliary, the only combination the energy sees."""
    params = params or rp.LightingParameters()
    return (params.photon_efficacy_umol_per_J
            * params.yield_on_light_g_per_mol
            / params.auxiliary_load_factor)


def required_lighting_group(grid_gco2e_per_kwh: float) -> float:
    """The value that group must reach to break even on a given grid."""
    return _KWH_NUMERATOR / break_even_electricity_kwh_per_kg(
        grid_gco2e_per_kwh)


def required_single_parameter(grid_gco2e_per_kwh: float,
                              parameter: str,
                              params=None) -> dict:
    """What ONE parameter must become, the other two left alone.

    Args:
        parameter: 'photon_efficacy_umol_per_J', 'yield_on_light_g_per_mol'
            or 'auxiliary_load_factor'.

    Returns:
        dict with the required value, whether it is inside this module's
        ceilings, and the headroom.
    """
    params = params or rp.LightingParameters()
    needed_group = required_lighting_group(grid_gco2e_per_kwh)

    if parameter == 'photon_efficacy_umol_per_J':
        required = (needed_group * params.auxiliary_load_factor
                    / params.yield_on_light_g_per_mol)
        ceiling = rp.PHOTON_EFFICACY_CEILING_UMOL_PER_J
        physical = 5.52     # 660 nm quantum limit at unit wall-plug efficiency
        achievable = required <= ceiling
    elif parameter == 'yield_on_light_g_per_mol':
        required = (needed_group * params.auxiliary_load_factor
                    / params.photon_efficacy_umol_per_J)
        ceiling = rp.YIELD_ON_LIGHT_CEILING_G_PER_MOL
        physical = ceiling
        achievable = required <= ceiling
    elif parameter == 'auxiliary_load_factor':
        required = (params.photon_efficacy_umol_per_J
                    * params.yield_on_light_g_per_mol / needed_group)
        #: Below 1.0 would mean the auxiliaries consume negative power.
        ceiling = 1.0
        physical = 1.0
        achievable = required >= ceiling
    else:
        raise ValueError(
            f"{parameter!r} is not one of the three lighting parameters: "
            "photon_efficacy_umol_per_J, yield_on_light_g_per_mol, "
            "auxiliary_load_factor")

    #: How much of the headroom the requirement eats. For efficacy and yield
    #: the bound is an upper one, so this is required/ceiling and a value
    #: near 1.0 means "allowed by the ceiling, and at the physical limit" --
    #: which is not the same as feasible. For the auxiliary factor the bound
    #: is a FLOOR, so the ratio is inverted to keep "near 1.0 means at the
    #: limit" true for all three.
    if parameter == 'auxiliary_load_factor':
        fraction_of_limit = ceiling / required if required > 0.0 else float('inf')
    else:
        fraction_of_limit = required / ceiling

    return {
        'parameter': parameter,
        'current': getattr(params, parameter),
        'required': required,
        'ceiling': ceiling,
        'physical_limit': physical,
        'achievable_within_ceiling': achievable,
        'fraction_of_limit': fraction_of_limit,
        #: Allowed by the bound, but sitting within 5% of it. Reported
        #: separately because "inside the ceiling" and "buildable" are not
        #: the same statement, and a requirement at 99% of the theoretical
        #: maximum of photosynthesis is not an engineering target.
        'at_the_limit': achievable and fraction_of_limit > 0.95,
    }


def pathway_lighting_efficiency(grid_gco2e_per_kwh: float = None,
                                params=None) -> Pathway:
    """Spend less electricity per kg. The one lever that works today."""
    grid = (rp.DEFAULT_GRID_GCO2E_PER_KWH if grid_gco2e_per_kwh is None
            else grid_gco2e_per_kwh)
    params = params or rp.LightingParameters()

    metrics = {
        'grid_gco2e_per_kwh': grid,
        'drawn_kwh_per_kg': rp.specific_electricity_kwh_per_kg(
            params)['total_kwh_per_kg'],
        'allowed_kwh_per_kg': break_even_electricity_kwh_per_kg(grid),
        'required_cut_fraction': required_cut_fraction(grid, params),
        'current_group': lighting_group(params),
        'required_group': required_lighting_group(grid),
    }
    for parameter in ('photon_efficacy_umol_per_J',
                      'yield_on_light_g_per_mol',
                      'auxiliary_load_factor'):
        metrics[parameter] = required_single_parameter(grid, parameter, params)

    #: 4.0 umol/J fixtures are on the market. Does one alone do it?
    on_the_market = rp.LightingParameters(
        photon_efficacy_umol_per_J=4.0,
        yield_on_light_g_per_mol=params.yield_on_light_g_per_mol,
        auxiliary_load_factor=params.auxiliary_load_factor)
    metrics['with_4_umol_per_J'] = rp.carbon_balance(grid, on_the_market)
    flips = metrics['with_4_umol_per_J']['is_net_sink']

    return Pathway(
        name='lighting efficiency',
        hypotheses=(
            "The organism, the stoichiometry and the grid are unchanged; only "
            "the lighting chain moves.",
            "A luminaire photon efficacy of 4.0 umol/J is purchasable today: "
            "DLC-listed broad-spectrum horticultural fixtures are quoted at "
            "2.8-3.2 umol/J and the best at or above 4.0, against a 660 nm "
            "thermodynamic limit of 5.52 umol/J.",
            "The yield on light and the auxiliary load factor stay at the "
            "values reactor_performance.py defends, so this is the efficacy "
            "lever ALONE and not a stack of three optimistic assumptions.",
            "The reactor still runs on electricity from the same grid: this "
            "pathway makes no claim about where the power comes from.",
        ),
        metrics=metrics,
        flips_sign=flips,
        validated_by=(
            "The wall-plug photon efficacy of the fixture actually installed, "
            "measured as delivered PPF over measured input power at the "
            "luminaire -- not the die's datasheet figure, and not the "
            "manufacturer's PPF at a drive current the reactor does not use."),
        notes=(
            "This is the only pathway here that flips the sign with hardware "
            "on the market, and it does so with a 3.4% margin on the French "
            "production grid. A margin that thin is a reason to measure, not "
            "a reason to claim."),
    )


# ──────────────────────────────────────────────
# Pathway 2 — sunlight
# ──────────────────────────────────────────────

def auxiliary_only_electricity_kwh_per_kg(params=None) -> float:
    """What remains when the luminaire is switched off.

    DERIVED, not assumed: the auxiliary load is defined as a multiple of the
    lighting load, so removing the lighting leaves total - light, which is
    (auxiliary_load_factor - 1) x light. On the published parameterisation
    that is 0.3 x 86.8 = 26.0 kWh/kg -- but the 0.3 falls out of the factor,
    it is not a second assumption.
    """
    electricity = rp.specific_electricity_kwh_per_kg(params)
    return electricity['auxiliary_kwh_per_kg']


def pathway_sunlight(grid_gco2e_per_kwh: float = None, params=None) -> Pathway:
    """Let the sun do the lighting. Flips the energy; takes the rate with it."""
    grid = (rp.DEFAULT_GRID_GCO2E_PER_KWH if grid_gco2e_per_kwh is None
            else grid_gco2e_per_kwh)
    aux_kwh = auxiliary_only_electricity_kwh_per_kg(params)
    emitted = aux_kwh * grid / 1000.0
    net = rp.CO2_FIXED_PER_KG_DRY_BIOMASS - emitted

    metrics = {
        'grid_gco2e_per_kwh': grid,
        'kwh_per_kg': aux_kwh,
        'co2_emitted_kg_per_kg': emitted,
        'net_co2_kg_per_kg': net,
        'break_even_gco2e_per_kwh': (
            rp.CO2_FIXED_PER_KG_DRY_BIOMASS * 1000.0 / aux_kwh),
        'is_net_sink_on_this_grid': net > 0.0,
        #: What it does NOT establish.
        'productivity_g_per_l_per_day': UNQUANTIFIED(
            'under sunlight the volumetric rate is set by a_light, the local '
            'irradiance and the day length, none of which this repository '
            'holds a datum for'),
    }

    return Pathway(
        name='sunlight instead of LED',
        hypotheses=(
            "The luminaire is removed entirely; pumping, thermal regulation, "
            "control, harvesting and dewatering still run on grid "
            "electricity.",
            "The auxiliary load is unchanged in absolute terms -- which is "
            "ITSELF questionable under sunlight, where thermal regulation of "
            "a sunlit vessel is plausibly harder, not easier.",
            "NO productivity is claimed. 0.70 g/L/day was measured on an "
            "LED-lit reactor; it does not transfer, because under sunlight "
            "the rate is set by the illuminated area per unit volume, the "
            "local irradiance and the day length.",
            "The carbon fixed per kg is unchanged: stoichiometry does not "
            "care where the photons came from.",
        ),
        metrics=metrics,
        flips_sign=UNQUANTIFIED(
            'the energy balance flips, but the output per module does not '
            'follow from anything in this repository, so the FLEET outcome '
            'cannot be computed -- only the per-kg one'),
        validated_by=(
            "A measured areal productivity for this vessel outdoors, in "
            "g per m2 of illuminated area per day, together with the site's "
            "annual PAR irradiance. Those two convert to g/L/day through "
            "a_light; neither exists here, and assuming one would be "
            "crediting sunlight with free photons AND the LED-era rate."),
        notes=(
            "Per kg of biomass this is the largest effect of any pathway in "
            "this module -- the lighting load is 77% of the draw. It is "
            "reported per kg only. Any fleet projection built on it would be "
            "multiplying an honest per-kg figure by an invented rate."),
    )


# ──────────────────────────────────────────────
# Pathway 3 — geometry
# ──────────────────────────────────────────────

def pathway_geometry(grid_gco2e_per_kwh: float = None, params=None) -> Pathway:
    """More illuminated area per unit volume. Not an energy lever under LEDs.

    Tested rather than assumed: the specific electricity is computed from the
    photon yield, the luminaire efficacy and the auxiliary factor. None of
    those is a function of the vessel's shape, so the energy per kg of biomass
    is invariant under geometry. What geometry changes is the volume -- and
    therefore the capital, the footprint and the water -- per kg per day.
    """
    grid = (rp.DEFAULT_GRID_GCO2E_PER_KWH if grid_gco2e_per_kwh is None
            else grid_gco2e_per_kwh)
    baseline = rp.carbon_balance(grid, params)

    drum = rp.WALL_LIT_VESSEL_CEILING
    tube = rp.TUBE_90MM_CEILING
    area_ratio = (tube.specific_illuminated_area_per_m
                  / drum.specific_illuminated_area_per_m)

    metrics = {
        'grid_gco2e_per_kwh': grid,
        'a_light_drum_per_m': drum.specific_illuminated_area_per_m,
        'a_light_tube_per_m': tube.specific_illuminated_area_per_m,
        'a_light_ratio': area_ratio,
        #: The point of the pathway: these two are the same number.
        'kwh_per_kg_any_geometry': rp.specific_electricity_kwh_per_kg(
            params)['total_kwh_per_kg'],
        'net_co2_kg_per_kg_any_geometry': baseline['net_co2_kg_per_kg'],
        #: What it DOES buy, under electric light.
        'volume_per_kg_per_day_ratio': 1.0 / area_ratio,
    }

    return Pathway(
        name='geometry / higher a_light',
        hypotheses=(
            "Under ELECTRIC light the photons are bought by the joule, so the "
            "energy per kg is fixed by the photon yield and the luminaire, "
            "not by the vessel.",
            "A higher a_light therefore buys volume, footprint, water and "
            "capital per kg -- real engineering gains -- and buys nothing at "
            "all on the carbon balance.",
            "Under SUNLIGHT the opposite holds: the photons are free and "
            "a_light sets the rate, so geometry becomes the decisive "
            "variable. That is pathway 2's problem, not this one's.",
            "The Arthrospira ceilings are quoted as geometry, never as "
            "Chlorella rates: 1.5232 g/L/day for the 90 mm tube remains an "
            "advisory for the wrong organism.",
        ),
        metrics=metrics,
        flips_sign=False,
        validated_by=(
            "Nothing needs measuring to settle this one: it follows from the "
            "definition of the specific electricity. What WOULD need measuring "
            "is the claim geometry makes under sunlight -- see pathway 2."),
        notes=(
            "Reported because the intuition that a thinner reactor is a "
            "greener reactor is strong and, under electric light, simply "
            "wrong. The 7.8x in a_light moves the energy per kg by exactly "
            "zero."),
    )


# ──────────────────────────────────────────────
# Pathway 4 — the grid
# ──────────────────────────────────────────────

def pathway_grid_choice(params=None) -> Pathway:
    """Plug it in somewhere cleaner. Nothing in the table is clean enough."""
    break_even = rp.break_even_grid_intensity(params)
    rows = {}
    for name, intensity in rp.GRID_SCENARIOS.items():
        balance = rp.carbon_balance(intensity, params)
        rows[name] = {
            'gco2e_per_kwh': intensity,
            'net_co2_kg_per_kg': balance['net_co2_kg_per_kg'],
            'is_net_sink': balance['is_net_sink'],
        }
    pv = rp.carbon_balance(rp.PV_LIFECYCLE_GCO2E_PER_KWH, params)
    rows['PV_IPCC_AR5_LIFECYCLE'] = {
        'gco2e_per_kwh': rp.PV_LIFECYCLE_GCO2E_PER_KWH,
        'net_co2_kg_per_kg': pv['net_co2_kg_per_kg'],
        'is_net_sink': pv['is_net_sink'],
    }

    metrics = {
        'break_even_gco2e_per_kwh': break_even,
        'rows': rows,
        'any_row_below_break_even': any(
            row['gco2e_per_kwh'] < break_even for row in rows.values()),
        #: Counter-intuitive and worth stating: dedicated PV is WORSE than the
        #: French grid, because France runs mostly on nuclear and hydro.
        'pv_is_worse_than_french_grid': (
            rp.PV_LIFECYCLE_GCO2E_PER_KWH
            > rp.GRID_SCENARIOS['FR_RTE_2025_PRODUCTION']),
        #: Deliberately absent. See the hypotheses.
        'nuclear_only_gco2e_per_kwh': UNQUANTIFIED(
            'neither this repository nor symbioticfactory holds a life-cycle '
            'intensity for nuclear generation; the only IPCC AR5 Annex III '
            'figure either of them carries is the 41 gCO2e/kWh median for '
            'utility-scale PV'),
    }

    return Pathway(
        name='grid choice',
        hypotheses=(
            "The reactor is unchanged; only the electricity supply moves.",
            "Break-even is a property of the reactor, not of the grid: "
            f"{break_even:.1f} gCO2e/kWh at these parameters, and it moves "
            "only if the reactor does.",
            "Dedicated utility PV is not a way out. At 41 gCO2e/kWh "
            "life-cycle it is WORSE than the French grid at 19.6, because "
            "France runs mostly on nuclear and hydro. Building a solar farm "
            "for this reactor makes its carbon balance worse, not better.",
            "A nuclear-only supply is the obvious remaining candidate and is "
            "NOT evaluated here, because neither repository holds a figure "
            "for it and inventing one would be the exact failure this work "
            "exists to avoid.",
        ),
        metrics=metrics,
        flips_sign=False,
        validated_by=(
            "A life-cycle carbon intensity, with its publication and year, "
            "for whatever supply is actually proposed -- on the same "
            "accounting basis as the 19.6 and 29.0 already in the table, so "
            "that the comparison means something."),
        notes=(
            "This pathway fails as stated, and its failure is the useful "
            "part: it localises the problem in the reactor. Improving the "
            "grid cannot fix a reactor whose break-even is below every grid; "
            "improving the reactor can."),
    )


# ──────────────────────────────────────────────
# Pathway 5 — substitution
# ──────────────────────────────────────────────

def net_co2_with_displacement(grid_gco2e_per_kwh: float,
                              displacement_kg_co2e_per_kg: float,
                              params=None) -> float:
    """Net CO2 per kg once the biomass displaces something, kg/kg.

        net = fixed - emitted + displaced

    `displacement_kg_co2e_per_kg` has NO DEFAULT and must be passed. A
    displacement factor for protein meal, fertiliser or fuel is a published
    figure that neither repository holds, so there is no value this module
    could supply that would not be an invention. Passing 0.0 is allowed and
    means "nothing is displaced"; it has to be written down.
    """
    if displacement_kg_co2e_per_kg < 0.0:
        raise ValueError(
            "a displacement factor is emissions AVOIDED per kg of biomass and "
            f"cannot be negative, got {displacement_kg_co2e_per_kg}")
    return (rp.net_co2_per_kg_biomass(grid_gco2e_per_kwh, params)
            + displacement_kg_co2e_per_kg)


def required_displacement_to_flip(grid_gco2e_per_kwh: float,
                                  params=None) -> float:
    """Displacement factor that would make the reactor break even, kg/kg.

    Zero where it is already a sink. This is the pathway's whole output: it
    converts an unsourced claim into a measurable target.
    """
    net = rp.net_co2_per_kg_biomass(grid_gco2e_per_kwh, params)
    return max(0.0, -net)


def pathway_substitution(params=None) -> Pathway:
    """The biomass replaces something. Mechanism built, number withheld."""
    required = {}
    for name, intensity in rp.GRID_SCENARIOS.items():
        required[name] = {
            'gco2e_per_kwh': intensity,
            'required_displacement_kg_co2e_per_kg':
                required_displacement_to_flip(intensity, params),
        }
    required['PV_IPCC_AR5_LIFECYCLE'] = {
        'gco2e_per_kwh': rp.PV_LIFECYCLE_GCO2E_PER_KWH,
        'required_displacement_kg_co2e_per_kg':
            required_displacement_to_flip(
                rp.PV_LIFECYCLE_GCO2E_PER_KWH, params),
    }

    metrics = {
        'required': required,
        'displacement_factor_used': UNQUANTIFIED(
            'no displacement factor is supplied: it is a required input with '
            'no default, so the model cannot silently credit one'),
    }

    return Pathway(
        name='substitution / avoided emissions',
        hypotheses=(
            "The biomass replaces an incumbent product -- protein meal, "
            "fertiliser, a fuel -- whose own production emitted something.",
            "Those avoided emissions are a legitimate credit ONLY if the "
            "displacement is real: the incumbent must actually not be "
            "produced, not merely be produced for someone else.",
            "The displacement factor is a published figure that NEITHER "
            "repository holds. It is therefore a required input with no "
            "default. The model cannot credit it by accident.",
            "What is reported instead is the value it would have to take. "
            "That turns the claim into a target a measurement can refute.",
        ),
        metrics=metrics,
        flips_sign=UNQUANTIFIED(
            'the mechanism exists and the required magnitude is computed, but '
            'no displacement factor is supplied, so the sign is not decided '
            'here'),
        validated_by=(
            "A life-cycle displacement factor, in kg CO2e avoided per kg of "
            "dry biomass, for the specific product this biomass replaces and "
            "the specific market it replaces it in -- with the study it comes "
            "from. A factor quoted without a market is not a measurement."),
        notes=(
            "This is the lever most easily fabricated, which is why the "
            "number is withheld and the requirement published instead. On the "
            "French production grid the bar is low in absolute terms; on the "
            "EU average it is not."),
    )


# ──────────────────────────────────────────────
# Pathway 6 — biochar permanence
# ──────────────────────────────────────────────

def pathway_biochar_permanence() -> Pathway:
    """Cannot be quantified here, and the reason is upstream and specific."""
    return Pathway(
        name='biochar permanence share',
        hypotheses=(
            "Part of the biomass becomes char, and part of that char's carbon "
            "stays out of the atmosphere for long enough to count.",
            "How much is governed by a permanence fraction keyed on the "
            "char's molar H:C_org ratio -- and WHICH framework's bands apply "
            "is exactly what is unsettled.",
            "The Symbiotic Factory twin deliberately REFUSES to return a "
            "permanence fraction (its PR 11): the 0.4 and 0.7 H:C thresholds "
            "were attributed to the IPCC 2019 Refinement, that attribution "
            "appears wrong -- the IPCC keys its own defaults on pyrolysis "
            "temperature and the thresholds look to be the European Biochar "
            "Certificate's -- and it could not be confirmed against the "
            "primary source, which returns HTTP 403 to automated fetches.",
            "The measured H:C of 1.012 puts this char ABOVE both candidate "
            "bands, so even the framework question resolved would not "
            "obviously qualify it.",
        ),
        metrics={
            'permanence_fraction': UNQUANTIFIED(
                'the governing framework is unsettled upstream and the '
                'measured H:C of 1.012 sits above both candidate bands'),
        },
        flips_sign=UNQUANTIFIED(
            'no permanence fraction can be stated without choosing between '
            'two frameworks on an attribution that was already found wrong '
            'once'),
        validated_by=(
            "The primary source itself: which framework's H:C_org bands apply "
            "to this char, read from the IPCC 2019 Refinement Appendix 4 or "
            "the European Biochar Certificate directly, plus a measured "
            "H:C_org for char from THIS pyrolyser. Until then any number here "
            "would be the same error PR 11 withdrew, restated."),
        notes=(
            "PR #19 keeps biochar on gross biomass on purpose. That is a "
            "mass-balance choice and it is not affected by this: the "
            "permanence question is about how much of the char's carbon "
            "counts, not about how much char there is."),
    )


# ──────────────────────────────────────────────
# The set
# ──────────────────────────────────────────────

def all_pathways(grid_gco2e_per_kwh: float = None, params=None) -> list:
    """Every lever, surviving or not. Failures are kept, not dropped."""
    return [
        pathway_lighting_efficiency(grid_gco2e_per_kwh, params),
        pathway_sunlight(grid_gco2e_per_kwh, params),
        pathway_geometry(grid_gco2e_per_kwh, params),
        pathway_grid_choice(params),
        pathway_substitution(params),
        pathway_biochar_permanence(),
    ]


def surviving_pathways(grid_gco2e_per_kwh: float = None, params=None) -> list:
    """Those that are quantified AND flip the sign.

    Note what this excludes: sunlight, whose energy balance flips but whose
    output per module is unquantified, and substitution, whose mechanism is
    built but whose factor is not supplied. Neither is a failure; both are
    waiting on a datum.
    """
    return [p for p in all_pathways(grid_gco2e_per_kwh, params)
            if p.is_quantified and p.flips_sign]


def format_report(grid_gco2e_per_kwh: float = None, params=None) -> str:
    """The pathway table, for the simulator's banner."""
    grid = (rp.DEFAULT_GRID_GCO2E_PER_KWH if grid_gco2e_per_kwh is None
            else grid_gco2e_per_kwh)
    lines = [
        f"  WHAT WOULD HAVE TO BE TRUE, at {grid:.1f} gCO2e/kWh",
        f"  {'-' * 70}",
    ]
    for pathway in all_pathways(grid, params):
        if isinstance(pathway.flips_sign, _Unquantified):
            verdict = 'UNQUANTIFIED'
        else:
            verdict = 'FLIPS THE SIGN' if pathway.flips_sign else 'does not flip'
        lines.append(f"  {pathway.name:<34} {verdict}")
    lines.append("")

    lighting = pathway_lighting_efficiency(grid, params)
    metrics = lighting.metrics
    lines.append(
        f"  To break even the reactor must draw "
        f"{metrics['allowed_kwh_per_kg']:.1f} kWh/kg against "
        f"{metrics['drawn_kwh_per_kg']:.1f} drawn: a "
        f"{metrics['required_cut_fraction'] * 100:.0f}% cut.")
    lines.append("  Each parameter ALONE would have to reach:")
    for parameter in ('photon_efficacy_umol_per_J',
                      'yield_on_light_g_per_mol',
                      'auxiliary_load_factor'):
        requirement = metrics[parameter]
        reach = 'within' if requirement['achievable_within_ceiling'] else 'BEYOND'
        # For the auxiliary factor the bound is a FLOOR, not a ceiling: it is
        # a multiple of the lighting load, so 1.0 is lighting with no
        # auxiliaries at all.
        bound = ('floor' if parameter == 'auxiliary_load_factor'
                 else 'ceiling')
        lines.append(
            f"    {parameter:<30} {requirement['current']:>6.2f} -> "
            f"{requirement['required']:>6.2f}   ({reach} the {bound} of "
            f"{requirement['ceiling']:.2f})")
    balance = metrics['with_4_umol_per_J']
    lines.append(
        f"  A 4.0 umol/J fixture alone: {balance['total_kwh_per_kg']:.1f} "
        f"kWh/kg, net {balance['net_co2_kg_per_kg']:+.3f} kg/kg -- "
        f"{'a net SINK' if balance['is_net_sink'] else 'still a net SOURCE'}.")

    sun = pathway_sunlight(grid, params)
    lines.append(
        f"  Sunlight, auxiliaries only: {sun.metrics['kwh_per_kg']:.1f} "
        f"kWh/kg, net {sun.metrics['net_co2_kg_per_kg']:+.3f} kg/kg "
        f"(break-even {sun.metrics['break_even_gco2e_per_kwh']:.0f} "
        f"gCO2e/kWh) -- but the productivity is UNQUANTIFIED.")

    substitution = pathway_substitution(params)
    lines.append("  Displacement that would be needed, kg CO2e avoided per kg:")
    for name, row in substitution.metrics['required'].items():
        lines.append(
            f"    {name:<30} {row['gco2e_per_kwh']:>6.1f} gCO2e/kWh -> "
            f"{row['required_displacement_kg_co2e_per_kg']:>6.3f}")
    return "\n".join(lines)


if __name__ == '__main__':
    print(format_report())
