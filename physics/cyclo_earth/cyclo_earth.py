"""
Cyclo-Earth — Planetary Symbiosis Simulator Core
==================================================

Implements the PSC (Planetary Symbiotic Cycle) mathematical extensions
on top of the Joos et al. (2013) PD100 impulse response and the AR6 TCRE
(`carbon_cycle.py`):

  1. F_cyclo  — Cycloreactor Array CO₂ Capture Flux
  2. F_char   — Biochar Sequestration Flux (double-exponential decay)
  3. F_soil   — Soil Regeneration Feedback (NPP amplification)

These two lines said "on top of the Hector carbon-cycle model" and "the
production version compiles Hector to WebAssembly". NO HECTOR RUNS ANYWHERE
IN THIS REPOSITORY and none ever has; `build_hector_wasm.sh` is a script that
was never wired in. The carbon cycle here is the published impulse response,
which is a different and much smaller thing: a linear response fitted to a
100 GtC pulse, with no ocean heat uptake and no multi-pool bookkeeping.

TO BE REVIEWED OR IMPROVED
--------------------------
The sliders can drive the perturbation well past the 100 GtC pulse the Joos
fit was made for; `within_calibration()` reports when they do, and beyond it
the linear response is being EXTRAPOLATED. What would settle whether that
matters: running the same scenarios through an actual reduced-complexity
model (Hector, MAGICC, FaIR) and reporting the difference. Nobody has.

Usage:
  python cyclo_earth.py --scenario psc_aggressive --years 2025-2100

Spec reference: Cyclo-Earth Specification §2
"""

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pathways
import reactor_performance


# ──────────────────────────────────────────────
# Physical / Biological Constants
# ──────────────────────────────────────────────

# Atmospheric conversion. The mass of the atmosphere fixes this: 1 ppm by
# volume of CO₂ is 2.131 Gt of CARBON, hence 0.4692 ppm per GtC.
#
# The previous revision used 0.128 ppm/Gt, labelled "1 GtC ≈ 0.128 ppm". That
# figure is correct for a gigatonne of CO₂, not of carbon -- it is this
# constant times 12.011/44.009. Everything in this model is in GtC (the code
# converts at F_cyclo with `/ 3.67`), so atmospheric change came out 3.67x too
# small. Combined with the double-counted airborne fraction below, the
# business-as-usual case had atmospheric CO₂ FALLING from 421 ppm to 414 ppm
# by 2100 with no reactors deployed at all.
GTC_PER_PPM = 2.131              # Gt of carbon per ppm by volume
PPM_PER_GTC = 1.0 / GTC_PER_PPM  # 0.4692 ppm per GtC
C_TO_CO2 = 44.009 / 12.011       # 3.6644 g CO₂ per g C
PPM_PER_GTCO2 = PPM_PER_GTC / C_TO_CO2  # 0.1280 ppm per GtCO₂

STOICHIOMETRIC_RATIO = 1.83      # 1 g algae sequesters 1.83 g CO₂
SECONDS_PER_YEAR = 365.25 * 86400
PRE_INDUSTRIAL_CO2 = 280.0      # ppm
CURRENT_CO2 = 421.0             # ppm (2025 baseline)

#: Which carbon model run_simulation uses.
#:   "impulse_response" -- Joos et al. (2013) PD100 impulse response with the
#:       AR6 TCRE, via carbon_cycle.py. The sinks are the DECAY of the
#:       response function, so sink weakening and sink reversal are produced
#:       by the model rather than assumed away by a constant.
#:   "one_box" -- the previous bookkeeping: an explicit sink subtracted from
#:       emissions, then an equilibrium sensitivity relaxed through a single
#:       15-year time constant. Kept so the two can be compared, and because
#:       the web front end and simple_climate_step's own tests exercise it.
CARBON_MODEL_IMPULSE_RESPONSE = "impulse_response"
CARBON_MODEL_ONE_BOX = "one_box"

# Vegetated land area, used to scale a per-hectare soil response up to the
# global terrestrial sink. ~104 million km^2 carries vegetation; global
# cropland is ~1.6e9 ha of it.
GLOBAL_VEGETATED_HECTARES = 1.04e10


