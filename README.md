# OpenCyclo Initiative — CV-PBR-V1

**An exploratory, open-source design study of a 1,000 L cyclo-vortex algae photobioreactor, and the control system that would run it.**

[![License: CERN-OHL-S](https://img.shields.io/badge/Hardware-CERN--OHL--S-blue)](https://ohwr.org/cern_ohl_s_v2.txt)
[![License: MIT](https://img.shields.io/badge/Software-MIT-green)](LICENSE-SOFTWARE)
[![License: OpenMTA](https://img.shields.io/badge/Wetware-OpenMTA-orange)](https://www.addgene.org/open-mta/)
[![Status](https://img.shields.io/badge/Status-exploratory%3A_nothing_built-lightgrey)](#status-exploratory)
[![Tests](https://img.shields.io/badge/tests-133_passing-brightgreen)](#run-it-yourself)
[![Hardware validation](https://img.shields.io/badge/hardware_validation-none-critical)](#status-exploratory)

> A 1,000-Litre Standard Modular Unit (SMU-1000) for continuous algae cultivation using cyclo-vortex hydrodynamics and nanobubble gas delivery. It is a **design**, not a product.

## Status: exploratory

**Nothing in this repository has been built or run on hardware.** No vessel
exists, no pump has turned, no culture has been grown, and the control system
has never been connected to anything physical. The tracked CAD files are
**empty stubs** — 206–246 bytes each; `CV_SMU1000_Master.step` is a STEP header
reading `"Dummy STEP File"` with no entities in it. There is no OpenFOAM case in
this repository that can start: no mesh, no geometry, and fields for only one of
the two declared phases.

**133 tests pass**, and that is worth exactly what it is: the Python that exists
imports, runs, and agrees with itself. It validates no physics and no hardware.

[`RELEASE_v1.0.0.md`](RELEASE_v1.0.0.md) was withdrawn on 2026-12-27. It had
announced *"Status: Planetary Ready"*, *"Validation Complete"* and a system
*"cleared for physical construction"*. None of that was true, and the file is
kept as a record of what was claimed rather than deleted. (See
[Known inconsistencies](#known-inconsistencies) — one statement inside that
withdrawal is itself wrong.)

Before connecting any of this to a vessel, a gas supply or a pump, read
**[SAFETY.md](SAFETY.md)**. The interlocks in this software are **not a safety
device** and cannot replace a normally-closed solenoid, a pressure relief and an
independent pH alarm. A sealed polycarbonate vessel fed compressed CO₂ is a
pressure vessel, in a room where CO₂ collects at floor level.

---

## What this project has actually established

These are results that are **on `main`** and reproducible from the code here.
Each one contradicts something an earlier revision of this project asserted.
Anything that depends on an open pull request is in
[Under review](#under-review) instead, not here.

### The reactor fleet is not what moves the carbon curve

`cyclo_earth.py` still prints a "golden cross" in 2041 — but it now prints the
counterfactual next to it, and the counterfactual is the result:

```
  🏆 GOLDEN CROSS: Net-Negative Emissions achieved in 2041
     ⚠️  The same pathway crosses in 2041 WITHOUT the fleet.
        This crossing is the assumed emissions decline, not the reactors.
```

The fleet's own contribution over 75 years, at 100 million modules, is
**2.4 GtCO₂ removed cumulatively** and **0.7 ppm avoided** by 2100 (371.1 ppm
with the fleet against 371.8 without). What survives of the headline is net
emissions falling from **+4.4 GtC/yr in 2025 to −2.7 GtC/yr in 2100**, and that
fall is driven by the **assumed emissions pathway**, not by the reactors — the
same run without the fleet reaches 371.8 ppm against 371.1. The earlier claim of
*"the exact decade Earth hits Net Zero"* rested on three unit errors: a GtCO₂
factor applied to GtC, a double-counted airborne fraction, and a per-hectare soil
intensity applied to a global tonnage.

→ `physics/cyclo_earth/cyclo_earth.py`; reproduce with the command below.

### The geometry does not fit the frame

`01_Polycarbonate_Vessel.py` previously hard-coded OD 300 mm × 1200 mm and
called it the 1,000 L vessel. That is **79.3 L** — a twelvefold error, which
`BOM.csv` repeated. Dimensions are now *derived* from the target volume, and
1,000 L at a 4:1 length-to-diameter ratio gives **OD 702.8 mm × 2731.1 mm**.

But `CV_SMU1000_Master.py` still extrudes an **800 × 800 × 2000 mm** chassis
and places none of its sub-assemblies. A 1,000 L vessel **overhangs that frame
by 731 mm**. This is an unresolved contradiction between two files in the same
directory, and resolving it is a decision, not a bug fix — see
[Open questions](#open-questions-for-the-maintainer).

### Claims that the code contradicts are now gated in CI

`scripts/check_claims.py` runs **12 checks** on every push and pull request,
verifying that the claims withdrawn on 2026-12-27 have not come back. It passes
today. This is the mechanism that is supposed to stop this repository drifting
back into overclaiming; if you remove a claim, add a check.

```bash
python scripts/check_claims.py    # ✅ all 12 claim checks passed
```

### The industrial pH loop dosed CO₂ in the wrong direction

It was wired backwards, and no test caught it, because there was no CI at all —
twenty-five commits and three test suites with nothing running them, which is
how `physics/cyclo_twin` came to sit on `main` with seven tests failing against
the project's *own* declared NumPy pin.

---

## Under review

These are on **open pull requests, not on `main`**. Do not cite them as this
repository's results; read the PR.

* **[#19](https://github.com/xaviercallens/OpenCycloInitiative/pull/19) — the
  electricity the fleet burns.** `cyclo_earth` on `main` credits the fleet with
  CO₂ removal without charging it for the power its lighting draws, so the
  planetary flux carries no sign. #19 adds `reactor_performance.py` to derive the
  specific electricity from the photon budget and net the fleet's flux against
  it. **On `main` today the sign is simply absent**, which is its own problem.
  The sister project's `energy_carbon.py` — which does model this — finds the
  sign turns on the **lighting chain and the auxiliary load, not on the grid**:
  improving the grid cannot fix it, improving the reactor can. Read #19 for the
  figures; this README states none of them as repository output.
* **[#10](https://github.com/xaviercallens/OpenCycloInitiative/pull/10)** and
  **[#7](https://github.com/xaviercallens/OpenCycloInitiative/pull/7)** — wiring
  a published impulse-response carbon cycle (Joos 2013) and AR6 TCRE in place of
  the constant sink. `cyclo_earth.py:301` says plainly that the model as it
  stands has *"no impulse-response decomposition, no ocean chemistry and no
  carbon-cycle feedback"*, so every atmospheric figure above is from a one-box
  model. **[#15](https://github.com/xaviercallens/OpenCycloInitiative/pull/15)**
  carries the same change into the browser model.
* **[#16](https://github.com/xaviercallens/OpenCycloInitiative/pull/16)** —
  withdrawing the 3,000 s⁻¹ shear limit where it is still asserted. See below.
* Also open: #8 (make the CAD scripts run), #9 (project contaminants instead of
  inventing bounding boxes), #11 (growth depends on temperature), #12 (stop an
  uncalibrated colour ratio opening the harvest valve), #13 (close the telemetry
  API's open CORS), #14 (withdraw two climate claims), #17 (systemd watchdog),
  #18 (the HUD must not show a fabricated number as a measurement).

---

## Known inconsistencies

Stated rather than quietly reconciled, because a contributor will hit them and
because picking a winner is a judgement someone should defend.

* **The 3,000 s⁻¹ shear criterion is withdrawn, and `TODO.md` still asserts
  it.** `RELEASE_v1.0.0.md` records that OQ-5's shear threshold *"has neither a
  simulation nor a citation"* and that nothing proves G_max ≤ 3000 s⁻¹. But
  `TODO.md:195` still carries it **ticked** as the *"primary validation
  criterion"*, `TODO.md:331` records OQ-5 as *"RESOLVED to 3,000 s⁻¹"*, and
  `docs/These documents synthesize all the engin.md` asserts it twice as a
  design constraint. The number has **no replacement**: the shear question is
  open, and this README does not re-assert the figure. Open
  [PR #16](https://github.com/xaviercallens/OpenCycloInitiative/pull/16)
  addresses the docs but leaves `TODO.md` alive.
* **`RELEASE_v1.0.0.md` says there is no tag. There is.** Its withdrawal notice
  states *"There is no git tag and no GitHub release for v1.0.0."* There is no
  GitHub **release** — correct. But an annotated git tag **`v1.0.0` does exist
  on `origin`**, dated 20 February 2026, subject *"OpenCyclo Initiative v1.0.0
  Release"*, pointing at commit `2556053`. Verify with
  `git ls-remote --tags origin`. Whether to delete that tag or correct the
  sentence is the owner's call; this PR does neither.
* **Zero DOIs across the whole repository.** 43 Markdown documents and 41 Python
  files contain **no DOI and no `doi.org` link** — `grep -rn "doi\.org\|doi:"`
  returns nothing. Several documents cite named correlations, strain
  collections, Rietema proportions and the Han model without a resolvable
  reference anywhere. This is concrete, claimable work; see
  [How to contribute](#how-to-contribute).
* **µmax for *Chlorella*: 1.44 /d here, 0.4 /d in the sister project.**
  `physics/cyclo_twin/sitl/ros2_hardware_bridge.py:94` and
  `precice_han_adapter.py:217` both set `mu_max = 0.06 /h`, i.e. **1.44 /d**.
  [symbioticfactory](https://github.com/xaviercallens/symbioticfactory) models
  the same organism at **0.4 /d**, citing a measured batch band of 0.344–0.84 /d.
  Both cannot be right for the same strain under the same conditions, and
  neither file cites the other.
* **The PINN surrogate is untrained and has nothing to train on**, because there
  are no CFD fields. The `.step`/`.stl` files are stubs, and the FreeCAD
  assembly macro will dutifully import them. `generate_cad.py` also shells out to
  a bare `python` rather than `sys.executable`, and each part script exports to a
  bare filename, so output lands wherever you ran it from.

---

## Run it yourself

Every command below was executed against this branch before it was written.
Python 3.11 was used.

```bash
git clone https://github.com/xaviercallens/OpenCycloInitiative.git
cd OpenCycloInitiative
python -m venv .venv && . .venv/bin/activate
```

### The control system — 64 tests

The Adafruit/Blinka packages in `requirements.txt` need real I²C hardware and
pull a large tree; the modules that use them guard their imports, so install the
rest (this is what CI does):

```bash
pip install "opencv-python-headless>=4.8.0,<5.0" "numpy>=1.24.0,<2.0" \
            "simple-pid>=2.0.0,<3.0" "pytest>=7.4.0" "pytest-asyncio>=0.21.0"
cd software/opencyclo_os && PYTHONPATH=$PWD pytest tests -q   # 64 passed
```

### The digital twin — 33 tests

```bash
pip install -r physics/cyclo_twin/requirements.txt
cd physics/cyclo_twin && PYTHONPATH=$PWD pytest tests -q      # 33 passed
```

### The planetary model — 36 tests, and the result above

```bash
pip install -r physics/cyclo_earth/requirements.txt
cd physics/cyclo_earth && PYTHONPATH=$PWD pytest tests -q     # 36 passed
PYTHONPATH=$PWD python cyclo_earth.py                         # prints the 2041 counterfactual
```

### The claims guard — 12 checks

```bash
python scripts/check_claims.py                                # all 12 passed
```

**133 tests in total.** None of them touch hardware, OpenFOAM, Blender or a
trained model, because none of those exist here.

### What will not run

* **CFD.** `physics/openfoam/` has no mesh and no geometry. `blockMesh` has
  nothing to mesh.
* **CAD.** The `cadquery` scripts are real but have never been run; the tracked
  outputs are stubs. `pip install cadquery` and run them yourself to get
  geometry.

---

## Open questions for the maintainer

Decisions, not contributor tasks. Each is filed as an issue.

* **Frame or vessel?** The derived 1,000 L vessel is OD 702.8 × 2731.1 mm; the
  chassis in `CV_SMU1000_Master.py` is 800 × 800 × 2000 mm. The vessel overhangs
  by 731 mm. Either the frame grows, or the SMU is not 1,000 L. Both are
  defensible; neither is a contributor's call.
* **The `v1.0.0` tag.** It exists on `origin` while `RELEASE_v1.0.0.md` says it
  does not, and the release it marks was withdrawn. Delete the tag, or correct
  the sentence.
* **What replaces the 3,000 s⁻¹ shear criterion** — a measurement, a citation
  for *Chlorella vulgaris* specifically, or an explicit "unknown" that blocks
  the pump sizing.

---

## How to contribute

Read [CONTRIBUTING.md](CONTRIBUTING.md), then [SAFETY.md](SAFETY.md), then
[SECURITY.md](SECURITY.md) if you have found a safety problem that should not be
filed in public.

The most useful contributions here, in order:

1. **Add the citations.** Zero DOIs across 84 documents and source files. Every
   correlation, threshold and strain claim in this repository is currently
   unverifiable by a reader. Pick one document, find the references it is
   leaning on, add resolvable DOIs — and **open an issue for any claim whose
   source you cannot find**, because that is the more valuable half of the job.
2. **A physical measurement.** Shear tolerance for *Chlorella vulgaris* UTEX
   2714, kLa for the nanobubble sparger, or anything else this project asserts
   without having measured. Use the measurement-result issue template, and
   report results that *contradict* the design — those are worth more.
3. **Make the CAD scripts produce real geometry** and replace the stubs, which
   is the precondition for CFD, for the PINN, and for OQ-1.
4. **Find another claim this repository cannot support.** File it with the file,
   the line and the arithmetic, and add a check to `scripts/check_claims.py` so
   it cannot come back. A refutation is a contribution here.

Please do not open a PR that claims a result the code in it does not produce.

---

## 📁 Repository Structure

```
OpenCycloInitiative/CV-PBR-V1/
├── docs/                          # Technical specifications & documentation
│   └── technical_specifications.md
├── hardware/                      # CAD & mechanical engineering files
│   └── cad/
│       ├── README.md
│       ├── CV_SMU1000_Master.step         # Master assembly (1000L SMU)
│       ├── 01_Polycarbonate_Vessel.step   # Main PBR cylinder
│       ├── 02_Hydro_Base_60deg.step       # Cyclo-Vortex base cone (316L SS)
│       ├── 03_Top_Manifold.step           # Top light & sensor manifold
│       └── 04_Hydrocyclone_Harvester.stl  # 3D-printed hydrocyclone
├── software/                      # Python control system (OpenCyclo OS)
│   └── opencyclo_os/
│       ├── main_loop.py           # Core async orchestrator / state-machine
│       ├── vision_density.py      # YOLOv8 computer vision soft sensor
│       ├── ph_stat_co2.py         # Carbon dosing PID controller
│       ├── led_pwm_sync.py        # Flashing light effect sync
│       ├── config.py              # System-wide configuration & constants
│       └── requirements.txt       # Python dependencies
├── physics/                       # CFD simulation (OpenFOAM v2312)
│   ├── openfoam/                  # Base OpenFOAM case
│   ├── cyclo_twin/                # Digital Twin (SITL, Han model, VDB rendering)
│   └── cyclo_earth/               # Planetary Symbiosis Simulator
└── wetware/                       # Biological SOPs & protocols
    └── protocols/
        ├── SOP-101_Media_Formulation.md
        ├── SOP-102_Strain_Inoculation.md
        ├── SOP-103_Turbidostat_Harvesting.md
        └── SOP-104_Contamination_Biosecurity.md
```

---

## 🚀 Quick Start

The commands that **actually run** are in [Run it yourself](#run-it-yourself)
above. They are not duplicated here, so there is only one copy to keep correct.

### Hardware
[`hardware/cad/README.md`](hardware/cad/README.md) has the machining and
printing notes — read its warning first: **every tracked `.step` and `.stl` file
is an empty stub.** To get real geometry you must `pip install cadquery` and run
the part scripts yourself.

### Software (Python Control OS)
```bash
pip install -r software/opencyclo_os/requirements.txt
python software/opencyclo_os/main_loop.py
```
Python 3.10+, intended for a Jetson Nano or Raspberry Pi 5. **It has never been
connected to hardware.** Read [SAFETY.md](SAFETY.md) before it drives a
solenoid, a pump or a heater: the interlocks in this software are not a safety
device.

### CFD Simulation
**There is no case here that can start.** `physics/openfoam/` has no mesh and no
geometry, and carries fields for only one of its two declared phases, so
`blockMesh` has nothing to mesh. Building a runnable case is open work — see
[How to contribute](#how-to-contribute). The intended toolchain is OpenFOAM
v2312 with `reactingMultiphaseEulerFoam`.

---

## ⚡ Key Technologies

| Layer | Technology | Purpose |
|---|---|---|
| **Hardware** | 316L SS + UV-PC + Delrin | Biocompatible, corrosion-resistant structure |
| **Hydrodynamics** | Rankine Vortex (Cyclonic) | Zero dead-zones, passive cell suspension |
| **Gas Delivery** | Nanobubble Sparger | Improved gas-liquid mass transfer (efficiency unmeasured) |
| **Harvesting** | Hydrocyclone (Rietema) | Passive centrifugal concentration |
| **Control OS** | Python `asyncio` on Jetson Nano | Edge AI, real-time PID control |
| **Soft Sensor** | YOLOv8 INT8 + OpenCV | Non-invasive biomass density estimation |
| **CFD** | OpenFOAM `reactingMultiphaseEulerFoam` | Intended for fluid mechanics validation — **no case runs yet** |
| **Digital Twin** | NVIDIA Modulus + Han ODE | PINN surrogate (untrained — no CFD fields to train on) + photosynthetic model |
| **Cyclo-Earth** | One-box carbon bookkeeping + PSC fluxes | Planetary CO₂ drawdown estimate (**not** Hector: no impulse response, no ocean chemistry). The fleet's flux is NET of the electricity its lighting burns, so it carries a sign: at published reactor parameters it is **negative on every real grid**, dedicated PV included — see `physics/cyclo_earth/reactor_performance.py` |
| **Biology** | *Chlorella vulgaris* UTEX 2714 | High shear-tolerant production strain |

---

## 📜 Licensing

- **Hardware** (CAD files, schematics): [CERN Open Hardware Licence v2 - Strongly Reciprocal (CERN-OHL-S)](https://ohwr.org/cern_ohl_s_v2.txt)
- **Software** (Python scripts, firmware): [MIT License](LICENSE-SOFTWARE)
- **Wetware** (Biological protocols, SOPs): [Open Material Transfer Agreement (OpenMTA)](https://www.addgene.org/open-mta/)

---

## 🤝 Contributing

This project is open to engineers, microbiologists, software developers, and sustainability advocates. Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) before submitting pull requests.

---

*Part of the OpenCyclo Initiative — Democratizing algae biotechnology for food, fuel, and carbon capture.*
