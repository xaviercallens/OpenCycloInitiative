# 🌍 Cyclo-Earth: Project Genesis

The ultimate strategic visualization of the OpenCyclo Initiative. This frontend interface bridges individual user experience with global climate dynamics, allowing anyone to tangibly see the difference 1,000,000 decentralized cycloreactors make on atmospheric chemistry.

## 🛠️ The Simulation Stack
- **Browser-Side Climate Physics**: `genesis.js` projects biochar latency grids
  and carbon flux (BAU and PSC variants) out to 2100.

  > [!NOTE]
  > **It is not a port of Hector or MAGICC, and not equivalent to them.** That
  > claim stood here and is withdrawn: those are published
  > reduced-complexity models with multi-pool carbon cycles and ocean heat
  > uptake, and this is about a hundred lines of arithmetic in a browser.
  >
  > What it *is*, since this file was corrected: the **Joos et al. (2013)
  > PD100 impulse response** and the **AR6 TCRE**, the same functions and the
  > same coefficients as `physics/cyclo_earth/carbon_cycle.py`. The two sides
  > agree because they compute the same thing, not because either was tuned
  > to match the other — `irf_co2` is identical to twelve decimal places at
  > every age tested, and `test_browser_model_agrees.py` reads the constants
  > back out of this JavaScript on every CI run so the two copies cannot
  > drift apart silently.
  >
  > Three defects were fixed with it, recorded here because the figures on
  > the dashboard moved when they were:
  >
  > - **the carbon cycle was one constant.** `dCO2 = netGtC * 0.44 * 0.47`
  >   applied a fixed airborne fraction with no pools and no decay, so a
  >   tonne removed in 2030 and one removed in 2090 were treated alike. It is
  >   the same defect #2 removed from the Python model, which had survived on
  >   this side.
  > - **the temperature had no thermal lag.** It declared `temp_2025: 1.2`
  >   and its own equilibrium formula returned 1.765 °C at 421 ppm, so the
  >   anomaly **jumped +0.565 °C on the first step**. It now reads 1.217 °C.
  >   No lag parameter was introduced to achieve that: TCRE is a *transient*
  >   response, so the lag is inside the published number rather than being a
  >   coefficient somebody would have had to fit.
  > - **the ocean and land sink on the dashboard was decorative.**
  >   `5.5 + (co2 - 280) * 0.01` fed `kpi-ocean` and `kpi-land` and never
  >   entered the carbon budget, so the figure a viewer read played no part
  >   in the simulation beside it. It is now derived from the same
  >   convolution that sets the concentration, and **goes negative** when the
  >   sinks give carbon back under strong removal — which a constant could
  >   not express.
  >
  > Still true, and the reason this is a note and not a certificate:
  > `build_hector_wasm.sh` suggests a real Hector build was intended and is
  > still not wired in, and the sliders can push the perturbation well past
  > the 100 GtC pulse the Joos fit was made for. The model now reports
  > `withinCalibration` so that case can be shown rather than hidden, but
  > beyond it the linear response is being extrapolated and the output is an
  > illustration, not a prediction.

- **The Golden Cross**: the first year `netGtC < 0` under the user's inputs.
  Note it is measured on *gross anthropogenic* flux — fossil emissions minus
  the fleet's removals — and does **not** credit the biosphere's own sinks to
  the reactors. That is the honest definition, and the stricter one: the
  Python model reached a crossing in 2041 partly by subtracting a constant
  5.6 GtC/yr natural sink, and reaches none at all once that is corrected.
- **WebGL Interactivity**: Draws tens of thousands of procedural map data points rendering the simulation entirely locally via the `canvas` context without taxing high bandwidth resources.

Project Genesis is the "Why" to the CV-PBR-V1's "How".

## ☁️ Deploying to Google Cloud Platform (GCP)
For public demonstration of the Planetary Symbiosis Cycle, this repository includes everything needed to instantaneously deploy to Google Cloud Platform:
- `Dockerfile`: Wraps the simulator in an NGINX Alpine lightweight container for **Cloud Run** (massively scalable).
- `app.yaml`: An alternative static-serving configuration for **Google App Engine** (free tier friendly).

### Automated Shell Setup
If you have the `gcloud CLI` installed locally on your system, just run the deployment script to push it live to the internet:
```bash
cd software/cyclo_earth_web
chmod +x deploy_gcp.sh
./deploy_gcp.sh
```
This will allow you to pick the containerized or static deployment and give you a global URL instantly!