@dataclass
class CycloReactorFleet:
    """Parameters for the global Cycloreactor fleet."""
    initial_modules: int = 1           # Starting 1000L modules
    growth_rate_per_year: float = 2.0  # Multiplicative annual growth
    max_modules: int = 50_000_000      # Saturation limit (50M modules)
    # Volumetric productivity, for the organism this project actually
    # cultures. 0.70 g/L/day is what the Symbiotic Factory twin's Chlorella
    # vulgaris correlation produces, from a maximum specific growth rate of
    # 0.4 /day bounded inside the measured batch band of 0.344-0.84 /day, and
    # it sits inside that twin's measured volumetric band of 0.5-2.0 g/L/day.
    # See reactor_performance.py for the provenance and the uncertainty.
    #
    # Two figures it replaces. 1.5 was the optimistic end of an unattributed
    # literature range, with no organism attached and no reactor in this
    # project having grown anything. Before that, 6.0 "(AI-optimized)" --
    # four times the optimistic end, twice the best laboratory result, no
    # citation. Capture scales linearly with this number.
    biomass_growth_rate: float = reactor_performance.PRODUCTIVITY_G_PER_L_PER_DAY
    volume_per_module_l: float = 1000  # Liters per module (see hardware/cad)
    uptime_fraction: float = 0.92     # 92% uptime with maintenance
    capture_ratio: float = reactor_performance.CO2_FIXED_PER_KG_DRY_BIOMASS
    # Carbon intensity of the electricity the modules run on, gCO2e/kWh. An
    # INPUT, never a constant: the same reactor is a sink or a source
    # depending only on where it is plugged in. Defaults to the French
    # generation average (RTE, Bilan electrique 2025), the most favourable
    # honest choice among real national grids. Until this field existed the
    # model charged the fleet nothing for its electricity, which is the same
    # as asserting a grid at 0 gCO2e/kWh.
    grid_gco2e_per_kwh: float = reactor_performance.DEFAULT_GRID_GCO2E_PER_KWH
    # The lighting chain the electricity is computed from. Three separate
    # parameters rather than one lumped efficiency, so that it is visible
    # which of them would have to improve.
    lighting: reactor_performance.LightingParameters = field(
        default_factory=reactor_performance.LightingParameters)


@dataclass
class BiocharParams:
    """Parameters for biochar soil sequestration."""
    pyrolysis_yield: float = 0.35     # 35% of biomass → biochar
    carbon_content: float = 0.80      # 80% of biochar is carbon
    recalcitrant_fraction: float = 0.95  # 95% enters stable pool
    labile_fraction: float = 0.05      # 5% decomposes in years
    mrt_recalcitrant_years: float = 1000.0  # Mean Residence Time
    mrt_labile_years: float = 10.0
    hectares_amended_per_year: float = 1e6  # Millions of hectares
    application_rate_t_per_ha: float = 10.0  # Tonnes biochar/hectare


@dataclass
class SoilFeedback:
    """Soil regeneration feedback loop parameters.

    Note the units of soc_increase_per_biochar_t: PERCENTAGE POINTS of soil
    organic carbon per tonne of biochar PER HECTARE. It is an intensity on one
    hectare of amended land, not a property of a global tonnage -- see
    compute_f_soil for what went wrong when it was treated as the latter.
    """
    # Field trials put ~10 t/ha of biochar at roughly +0.2 to +0.5 percentage
    # points of SOC, so ~0.02-0.05 pp per (t/ha). The previous revision used
    # 0.002 with the comment "0.2% SOC per tonne/ha", which is the comment's
    # own figure out by a factor of 100 whichever way the units are read.
    soc_increase_per_biochar_t: float = 0.02   # pp SOC per (tonne/hectare)
    npp_boost_per_soc_pct: float = 0.15        # 15% NPP boost per 1pp SOC
    base_terrestrial_sink_gtc: float = 3.1     # Current terrestrial sink


@dataclass
class ClimateBaseline:
    """Baseline climate parameters (simplified Hector-like model)."""
    co2_ppm: float = CURRENT_CO2
    temperature_anomaly_c: float = 1.2   # °C above pre-industrial
    ocean_sink_gtc_yr: float = 2.5       # Current ocean carbon sink
    terrestrial_sink_gtc_yr: float = 3.1
    fossil_emissions_gtc_yr: float = 10.0
    # 3%/yr sustained decline is an AGGRESSIVE MITIGATION pathway, not
    # business as usual: it takes fossil emissions from 10 GtC/yr to 1.0 by
    # 2100. The "bau" series below is therefore not a no-policy baseline --
    # it is the same emissions pathway without the reactor fleet. Set this to
    # 0.0 for a genuine no-policy run.
    emissions_reduction_rate: float = 0.03  # 3% annual decline (mitigation)
    climate_sensitivity: float = 3.0     # ECS: °C per CO₂ doubling
    # Unused: the temperature path goes straight from concentration to an
    # equilibrium anomaly via climate_sensitivity, so no radiative forcing in
    # W/m² is computed. Kept because the web front end reads this config
    # shape; it is not a parameter of the model as it stands.
    co2_radiative_efficiency: float = 5.35  # W/m² per ln(CO₂/CO₂_ref)

    #: Which carbon model run_simulation uses; see CARBON_MODEL_* above.
    #: With "impulse_response" the ocean_sink_gtc_yr and
    #: terrestrial_sink_gtc_yr fields below are NOT used -- the sink is the
    #: decay of the response function -- and climate_sensitivity is not used
    #: either, because the temperature comes from TCRE. They are left in place
    #: because the web front end reads this config shape.
    carbon_model: str = CARBON_MODEL_IMPULSE_RESPONSE


@dataclass
class SimulationConfig:
    """Master simulation configuration."""
    start_year: int = 2025
    end_year: int = 2100
    dt_years: float = 1.0
    fleet: CycloReactorFleet = field(default_factory=CycloReactorFleet)
    biochar: BiocharParams = field(default_factory=BiocharParams)
    soil: SoilFeedback = field(default_factory=SoilFeedback)
    climate: ClimateBaseline = field(default_factory=ClimateBaseline)


