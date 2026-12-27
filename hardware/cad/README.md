# OpenCyclo Initiative — Hardware & CAD Specification

> [!CAUTION]
> **The `.step` and `.stl` files in this directory are empty placeholders, not
> geometry.** Every one is 206-246 bytes. `CV_SMU1000_Master.step` is 234
> bytes of UTF-16 reading
> `FILE_DESCRIPTION(('Dummy STEP File for CV_SMU1000_Master'),'2;1')` — a STEP
> header with no entities in it. `04_Hydrocyclone_Harvester.stl` is 206 bytes
> holding a single degenerate facet: normal `0 0 0`, one vertex at the origin.
>
> **Nothing here can be machined, printed or assembled.** The FreeCAD assembly
> macro below will import stubs. The `cadquery` scripts are real, but they have
> never been run to produce these files, and until they are, OQ-1 is **open**.

This directory holds the parametric scripts intended to generate the STEP and
STL files for the Cyclo-Vortex Open-Source Planetary Bioreactor. Nothing here
is ready to fabricate from: see above.

## Available CAD Generation Scripts

A code-to-cad modelling approach (via `cadquery`), intended to close the OQ-1
dimensional gaps with parameterised geometry that adapts to the final
volumetric requirement.

1. `CV_SMU1000_Master.py`: **Not an assembly.** It extrudes a hollow
   800 x 800 x 2000 mm box and places none of the sub-assemblies its docstring
   says it aggregates. A master assembly still has to be written.
2. `01_Polycarbonate_Vessel.py`: UV-stabilized extruded polycarbonate cylinder.
   Its dimensions were OD 300 mm x 1200 mm, which is **79.3 L**, not the 1000 L
   it was labelled — a twelvefold error that `BOM.csv` repeats on a single
   line. Corrected to derive its dimensions from the target volume.
3. `02_Hydro_Base_60deg.py`: Cyclone base cone in 316L SS with strictly calculated tangent inlets to resolve vortex cavitation issues.
4. `03_Top_Manifold.py`: Top manifold CNC porting. (Re: OQ-6 Material decision — we have settled on Delrin (POM-C) for superior machinability and thread retention compared to HDPE).
5. `04_Hydrocyclone_Harvester.py`: 100mm Rietema-proportioned SLA extraction cyclone.

### Accessing the Files (FreeCAD)
The `.step` and `.stl` files tracked here are **stubs** (see the warning at the
top). They are tracked through git-lfs, so a clone without `git lfs` installed
gives you pointer files rather than even the stubs. To get real geometry you
must install `cadquery` and run the scripts yourself — and note that
`generate_cad.py` shells out to a bare `python` rather than `sys.executable`,
while each part script exports to a bare filename, so the output lands in
whatever directory you ran it from, not in `hardware/cad/`.

**FreeCAD Assembly Macro (Recommended):**
Since the Planetary Bioreactor is composed of multiple high-tolerance parts, we've provided a FreeCAD native assembly macro:
1. Open **FreeCAD**
2. Go to **Macro > Macros...**
3. Select `Assemble_OpenCyclo.FCMacro` from the `hardware/cad/` directory and click **Execute**.
This will automatically import all STEP and STL files, color-code them according to their material specifications (e.g., Transparent Cyan for the Polycarbonate Vessel, Orange SLA for the Harvester), and set up the axometric view. You do NOT need to manually assemble them.

### Modifying the Source Files
Before adjusting the `cadquery` python scripts dynamically, install cadquery:

```bash
pip install cadquery
```

Run each python script directly to generate the `.step` or `.stl` file:
```bash
python 02_Hydro_Base_60deg.py
```

## Bill of Materials
Refer to `BOM.csv` in this directory for quantities and part numbers.

> [!WARNING]
> `BOM.csv` describes the main vessel as "Main PBR Cylinder 1000L ... OD 300mm
> length 1200mm" — a capacity and a geometry that contradict each other by a
> factor of twelve on the same line. The geometry has been corrected in
> `01_Polycarbonate_Vessel.py`; the BOM has not, because it is a git-lfs
> pointer and `.gitattributes` routes every `*.csv` through the lfs filter.
> Treat its quantities as unverified. "Fabrication readiness" is not a property
> this BOM has: no part of it has been quoted, sourced or built.

### Notice to Fabricators:
**Do not fabricate from this directory.** The tracked geometry is empty, the
wall thickness in `01_Polycarbonate_Vessel.py` is a placeholder that has not
been derived from a stress calculation, and the hydrodynamic claims the
geometry was said to satisfy have never been simulated — see
`physics/openfoam/VALIDATION_REPORT.md`.

The tangent angle on the 02 Hydro Base is described as defining the Rankine
vortex angular velocity. No simulation in this repository has established that
relationship (OQ-4 is open), so the instruction not to alter it rests on an
intention rather than a result.
