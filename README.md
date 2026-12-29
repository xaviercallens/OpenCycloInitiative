# 🌿 OpenCyclo Initiative — CV-PBR-V1

**Open-Source Cyclo-Vortex Algae Photobioreactor System**

[![License: CERN-OHL-S](https://img.shields.io/badge/Hardware-CERN--OHL--S-blue)](https://ohwr.org/cern_ohl_s_v2.txt)
[![License: MIT](https://img.shields.io/badge/Software-MIT-green)](LICENSE-SOFTWARE)
[![License: OpenMTA](https://img.shields.io/badge/Wetware-OpenMTA-orange)](https://www.addgene.org/open-mta/)

> A fully open-source, AI-driven 1,000-Liter Standard Modular Unit (SMU-1000) for continuous, high-density algae cultivation using Cyclo-Vortex hydrodynamics and nanobubble gas delivery.

> [!WARNING]
> **Nothing here has been built or run on hardware.** This is a design and a
> control system, not a validated product. Before connecting any of it to a
> vessel, a gas supply or a pump, read **[SAFETY.md](SAFETY.md)** — in
> particular, the interlocks in this software are **not a safety device** and
> cannot replace a normally-closed solenoid, a pressure relief, and an
> independent pH alarm.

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

### Hardware
See [`hardware/cad/README.md`](hardware/cad/README.md) for machining and 3D printing instructions.

### Software (Python Control OS)
```bash
# Install dependencies (Python 3.10+, on Jetson Nano or Raspberry Pi 5)
pip install -r software/opencyclo_os/requirements.txt

# Launch the control daemon
python software/opencyclo_os/main_loop.py
```

### CFD Simulation
```bash
# Requires OpenFOAM v2312
cd physics/openfoam
blockMesh && snappyHexMesh -overwrite
reactingMultiphaseEulerFoam
paraFoam  # Visualize results
```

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