# ──────────────────────────────────────────────
# PSC Flux Equations
# ──────────────────────────────────────────────

def _active_modules(fleet: CycloReactorFleet, year: int, start_year: int) -> float:
    """Modules in service in a given year, after saturation."""
    years_elapsed = year - start_year
    n_active = fleet.initial_modules * (fleet.growth_rate_per_year ** years_elapsed)
    return min(n_active, fleet.max_modules)


def compute_f_cyclo_gross(fleet: CycloReactorFleet, year: int,
                          start_year: int) -> float:
    """GROSS CO2 fixed by the fleet, GtCO2/year.

        F_gross = N_active * mu * V * eta_capture * uptime * 365.25

    This is carbon the algae take out of the gas phase. It says nothing about
    where the energy to grow them came from, so it is NOT the fleet's
    contribution to the atmosphere -- see compute_f_cyclo for that.

    Returns:
        (gross GtCO2 per year, active modules)
    """
    n_active = _active_modules(fleet, year, start_year)

    # Daily biomass production per module (grams)
    daily_biomass_g = fleet.biomass_growth_rate * fleet.volume_per_module_l

    # Annual CO2 fixed per module (grams)
    annual_co2_g = (daily_biomass_g * fleet.capture_ratio *
                    fleet.uptime_fraction * 365.25)

    return n_active * annual_co2_g / 1e15, n_active


def compute_f_cyclo_electricity(fleet: CycloReactorFleet, year: int,
                                start_year: int) -> float:
    """CO2 EMITTED by the electricity the fleet draws, GtCO2/year.

    Lighting plus auxiliaries, at the fleet's grid carbon intensity. Always
    positive: it is an emission.

    Returns:
        (GtCO2 emitted per year, active modules)
    """
    n_active = _active_modules(fleet, year, start_year)

    biomass_kg_per_module = reactor_performance.annual_biomass_per_module_kg(
        fleet.volume_per_module_l, fleet.uptime_fraction,
        fleet.biomass_growth_rate)
    emitted_kg_per_module = (
        biomass_kg_per_module
        * reactor_performance.co2_emitted_per_kg_biomass(
            fleet.grid_gco2e_per_kwh, fleet.lighting))

    # kg -> Gt
    return n_active * emitted_kg_per_module / 1e12, n_active


def compute_f_cyclo(fleet: CycloReactorFleet, year: int, start_year: int) -> float:
    """Cycloreactor Array NET CO2 flux (GtCO2/year), SIGN KEPT.

        F_cyclo = F_gross - F_electricity

    POSITIVE is carbon removed from the atmosphere; NEGATIVE means the fleet
    puts more carbon in than it takes out, because the electricity that lit it
    emitted more than the algae fixed. The sign is the result, so nothing here
    clamps it at zero.

    Until this function charged the fleet for its electricity it returned the
    gross figure, which is only the net flux on a grid at 0 gCO2e/kWh. No real
    grid is, and neither is dedicated utility PV at 41 gCO2e/kWh life-cycle.

    Args:
        fleet: Fleet parameters, including the grid it runs on
        year: Current simulation year
        start_year: Simulation start year

    Returns:
        (net GtCO2 per year, active modules)
    """
    gross_gt, n_active = compute_f_cyclo_gross(fleet, year, start_year)
    emitted_gt, _ = compute_f_cyclo_electricity(fleet, year, start_year)
    return gross_gt - emitted_gt, n_active


def compute_f_char(biochar: BiocharParams, biomass_supply_gt: float) -> float:
    """
    Biochar Sequestration Flux (GtC/year).

    Uses a double-exponential decay model:
      C_stored = biomass × yield × C_content × (
          f_recalcitrant × exp(-t/MRT_rec) +
          f_labile × exp(-t/MRT_lab)
      )

    For the yearly flux, we compute the net sequestration rate.

    Args:
        biochar: Biochar parameters
        biomass_supply_gt: Available biomass from reactors (GtCO₂)

    Returns:
        Carbon permanently sequestered (GtC/year)
    """
    # Convert GtCO₂ → Gt biomass → Gt biochar → GtC
    gt_biomass = biomass_supply_gt / STOICHIOMETRIC_RATIO
    gt_biochar = gt_biomass * biochar.pyrolysis_yield
    gt_carbon = gt_biochar * biochar.carbon_content

    # Stable carbon (recalcitrant pool, nearly permanent)
    stable_c = gt_carbon * biochar.recalcitrant_fraction
    # Annual loss from stable pool is negligible (MRT = 1000 years)
    stable_loss = stable_c / biochar.mrt_recalcitrant_years

    return stable_c - stable_loss


