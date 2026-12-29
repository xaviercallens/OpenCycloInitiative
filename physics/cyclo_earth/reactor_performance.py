"""
Cyclo-Earth — What one cycloreactor module actually does
========================================================

The planetary simulator used to describe a module with a single number: a
volumetric productivity, multiplied by a volume, a stoichiometric ratio and an
uptime. Everything else about the reactor -- above all the electricity it
burns to light the culture -- was absent, which is the same as asserting that
the electricity is free and carbon-free.

This module holds the reactor-side figures the climate model needs, each with
the measurement or publication it comes from, and computes the one quantity
the simulator was missing: the NET CO2 a kilogram of dry biomass represents
once the emissions of the electricity that grew it are charged against the
carbon it fixed.

It answers three questions and refuses a fourth:

  1. How fast does the culture actually grow?       -> PRODUCTIVITY_*
  2. What electricity does a kg of dry biomass cost? -> specific_electricity_kwh_per_kg
  3. What is that worth in CO2, on which grid?       -> net_co2_per_kg_biomass
  4. What does THIS vessel's geometry allow?         -> see the advisory below,
     which deliberately does not return a number the caller can use as a rate.

Nothing here is hard-coded downstream of its inputs: the specific electricity
is computed from the three lighting parameters, and the tests pin the result
rather than the module asserting it.


PRODUCTIVITY
------------
0.70 g/L/day, for *Chlorella vulgaris*.

This is the figure the Symbiotic Factory twin produces for the same organism
OpenCyclo cultures (*C. vulgaris* UTEX 2714), from a maximum specific growth
rate of 0.4 /day bounded inside the measured batch band of 0.344-0.84 /day.
It sits inside that twin's own measured volumetric band of 0.5-2.0 g/L/day for
Chlorella in a photobioreactor, which is carried across here as the declared
uncertainty.

Two numbers it replaces, and why neither survives:

  * 1.5 g/L/day was the optimistic end of a literature range, with nothing
    measured behind it and no organism attached.
  * 6.0 g/L/day, still in the browser model before this change, was labelled
    "AI-optimized" and is four times that optimistic end. Capture scales
    linearly with this number.


LIGHTING AND ELECTRICITY
------------------------
Three separate parameters, never one lumped "efficiency", because a lumped
figure hides which of them you would have to improve:

  * 3.2 umol/J luminaire photon efficacy. Top-tier DLC-listed broad-spectrum
    horticultural fixtures (Gavita Pro RS 2400e, DesignLights Consortium QPL,
    2026).
  * 1.0 g dry biomass per mol PAR photons. The theoretical maximum for red
    light is 1.5-1.8 g/mol; ~1.3 g/mol is the best reached in a well-mixed
    simulated PBR; 1.0 is what a real reactor with light gradients,
    respiration and dark zones delivers.
  * x1.3 auxiliary load factor: pumping, thermal regulation, control,
    harvesting and dewatering, as a multiple of the lighting load.

Together these give ~113 kWh per kg of dry biomass -- computed below, not
asserted -- against a published anchor of 102.71 kWh/kg for a 1 m3
renewable-energy-driven light-guiding cultivation system, and a literature
spread of ~11-267 kWh/kg across pilot and industrial configurations.

A figure of 569 kWh/kg circulated in this project's notes, implying a net of
+9.32 kg CO2 per kg of biomass. It is NOT used here. It corresponds to a yield
on light of ~0.20 g/mol -- a fifth of the value above -- and that parameter
appears on no branch of either repository, while a test in the Symbiotic
Factory twin pins the default at 1.0 g/mol. Adopting 569 would mean inventing
a parameter, so this module uses the figure the code actually supports and
says what the other one would have required.


GRID CARBON INTENSITY
---------------------
An INPUT, never a constant: the same reactor is a carbon sink or a carbon
source depending only on where it is plugged in. Citations stay attached to
their numbers:

  * 19.6 gCO2e/kWh  French GENERATION average, 2025 (RTE, Bilan electrique
    2025, published April 2026; consumption-side, with trade, 20.0).
  * 29.0 gCO2e/kWh  French LIFE-CYCLE intensity, 2025 (same RTE review).
    Other consumption-side life-cycle estimates for France 2025 run higher,
    ~41 gCO2e/kWh on Ember/Our World in Data bases; this table keeps RTE's own
    figure because it is the one RTE publishes alongside 19.6, so the two are
    on the same accounting basis.
  * 210 gCO2e/kWh  EU-27 generation average, 2025 (Ember, Global Electricity
    Review 2026; 211 in 2024). Eurelectric's Power Barometer 2026 reports
    182 gCO2/kWh for the same year on an Elda basis -- the European number is
    methodology-dependent to +/-15%.
  * 41 gCO2e/kWh    utility-scale PV, life-cycle median (IPCC AR5 Annex III).

These are transcribed from the Symbiotic Factory twin's energy_carbon module,
which is where they were sourced.


STOICHIOMETRY
-------------
1.83 kg CO2 per kg of dry biomass, from a carbon content of 50.5%
(0.505 x 44.01/12.011). Three values for this one quantity exist across the
two repositories -- 1.83, 1.8504 (the unrounded form of the same formula, used
implicitly by the Symbiotic Factory MDO) and 1.7631 (from an elemental formula
for *Arthrospira platensis*). This module does not pick between them and does
not add a fourth; it uses the 1.83 already in cyclo_earth.py so that nothing
downstream moves for a reason unrelated to the reactor.


WHAT THIS MODULE IS NOT
-----------------------
It is not a photobioreactor model. The productivity above is a correlation
fitted to measurements, not a radiative transfer calculation, and this module
makes no claim about what any particular vessel geometry can deliver -- see
`arthrospira_geometric_ceiling` for the one thing that can be said about the
geometry, and for why it cannot be used as a Chlorella growth rate.

Spec reference: Cyclo-Earth Specification §2
"""

