# 🌊 OpenFOAM Physics Simulation — NOT YET RUNNABLE

> [!CAUTION]
> **No CFD simulation of this reactor has been run.** This directory contains
> no OpenFOAM case. The figures previously presented here as results — a
> 1,240 s⁻¹ peak shear rate, a 3-million-cell mesh-independence study,
> y⁺ < 1 at the walls — were not produced by anything in this repository, and
> nothing here can reproduce them. See
> [VALIDATION_REPORT.md](VALIDATION_REPORT.md).

## What is actually here

Nothing but this README, the validation report and a `.gitkeep`. The
repository's own Quick Start says:

```bash
cd physics/openfoam && blockMesh && snappyHexMesh -overwrite && reactingMultiphaseEulerFoam
```

That cannot work: there is no `system/`, no `constant/` and no `0/` directory
in this folder.

## Where the dictionaries are, and why they do not run either

A partial case lives one directory up, in `physics/cyclo_twin/`:

```
physics/cyclo_twin/system/     blockMeshDict, snappyHexMeshDict, controlDict,
                               fvSchemes, fvSolution, decomposeParDict
physics/cyclo_twin/constant/   g, phaseProperties, radiationProperties,
                               turbulenceProperties.water
physics/cyclo_twin/0/          U.water, alpha.water, k.water, omega.water, p_rgh
```

Two things stop it from starting:

1. **No geometry.** `snappyHexMeshDict` refers to `vessel.stl` as a
   `triSurfaceMesh`, and `constant/triSurface/` does not exist. Without it
   `snappyHexMesh` fails immediately, so there is no mesh.

2. **Only one phase has fields.** `constant/phaseProperties` declares
   `phases (water gas)`, but `0/` holds fields for water alone — there is no
   `alpha.gas`, no `U.gas`, no `k.gas` or `omega.gas`, and no temperature
   field for either phase. `reactingMultiphaseEulerFoam` cannot initialise a
   two-phase case from that.

## What a real CFD validation of OQ-5 would require

- A watertight `vessel.stl` of the internal volume, generated from the CAD in
  `hardware/cad/` once those scripts produce real geometry — today they
  produce stubs, see `hardware/cad/README.md`.
- A complete `0/` for both phases, with inlet and wall conditions for the
  tangential inlets and the sparger.
- A mesh-independence study across at least three refinement levels, reported
  with the quantity it was judged on.
- Wall treatment consistent with the turbulence model, with the achieved y⁺
  reported rather than asserted.
- A defensible shear metric. The quantity reported before was a shear **rate**
  in s⁻¹ described as a shear **stress**; the *Chlorella* lysis threshold it
  was compared against needs its own citation, and the comparison needs to say
  whether it is an instantaneous peak, a time average, or exposure-weighted.
- The solver, version and decomposition actually used, so the run can be
  repeated.

Until that exists, **OQ-5 is open** and the shear constraint on this design is
unverified.
