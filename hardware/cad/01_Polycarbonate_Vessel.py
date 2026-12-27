"""
OpenCyclo Initiative — Main PBR Cylinder
========================================

Generates the 01_Polycarbonate_Vessel.step CAD file.

⚠️ This script has never been run to produce a usable STEP file. The file
checked in at hardware/cad/01_Polycarbonate_Vessel.step is a stub: see
hardware/cad/README.md.

── The volume error this file used to carry ───────────────────────────────

The previous revision hard-coded OD = 300 mm, wall = 5 mm, length = 1200 mm
and described the result as the "1000L SMU" vessel. Those dimensions give

    V = pi * (0.145 m)^2 * 1.200 m = 0.0793 m^3 = 79.3 litres

on an internal diameter of 290 mm -- about one twelfth of the 1,000 L that the
project's own name, its config.py INDUSTRIAL profile and its Cyclo-Earth fleet
model all assume. BOM.csv compounds it on a single line: "Main PBR Cylinder
1000L ... OD 300mm length 1200mm".

A 1,000 L vessel at 300 mm OD would need 14.1 m of cylinder, which is not a
vessel, so the diameter is what has to change. Dimensions are now DERIVED from
a target volume and a length-to-diameter ratio, and `internal_volume_l()` is
the single source of truth for what a given geometry holds. A label and a
geometry can no longer disagree without a test failing.

Specifications (SMU-1000):
- Material: UV-stabilized Polycarbonate
- Target internal volume: 1000 L
- Length/diameter ratio: 4.0 (vortex residence time, see OQ-1)
- Wall thickness: 10 mm — PLACEHOLDER, see the note below
- Ends: Flat machined for EPDM gasket mating
"""

import math

try:
    import cadquery as cq
except ImportError:  # pragma: no cover — cadquery is optional for the maths
    cq = None


# ──────────────────────────────────────────────
# Geometry
# ──────────────────────────────────────────────

def internal_volume_l(internal_diameter_mm: float, length_mm: float) -> float:
    """Internal volume of a plain cylinder, in litres.

    The only place this repository computes a vessel volume. Anything that
    states a capacity should state it from here.
    """
    radius_m = internal_diameter_mm / 2000.0
    length_m = length_mm / 1000.0
    return math.pi * radius_m ** 2 * length_m * 1000.0


def dimensions_for_volume(
    target_volume_l: float,
    length_over_diameter: float = 4.0,
    wall_thickness_mm: float = 10.0,
) -> tuple[float, float, float]:
    """Return (OD, ID, length) in mm for a target internal volume.

    Solves pi/4 * d^2 * (k*d) = V for the internal diameter, so the aspect
    ratio is honoured rather than the diameter being guessed and the length
    stretched to compensate.
    """
    volume_m3 = target_volume_l / 1000.0
    # V = pi/4 * d^2 * (k*d) = pi*k*d^3/4  ->  d = (4V / (pi*k))^(1/3)
    internal_d_m = (4.0 * volume_m3 / (math.pi * length_over_diameter)) ** (1.0 / 3.0)
    internal_d_mm = internal_d_m * 1000.0
    length_mm = internal_d_mm * length_over_diameter
    outer_d_mm = internal_d_mm + 2.0 * wall_thickness_mm
    return outer_d_mm, internal_d_mm, length_mm


# Target capacity. SMU-1000 means 1000 litres; config.py's INDUSTRIAL profile
# and cyclo_earth's volume_per_module_l both assume it.
TARGET_VOLUME_L = 1000.0
LENGTH_OVER_DIAMETER = 4.0

# Wall thickness: 5 mm was specified for a 300 mm tube. A ~700 mm polycarbonate
# cylinder under even a static head of culture needs more, and this figure is
# NOT derived from a stress calculation -- it is a placeholder pending the
# hoop-stress and creep analysis that polycarbonate at this diameter requires.
# Polycarbonate creeps under sustained load, so the design stress is well below
# the short-term yield stress. Do not build from this number.
WALL_THICKNESS = 10.0  # mm — PLACEHOLDER, not stress-derived

OD, ID, LENGTH = dimensions_for_volume(
    TARGET_VOLUME_L,
    length_over_diameter=LENGTH_OVER_DIAMETER,
    wall_thickness_mm=WALL_THICKNESS,
)

#: What the previous revision drew, kept so the discrepancy stays on record.
LEGACY_OD = 300.0
LEGACY_WALL = 5.0
LEGACY_LENGTH = 1200.0
LEGACY_VOLUME_L = internal_volume_l(LEGACY_OD - 2 * LEGACY_WALL, LEGACY_LENGTH)


def build_vessel():
    if cq is None:
        raise ImportError("cadquery is required to build the vessel geometry")
    # Create the main cylinder
    vessel = (cq.Workplane("XY")
              .circle(OD / 2.0)
              .circle(ID / 2.0)
              .extrude(LENGTH))

    # Add chamfers at the ends for O-ring/gasket seating
    # Selecting the outer edges of the top and bottom faces
    edges = vessel.edges("%CIRCLE")
    vessel = vessel.chamfer(0.5, edges)

    return vessel


if __name__ == "__main__":
    print("01_Polycarbonate_Vessel")
    print(f"  target volume      : {TARGET_VOLUME_L:.0f} L")
    print(f"  outer diameter     : {OD:.1f} mm")
    print(f"  internal diameter  : {ID:.1f} mm")
    print(f"  length             : {LENGTH:.1f} mm  (L/D = {LENGTH_OVER_DIAMETER})")
    print(f"  wall thickness     : {WALL_THICKNESS:.1f} mm  (PLACEHOLDER)")
    print(f"  internal volume    : {internal_volume_l(ID, LENGTH):.1f} L")
    print()
    print(f"  previous revision  : OD {LEGACY_OD:.0f} mm x {LEGACY_LENGTH:.0f} mm "
          f"= {LEGACY_VOLUME_L:.1f} L, labelled 1000 L")
    print()
    print("Generating 01_Polycarbonate_Vessel.step...")
    result = build_vessel()
    cq.exporters.export(result, "01_Polycarbonate_Vessel.step")
    print("Export complete.")