from dataclasses import dataclass


# ──────────────────────────────────────────────
# Productivity
# ──────────────────────────────────────────────

#: Volumetric productivity of *Chlorella vulgaris*, g dry biomass per litre
#: per day. See the module docstring for its provenance.
PRODUCTIVITY_G_PER_L_PER_DAY = 0.70

#: The measured band this figure sits inside, g/L/day. Carried across from the
#: Symbiotic Factory twin as the declared uncertainty on the figure above.
PRODUCTIVITY_BAND_MIN_G_PER_L_PER_DAY = 0.5
PRODUCTIVITY_BAND_MAX_G_PER_L_PER_DAY = 2.0

#: The organism every productivity figure in this module refers to.
ORGANISM = 'Chlorella vulgaris'


# ──────────────────────────────────────────────
# Stoichiometry
# ──────────────────────────────────────────────

#: kg CO2 whose carbon ends up in 1 kg of dry biomass (50.5% C,
#: M_CO2/M_C = 3.664). The same figure cyclo_earth.py uses.
CO2_FIXED_PER_KG_DRY_BIOMASS = 1.83


# ──────────────────────────────────────────────
# Grid carbon intensity
# ──────────────────────────────────────────────

#: Named grid scenarios, gCO2e/kWh. Citations in the module docstring; each
#: number keeps the source it came from.
GRID_SCENARIOS = {
    'FR_RTE_2025_PRODUCTION': 19.6,
    'FR_RTE_2025_LIFECYCLE': 29.0,
    'EU_EMBER_2025': 210.0,
}

#: Where each scenario comes from. Kept beside the numbers so that a figure
#: cannot be quoted without its basis.
GRID_SCENARIO_SOURCES = {
    'FR_RTE_2025_PRODUCTION': (
        'French generation average, 2025. RTE, Bilan electrique 2025, '
        'published April 2026; consumption-side, with trade, 20.0.'),
    'FR_RTE_2025_LIFECYCLE': (
        'French life-cycle intensity, 2025. Same RTE review. Ember and Our '
        'World in Data bases put France 2025 nearer 41 gCO2e/kWh on a '
        'consumption-side life-cycle basis; RTE\'s own figure is kept so that '
        'it shares an accounting basis with the 19.6 above.'),
    'EU_EMBER_2025': (
        'EU-27 generation average, 2025. Ember, Global Electricity Review '
        '2026; 211 in 2024. Eurelectric Power Barometer 2026 reports 182 '
        'gCO2/kWh for the same year on an Elda basis.'),
}

