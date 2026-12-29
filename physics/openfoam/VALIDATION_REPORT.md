# 🧪 OpenCyclo Initiative — Validation Report

> **Phase 8 Integration & Validation**
> Documenting the compliance of the OpenCyclo `CV-PBR-V1` with biological,
> mechanical, and software thresholds.
> Last updated: 2026-12-27

> [!CAUTION]
> **This report previously claimed results that nothing in this repository
> produced.** It is corrected below. Nothing here has been built, no CFD
> simulation has been run, and the prototype is **not** cleared for physical
> construction. The claims withdrawn on 2026-12-27 are listed at the end, so
> that anyone who read the earlier version can see exactly what changed.

---

## 🌊 1. CFD Hydrodynamic Validation [CFD-07, INT-1, INT-2]
**Status:** ❌ NOT RUN — no OpenFOAM case in this repository can start

* **Mesh Independence:** Not performed. There is no mesh. `snappyHexMeshDict`
  (in `physics/cyclo_twin/system/`) refers to `vessel.stl` as a
  `triSurfaceMesh` and `constant/triSurface/` does not exist, so
  `snappyHexMesh` fails before meshing. No cell count, no boundary-layer
  resolution and no y⁺ figure has been measured.
* **Shear rate (G_max):** **OQ-5 is open.** No simulation has resolved a shear
  field in this geometry. `constant/phaseProperties` declares
  `phases (water gas)` while `0/` contains fields for water only, so
  `reactingMultiphaseEulerFoam` cannot initialise. The threshold itself — a
  figure near 3,000 s⁻¹ for *Chlorella vulgaris* lysis — also needs a citation
  this repository does not carry, and a statement of whether it applies to an
  instantaneous peak or to accumulated exposure.
* **Angular velocity (Phase-Lock Sync):** **OQ-4 is open.** No coefficient has
  been derived and none has been fed into `led_pwm_sync.py`. That module says
  so itself, at lines 137–150: the relationship "must be derived from CFD
  simulation (see OQ-4)" and what it uses is "a simple linear scaling … as a
  placeholder", with `base_pump_freq = 50.0` hard-coded.

See [README.md](README.md) for what a real validation of OQ-5 would require.

## 🐍 2. Software Control Loop Validation [INT-3]
**Status:** ⚠️ PARTIAL — tested against stubs, never against hardware

* **State Machine Integrity:** `main_loop.py` transitions across `NURSERY` ➔
  `LOGARITHMIC_GROWTH` ➔ `STEADY_STATE_TURBIDOSTAT` under
  `SimplifiedPhysicsModel`. This is a unit-test result, not a bench test:
  there is no bench. No ROS 2 bridge has been run against a reactor.
* **Resilience:** The atomic JSON state saving is exercised by unit tests.
  "Repeated simulated SIGKILL (power loss) events" overstates it — the tests
  write and re-read state; they do not kill a running process, and a power
  loss on real hardware also leaves actuators in an undefined position, which
  nothing here addresses.
* **pH-Stat Stability:** **The claim was false in a way that mattered.** The
  industrial PID was wired the wrong way round: it shut the CO₂ valve when the
  culture was too alkaline and opened it when the culture was already too
  acidic. No titration, mocked or otherwise, could have held pH 6.8 ± 0.1 with
  that sign. Corrected in the pH control group; see `SAFETY.md`, and note that
  the software interlocks there are **not a safety device**.

## 👁️ 3. Computer Vision Soft-Sensor [INT-4, INT-5]
**Status:** ⚠️ PENDING WET-RUN CALIBRATION

* **Optical Density (OD):** The OpenCV HSV and Green/Red ratio logic runs.
  `config.py` ships `density_poly_coeffs=(0.0, 1.0, 0.0)` — an identity
  polynomial — so the reported "g/L" is the raw ratio, and the automated
  harvest in `main_loop.py` fires on it. Centrifuge dry-weight calibration is
  required before that number means anything.
* **Biosecurity (YOLOv8):** **The synthetic labels are random numbers.**
  `render_vdb.py:326-332` writes each bounding box from
  `random.uniform(-0.3, 0.3)` with the comment "would need proper 3D→2D
  projection". The boxes bear no relation to where the contaminants were
  rendered, so a detector trained on this dataset learns noise. **OQ-2 is
  blocked on the projection, not on the domain gap.**

## 🧫 4. Hardware & Wetware Full Integration [INT-6, INT-7]
**Status:** ❌ BLOCKED — there is no hardware and the CAD is unbuilt

* **Turbidostat Harvest:** The GPIO valve logic runs in software. "Actuates
  perfectly in SIL" describes a test with no valve in it.
* **SOP Protocols:** Cannot proceed. The `.step` and `.stl` files in
  `hardware/cad/` are **stubs** — a STEP header with no geometry, and an STL
  with a single degenerate facet — so there is nothing to machine. See
  `hardware/cad/README.md`.

---

### Conclusion

`CV-PBR-V1` is an unbuilt design with a control system that has never been
connected to hardware. Its central physical claim — that the vortex is gentle
enough not to lyse the culture — is **unverified**, because the simulation that
was said to verify it does not exist in this repository and cannot be run from
what is here.

The prototype is **not** cleared for physical construction. Before a wet run:

1. Produce real CAD geometry and a watertight `vessel.stl` (OQ-1).
2. Build a complete, runnable OpenFOAM case and settle OQ-5 and OQ-4.
3. Fix the synthetic-label projection before training anything (OQ-2).
4. Calibrate the density soft sensor. Automated harvest is now BLOCKED in
   code until it is: `main_loop._density_may_actuate` refuses to actuate on
   an uncalibrated sensor, because with the shipped placeholder coefficients
   the polynomial is the identity and the "g/L" reading is a green/red colour
   ratio. A ratio of 2.0 is reachable by a dense culture and the trigger is
   2.0 g/L, so the valve could open at a true density nobody had measured.
   An operator can still override, explicitly and with a logged warning.
5. Read `SAFETY.md` and fit the hardware protections it lists. The software
   interlocks cannot substitute for a normally-closed solenoid, mechanical
   pressure relief, and an independent pH alarm.

### Claims withdrawn on 2026-12-27

| Claim | Why it was withdrawn |
|---|---|
| CFD "✅ PASSED (Virtual Simulation)" | No case in this repository can start |
| "~3 million hexahedral cells demonstrated stable k_L a" | No mesh exists |
| "achieved y⁺ < 1 along the polycarbonate walls" | Never measured |
| "peak shear stress of 1,240 s⁻¹" | Not produced here; also a shear *rate*, not a stress |
| OQ-4 coefficient "was fed back into `led_pwm_sync.py`" | That file still calls its value a placeholder |
| pH-stat "capable of maintaining pH 6.8 ± 0.1" | The control loop's sign was inverted |
| "repeated simulated SIGKILL (power loss) events" | Unit tests, not killed processes |
| Synthetic pipeline "capable of producing bounding boxes" | The boxes are randomly placed |
| "demonstrate **Total Feasibility**" | Not demonstrated |
| "cleared for physical construction and the 7-Day Alpha Node Wet-Run" | Not cleared |