def compute_f_soil(
    soil: SoilFeedback,
    cumulative_biochar_gt: float,
    biochar: "BiocharParams",
) -> float:
    """
    Soil Regeneration Feedback — additional terrestrial carbon uptake
    from improved soil health due to biochar application.

    Every 1 percentage point increase in SOC boosts LOCAL NPP by 10-20%, on
    the land that was actually amended. Two conversions are needed to get from
    there to a global sink, and the previous revision made neither:

        soc_increase_pct = cumulative_biochar_gt * 0.002 * 1e9

    took the global biochar tonnage and multiplied it by a per-hectare
    intensity, as though every tonne ever produced had gone onto a single
    hectare. 1e9 converts Gt to t and nothing converts t to t/ha. It then
    applied the resulting NPP boost to the WHOLE terrestrial sink, as though
    all vegetated land had been amended.

    The two errors compounded: the 5-percentage-point SOC cap was reached
    after 2,500 tonnes of biochar -- within the first simulated decade -- and
    the soil term pinned at a constant 2.325 GtC/yr thereafter. That constant
    was 98% of the model's total drawdown. The reactors themselves contributed
    0.046 GtCO2/yr, about half a percent of it. The headline result was a unit
    error sitting on a clamp, and it barely moved when the fleet's
    productivity was changed by a factor of four.

    `hectares_amended_per_year` and `application_rate_t_per_ha` existed in
    BiocharParams for exactly this calculation and were never read.

    Args:
        soil: Soil feedback parameters
        cumulative_biochar_gt: Total biochar applied to date (Gt)
        biochar: Application parameters (area and rate)

    Returns:
        Additional terrestrial sink enhancement (GtC/year)
    """
    if cumulative_biochar_gt <= 0.0 or biochar.application_rate_t_per_ha <= 0.0:
        return 0.0

    # Area that the biochar produced so far can actually cover, at the
    # specified application rate.
    cumulative_biochar_t = cumulative_biochar_gt * 1e9
    hectares_amended = cumulative_biochar_t / biochar.application_rate_t_per_ha

    # On that land, SOC rises by the application rate times the per-(t/ha)
    # intensity. Spreading the same biochar more thinly amends more hectares
    # at a proportionally smaller SOC gain, which is the trade-off the rate
    # parameter is for.
    soc_increase_pct = min(
        biochar.application_rate_t_per_ha * soil.soc_increase_per_biochar_t,
        5.0,  # Cap: beyond ~5pp SOC the NPP response saturates
    )
    npp_multiplier = 1.0 + soc_increase_pct * soil.npp_boost_per_soc_pct

    # Scale the local response by the share of vegetated land amended. The
    # base sink is a global figure, so only the amended fraction of it
    # responds.
    amended_fraction = min(1.0, hectares_amended / GLOBAL_VEGETATED_HECTARES)
    enhanced_sink = (
        soil.base_terrestrial_sink_gtc * amended_fraction * (npp_multiplier - 1.0)
    )

    return max(0.0, enhanced_sink)


# ──────────────────────────────────────────────
# Simplified Climate Model (Hector-equivalent)
# ──────────────────────────────────────────────

def simple_climate_step(
    co2_ppm: float,
    temp_anomaly: float,
    net_emissions_gtc: float,
    climate: ClimateBaseline,
    dt: float = 1.0,
) -> tuple[float, float]:
    """
    Single timestep of the simplified climate model.

    Converts the net atmospheric carbon flux to a concentration change and
    steps the temperature toward its equilibrium with a single ocean time
    constant. This is NOT the Bern carbon cycle and not Hector: there is no
    impulse-response decomposition, no ocean chemistry, and no carbon-cycle
    feedback. It is a one-box bookkeeping model, and the sink response that
    does exist lives in run_simulation(), not here.

    Args:
        co2_ppm: Current atmospheric CO₂ (ppm)
        temp_anomaly: Current temperature anomaly (°C)
        net_emissions_gtc: Net carbon emissions (GtC, negative = net removal)
        climate: Climate baseline parameters
        dt: Timestep in years

    Returns:
        (new_co2_ppm, new_temp_anomaly)
    """
    # `net_emissions_gtc` is what is left AFTER the ocean and terrestrial
    # sinks have been subtracted by the caller, so it is the atmospheric
    # increment itself and converts straight to ppm.
    #
    # The previous revision also multiplied by an airborne fraction of 0.45.
    # The airborne fraction IS the empirical result of those same sinks:
    # applying both counted them twice, removing a further 55% of what the
    # explicit sinks had already removed.
    delta_co2 = net_emissions_gtc * PPM_PER_GTC * dt

    new_co2 = co2_ppm + delta_co2
    new_co2 = max(200.0, new_co2)  # Physical floor

    # Equilibrium temperature (with inertia)
    equilibrium_temp = climate.climate_sensitivity * math.log(new_co2 / PRE_INDUSTRIAL_CO2) / math.log(2)
    # Thermal inertia: temperature lags forcing
    tau_thermal = 15.0  # Ocean thermal inertia (years)
    new_temp = temp_anomaly + (equilibrium_temp - temp_anomaly) * dt / tau_thermal

    return new_co2, new_temp


# ──────────────────────────────────────────────
# The published carbon cycle (carbon_cycle.py, same directory)
# ──────────────────────────────────────────────