#: Default grid for the simulator: the cleanest real national grid in Europe
#: bar Norway, which is the most favourable honest choice.
DEFAULT_GRID_GCO2E_PER_KWH = GRID_SCENARIOS['FR_RTE_2025_PRODUCTION']

#: Life-cycle intensity of utility-scale PV, gCO2e/kWh (IPCC AR5 Annex III
#: median). Dedicating a solar farm to the reactor does not make its
#: electricity free of carbon, and this is the figure that says by how much.
PV_LIFECYCLE_GCO2E_PER_KWH = 41.0


# ──────────────────────────────────────────────
# Lighting chain
# ──────────────────────────────────────────────

#: Buildable ceiling on luminaire photon efficacy, umol/J. Package-level
#: claims above this are for monochromatic deep-red die, not fixtures.
PHOTON_EFFICACY_CEILING_UMOL_PER_J = 4.5

#: Theoretical maximum biomass yield on red light, g dry biomass per mol PAR
#: photons. Above this you are claiming fewer than 8 photons per fixed CO2.
YIELD_ON_LIGHT_CEILING_G_PER_MOL = 1.8

_G_PER_KG = 1000.0
_UMOL_PER_MOL = 1e6
_J_PER_KWH = 3.6e6


@dataclass
class LightingParameters:
    """The three parameters that set a module's electricity draw.

    Args:
        photon_efficacy_umol_per_J: PAR photons delivered per joule drawn at
            the wall, at the fixture.
        yield_on_light_g_per_mol: g of dry biomass per mol of PAR photons
            incident on the culture.
        auxiliary_load_factor: total electrical load as a multiple of the
            lighting load. 1.0 means lighting only.
    """

    photon_efficacy_umol_per_J: float = 3.2
    yield_on_light_g_per_mol: float = 1.0
    auxiliary_load_factor: float = 1.3

    def __post_init__(self):
        if self.photon_efficacy_umol_per_J <= 0.0:
            raise ValueError(
                "photon_efficacy_umol_per_J must be positive, got "
                f"{self.photon_efficacy_umol_per_J}")
        if self.photon_efficacy_umol_per_J > PHOTON_EFFICACY_CEILING_UMOL_PER_J:
            raise ValueError(
                f"photon efficacy {self.photon_efficacy_umol_per_J} umol/J "
                f"exceeds the buildable ceiling of "
                f"{PHOTON_EFFICACY_CEILING_UMOL_PER_J} umol/J")
        if self.yield_on_light_g_per_mol <= 0.0:
            raise ValueError(
                "yield_on_light_g_per_mol must be positive, got "
                f"{self.yield_on_light_g_per_mol}")
        if self.yield_on_light_g_per_mol > YIELD_ON_LIGHT_CEILING_G_PER_MOL:
            raise ValueError(
                f"yield on light {self.yield_on_light_g_per_mol} g/mol "
                f"exceeds the theoretical maximum of "
                f"{YIELD_ON_LIGHT_CEILING_G_PER_MOL} g/mol for red light")
        if self.auxiliary_load_factor < 1.0:
            raise ValueError(
                "auxiliary_load_factor is a MULTIPLE of the lighting load and "
                f"cannot be below 1.0, got {self.auxiliary_load_factor}")


def specific_electricity_kwh_per_kg(params=None) -> dict:
    """Electricity drawn per kg of dry biomass, in kWh/kg.

    Computed from the three lighting parameters. No figure here is written
    down: change a parameter and every number below moves with it.

    Returns:
        dict with photons_mol_per_kg, light_kwh_per_kg,
        auxiliary_kwh_per_kg and total_kwh_per_kg.
    """
    params = params or LightingParameters()
    photons_mol_per_kg = _G_PER_KG / params.yield_on_light_g_per_mol
    light_J_per_kg = (photons_mol_per_kg * _UMOL_PER_MOL
                      / params.photon_efficacy_umol_per_J)
    light_kwh = light_J_per_kg / _J_PER_KWH
    total_kwh = light_kwh * params.auxiliary_load_factor
    return {
        'photons_mol_per_kg': photons_mol_per_kg,
        'light_kwh_per_kg': light_kwh,
        'auxiliary_kwh_per_kg': total_kwh - light_kwh,
        'total_kwh_per_kg': total_kwh,
    }


