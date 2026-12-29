/* ═══════════════════════════════════════════════════════ */
/*  Cyclo-Earth: Project Genesis — JavaScript Engine       */
/*  Interactive Planetary Symbiosis Simulator               */
/* ═══════════════════════════════════════════════════════ */

(() => {
    'use strict';

    // ─── COLORS ───
    const CC = {
        VOID: '#03050A',
        CYAN: '#00E5FF',
        EMERALD: '#00FF66',
        AMBER: '#FFC400',
        CRIMSON: '#FF4500',
    };

    // ═══════════════════════════════════════════════════════
    //  CLIMATE MODEL
    //
    //  The carbon cycle is the Joos et al. (2013) PD100 impulse response and
    //  the temperature is the AR6 TCRE, the SAME functions and the SAME
    //  coefficients as physics/cyclo_earth/carbon_cycle.py. The two sides
    //  agree because they compute the same thing, not because either was
    //  tuned to match the other.
    //
    //  What this replaced:
    //
    //    dCO2 = netGtC * 0.44 * 0.47
    //
    //  a constant airborne fraction with no pools and no decay, so a tonne
    //  removed in 2030 and one removed in 2090 were treated alike. That is
    //  the defect removed from the Python model earlier; it survived here.
    //  And:
    //
    //    temp = rf * ecs / (5.35 * ln2)
    //
    //  the EQUILIBRIUM response, reached instantly. It declared
    //  temp_2025 = 1.2 and then returned 1.765 degC at 421 ppm, so the
    //  anomaly on display jumped +0.565 degC on the first step. Equilibrium
    //  is reached over centuries.
    //
    //  No thermal-lag parameter is introduced to repair that, because none is
    //  needed: TCRE is a TRANSIENT response, measured against cumulative
    //  emissions, so the lag is already inside the published number rather
    //  than being a coefficient someone would have to fit.
    // ═══════════════════════════════════════════════════════

    const CLIMATE = {
        // Baseline
        co2_2025: 421,       // ppm
        temp_2025: 1.2,      // °C anomaly
        bau_emissions: 10.5, // GtC/yr (BAU fossil)
        bau_growth: 0.005,   // BAU emission growth rate

        // Conversion. The old `ppm_per_gtc: 2.12 / 1000 * 1e3` was dead code
        // AND mislabelled: it evaluates to 2.12, which is GtC per ppm, the
        // inverse of its own name, while the comment beside it said 0.47.
        // Nothing read it; both dCO2 lines hardcoded 0.47 instead.
        gtc_per_ppm: 2.124,
        ppm_per_gtc: 1.0 / 2.124,   // 0.4708 ppm per GtC

        // Stoichiometry
        co2_to_c_ratio: 12 / 44, // GtCO2 → GtC
    };

    // ── Joos et al. (2013), doi:10.5194/acp-13-2793-2013, table 5, PD100 ──
    // The 100 GtC pulse on a present-day background: the right case for a run
    // that starts at 421 ppm. The coefficients sum to 1, so irfCO2(0) = 1.
    const JOOS_A0 = 0.2173;
    const JOOS_MODES = [
        [0.2240, 394.4],
        [0.2824, 36.54],
        [0.2763, 4.304],
    ];

    // ── IPCC AR6 WG1, TCRE ──
    const TCRE_C_PER_1000_GTC = 1.65;   // likely range 1.0 to 2.3

    /**
     * Fraction of a CO2 pulse still airborne `years` after it was emitted.
     * The DECAY of this function IS the natural sink: there is no separate
     * sink parameter, which is the whole point.
     */
    function irfCO2(years) {
        if (years < 0) return 1.0;
        let total = JOOS_A0;
        for (const [amplitude, tau] of JOOS_MODES) {
            total += amplitude * Math.exp(-years / tau);
        }
        return total;
    }

    // The pulse size the Joos fit was made for, GtC. The sliders can drive
    // the perturbation far beyond it, and when they do the linear response is
    // being extrapolated -- the result is an illustration and not a
    // prediction. Same convention as carbon_cycle.py: ten times the pulse,
    // declared here as a flag for extrapolation, NOT a published limit.
    const JOOS_PULSE_GTC = 100.0;
    const CALIBRATION_LIMIT_GTC = 10.0 * JOOS_PULSE_GTC;

    function withinCalibration(peakPerturbationGtC) {
        return Math.abs(peakPerturbationGtC) <= CALIBRATION_LIMIT_GTC;
    }

    /** Warming from cumulative emissions, AR6 TCRE. Transient, not ECS. */
    function temperatureFromCumulative(cumulativeGtC) {
        return TCRE_C_PER_1000_GTC * cumulativeGtC / 1000.0;
    }

    /**
     * The ocean and land uptake the response function implies, GtC/yr.
     *
     * The dashboard used to show `5.5 + (co2 - 280) * 0.01`, a figure that
     * never entered the carbon budget beside it. This one is DERIVED from the
     * same convolution that sets the concentration, so the number a viewer
     * reads is the number the model used. It goes NEGATIVE when the sinks
     * give carbon back, which a constant could not express.
     */
    function impliedSinkGtC(history, dtYears) {
        if (history.length < 2) return 0.0;
        const n = history.length;
        let previous = 0.0;
        let current = 0.0;
        for (let k = 0; k < n; k++) {
            current += history[k] * dtYears * irfCO2((n - 1 - k) * dtYears);
            if (k < n - 1) {
                previous += history[k] * dtYears * irfCO2((n - 2 - k) * dtYears);
            }
        }
        // Emitted this step, minus what the atmosphere actually gained.
        return history[n - 1] * dtYears - (current - previous);
    }

    // ═══════════════════════════════════════════════════════
    //  REACTOR PERFORMANCE
    //  Mirrors physics/cyclo_earth/reactor_performance.py. The Python test
    //  tests/test_browser_reactor_constants.py reads these values back out of
    //  this file, so the two models cannot drift apart silently. Change a
    //  number here and you must change it there.
    // ═══════════════════════════════════════════════════════

    const REACTOR = {
        // Chlorella vulgaris, the organism OpenCyclo cultures. 0.70 g/L/day
        // comes from the Symbiotic Factory twin's correlation for that
        // organism, inside its measured band of 0.5-2.0 g/L/day. This replaces
        // 6.0 g/L/day, which was labelled "AI-optimized", had no citation,
        // and was four times the optimistic end of the literature.
        productivity_g_per_l_per_day: 0.70,
        productivity_band_min: 0.5,
        productivity_band_max: 2.0,
        organism: 'Chlorella vulgaris',

        volume_per_module_l: 1000,
        uptime_fraction: 0.92,

        // kg CO2 fixed per kg dry biomass (50.5% C x 44.01/12.011).
        co2_fixed_per_kg_biomass: 1.83,

        // The lighting chain. Three separate parameters, never one lumped
        // efficiency: 3.2 umol/J is a top-tier DLC-listed fixture (Gavita Pro
        // RS 2400e, DesignLights Consortium QPL 2026), 1.0 g/mol is what a
        // real reactor with light gradients and dark zones delivers against a
        // red-light maximum of 1.5-1.8, and x1.3 covers pumping, thermal
        // regulation, control, harvesting and dewatering.
        photon_efficacy_umol_per_J: 3.2,
        yield_on_light_g_per_mol: 1.0,
        auxiliary_load_factor: 1.3,

        // Grid carbon intensity, gCO2e/kWh. An INPUT, never a constant: the
        // same reactor is a sink or a source depending only on where it is
        // plugged in. Until this existed the browser model charged the fleet
        // nothing for its electricity, i.e. assumed a grid at zero.
        //   19.6  French generation average 2025 (RTE, Bilan electrique 2025)
        //   29.0  French life-cycle intensity 2025 (same RTE review)
        //  210.0  EU-27 generation average 2025 (Ember, Global Electricity
        //         Review 2026)
        //   41.0  utility-scale PV life-cycle median (IPCC AR5 Annex III)
        grid_gco2e_per_kwh: 19.6,
        grid_scenarios: {
            FR_RTE_2025_PRODUCTION: 19.6,
            FR_RTE_2025_LIFECYCLE: 29.0,
            EU_EMBER_2025: 210.0,
        },
        pv_lifecycle_gco2e_per_kwh: 41.0,
    };

    // kWh of electricity per kg of dry biomass. COMPUTED from the three
    // parameters above, never written down, so that changing one of them
    // moves it.
    function specificElectricityKwhPerKg() {
        const photonsMolPerKg = 1000.0 / REACTOR.yield_on_light_g_per_mol;
        const lightJPerKg = photonsMolPerKg * 1e6
            / REACTOR.photon_efficacy_umol_per_J;
        const lightKwh = lightJPerKg / 3.6e6;
        return lightKwh * REACTOR.auxiliary_load_factor;
    }

    // NET kg CO2 per kg of dry biomass, SIGN KEPT. Positive is carbon fixed;
    // negative means the electricity emitted more than the culture fixed.
    function netCo2PerKgBiomass(gridGco2ePerKwh) {
        const grid = gridGco2ePerKwh === undefined
            ? REACTOR.grid_gco2e_per_kwh : gridGco2ePerKwh;
        const emitted = specificElectricityKwhPerKg() * grid / 1000.0;
        return REACTOR.co2_fixed_per_kg_biomass - emitted;
    }

    // The grid intensity below which the reactor breaks even, gCO2e/kWh.
    function breakEvenGridIntensity() {
        return REACTOR.co2_fixed_per_kg_biomass * 1000.0
            / specificElectricityKwhPerKg();
    }

    function runSimulation(reactorSlider, biocharSlider, reforestSlider) {
        const years = [];
        const co2_psc = [];
        const co2_bau = [];
        const temp_psc = [];
        const temp_bau = [];
        const net_emissions = [];

        // The impulse response is not a step: the concentration is the
        // convolution of the whole history, so the history has to be kept.
        const DT_YEARS = 1.0;
        const emissionHistory = [];
        const emissionHistoryBau = [];
        let cumulativeGtC = 0.0;
        let cumulativeGtCBau = 0.0;
        // Tracked SEPARATELY. Taking the maximum of the two would let the
        // BAU excursion -- 539.2 GtC, identical in every scenario -- mask the
        // one the user is actually looking at.
        let peakPerturbationGtC = 0.0;
        let peakPerturbationBauGtC = 0.0;

        // Track specific fluxes for NASA KPI HUD
        const flux_fossil = [];
        const flux_cyclo = [];
        const flux_soil = [];
        const flux_reforest = [];
        const flux_ocean_land_sink = [];

        // Scale slider values (0-100) to physical parameters
        const reactorPower = reactorSlider / 100;
        const biocharPower = biocharSlider / 100;
        const reforestPower = reforestSlider / 100;

        // Fleet scaling: 1 unit → 10B nodes (exponential)
        const initialModules = Math.max(1, Math.pow(10, reactorPower * 10)); // 10^10 max
        const growthRate = 1.0 + reactorPower * 2.5; // 1x to 3.5x/yr scale-out
        // 10 billion 1000 L modules is 1e13 L = 1e10 m3 of culture, i.e. 10
        // cubic kilometres of it, to be lit around the clock. At the
        // electricity computed above that
        // fleet would draw roughly 2.7e14 kWh/yr -- of order nine times world
        // electricity generation. The figure is left as it stands because the
        // ceiling is a product decision, not a physics one; it is flagged
        // here so that nobody reads it as a feasibility claim.
        // TO BE REVIEWED OR IMPROVED: 10 billion nodes is a round number with
        // nothing behind it. At 1000 L each that is 1e13 L of culture, more
        // than a cubic kilometre of reactor, and the ceiling is reached by
        // the growth curve rather than by any constraint on materials,
        // nutrients, land or capital. It exists to stop the exponential
        // running away on screen, NOT as a projection of a buildable fleet.
        // What would replace it with something defensible: a bound derived
        // from one physical limit -- CO2 supply, land, or polycarbonate
        // output -- which nobody has computed.
        const maxModules = 1e10; // 10 Billion Nodes -- arbitrary, see above

        // Biochar: 0 to 500M hectares
        const biocharHectares = biocharPower * 500e6;
        const biocharYield = 0.35;
        const biocharCarbonContent = 0.78;

        // Reforestation: 0 to 1 trillion trees
        const trees = reforestPower * 1e12;
        const treeSeqPerYear = 22; // kg CO₂ per tree per year
        const treeGtC = (trees * treeSeqPerYear * 1e-12) * CLIMATE.co2_to_c_ratio;

        let co2 = CLIMATE.co2_2025;
        let co2_b = CLIMATE.co2_2025;
        let temp = CLIMATE.temp_2025;
        let temp_b = CLIMATE.temp_2025;
        let goldenCross = null;
        let cumulBiochar = 0;

        for (let year = 2025; year <= 2100; year++) {
            const t = year - 2025;

            // BAU emissions
            const bauEmissions = CLIMATE.bau_emissions * (1 + CLIMATE.bau_growth * t);

            // --- PSC Fluxes ---

            // F_cyclo: the fleet's flux, in three parts.
            //
            // The algae fix fCycloGross; the electricity that lit them emits
            // fCycloElec; the fleet's contribution to the atmosphere is the
            // difference, and it KEEPS ITS SIGN. A negative fCyclo means the
            // fleet is a net source, which is the result on every real grid at
            // these parameters -- nothing here clamps it at zero.
            const nModules = Math.min(initialModules * Math.pow(growthRate, t), maxModules);
            const biomassPerModuleKgPerYear =
                REACTOR.productivity_g_per_l_per_day
                * REACTOR.volume_per_module_l
                * REACTOR.uptime_fraction * 365.25 / 1000.0;
            // GtCO₂ fixed per module per year
            const grossPerModule = biomassPerModuleKgPerYear
                * REACTOR.co2_fixed_per_kg_biomass / 1e12;
            const fCycloGross = nModules * grossPerModule;
            const fCycloElec = nModules * biomassPerModuleKgPerYear
                * (specificElectricityKwhPerKg()
                   * REACTOR.grid_gco2e_per_kwh / 1000.0) / 1e12;
            const fCyclo = fCycloGross - fCycloElec;
            const fCycloGtC = fCyclo * CLIMATE.co2_to_c_ratio;

            // F_char: biochar sequestration. Driven by the GROSS biomass,
            // which physically exists whatever its electricity cost --
            // charging the emission against the flux and again against the
            // char would count it twice.
            const biomassFromCyclo = fCycloGross
                / REACTOR.co2_fixed_per_kg_biomass; // Gt dry biomass
            const charC = biomassFromCyclo * biocharYield * biocharCarbonContent * (biocharPower);
            cumulBiochar += charC;

            // F_soil: soil feedback
            const soilGain = cumulBiochar * 0.004 * (1 - Math.exp(-cumulBiochar * 5));

            // Reforestation
            const reforestC = treeGtC * Math.min(1, t / 20); // Trees mature over 20 years

            // Net emissions
            const netGtC = bauEmissions - fCycloGtC - charC - soilGain - reforestC;

            // ── Concentration: convolve the whole emission history with the
            //    Joos response. Each year's flux decays on its own clock, so
            //    a removal is partly given back as the sinks weaken.
            emissionHistory.push(netGtC);
            emissionHistoryBau.push(bauEmissions);

            let perturbation = 0.0;
            let perturbationBau = 0.0;
            const n = emissionHistory.length;
            for (let k = 0; k < n; k++) {
                const age = (n - 1 - k) * DT_YEARS;
                perturbation += emissionHistory[k] * DT_YEARS * irfCO2(age);
                perturbationBau += emissionHistoryBau[k] * DT_YEARS * irfCO2(age);
            }

            peakPerturbationGtC = Math.max(peakPerturbationGtC,
                                           Math.abs(perturbation));
            peakPerturbationBauGtC = Math.max(peakPerturbationBauGtC,
                                              Math.abs(perturbationBau));

            co2 = Math.max(200, CLIMATE.co2_2025
                                + perturbation * CLIMATE.ppm_per_gtc);
            co2_b = Math.max(200, CLIMATE.co2_2025
                                  + perturbationBau * CLIMATE.ppm_per_gtc);

            // ── Temperature: AR6 TCRE on cumulative emissions, added to the
            //    observed starting anomaly. Transient, so no lag parameter is
            //    needed and none is invented.
            cumulativeGtC += netGtC * DT_YEARS;
            cumulativeGtCBau += bauEmissions * DT_YEARS;
            temp = CLIMATE.temp_2025 + temperatureFromCumulative(cumulativeGtC);
            temp_b = CLIMATE.temp_2025
                     + temperatureFromCumulative(cumulativeGtCBau);

            // Golden Cross detection
            if (netGtC < 0 && goldenCross === null) {
                goldenCross = year;
            }

            // Ocean and land uptake, DERIVED from the same convolution that
            // set the concentration above, so the dashboard figure is the one
            // the model used. The previous line here,
            // `5.5 + (co2 - 280) * 0.01`, was displayed on kpi-ocean and
            // kpi-land and never entered netGtC at all.
            const sink_c = impliedSinkGtC(emissionHistory, DT_YEARS);

            years.push(year);
            co2_psc.push(co2);
            co2_bau.push(co2_b);
            temp_psc.push(temp);
            temp_bau.push(temp_b);
            net_emissions.push(netGtC);

            flux_fossil.push(bauEmissions);
            flux_cyclo.push(fCycloGtC);
            flux_soil.push(charC + soilGain);
            flux_reforest.push(reforestC);
            flux_ocean_land_sink.push(sink_c);
        }

        const final = years.length - 1;
        return {
            years,
            co2_psc,
            co2_bau,
            temp_psc,
            temp_bau,
            net_emissions,
            flux_fossil,
            flux_cyclo,
            flux_soil,
            flux_reforest,
            flux_ocean_land_sink,
            // The golden cross is UNCHANGED by the carbon-model port, by
            // design: it triggers on netGtC < 0, which is gross anthropogenic
            // flux -- fossil emissions minus the fleet's own removals, with
            // no natural sink credited to the reactors. That was already the
            // honest definition and the stricter of the two, so it was left
            // exactly as it was. Do not "fix" it to subtract a sink: the
            // Python model did that and reported a crossing in 2041 that was
            // the biosphere's work, not the fleet's.
            goldenCross,

            // Whether the scenario stayed near the response function's
            // calibration. The sliders can push the perturbation an order of
            // magnitude past the 100 GtC pulse the fit was made for, and past
            // that the linear response is extrapolated: an illustration, not
            // a prediction.
            peakPerturbationGtC,
            peakPerturbationBauGtC,
            withinCalibration: withinCalibration(peakPerturbationGtC),
            withinCalibrationBau: withinCalibration(peakPerturbationBauGtC),
            calibrationLimitGtC: CALIBRATION_LIMIT_GTC,

            final_co2: co2_psc[final],
            final_temp: temp_psc[final],
            final_co2_bau: co2_bau[final],
            final_temp_bau: temp_bau[final],
            nModulesMax: Math.min(initialModules * Math.pow(growthRate, 75), maxModules),
        };
    }

    // ═══════════════════════════════════════════════════════
    //  3D GLOBE (Canvas 2D with projection)
    // ═══════════════════════════════════════════════════════

    let globeAngle = 0;
    const dots = [];
    const reactorNodes = [];

    // Generate landmass dots (simplified)
    function generateGlobeDots() {
        dots.length = 0;
        // Generate ~3000 random points on sphere, filter to crude landmass
        for (let i = 0; i < 3000; i++) {
            const lat = (Math.random() - 0.5) * Math.PI;
            const lon = Math.random() * Math.PI * 2;

            // Very crude land filter (approximate)
            const isLand = isLandApprox(lat * 180 / Math.PI, lon * 180 / Math.PI);

            dots.push({
                lat, lon,
                isLand,
                brightness: isLand ? 0.3 + Math.random() * 0.4 : 0,
                size: isLand ? 1 + Math.random() * 1.5 : 0.5,
            });
        }
    }

    function isLandApprox(latDeg, lonDeg) {
        // Very rough approximation — enough for visual effect
        // North America
        if (latDeg > 25 && latDeg < 70 && lonDeg > 190 && lonDeg < 310) return Math.random() > 0.4;
        // South America
        if (latDeg > -55 && latDeg < 12 && lonDeg > 280 && lonDeg < 330) return Math.random() > 0.5;
        // Europe
        if (latDeg > 35 && latDeg < 70 && lonDeg > -10 + 360 && lonDeg < 40 + 360) return Math.random() > 0.5;
        if (latDeg > 35 && latDeg < 70 && lonDeg > 350) return Math.random() > 0.5;
        if (latDeg > 35 && latDeg < 70 && lonDeg < 40) return Math.random() > 0.5;
        // Africa
        if (latDeg > -35 && latDeg < 35 && lonDeg > 345 || (latDeg > -35 && latDeg < 35 && lonDeg < 50)) return Math.random() > 0.5;
        // Asia
        if (latDeg > 10 && latDeg < 70 && lonDeg > 40 && lonDeg < 180) return Math.random() > 0.4;
        // Australia
        if (latDeg > -40 && latDeg < -10 && lonDeg > 110 && lonDeg < 155) return Math.random() > 0.5;
        return false;
    }

    function generateReactorNodes(power) {
        reactorNodes.length = 0;
        const count = Math.floor(power * 200);
        for (let i = 0; i < count; i++) {
            const lat = (Math.random() - 0.5) * Math.PI * 0.85;
            const lon = Math.random() * Math.PI * 2;
            // Bias toward industrial zones / coastlines
            if (isLandApprox(lat * 180 / Math.PI, lon * 180 / Math.PI) || Math.random() > 0.7) {
                reactorNodes.push({ lat, lon, phase: Math.random() * Math.PI * 2 });
            }
        }
    }

    function drawGlobe(canvas, reactorPower, healthLevel) {
        if (!canvas) return;
        const ctx = canvas.getContext('2d');

        if (canvas.width !== canvas.parentElement.clientWidth) {
            canvas.width = canvas.parentElement.clientWidth;
            canvas.height = canvas.parentElement.clientHeight;
        }

        const w = canvas.width;
        const h = canvas.height;
        const cx = w / 2;
        const cy = h / 2;
        const R = Math.min(w, h) * 0.32;

        ctx.clearRect(0, 0, w, h);

        // Starfield background
        if (!canvas._stars) {
            canvas._stars = [];
            for (let i = 0; i < 300; i++) {
                canvas._stars.push({
                    x: Math.random() * w,
                    y: Math.random() * h,
                    s: 0.5 + Math.random() * 1,
                    b: 0.3 + Math.random() * 0.7,
                });
            }
        }
        canvas._stars.forEach(s => {
            ctx.beginPath();
            ctx.arc(s.x, s.y, s.s, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(255,255,255,${s.b * 0.4})`;
            ctx.fill();
        });

        // Atmospheric haze
        const hazeAlpha = 0.03 + healthLevel * 0.04;
        const hazeColor = healthLevel > 0.5
            ? `rgba(0, 255, 102, ${hazeAlpha})`
            : `rgba(255, 69, 0, ${hazeAlpha})`;
        const hazeGrad = ctx.createRadialGradient(cx, cy, R * 0.8, cx, cy, R * 1.6);
        hazeGrad.addColorStop(0, 'transparent');
        hazeGrad.addColorStop(0.5, hazeColor);
        hazeGrad.addColorStop(1, 'transparent');
        ctx.fillStyle = hazeGrad;
        ctx.fillRect(0, 0, w, h);

        // Atmosphere glow ring
        ctx.beginPath();
        ctx.arc(cx, cy, R + 8, 0, Math.PI * 2);
        ctx.strokeStyle = healthLevel > 0.5
            ? `rgba(0, 229, 255, ${0.08 + healthLevel * 0.08})`
            : `rgba(255, 69, 0, 0.06)`;
        ctx.lineWidth = 16;
        ctx.stroke();

        // Globe circle (dark ocean)
        ctx.beginPath();
        ctx.arc(cx, cy, R, 0, Math.PI * 2);
        ctx.fillStyle = '#060a12';
        ctx.fill();

        globeAngle += 0.003;

        // Plot landmass dots
        dots.forEach(d => {
            if (!d.isLand) return;
            const x3d = Math.cos(d.lat) * Math.cos(d.lon + globeAngle);
            const y3d = Math.sin(d.lat);
            const z3d = Math.cos(d.lat) * Math.sin(d.lon + globeAngle);

            if (z3d < -0.1) return; // behind globe

            const sx = cx + x3d * R;
            const sy = cy - y3d * R;
            const alpha = 0.1 + z3d * 0.5;

            ctx.beginPath();
            ctx.arc(sx, sy, d.size * (0.5 + z3d * 0.5), 0, Math.PI * 2);
            ctx.fillStyle = `rgba(180, 200, 220, ${alpha * d.brightness})`;
            ctx.fill();
        });

        // Reactor nodes (cyan dots)
        reactorNodes.forEach(n => {
            const x3d = Math.cos(n.lat) * Math.cos(n.lon + globeAngle);
            const y3d = Math.sin(n.lat);
            const z3d = Math.cos(n.lat) * Math.sin(n.lon + globeAngle);

            if (z3d < 0) return;

            const sx = cx + x3d * R;
            const sy = cy - y3d * R;
            const pulse = 0.5 + Math.sin(performance.now() * 0.003 + n.phase) * 0.5;

            ctx.beginPath();
            ctx.arc(sx, sy, 2 + pulse * 2, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(0, 229, 255, ${0.3 + z3d * 0.5 + pulse * 0.2})`;
            ctx.shadowColor = CC.CYAN;
            ctx.shadowBlur = 8;
            ctx.fill();
            ctx.shadowBlur = 0;
        });

        // Contes beacon (always visible — lat 43.8°N, lon 7.3°E)
        const contesLat = 43.8 * Math.PI / 180;
        const contesLon = 7.3 * Math.PI / 180;
        const cx3d = Math.cos(contesLat) * Math.cos(contesLon + globeAngle);
        const cy3d = Math.sin(contesLat);
        const cz3d = Math.cos(contesLat) * Math.sin(contesLon + globeAngle);

        if (cz3d > 0) {
            const csx = cx + cx3d * R;
            const csy = cy - cy3d * R;
            const cPulse = 0.5 + Math.sin(performance.now() * 0.005) * 0.5;

            // Outer ring
            ctx.beginPath();
            ctx.arc(csx, csy, 6 + cPulse * 4, 0, Math.PI * 2);
            ctx.strokeStyle = `rgba(0, 255, 102, ${0.4 + cPulse * 0.4})`;
            ctx.lineWidth = 1.5;
            ctx.shadowColor = CC.EMERALD;
            ctx.shadowBlur = 12;
            ctx.stroke();

            // Inner dot
            ctx.beginPath();
            ctx.arc(csx, csy, 3, 0, Math.PI * 2);
            ctx.fillStyle = CC.EMERALD;
            ctx.fill();
            ctx.shadowBlur = 0;
        }

        // Biochar green aura on land (based on biochar slider)
        if (healthLevel > 0.2) {
            dots.forEach(d => {
                if (!d.isLand || Math.random() > healthLevel * 0.3) return;
                const x3d = Math.cos(d.lat) * Math.cos(d.lon + globeAngle);
                const y3d = Math.sin(d.lat);
                const z3d = Math.cos(d.lat) * Math.sin(d.lon + globeAngle);
                if (z3d < 0) return;

                const sx = cx + x3d * R;
                const sy = cy - y3d * R;

                ctx.beginPath();
                ctx.arc(sx, sy, 3, 0, Math.PI * 2);
                ctx.fillStyle = `rgba(0, 255, 102, ${z3d * healthLevel * 0.15})`;
                ctx.fill();
            });
        }
    }


    // ═══════════════════════════════════════════════════════
    //  TIMELINE CHART
    // ═══════════════════════════════════════════════════════

    function drawTimeline(canvas, results) {
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const w = canvas.width;
        const h = canvas.height;
        const pad = { l: 35, r: 10, t: 10, b: 20 };

        ctx.clearRect(0, 0, w, h);

        const plotW = w - pad.l - pad.r;
        const plotH = h - pad.t - pad.b;

        // Axes
        ctx.strokeStyle = 'rgba(255,255,255,0.08)';
        ctx.lineWidth = 0.5;
        ctx.beginPath();
        ctx.moveTo(pad.l, pad.t);
        ctx.lineTo(pad.l, h - pad.b);
        ctx.lineTo(w - pad.r, h - pad.b);
        ctx.stroke();

        // Y-axis label
        ctx.font = '8px "Fira Code"';
        ctx.fillStyle = 'rgba(255,255,255,0.3)';
        ctx.fillText('CO₂', 2, pad.t + 8);

        // X-axis years
        [2025, 2050, 2075, 2100].forEach(yr => {
            const x = pad.l + ((yr - 2025) / 75) * plotW;
            ctx.fillText(yr.toString(), x - 10, h - 4);
        });

        const allCO2 = [...results.co2_bau, ...results.co2_psc];
        const minCO2 = Math.min(...allCO2) - 20;
        const maxCO2 = Math.max(...allCO2) + 20;

        const toX = (i) => pad.l + (i / (results.years.length - 1)) * plotW;
        const toY = (v) => pad.t + plotH - ((v - minCO2) / (maxCO2 - minCO2)) * plotH;

        // BAU line (red)
        ctx.beginPath();
        results.co2_bau.forEach((v, i) => {
            const x = toX(i), y = toY(v);
            i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        });
        ctx.strokeStyle = CC.CRIMSON;
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 3]);
        ctx.stroke();
        ctx.setLineDash([]);

        // PSC line (cyan → emerald based on health)
        ctx.beginPath();
        results.co2_psc.forEach((v, i) => {
            const x = toX(i), y = toY(v);
            i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        });
        ctx.strokeStyle = results.goldenCross ? CC.EMERALD : CC.CYAN;
        ctx.lineWidth = 2;
        ctx.shadowColor = results.goldenCross ? CC.EMERALD : CC.CYAN;
        ctx.shadowBlur = 6;
        ctx.stroke();
        ctx.shadowBlur = 0;

        // Golden Cross marker
        if (results.goldenCross) {
            const gcIdx = results.goldenCross - 2025;
            const gcX = toX(gcIdx);
            ctx.beginPath();
            ctx.moveTo(gcX, pad.t);
            ctx.lineTo(gcX, h - pad.b);
            ctx.strokeStyle = 'rgba(0,255,102,0.3)';
            ctx.lineWidth = 1;
            ctx.setLineDash([2, 2]);
            ctx.stroke();
            ctx.setLineDash([]);

            ctx.font = '7px "Fira Code"';
            ctx.fillStyle = CC.EMERALD;
            ctx.fillText(`NET ZERO ${results.goldenCross}`, gcX - 25, pad.t + 10);
        }

        // Legend
        ctx.font = '7px "Fira Code"';
        ctx.fillStyle = CC.CRIMSON;
        ctx.fillText('BAU', w - pad.r - 22, pad.t + 10);
        ctx.fillStyle = results.goldenCross ? CC.EMERALD : CC.CYAN;
        ctx.fillText('PSC', w - pad.r - 22, pad.t + 20);
    }


    // ═══════════════════════════════════════════════════════
    //  REALITY SYNC CHART
    // ═══════════════════════════════════════════════════════

    let syncTime = 0;

    function drawSyncChart() {
        const canvas = document.getElementById('sync-chart-canvas');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const w = canvas.width;
        const h = canvas.height;

        ctx.clearRect(0, 0, w, h);
        syncTime += 0.05;

        // Simulated line (cyan dashed)
        ctx.beginPath();
        for (let x = 0; x < w; x++) {
            const t = x / w * 24;
            const y = h / 2 - Math.sin(t * 0.3 + 0.5) * 15 - t * 0.7;
            x === 0 ? ctx.moveTo(x, y + h * 0.3) : ctx.lineTo(x, y + h * 0.3);
        }
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = 'rgba(0,229,255,0.4)';
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.setLineDash([]);

        // Real line (emerald solid)
        ctx.beginPath();
        for (let x = 0; x < w; x++) {
            const t = x / w * 24;
            const y = h / 2 - Math.sin(t * 0.3 + 0.3) * 14 - t * 0.65 + Math.sin(t + syncTime) * 2;
            x === 0 ? ctx.moveTo(x, y + h * 0.3) : ctx.lineTo(x, y + h * 0.3);
        }
        ctx.strokeStyle = CC.EMERALD;
        ctx.lineWidth = 1.5;
        ctx.shadowColor = 'rgba(0,255,102,0.3)';
        ctx.shadowBlur = 4;
        ctx.stroke();
        ctx.shadowBlur = 0;
    }


    // ═══════════════════════════════════════════════════════
    //  UI UPDATE ENGINE
    // ═══════════════════════════════════════════════════════

    let currentResults = null;
    let goldenShown = false;

    function formatModules(n) {
        if (n < 1000) return `${Math.round(n)} Units`;
        if (n < 1e6) return `${(n / 1e3).toFixed(1)}K Units`;
        if (n < 1e9) return `${(n / 1e6).toFixed(1)}M Nodes`;
        return `${(n / 1e9).toFixed(1)}B Nodes`;
    }

    function formatHectares(pct) {
        const ha = pct / 100 * 500e6;
        if (ha < 1e6) return `${(ha / 1e3).toFixed(0)}K Hectares`;
        return `${(ha / 1e6).toFixed(0)}M Hectares`;
    }

    function formatTrees(pct) {
        const trees = pct / 100 * 1e12;
        if (trees < 1e9) return `${(trees / 1e6).toFixed(0)}M Trees`;
        return `${(trees / 1e9).toFixed(0)}B Trees`;
    }

    function onSliderChange() {
        const reactorVal = parseInt(document.getElementById('slider-reactors').value);
        const biocharVal = parseInt(document.getElementById('slider-biochar').value);
        const reforestVal = parseInt(document.getElementById('slider-reforest').value);

        // Update labels
        const modules = Math.max(1, Math.pow(10, reactorVal / 100 * 10)); // matched to 10^10 max
        document.getElementById('val-reactors').textContent = formatModules(modules);
        document.getElementById('val-biochar').textContent = formatHectares(biocharVal);
        document.getElementById('val-reforest').textContent = formatTrees(reforestVal);

        // Run simulation
        currentResults = runSimulation(reactorVal, biocharVal, reforestVal);

        // Update globe reactor nodes
        generateReactorNodes(reactorVal / 100);

        // Update scoreboard
        updateScoreboard(currentResults);

        // Draw timeline
        drawTimeline(document.getElementById('timeline-canvas'), currentResults);
    }

    function updateScoreboard(r) {
        const yearSlider = document.getElementById('time-slider');
        if (!yearSlider) return;
        const currentYear = parseInt(yearSlider.value);
        const yearIdx = currentYear - 2025;

        const tempEl = document.getElementById('score-temp');
        const co2El = document.getElementById('score-co2');
        const goldenEl = document.getElementById('score-golden');

        // Scrubber exact values
        const currentTemp = r.temp_psc[yearIdx];
        const currentCO2 = r.co2_psc[yearIdx];

        tempEl.textContent = (currentTemp >= 0 ? '+' : '') + currentTemp.toFixed(1);
        co2El.textContent = Math.round(currentCO2);

        // Color coding
        const isCool = currentTemp < 1.5;
        tempEl.className = 'score-value' + (isCool ? ' cool' : (currentTemp < 2.0 ? ' cool' : ''));
        co2El.className = 'score-value' + (currentCO2 < 400 ? ' safe' : (currentCO2 < 450 ? ' cool' : ''));

        // NASA Budget Panel Updates
        if (r.flux_fossil) {
            document.getElementById('kpi-fossil').textContent = "+" + r.flux_fossil[yearIdx].toFixed(2);
            document.getElementById('kpi-ocean').textContent = "-" + (r.flux_ocean_land_sink[yearIdx] * 0.45).toFixed(2); // approximate stat split
            document.getElementById('kpi-land').textContent = "-" + (r.flux_ocean_land_sink[yearIdx] * 0.55).toFixed(2);
            document.getElementById('kpi-psc-forest').textContent = "-" + r.flux_reforest[yearIdx].toFixed(2);
            document.getElementById('kpi-psc-cyclo').textContent = "-" + r.flux_cyclo[yearIdx].toFixed(2);

            const net = r.net_emissions[yearIdx];
            const netEl = document.getElementById('kpi-netflux');
            netEl.textContent = (net > 0 ? "+" : "") + net.toFixed(2);
            netEl.style.color = net > 0 ? "var(--amber)" : "var(--emerald)";
        }

        // Golden Cross
        if (r.goldenCross) {
            goldenEl.textContent = r.goldenCross;
            goldenEl.className = 'score-value golden-cross-value safe';

            if (!goldenShown && currentYear >= r.goldenCross) {
                goldenShown = true;
                const popup = document.getElementById('golden-popup');
                if (popup) {
                    popup.classList.remove('hidden');
                    popup.classList.add('show');
                    setTimeout(() => {
                        popup.classList.remove('show');
                        popup.classList.add('hidden');
                    }, 4000);
                }
            }
        } else {
            goldenEl.textContent = 'NEVER';
            goldenEl.className = 'score-value golden-cross-value';
            goldenShown = false;
        }

        // Atmosphere overlay
        const atmoOverlay = document.getElementById('atmo-overlay');
        const healthLevel = Math.max(0, Math.min(1, 1 - (currentTemp - 1.0) / 2.5));
        if (healthLevel > 0.5) {
            atmoOverlay.classList.add('healthy');
        } else {
            atmoOverlay.classList.remove('healthy');
        }
    }




    // ═══════════════════════════════════════════════════════
    //  LIVE CO₂ TICKER
    // ═══════════════════════════════════════════════════════

    let liveCO2 = 42.58;

    function updateLiveCO2() {
        liveCO2 += 0.01 + Math.random() * 0.02;
        document.getElementById('live-co2').textContent = liveCO2.toFixed(2);
    }


    // ═══════════════════════════════════════════════════════
    //  MAIN RENDER LOOP
    // ═══════════════════════════════════════════════════════

    let frameCount = 0;

    function render() {
        frameCount++;

        // Globe
        const reactorVal = parseInt(document.getElementById('slider-reactors')?.value || '0');
        const healthLevel = currentResults
            ? Math.max(0, Math.min(1, 1 - (currentResults.final_temp - 1.0) / 2.5))
            : 0.2;

        drawGlobe(document.getElementById('globe-canvas'), reactorVal / 100, healthLevel);

        // Sync chart (slower)
        if (frameCount % 3 === 0) drawSyncChart();
        if (frameCount % 60 === 0) updateLiveCO2();

        requestAnimationFrame(render);
    }


    // ═══════════════════════════════════════════════════════
    //  INIT & BOOT
    // ═══════════════════════════════════════════════════════

    function boot() {
        const overlay = document.getElementById('loading-overlay');
        const status = document.getElementById('loader-status');
        const app = document.getElementById('app');

        generateGlobeDots();

        setTimeout(() => status.textContent = 'Compiling climate equations...', 500);
        setTimeout(() => status.textContent = 'Initializing WebGL globe...', 1200);
        setTimeout(() => status.textContent = 'Connecting to alpha node...', 2000);

        setTimeout(() => {
            status.textContent = 'Earth System Model ready.';

            // Run default simulation (no intervention)
            currentResults = runSimulation(0, 0, 0);
            drawTimeline(document.getElementById('timeline-canvas'), currentResults);
            updateScoreboard(currentResults);

            // Transition
            setTimeout(() => {
                overlay.classList.add('done');
                app.classList.remove('hidden');
                app.style.opacity = '1';

                // Bind sliders
                ['slider-reactors', 'slider-biochar', 'slider-reforest'].forEach(id => {
                    document.getElementById(id).addEventListener('input', () => {
                        document.getElementById('scenario-dropdown').value = 'custom';
                        onSliderChange();
                    });
                });

                // Bind Time Scrubber
                const timeSlider = document.getElementById('time-slider');
                const timeYearVal = document.getElementById('time-year-val');
                timeSlider.addEventListener('input', () => {
                    timeYearVal.textContent = timeSlider.value;
                    if (currentResults) updateScoreboard(currentResults);
                });

                // Bind Time Play Button
                let playInterval = null;
                const playBtn = document.getElementById('time-play-btn');
                playBtn.addEventListener('click', () => {
                    if (playInterval) {
                        clearInterval(playInterval);
                        playInterval = null;
                        playBtn.textContent = '▶ PLAY';
                    } else {
                        playBtn.textContent = '⏸ PAUSE';
                        playInterval = setInterval(() => {
                            let val = parseInt(timeSlider.value);
                            if (val >= 2100) val = 2025;
                            val++;
                            timeSlider.value = val;
                            timeYearVal.textContent = val;
                            if (currentResults) updateScoreboard(currentResults);
                        }, 200);
                    }
                });

                // Bind Scenario Dropdown
                document.getElementById('scenario-dropdown').addEventListener('change', (e) => {
                    const mode = e.target.value;
                    if (mode === 'bau') {
                        document.getElementById('slider-reactors').value = 0;
                        document.getElementById('slider-biochar').value = 0;
                        document.getElementById('slider-reforest').value = 0;
                        onSliderChange();
                    } else if (mode === 'golden') {
                        document.getElementById('slider-reactors').value = 93; // Approx 3.2B nodes
                        document.getElementById('slider-biochar').value = 100;
                        document.getElementById('slider-reforest').value = 10;
                        onSliderChange();
                    }
                });

                // Bind Initiate Button
                const initiateBtn = document.getElementById('initiate-btn');
                if (initiateBtn) {
                    initiateBtn.addEventListener('click', () => {
                        const heroHeader = document.getElementById('hero-header');
                        heroHeader.style.transition = 'opacity 1s ease';
                        heroHeader.style.opacity = '0';
                        setTimeout(() => heroHeader.classList.add('hidden'), 1000);

                        // Start an auto-scenario
                        document.getElementById('scenario-dropdown').value = 'golden';
                        document.getElementById('scenario-dropdown').dispatchEvent(new Event('change'));

                        // Auto-play time
                        setTimeout(() => { playBtn.click(); }, 1500);
                    });
                }

                // Start render loop
                requestAnimationFrame(render);
            }, 500);
        }, 2500);
    }

    // Resize handler
    window.addEventListener('resize', () => {
        const canvas = document.getElementById('globe-canvas');
        if (canvas) {
            canvas.width = canvas.parentElement.clientWidth;
            canvas.height = canvas.parentElement.clientHeight;
            canvas._stars = null; // Regenerate starfield
        }
    });

    document.addEventListener('DOMContentLoaded', boot);

})();
