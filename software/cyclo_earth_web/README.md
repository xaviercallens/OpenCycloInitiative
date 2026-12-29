# 🌍 Cyclo-Earth: Project Genesis

The ultimate strategic visualization of the OpenCyclo Initiative. This frontend interface bridges individual user experience with global climate dynamics, allowing anyone to tangibly see the difference 1,000,000 decentralized cycloreactors make on atmospheric chemistry.

## 🛠️ The Simulation Stack
- **Browser-Side Climate Physics**: `genesis.js` projects biochar latency grids
  and carbon flux (BAU and PSC variants) out to 2100.

  > [!WARNING]
  > **It is not a port of Hector or MAGICC, and not equivalent to them.** That
  > claim stood here and is withdrawn. Hector and MAGICC are published
  > reduced-complexity models with multi-pool carbon cycles and ocean heat
  > uptake. `genesis.js` is roughly a hundred lines of arithmetic:
  >
  > - **the carbon cycle is one constant.** `dCO2 = netGtC * 0.44 * 0.47`
  >   applies a fixed 0.44 airborne fraction. There are no pools and no decay,
  >   so a tonne removed in 2030 and one removed in 2090 are treated alike.
  >   This is the same defect that #2 removed from the Python model; the
  >   correction was never applied on this side.
  > - **the temperature has no thermal lag.** `temp = rf * ecs / (5.35 ln2)`
  >   is the *equilibrium* response, reached instantly. The file declares
  >   `temp_2025: 1.2` and then its own formula returns **1.765 °C** at
  >   421 ppm, so the displayed anomaly jumps **+0.565 °C on the first step**.
  >   Equilibrium is reached over centuries.
  > - **the ocean and land sink shown on the dashboard is decorative.**
  >   `sink_c = 5.5 + (co2 - 280) * 0.01` is pushed to `kpi-ocean` and
  >   `kpi-land`, split 0.45/0.55 by a line that calls itself an "approximate
  >   stat split", and it never enters `netGtC`. The figure a viewer reads
  >   plays no part in the simulation beside it.
  >
  > `build_hector_wasm.sh` in this directory suggests real Hector was intended
  > and never wired in. Until it is, read the output as an illustration, not
  > as a climate projection.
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