def co2_emitted_per_kg_biomass(grid_gco2e_per_kwh: float, params=None) -> float:
    """CO2 emitted by the electricity that grew 1 kg of dry biomass, kg/kg."""
    if grid_gco2e_per_kwh < 0.0:
        raise ValueError(
            "grid carbon intensity cannot be negative, got "
            f"{grid_gco2e_per_kwh}")
    total_kwh = specific_electricity_kwh_per_kg(params)['total_kwh_per_kg']
    return total_kwh * grid_gco2e_per_kwh / _G_PER_KG


def net_co2_per_kg_biomass(grid_gco2e_per_kwh: float, params=None) -> float:
    """NET CO2 per kg of dry biomass, kg/kg, SIGN KEPT.

    Positive is carbon FIXED (the reactor is a sink); negative is carbon
    EMITTED (the reactor is a source). The sign is the whole point of the
    function, so nothing here clamps it.

        net = CO2 fixed - CO2 emitted by the electricity

    Args:
        grid_gco2e_per_kwh: carbon intensity of the electricity, gCO2e/kWh.
        params: lighting parameters; defaults to the published chain.

    Returns:
        float, kg CO2 per kg of dry biomass. Positive = sink.
    """
    return (CO2_FIXED_PER_KG_DRY_BIOMASS
            - co2_emitted_per_kg_biomass(grid_gco2e_per_kwh, params))


def break_even_grid_intensity(params=None) -> float:
    """Grid intensity at which the reactor breaks even, gCO2e/kWh.

    Below this figure the reactor is a net carbon sink; above it, a net
    source. It depends only on the specific electricity and on how much CO2 a
    kg of biomass holds -- not on which grid you are on.
    """
    total_kwh = specific_electricity_kwh_per_kg(params)['total_kwh_per_kg']
    return CO2_FIXED_PER_KG_DRY_BIOMASS * _G_PER_KG / total_kwh


def carbon_balance(grid_gco2e_per_kwh: float, params=None) -> dict:
    """The whole per-kg balance on one grid, for reporting."""
    electricity = specific_electricity_kwh_per_kg(params)
    emitted = co2_emitted_per_kg_biomass(grid_gco2e_per_kwh, params)
    net = CO2_FIXED_PER_KG_DRY_BIOMASS - emitted
    return {
        'grid_gco2e_per_kwh': grid_gco2e_per_kwh,
        'total_kwh_per_kg': electricity['total_kwh_per_kg'],
        'co2_fixed_kg_per_kg': CO2_FIXED_PER_KG_DRY_BIOMASS,
        'co2_emitted_kg_per_kg': emitted,
        'net_co2_kg_per_kg': net,
        'is_net_sink': net > 0.0,
        'break_even_gco2e_per_kwh': break_even_grid_intensity(params),
    }


# ──────────────────────────────────────────────
# Per-module annual figures, for the fleet
# ──────────────────────────────────────────────

def annual_biomass_per_module_kg(volume_l: float,
                                 uptime_fraction: float,
                                 productivity_g_per_l_per_day: float = None
                                 ) -> float:
    """Dry biomass one module produces in a year, kg."""
    productivity = (PRODUCTIVITY_G_PER_L_PER_DAY
                    if productivity_g_per_l_per_day is None
                    else productivity_g_per_l_per_day)
    daily_g = productivity * volume_l
    return daily_g * uptime_fraction * 365.25 / _G_PER_KG


def annual_net_co2_per_module_kg(volume_l: float,
                                 uptime_fraction: float,
                                 grid_gco2e_per_kwh: float = None,
                                 productivity_g_per_l_per_day: float = None,
                                 params=None) -> float:
    """NET CO2 one module removes in a year, kg, SIGN KEPT.

    Negative means the module emits more than it fixes.
    """
    grid = (DEFAULT_GRID_GCO2E_PER_KWH if grid_gco2e_per_kwh is None
            else grid_gco2e_per_kwh)
    biomass_kg = annual_biomass_per_module_kg(
        volume_l, uptime_fraction, productivity_g_per_l_per_day)
    return biomass_kg * net_co2_per_kg_biomass(grid, params)


# ──────────────────────────────────────────────
# Geometric light limitation — an ADVISORY, not a rate
# ──────────────────────────────────────────────