def _load_carbon_cycle():
    """Import carbon_cycle.py beside this file, package or not."""
    import importlib.util
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location(
        "cyclo_earth_carbon_cycle", os.path.join(here, "carbon_cycle.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


carbon_cycle = _load_carbon_cycle()

# ──────────────────────────────────────────────
# Main Simulation Loop
# ──────────────────────────────────────────────

def run_simulation(config: Optional[SimulationConfig] = None) -> dict:
    """
    Run the Cyclo-Earth planetary simulation.

    Returns:
        Dict with year-by-year results for all metrics
    """
    if config is None:
        config = SimulationConfig()

    results = {
        "years": [],
        "co2_ppm": [],
        # Counterfactual: the SAME emissions pathway with no reactor fleet.
        # The key name is kept for the web front end; "BAU" is a misnomer
        # unless emissions_reduction_rate is set to 0.0.
        "co2_ppm_bau": [],          # No-PSC counterfactual
        "temperature_c": [],
        "temperature_bau_c": [],
        "net_emissions_gtc": [],
        "net_emissions_bau_gtc": [],   # Same pathway, no reactor fleet
        # NET of the electricity the fleet burns. Negative where the grid
        # emits more than the algae fix.
        "f_cyclo_gtco2": [],
        "f_cyclo_gross_gtco2": [],
        "f_cyclo_electricity_gtco2": [],
        "f_char_gtc": [],
        "f_soil_gtc": [],
        "n_modules": [],
        "cumulative_co2_removed_gt": [],
        "fossil_emissions_gtc": [],
    }

    co2 = config.climate.co2_ppm
    co2_bau = config.climate.co2_ppm
    temp = config.climate.temperature_anomaly_c
    temp_bau = config.climate.temperature_anomaly_c
    cumulative_removed = 0.0
    cumulative_biochar = 0.0

    # Under the impulse-response model the concentration is not stepped: it is
    # the convolution of the whole emission history with the response
    # function, so the history itself has to be kept. `co2_initial` is the
    # background the perturbation is measured from.
    if config.climate.carbon_model not in (CARBON_MODEL_IMPULSE_RESPONSE,
                                          CARBON_MODEL_ONE_BOX):
        raise ValueError(
            f"unknown carbon_model {config.climate.carbon_model!r}; expected "
            f"{CARBON_MODEL_IMPULSE_RESPONSE!r} or {CARBON_MODEL_ONE_BOX!r}. "
            f"Rejecting rather than defaulting: a typo here would silently "
            f"select the unsourced one-box model and the caller would never "
            f"know which physics produced the answer.")
    use_irf = config.climate.carbon_model == CARBON_MODEL_IMPULSE_RESPONSE
    emission_history: list[float] = []
    emission_history_bau: list[float] = []
    co2_initial = config.climate.co2_ppm
    temp_initial = config.climate.temperature_anomaly_c
    cumulative_emissions_gtc = 0.0
    cumulative_emissions_bau_gtc = 0.0
    peak_perturbation_gtc = 0.0

    n_years = int((config.end_year - config.start_year) / config.dt_years)

    for i in range(n_years + 1):
        year = config.start_year + i * config.dt_years

        # Fossil emissions (declining with policy)
        fossil = config.climate.fossil_emissions_gtc_yr * (
            (1 - config.climate.emissions_reduction_rate) ** (year - config.start_year)
        )

        # Natural sinks, scaled by how far CO₂ sits above pre-industrial.
        #
        # Held constant -- as they were -- the ocean and land keep absorbing
        # 5.6 GtC/yr however low the concentration goes, so once the declining
        # fossil term drops below that figure the model drives CO₂ downward
        # without limit. To first order both sinks are driven by the
        # atmospheric excess and vanish as it does, which is what stops the
        # business-as-usual case from showing a decline it has no mechanism
        # for. The response is linear here; the real one is not.
        excess_ref = CURRENT_CO2 - PRE_INDUSTRIAL_CO2
        if use_irf:
            # No explicit sink term. Subtracting one here AND letting the
            # response function decay would count the sinks twice, which is
            # the same error the 0.45 airborne fraction made before #2.
            natural_sink = 0.0
        else:
            excess_now = max(0.0, co2 - PRE_INDUSTRIAL_CO2)
            sink_scale = excess_now / excess_ref
            natural_sink = sink_scale * (config.climate.ocean_sink_gtc_yr +
                                         config.climate.terrestrial_sink_gtc_yr)

        # PSC fluxes.
        #
        # Three figures, not one. The algae fix f_cyclo_gross; the electricity
        # that lit them emits f_cyclo_elec; the fleet's contribution to the
        # atmosphere is the difference, and it carries its sign. Biochar is
        # driven by the GROSS figure because the biomass physically exists
        # whatever the electricity cost -- charging the emission twice, once
        # against the flux and again against the char, would be double
        # counting.
        f_cyclo_gross_gt, n_modules = compute_f_cyclo_gross(
            config.fleet, int(year), config.start_year)
        f_cyclo_elec_gt, _ = compute_f_cyclo_electricity(
            config.fleet, int(year), config.start_year)
        f_cyclo_gt = f_cyclo_gross_gt - f_cyclo_elec_gt
        f_cyclo_gtc = f_cyclo_gt / 3.67  # Convert GtCO₂ → GtC

        f_char = compute_f_char(config.biochar, f_cyclo_gross_gt)
        cumulative_biochar += f_char * config.dt_years

        f_soil = compute_f_soil(config.soil, cumulative_biochar, config.biochar)

        # Net emissions
        psc_removal = f_cyclo_gtc + f_char + f_soil
        net_emissions = fossil - natural_sink - psc_removal
        cumulative_removed += psc_removal * config.dt_years

        # BAU: no PSC. Its own concentration drives its own sinks.
        if use_irf:
            natural_sink_bau = 0.0
        else:
            excess_bau = max(0.0, co2_bau - PRE_INDUSTRIAL_CO2)
            natural_sink_bau = (excess_bau / excess_ref) * (
                config.climate.ocean_sink_gtc_yr +
                config.climate.terrestrial_sink_gtc_yr
            )
        net_bau = fossil - natural_sink_bau

        # Climate step
        if use_irf:
            # Concentration: convolve the emission history with the Joos et
            # al. (2013) response. Each year's flux decays on its own clock,
            # so a removal is partly given back as the sinks weaken -- the
            # behaviour a constant sink could not express.
            emission_history.append(net_emissions)
            emission_history_bau.append(net_bau)

            perturbation = sum(
                flux * config.dt_years
                * carbon_cycle.irf_co2((len(emission_history) - 1 - k)
                                       * config.dt_years)
                for k, flux in enumerate(emission_history))
            perturbation_bau = sum(
                flux * config.dt_years
                * carbon_cycle.irf_co2((len(emission_history_bau) - 1 - k)
                                       * config.dt_years)
                for k, flux in enumerate(emission_history_bau))
            peak_perturbation_gtc = max(peak_perturbation_gtc,
                                        abs(perturbation), abs(perturbation_bau))

            co2 = max(200.0, co2_initial + perturbation * carbon_cycle.PPM_PER_GTC)
            co2_bau = max(200.0,
                          co2_initial + perturbation_bau * carbon_cycle.PPM_PER_GTC)

            # Temperature: AR6 TCRE on cumulative emissions, added to the
            # observed starting anomaly. Not an equilibrium sensitivity
            # relaxed through a 15-year constant.
            cumulative_emissions_gtc += net_emissions * config.dt_years
            cumulative_emissions_bau_gtc += net_bau * config.dt_years
            temp = temp_initial + carbon_cycle.temperature_from_cumulative(
                cumulative_emissions_gtc)
            temp_bau = temp_initial + carbon_cycle.temperature_from_cumulative(
                cumulative_emissions_bau_gtc)
        else:
            co2, temp = simple_climate_step(co2, temp, net_emissions, config.climate, config.dt_years)
            co2_bau, temp_bau = simple_climate_step(co2_bau, temp_bau, net_bau, config.climate, config.dt_years)

        # Record
        results["years"].append(round(year, 1))
        results["co2_ppm"].append(round(co2, 2))
        results["co2_ppm_bau"].append(round(co2_bau, 2))
        results["temperature_c"].append(round(temp, 3))
        results["temperature_bau_c"].append(round(temp_bau, 3))
        results["net_emissions_gtc"].append(round(net_emissions, 4))
        results["net_emissions_bau_gtc"].append(round(net_bau, 4))
        results["f_cyclo_gtco2"].append(round(f_cyclo_gt, 6))
        results["f_cyclo_gross_gtco2"].append(round(f_cyclo_gross_gt, 6))
        results["f_cyclo_electricity_gtco2"].append(round(f_cyclo_elec_gt, 6))
        results["f_char_gtc"].append(round(f_char, 6))
        results["f_soil_gtc"].append(round(f_soil, 6))
        results["n_modules"].append(int(n_modules))
        results["cumulative_co2_removed_gt"].append(round(cumulative_removed, 4))
        results["fossil_emissions_gtc"].append(round(fossil, 4))

    # Find the "Golden Cross" — year when net emissions go negative.
    #
    # Reported alongside the year the SAME pathway crosses WITHOUT the reactor
    # fleet. Where the two are equal, the crossing is the work of the assumed
    # emissions decline and the fleet did not bring it forward: presenting it
    # as a result of the fleet would be a misattribution.
    def _first_negative(series):
        for i, value in enumerate(series):
            if value < 0:
                return results["years"][i]
        return None

    golden_cross = _first_negative(results["net_emissions_gtc"])
    golden_cross_bau = _first_negative(results["net_emissions_bau_gtc"])

    results["golden_cross_year"] = golden_cross
    results["golden_cross_year_bau"] = golden_cross_bau
    results["golden_cross_years_earlier"] = (
        None if golden_cross is None or golden_cross_bau is None
        else round(golden_cross_bau - golden_cross, 1)
    )
    results["config"] = {
        "start_year": config.start_year,
        "end_year": config.end_year,
        "initial_modules": config.fleet.initial_modules,
        "fleet_growth_rate": config.fleet.growth_rate_per_year,
        "biomass_growth_rate": config.fleet.biomass_growth_rate,
        "organism": reactor_performance.ORGANISM,
        "grid_gco2e_per_kwh": config.fleet.grid_gco2e_per_kwh,
        "specific_electricity_kwh_per_kg": round(
            reactor_performance.specific_electricity_kwh_per_kg(
                config.fleet.lighting)['total_kwh_per_kg'], 3),
        "net_co2_per_kg_biomass": round(
            reactor_performance.net_co2_per_kg_biomass(
                config.fleet.grid_gco2e_per_kwh, config.fleet.lighting), 4),
        "carbon_model": config.climate.carbon_model,
    }

    # Say which model produced these numbers, where it came from, and what it
    # does not cover -- in the results themselves, so a consumer of this dict
    # cannot read the temperature series without the caveat travelling with it.
    if use_irf:
        within, calibration_message = (
            carbon_cycle.check_perturbation_within_calibration(
                peak_perturbation_gtc))
        results["carbon_model"] = {
            "name": config.climate.carbon_model,
            "carbon_cycle_source": carbon_cycle.JOOS_2013_SOURCE,
            "temperature_source": carbon_cycle.TCRE_SOURCE,
            "peak_perturbation_gtc": round(peak_perturbation_gtc, 2),
            "within_calibration": within,
            "calibration_note": calibration_message,
            "reversibility_caveat":
                carbon_cycle.NEGATIVE_EMISSIONS_ASYMMETRY_CAVEAT,
            "linearity_caveat": carbon_cycle.LINEARITY_CAVEAT,
        }
        # The temperature interval, which a single TCRE value hides. At the
        # end of a scenario the AR6 likely range alone is wide.
        low, high = carbon_cycle.temperature_likely_range(
            cumulative_emissions_gtc)
        results["temperature_c_likely_low"] = round(temp_initial + low, 3)
        results["temperature_c_likely_high"] = round(temp_initial + high, 3)
    else:
        results["carbon_model"] = {
            "name": config.climate.carbon_model,
            "carbon_cycle_source":
                "none: a constant sink subtracted from emissions, scaled "
                "linearly by the atmospheric excess. Not a published model.",
            "temperature_source":
                "none: an equilibrium sensitivity relaxed through a single "
                "15-year ocean time constant. Equilibrium is reached over "
                "centuries, so this overstates near-term warming and "
                "understates the long-term commitment.",
        }

    return results


# ──────────────────────────────────────────────
# Pre-built Scenarios
# ──────────────────────────────────────────────

SCENARIOS = {
    "conservative": SimulationConfig(
        fleet=CycloReactorFleet(
            initial_modules=10,
            growth_rate_per_year=1.5,
            max_modules=10_000_000,
        ),
    ),
    "psc_aggressive": SimulationConfig(
        fleet=CycloReactorFleet(
            initial_modules=100,
            growth_rate_per_year=2.5,
            max_modules=100_000_000,
        ),
        biochar=BiocharParams(
            hectares_amended_per_year=5e6,
        ),
    ),
    "alpha_node": SimulationConfig(
        fleet=CycloReactorFleet(
            initial_modules=1,
            growth_rate_per_year=1.0,
            max_modules=1,
        ),
    ),
}


# ──────────────────────────────────────────────
# Reality Sync — Live Telemetry Integration
# ──────────────────────────────────────────────

class RealitySync:
    """
    Ingests live MQTT telemetry from physical Cycloreactors
    and compares against simulation predictions.

    Spec §3 Tier 3: "The Accountability Graph (SvR Index)"
    """

    def __init__(self, node_id: str = "CONTES_ALPHA_01"):
        self.node_id = node_id
        self.verified_co2_kg = 0.0
        self.simulated_co2_kg = 0.0
        self.svr_history: list[dict] = []

    def update_from_telemetry(self, density_g_l: float, volume_l: float, dt_hours: float):
        """
        Update verified CO₂ capture from live reactor data.

        Args:
            density_g_l: Current biomass density
            volume_l: Reactor volume
            dt_hours: Time since last reading
        """
        biomass_kg = density_g_l * volume_l / 1000.0
        # Growth rate approximation from density change
        co2_captured_kg = biomass_kg * STOICHIOMETRIC_RATIO * (dt_hours / 24.0) * 0.1
        self.verified_co2_kg += co2_captured_kg

    def update_simulated(self, co2_kg: float):
        """Update simulated prediction for comparison."""
        self.simulated_co2_kg += co2_kg

    def get_svr_index(self) -> float:
        """
        Simulation vs. Reality index.
        1.0 = perfect match. <1.0 = underperforming. >1.0 = overperforming.
        """
        if self.simulated_co2_kg == 0:
            return 0.0
        return self.verified_co2_kg / self.simulated_co2_kg

    def get_snapshot(self) -> dict:
        return {
            "node_id": self.node_id,
            "verified_co2_kg": round(self.verified_co2_kg, 3),
            "simulated_co2_kg": round(self.simulated_co2_kg, 3),
            "svr_index": round(self.get_svr_index(), 4),
        }


# ──────────────────────────────────────────────
# CLI Entry Point
# ──────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Cyclo-Earth Planetary Symbiosis Simulator")
    parser.add_argument("--scenario", choices=list(SCENARIOS.keys()), default="psc_aggressive")
    parser.add_argument("--start", type=int, default=2025)
    parser.add_argument("--end", type=int, default=2100)
    parser.add_argument("--output", type=str, default=None, help="Output JSON file path")
    args = parser.parse_args()

    config = SCENARIOS[args.scenario]
    config.start_year = args.start
    config.end_year = args.end

    print(f"\n  🌍 Cyclo-Earth Planetary Symbiosis Simulator")
    print(f"  Scenario: {args.scenario}")
    print(f"  Timeline: {args.start} → {args.end}")
    print(f"  Initial Fleet: {config.fleet.initial_modules} modules")
    print(f"  Growth Rate: {config.fleet.growth_rate_per_year}x/year\n")

    # What one module is assumed to do, and what its electricity costs. The
    # fleet's flux is linear in every one of these.
    print(reactor_performance.format_report(
        config.fleet.grid_gco2e_per_kwh, config.fleet.lighting))
    print()

    # And what would have to be true for that sign to turn. Reported, NOT
    # applied: no default below is changed by printing it.
    print(pathways.format_report(
        config.fleet.grid_gco2e_per_kwh, config.fleet.lighting))
    print()

    results = run_simulation(config)

    # Print key milestones
    print(f"  {'Year':>6} │ {'CO₂ ppm':>10} │ {'BAU ppm':>10} │ {'ΔT °C':>8} │ "
          f"{'Net GtC':>10} │ {'Modules':>12} │ {'Removed GtCO₂':>14}")
    print(f"  {'─'*6}─┼─{'─'*10}─┼─{'─'*10}─┼─{'─'*8}─┼─"
          f"{'─'*10}─┼─{'─'*12}─┼─{'─'*14}")

    for i in range(0, len(results["years"]), 5):
        print(f"  {results['years'][i]:>6.0f} │ "
              f"{results['co2_ppm'][i]:>10.1f} │ "
              f"{results['co2_ppm_bau'][i]:>10.1f} │ "
              f"{results['temperature_c'][i]:>8.2f} │ "
              f"{results['net_emissions_gtc'][i]:>10.3f} │ "
              f"{results['n_modules'][i]:>12,} │ "
              f"{results['cumulative_co2_removed_gt'][i]:>14.3f}")

    if results["golden_cross_year"]:
        print(f"\n  🏆 GOLDEN CROSS: Net-Negative Emissions achieved in "
              f"{results['golden_cross_year']:.0f}")
        earlier = results["golden_cross_years_earlier"]
        if results["golden_cross_year_bau"] is None:
            print("     The no-PSC counterfactual never crosses.")
        elif earlier and earlier > 0:
            print(f"     {earlier:.0f} year(s) earlier than the same pathway "
                  f"without the fleet ({results['golden_cross_year_bau']:.0f}).")
        else:
            print(f"     ⚠️  The same pathway crosses in "
                  f"{results['golden_cross_year_bau']:.0f} WITHOUT the fleet. "
                  f"This crossing is the assumed emissions decline, not the "
                  f"reactors.")
    else:
        print(f"\n  ⚠️  Golden Cross not reached by {args.end}")

    # Final comparison
    final = len(results["years"]) - 1
    print(f"\n  📊 {args.end} Summary:")
    print(f"     CO₂ with PSC:  {results['co2_ppm'][final]:.1f} ppm")
    print(f"     CO₂ BAU:       {results['co2_ppm_bau'][final]:.1f} ppm")
    print(f"     Difference:    {results['co2_ppm_bau'][final] - results['co2_ppm'][final]:.1f} ppm avoided")
    print(f"     Total Removed: {results['cumulative_co2_removed_gt'][final]:.4f} GtCO₂")

    # The fleet's own flux, with its sign, and the two halves it is made of.
    # A negative net flux means the electricity emitted more than the algae
    # fixed; where the cumulative removal is nevertheless positive, it is the
    # biochar term carrying it, not the reactors.
    print(f"\n     Fleet flux in {args.end}, GtCO₂/yr:")
    print(f"       gross fixed by the algae:   "
          f"{results['f_cyclo_gross_gtco2'][final]:+.6f}")
    print(f"       emitted by its electricity: "
          f"{-results['f_cyclo_electricity_gtco2'][final]:+.6f}")
    print(f"       NET:                        "
          f"{results['f_cyclo_gtco2'][final]:+.6f}")
    if results['f_cyclo_gtco2'][final] < 0.0:
        print("       ⚠️  The fleet is a net SOURCE on this grid: its "
              "electricity")
        print("          emits more CO₂ than its cultures fix. Removal shown "
              "above,")
        print("          where positive, is the biochar and soil terms, not "
              "the reactors.")
    print()

    # Save results
    if args.output:
        out_path = Path(args.output)
    else:
        out_path = Path(__file__).parent / "simulation_results.json"

    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"  💾 Results saved to {out_path}\n")
