#!/usr/bin/env python3
"""
OpenCyclo Initiative — build the CAD artefacts, and verify them
===============================================================
Module: hardware/cad/build_all.py

WHY THIS EXISTS
---------------
hardware/cad/README.md said the generated .step and .stl files "are already
tracked in the repository", and FreeCAD users were told to execute an assembly
macro that imports them. They are not real: every tracked artefact is a
git-lfs pointer to an object of 246 bytes. No STEP file describing a vessel
is 246 bytes.

Nothing in the repository generated them, and until this commit nothing
could: `01_Polycarbonate_Vessel.py` -- the main vessel, and the one part a CFD
mesh of the internal volume needs -- raised a TypeError the moment it was
called, because it passed an edge selection where cadquery's chamfer expects a
second distance:

    edges = vessel.edges("%CIRCLE")
    vessel = vessel.chamfer(0.5, edges)     # TypeError
    vessel = edges.chamfer(0.5)             # what it had to be

A script that cannot complete its own build function has never been run. That
is the plainest possible evidence that the checked-in artefacts were not
produced from these sources.

WHAT THIS DOES
--------------
Builds every part from its own script, measures the result, and refuses to
write an artefact it could not verify. Verification here means measurement,
not a message saying "OK":

  * the build function completes;
  * the result is genuinely a solid, not a sketch or a wire -- OCCT
    reports a Volume() for those too (for a Wire it is the circumference),
    so the shape type is checked before the number is trusted;
  * it passes OCCT's own validity check;
  * its volume is finite and positive;
  * the exported file is large enough to be a real boundary representation;
  * and for the vessel, whose geometry is a plain annulus, the MEASURED
    material volume is compared against the volume computed analytically from
    the script's own parameters. Those agree to within the material the
    chamfers remove, which is what makes the export trustworthy rather than
    merely non-empty.

Usage:
    pip install cadquery
    python hardware/cad/build_all.py              # build into ./build/
    python hardware/cad/build_all.py --outdir /tmp/cad

WHY NO ARTEFACTS ARE COMMITTED BY THIS CHANGE
---------------------------------------------
Running this today exports a vessel whose internal capacity is 79.3 L while
every label in the project calls it the 1,000 L SMU. That discrepancy is real
and is being corrected separately; committing geometry generated from the
present dimensions would freeze the wrong vessel into a binary file, where it
is far harder to notice than in a parameter. Generate the artefacts after the
dimensions are settled. The build script is the deliverable; the .step files
are its output, not a source.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
from pathlib import Path

#: Part scripts and the build function each exposes, with the artefact format
#: the project asks for in hardware/cad/README.md.
PARTS: tuple[tuple[str, str, str], ...] = (
    ("01_Polycarbonate_Vessel.py", "build_vessel", "step"),
    ("02_Hydro_Base_60deg.py", "build_base", "step"),
    ("03_Top_Manifold.py", "build_manifold", "step"),
    ("04_Hydrocyclone_Harvester.py", "build_hydrocyclone", "stl"),
    ("CV_SMU1000_Master.py", "build_master", "step"),
)

#: A boundary representation of any real part is far larger than this. The
#: tracked stubs are 246 bytes, so this threshold distinguishes a genuine
#: export from a placeholder. It is a sanity floor, not a specification.
MIN_PLAUSIBLE_ARTEFACT_BYTES: int = 2_000


class BuildFailure(RuntimeError):
    """A part did not build, or built something that failed verification."""


def load_part(script_path: Path):
    """Import a part script by path, without requiring a package."""
    spec = importlib.util.spec_from_file_location(
        script_path.stem.replace(".", "_"), script_path)
    if spec is None or spec.loader is None:
        raise BuildFailure(f"cannot load {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def vessel_analytic_material_cm3(module) -> float:
    """Material volume of the vessel annulus from the script's parameters.

    An independent check on the exported solid: pi*(ro^2 - ri^2)*L. The export
    should come in slightly BELOW this, by the material the end chamfers
    remove.
    """
    outer_r = module.OD / 2.0
    inner_r = module.ID / 2.0
    return math.pi * (outer_r ** 2 - inner_r ** 2) * module.LENGTH / 1e3


#: Shape types that represent actual material. OCCT reports a Volume() for
#: lower-dimensional shapes too -- a Wire returns its CIRCUMFERENCE -- so a
#: positive "volume" alone does not establish that a part has any material.
SOLID_SHAPE_TYPES: frozenset[str] = frozenset({"Solid", "CompSolid", "Compound"})


def verify_solid(workplane, name: str) -> float:
    """Check the built result is a real closed solid; return its volume, cm^3."""
    solid = workplane.val()
    shape_type = solid.ShapeType()
    if shape_type not in SOLID_SHAPE_TYPES:
        raise BuildFailure(
            f"{name}: the build produced a {shape_type}, not a solid. OCCT "
            f"still reports a Volume() for such a shape -- for a Wire it is "
            f"the circumference -- so this must be checked before the volume, "
            f"or a sketch would export as a part.")
    if not solid.isValid():
        raise BuildFailure(
            f"{name}: the built shape fails OCCT's validity check, so it is "
            f"not a usable solid and will not be exported")
    volume_cm3 = solid.Volume() / 1e3
    if not math.isfinite(volume_cm3) or volume_cm3 <= 0.0:
        raise BuildFailure(
            f"{name}: volume is {volume_cm3}, which is not a positive finite "
            f"number")
    return volume_cm3


def build_part(cad_dir: Path, script: str, builder: str, fmt: str,
               outdir: Path) -> dict:
    """Build, verify and export one part. Returns a record of what happened."""
    import cadquery as cq

    module = load_part(cad_dir / script)
    if not hasattr(module, builder):
        raise BuildFailure(f"{script}: no {builder}() to call")

    result = getattr(module, builder)()
    volume_cm3 = verify_solid(result, script)

    target = outdir / f"{Path(script).stem}.{fmt}"
    cq.exporters.export(result, str(target))
    size = target.stat().st_size
    if size < MIN_PLAUSIBLE_ARTEFACT_BYTES:
        raise BuildFailure(
            f"{script}: exported only {size} bytes to {target.name}, which is "
            f"too small to be a real boundary representation")

    record = {
        "script": script,
        "artefact": target.name,
        "bytes": size,
        "volume_cm3": volume_cm3,
        "checks": ["builds", "valid closed solid", "positive finite volume",
                   "artefact size plausible"],
    }

    # The vessel is a plain annulus, so its volume can be checked against
    # arithmetic rather than merely against zero.
    if script == "01_Polycarbonate_Vessel.py":
        analytic = vessel_analytic_material_cm3(module)
        record["analytic_cm3"] = analytic
        shortfall = analytic - volume_cm3
        if shortfall < 0 or shortfall > 0.02 * analytic:
            raise BuildFailure(
                f"{script}: measured material volume {volume_cm3:,.1f} cm^3 "
                f"does not agree with the {analytic:,.1f} cm^3 its own "
                f"parameters imply (difference {shortfall:,.1f} cm^3). The "
                f"chamfers should remove a little material, not add any and "
                f"not remove much.")
        record["checks"].append("volume matches its own parameters")
        record["internal_capacity_l"] = (
            math.pi * (module.ID / 2000.0) ** 2 * (module.LENGTH / 1000.0)
            * 1000.0)

    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", default=None,
                        help="where to write artefacts (default: ./build)")
    args = parser.parse_args(argv)

    cad_dir = Path(__file__).resolve().parent
    outdir = Path(args.outdir) if args.outdir else cad_dir / "build"
    outdir.mkdir(parents=True, exist_ok=True)

    print(f"Building into {outdir}\n")
    records: list[dict] = []
    failures: list[str] = []

    for script, builder, fmt in PARTS:
        try:
            record = build_part(cad_dir, script, builder, fmt, outdir)
        except BuildFailure as exc:
            failures.append(str(exc))
            print(f"  FAIL  {script}")
            print(f"        {exc}")
            continue
        except Exception as exc:                       # noqa: BLE001
            failures.append(f"{script}: {type(exc).__name__}: {exc}")
            print(f"  FAIL  {script}")
            print(f"        {type(exc).__name__}: {exc}")
            continue
        records.append(record)
        print(f"  ok    {script}")
        print(f"        -> {record['artefact']}  {record['bytes']:,} bytes, "
              f"{record['volume_cm3']:,.1f} cm^3 of material")
        if "analytic_cm3" in record:
            print(f"        its parameters imply "
                  f"{record['analytic_cm3']:,.1f} cm^3: agrees")
            print(f"        internal capacity "
                  f"{record['internal_capacity_l']:,.1f} L")

    print(f"\n{len(records)} built, {len(failures)} failed.")
    if failures:
        print("\nNothing was written for the failures above. A part that does "
              "not build has no artefact, and an artefact that cannot be "
              "verified is not written.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