#: Incident photon flux density the ceilings below were computed at,
#: umol.m-2.s-1. Full midday sun on a horizontal surface is ~2000.
GEOMETRIC_CEILING_PFD_UMOL_PER_M2_PER_S = 2000.0


@dataclass(frozen=True)
class ArthrospiraCeiling:
    """A light-limited productivity ceiling for the WRONG ORGANISM.

    Cornet and Dussap's formula (Biotechnol. Prog. 2009, 25, 424-435, eq. 22)
    is calibrated on *Arthrospira platensis*, a cyanobacterium, and validated
    against 31 published points for that organism. OpenCyclo cultures
    *Chlorella vulgaris*, a eukaryote. The difference is not a matter of
    degree: a cyanobacterium does not respire in the dark, so unlit volume
    merely idles, whereas a eukaryote's mitochondria keep respiring and every
    cubic metre below the compensation point becomes a NET CONSUMER of
    biomass. The productivity integral acquires a second, negative term that
    this figure does not contain.

    So the number carried here is an upper bound for a different organism,
    and it is held in this wrapper rather than returned as a float precisely
    so that it cannot be dropped into a growth-rate calculation by accident.
    Converting it to a number raises.

    Read it as: this geometry is light-limited by roughly this much. Do not
    read it as: this is what the culture will do.
    """

    organism: str
    geometry: str
    specific_illuminated_area_per_m: float
    incident_pfd_umol_per_m2_per_s: float
    ceiling_g_per_l_per_day: float
    source: str

    def __float__(self):
        raise TypeError(
            f"{self.ceiling_g_per_l_per_day} g/L/day is an {self.organism} "
            "ceiling, not a Chlorella growth rate. Read "
            "`ceiling_g_per_l_per_day` explicitly if you mean to compare "
            "against it, and say which organism you are quoting.")

    def ratio_to(self, chlorella_productivity_g_per_l_per_day: float) -> float:
        """How far the assumed Chlorella rate sits above this ceiling."""
        if self.ceiling_g_per_l_per_day <= 0.0:
            raise ValueError("the ceiling must be positive to divide by it")
        return (chlorella_productivity_g_per_l_per_day
                / self.ceiling_g_per_l_per_day)


_CORNET_SOURCE = (
    'Cornet & Dussap eq. (22) as implemented in the Symbiotic Factory twin '
    '(software_and_ai/digital_twin/twin/kinetics.py), run at '
    '2000 umol.m-2.s-1 with that package\'s Arthrospira platensis parameters '
    'from Cornet & Dussap 2009 Table 1.'
)

#: The vessel this project actually builds: a 1000 L cylinder lit through its
#: wall, 702.8 mm internal diameter at H/D = 1. a_light = 4/D.
WALL_LIT_VESSEL_CEILING = ArthrospiraCeiling(
    organism='Arthrospira platensis',
    geometry='cylinder lit radially through the wall, D = 702.8 mm',
    specific_illuminated_area_per_m=4.0 / 0.7028,
    incident_pfd_umol_per_m2_per_s=GEOMETRIC_CEILING_PFD_UMOL_PER_M2_PER_S,
    ceiling_g_per_l_per_day=0.1951,
    source=_CORNET_SOURCE,
)

#: A 90 mm tube, for contrast: the same formula, the same organism, the same
#: light, and 7.8x the productivity, purely because a_light = 4/D is 7.8x
#: larger. Volumetric productivity is a geometry property before it is a
#: biology one.
TUBE_90MM_CEILING = ArthrospiraCeiling(
    organism='Arthrospira platensis',
    geometry='tube lit radially, D = 90 mm',
    specific_illuminated_area_per_m=4.0 / 0.090,
    incident_pfd_umol_per_m2_per_s=GEOMETRIC_CEILING_PFD_UMOL_PER_M2_PER_S,
    ceiling_g_per_l_per_day=1.5232,
    source=_CORNET_SOURCE,
)


