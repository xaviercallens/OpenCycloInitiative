"""
Tests for the CAD build and its verification.

The cases that need cadquery skip where it is absent, so CI without the heavy
OpenCascade dependency still runs the arithmetic and the registry guards. The
geometry cases were run with cadquery 2.x installed and all five parts built.
"""

import importlib.util
import math
import os
import sys
from pathlib import Path

import pytest

CAD_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CAD_DIR))

import build_all  # noqa: E402


# ──────────────────────────────────────────────
# Guards that need no CAD kernel
# ──────────────────────────────────────────────

def test_every_part_script_is_registered():
    """A part script nobody builds is how the stubs survived in the first place."""
    on_disk = {p.name for p in CAD_DIR.glob("*.py")
               if p.name != "build_all.py"}
    registered = {script for script, _fn, _fmt in build_all.PARTS}
    assert on_disk == registered, (
        f"unregistered: {on_disk - registered}; "
        f"registered but missing: {registered - on_disk}")


def test_the_size_floor_rejects_the_tracked_stubs():
    """Every tracked artefact is an lfs pointer to a 246-byte object.

    The floor exists to stop a placeholder passing as an export, so it must
    sit above the stub size by a wide margin.
    """
    assert build_all.MIN_PLAUSIBLE_ARTEFACT_BYTES > 246 * 4


def test_part_formats_are_the_ones_the_readme_promises():
    formats = {fmt for _s, _b, fmt in build_all.PARTS}
    assert formats <= {"step", "stl"}
    by_script = {s: f for s, _b, f in build_all.PARTS}
    assert by_script["04_Hydrocyclone_Harvester.py"] == "stl"
    assert by_script["01_Polycarbonate_Vessel.py"] == "step"


def test_vessel_analytic_volume_is_the_annulus_formula():
    """Checked against arithmetic done independently of the function."""

    class FakeModule:
        OD = 300.0
        ID = 290.0
        LENGTH = 1200.0

    expected = math.pi * (150.0 ** 2 - 145.0 ** 2) * 1200.0 / 1e3
    assert build_all.vessel_analytic_material_cm3(FakeModule) == pytest.approx(
        expected)
    # 5,560.6 cm^3, i.e. 5.56 litres of polycarbonate.
    assert build_all.vessel_analytic_material_cm3(FakeModule) == pytest.approx(
        5560.6, abs=0.5)


def test_analytic_volume_scales_as_the_geometry_does():
    class Base:
        OD, ID, LENGTH = 300.0, 290.0, 1200.0

    class Twice(Base):
        LENGTH = 2400.0

    assert build_all.vessel_analytic_material_cm3(Twice) == pytest.approx(
        2.0 * build_all.vessel_analytic_material_cm3(Base))


def test_load_part_raises_for_a_missing_script():
    with pytest.raises(Exception):
        build_all.load_part(CAD_DIR / "99_Does_Not_Exist.py")


# ──────────────────────────────────────────────
# Geometry: needs cadquery
# ──────────────────────────────────────────────

#: Skip only the geometry cases where cadquery is absent, so the arithmetic
#: and registry guards above still run in a CI image without OpenCascade.
needs_cadquery = pytest.mark.skipif(
    importlib.util.find_spec("cadquery") is None,
    reason="cadquery/OpenCascade not installed in this environment")


@needs_cadquery
@pytest.mark.parametrize("script,builder,fmt", build_all.PARTS)
def test_every_part_builds_and_exports(script, builder, fmt, tmp_path):
    """The whole point: these scripts must actually run.

    Before the chamfer fix, 01_Polycarbonate_Vessel.py raised a TypeError here.
    """
    record = build_all.build_part(CAD_DIR, script, builder, fmt, tmp_path)
    assert record["bytes"] >= build_all.MIN_PLAUSIBLE_ARTEFACT_BYTES
    assert record["volume_cm3"] > 0
    assert (tmp_path / record["artefact"]).exists()


@needs_cadquery
def test_the_vessel_builds_a_valid_closed_solid(tmp_path):
    """Regression on the exact defect: chamfer(0.5, edges) was a TypeError."""
    module = build_all.load_part(CAD_DIR / "01_Polycarbonate_Vessel.py")
    result = module.build_vessel()
    assert result.val().isValid()


@needs_cadquery
def test_the_exported_vessel_matches_its_own_parameters(tmp_path):
    """Measured volume against arithmetic -- what makes the export credible.

    The chamfers must remove a little material and only a little: the export
    should land just below the analytic annulus, not above it.
    """
    record = build_all.build_part(
        CAD_DIR, "01_Polycarbonate_Vessel.py", "build_vessel", "step", tmp_path)
    measured = record["volume_cm3"]
    analytic = record["analytic_cm3"]
    assert measured < analytic
    assert measured > 0.98 * analytic


@needs_cadquery
def test_the_exported_vessel_is_far_larger_than_the_tracked_stub(tmp_path):
    record = build_all.build_part(
        CAD_DIR, "01_Polycarbonate_Vessel.py", "build_vessel", "step", tmp_path)
    assert record["bytes"] > 10_000


@needs_cadquery
def test_verify_solid_rejects_a_shape_that_is_not_solid():
    """A sketch must not export as a part, even though OCCT gives it a volume.

    This case caught a real hole in the verifier. A circle on a workplane is a
    Wire; OCCT reports Volume() = 62.83 for a 10 mm circle, which is its
    CIRCUMFERENCE, not any material. The first version of verify_solid checked
    only validity and positivity, so it accepted the wire and would have
    exported a sketch as a part. The shape type is now checked first.
    """
    import cadquery as cq
    wire = cq.Workplane("XY").circle(10.0)
    assert wire.val().ShapeType() == "Wire"
    assert wire.val().Volume() > 0        # the trap: positive but meaningless
    with pytest.raises(build_all.BuildFailure, match="not a solid"):
        build_all.verify_solid(wire, "a bare sketch")


@needs_cadquery
def test_verify_solid_accepts_a_real_solid():
    import cadquery as cq
    solid = cq.Workplane("XY").circle(10.0).extrude(5.0)
    volume = build_all.verify_solid(solid, "a cylinder")
    assert volume == pytest.approx(math.pi * 100.0 * 5.0 / 1e3)


@needs_cadquery
def test_build_part_refuses_an_unknown_builder(tmp_path):
    with pytest.raises(build_all.BuildFailure):
        build_all.build_part(
            CAD_DIR, "01_Polycarbonate_Vessel.py", "build_nothing", "step",
            tmp_path)


@needs_cadquery
def test_the_vessel_capacity_is_reported_and_is_not_the_labelled_volume(
        tmp_path):
    """The build reports capacity so a label cannot quietly contradict it.

    On the dimensions in this branch the vessel holds 79.3 L while the project
    calls it the 1,000 L SMU. This test does not assert that 79.3 L is
    correct -- it is not -- only that the build MEASURES and REPORTS the
    capacity, so the discrepancy is visible rather than buried in a binary.
    """
    record = build_all.build_part(
        CAD_DIR, "01_Polycarbonate_Vessel.py", "build_vessel", "step", tmp_path)
    assert "internal_capacity_l" in record
    assert record["internal_capacity_l"] > 0
