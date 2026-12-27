# 🚀 OpenCyclo Initiative Release v1.0.0 

**Date:** February 20, 2026  
**License:** CERN-OHL-S v2 (Hardware), MIT (Software), OpenMTA (Wetware)  
**Status:** Design draft — unbuilt, unvalidated

> [!CAUTION]
> **These release notes were withdrawn on 2026-12-27.** They announced a
> "stable release" with "Status: Planetary Ready" and "Validation Complete".
> None of that was accurate: nothing in this project has been built, no CFD
> simulation has been run, the tracked CAD files are empty stubs, and the
> industrial pH control loop dosed CO₂ in the wrong direction. The corrections
> are listed at the end of this file.
>
> There is no git tag and no GitHub release for v1.0.0. This file is kept as a
> record of what was claimed, not as a release announcement.

The OpenCyclo Initiative has published a first complete **design** of the
CV-PBR-V1 photobioreactor: hardware drawings, an edge control system, a
biophysical digital twin and a web front end, under open licences. It is a
design and a codebase. It is not a validated platform, and it is not ready for
decentralized scaling or for construction.

## 🗂️ Component Documentation (v1.0.0)

We have generated comprehensive documentation for each fundamental pillar of the project. Please dive into the readmes below to understand how the system operates:

1. 💻 **[C.Y.C.L.O.S. OS](software/opencyclo_os/README.md):** The edge intelligence daemon (Jetson/RPi5) managing physical actuators via the `main_loop.py` state machine.
2. 🌊 **[CFD Hydrodynamics](physics/openfoam/README.md):** ❌ **Not run.** There
   is no OpenFOAM case in this repository that can start — no mesh, no
   geometry, and fields for only one of the two declared phases. Nothing proves
   $G_{max} \le 3000\,s^{-1}$; OQ-5 is open.
3. 🧫 **[Wetware Protocols](wetware/protocols/README.md):** The garage biology SOPs to manage strains, run the continuous turbidostat, and mitigate contamination via pH shock safely.
4. 🤖 **[Holographic HUD](software/hud/README.md):** The stunning WebSockets telemetry interface offering real-time situational awareness, YOLOv8 vision feeds, and Web Audio SFX over the physical reactor.
5. 🌍 **[Cyclo-Earth Web](software/cyclo_earth_web/README.md):** The Project
   Genesis landing page. Its climate projections rested on three unit errors
   (a GtCO₂ factor applied to GtC, a double-counted airborne fraction, and a
   per-hectare soil intensity applied to a global tonnage). Corrected, the
   model does not calculate a decade for "Net Zero" from the reactor grid: a
   fleet of 50 million 1000 L modules shifts atmospheric CO₂ by about 0.3 ppm
   by 2100.
6. ⚙️ **[Hardware CAD](hardware/cad/README.md):** Parametric `cadquery`
   scripts — but **every tracked `.step` and `.stl` file is an empty stub**
   (206-246 bytes; the master STEP is a header reading "Dummy STEP File"), and
   the "master assembly" places none of its sub-assemblies. OQ-1 is open and
   the FreeCAD macro imports stubs.

## ❌ Blockers: none of these were resolved
* **[INT-1 & INT-2 — NOT verified]** No mesh-independence study was performed,
  because there is no mesh. The RPM-to-LED-frequency relationship was never
  derived: `led_pwm_sync.py:137-150` still describes its own value as "a simple
  linear scaling … as a placeholder" pending OQ-4.
* **[INT-3 — partial]** The state machine is covered by unit tests against a
  stub physics model. There was no Software-in-the-Loop bench, and "100% of
  State Machine paths" was not measured.
* **[OQ-1 to OQ-6 — OPEN]** A material choice was made (Delrin for the
  manifold, OQ-6). The rest did not move to concrete numbers: OQ-1 has no real
  geometry, OQ-2's synthetic labels are randomly placed, OQ-3's PID gains are
  untuned and were wired backwards, OQ-4 has no coefficient, and OQ-5's shear
  threshold has neither a simulation nor a citation.

## 🔧 Building The Physical Reactor
**Do not build from this release.** There is no machinable geometry, the BOM
contradicts the drawings by a factor of twelve on the vessel, and the control
system has never been connected to hardware.

Read **[SAFETY.md](SAFETY.md)** first. A sealed polycarbonate vessel fed
compressed CO₂ is a pressure vessel in a room where CO₂ collects at floor
level, and the interlocks in this software are **not a safety device**.

[HARDWARE_PLAN.md](hardware/HARDWARE_PLAN.md) sets out the intended bill of
materials and assembly approach. Treat it as a plan, not as instructions.

---

## Corrections made on 2026-12-27

| Claimed here | Actual |
|---|---|
| "Status: Planetary Ready" | Unbuilt design draft |
| "stable release", "validation phases" concluded | Nothing validated, no tag or release exists |
| CFD proofs of $G_{max} \le 3000\,s^{-1}$ | No runnable CFD case; OQ-5 open |
| "INT-1 & INT-2 Passed" | No mesh, no derived coefficient |
| "OQ-1 to OQ-6 Resolved" | Five of six still open |
| "Fully parametric … resolving OQ-1" | Tracked CAD files are empty stubs |
| "the exact decade Earth hits Net Zero" | Rested on three unit errors; the fleet shifts CO₂ by ~0.3 ppm |
| "ready for decentralized scaling" | Not ready to build one |