def geometric_light_limitation_advisory(
        productivity_g_per_l_per_day: float = None) -> str:
    """What the vessel's geometry says about the assumed productivity.

    Returns prose, not a number, because the comparison crosses an organism
    boundary and any number it produced would invite being used as a rate.
    """
    productivity = (PRODUCTIVITY_G_PER_L_PER_DAY
                    if productivity_g_per_l_per_day is None
                    else productivity_g_per_l_per_day)
    ratio = WALL_LIT_VESSEL_CEILING.ratio_to(productivity)
    return (
        f"The fleet assumes {productivity:.2f} g/L/day for {ORGANISM}. "
        f"The {WALL_LIT_VESSEL_CEILING.geometry} is light-limited to "
        f"{WALL_LIT_VESSEL_CEILING.ceiling_g_per_l_per_day:.4f} g/L/day for "
        f"{WALL_LIT_VESSEL_CEILING.organism} at "
        f"{WALL_LIT_VESSEL_CEILING.incident_pfd_umol_per_m2_per_s:.0f} "
        f"umol.m-2.s-1 -- about {ratio:.1f}x below the assumed rate. That "
        f"ceiling is for a cyanobacterium and is NOT a {ORGANISM} rate: a "
        f"eukaryote respires in the dark, so its own ceiling carries a "
        f"negative term this one does not, and would be lower still. What "
        f"the comparison does establish is geometric: wall illumination of a "
        f"{WALL_LIT_VESSEL_CEILING.specific_illuminated_area_per_m:.1f} 1/m "
        f"vessel cannot deliver the assumed rate, so "
        f"{productivity:.2f} g/L/day presumes internal or external "
        f"illumination this vessel does not have. The same formula gives "
        f"{TUBE_90MM_CEILING.ceiling_g_per_l_per_day:.4f} g/L/day for a "
        f"{TUBE_90MM_CEILING.geometry} -- "
        f"{TUBE_90MM_CEILING.ceiling_g_per_l_per_day / WALL_LIT_VESSEL_CEILING.ceiling_g_per_l_per_day:.1f}x "
        f"more from geometry alone."
    )


def format_report(grid_gco2e_per_kwh: float = None, params=None) -> str:
    """The reactor's own numbers, for the simulator's banner."""
    grid = (DEFAULT_GRID_GCO2E_PER_KWH if grid_gco2e_per_kwh is None
            else grid_gco2e_per_kwh)
    electricity = specific_electricity_kwh_per_kg(params)
    lines = [
        f"  Organism:                     {ORGANISM}",
        f"  Productivity:                 "
        f"{PRODUCTIVITY_G_PER_L_PER_DAY:.2f} g/L/day "
        f"(measured band {PRODUCTIVITY_BAND_MIN_G_PER_L_PER_DAY}-"
        f"{PRODUCTIVITY_BAND_MAX_G_PER_L_PER_DAY})",
        f"  Electricity, light only:      "
        f"{electricity['light_kwh_per_kg']:.1f} kWh/kg dry",
        f"  Electricity, total:           "
        f"{electricity['total_kwh_per_kg']:.1f} kWh/kg dry",
        f"  CO2 fixed:                    "
        f"{CO2_FIXED_PER_KG_DRY_BIOMASS:.2f} kg/kg dry",
        f"  Break-even grid intensity:    "
        f"{break_even_grid_intensity(params):.1f} gCO2e/kWh",
        "",
        f"  {'grid':<26}{'gCO2e/kWh':>10}{'emitted':>10}{'net':>10}  verdict",
    ]
    for name, intensity in GRID_SCENARIOS.items():
        balance = carbon_balance(intensity, params)
        verdict = 'net SINK' if balance['is_net_sink'] else 'net SOURCE'
        lines.append(
            f"  {name:<26}{intensity:>10.1f}"
            f"{balance['co2_emitted_kg_per_kg']:>10.2f}"
            f"{balance['net_co2_kg_per_kg']:>+10.2f}  {verdict}")
    pv = carbon_balance(PV_LIFECYCLE_GCO2E_PER_KWH, params)
    lines.append(
        f"  {'PV_IPCC_AR5_LIFECYCLE':<26}{PV_LIFECYCLE_GCO2E_PER_KWH:>10.1f}"
        f"{pv['co2_emitted_kg_per_kg']:>10.2f}"
        f"{pv['net_co2_kg_per_kg']:>+10.2f}  "
        f"{'net SINK' if pv['is_net_sink'] else 'net SOURCE'}")
    lines.append("")
    lines.append("  " + geometric_light_limitation_advisory())
    return "\n".join(lines)


if __name__ == '__main__':
    print(format_report())
