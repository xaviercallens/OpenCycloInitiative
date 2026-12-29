"""
CycloTwin — the 3D-to-2D projection the YOLO labels were missing
===============================================================
Module: physics/cyclo_twin/synthetic_vision/projection.py

WHY THIS EXISTS
---------------
`render_vdb.py` rendered contaminants at known world positions and then wrote
their bounding boxes like this:

    # For now, write placeholder bbox (would need proper 3D->2D projection)
    cx = 0.5 + random.uniform(-0.3, 0.3)
    cy = 0.5 + random.uniform(-0.3, 0.3)
    w = random.uniform(0.02, 0.08)
    h = random.uniform(0.01, 0.05)

The `contaminants` list carrying each rotifer's real x, y, z and scale was
passed into that function and never read. **Every label was a random number
uncorrelated with the image it annotated.** A detector trained on that learns
that rotifers are uniformly distributed noise, and fires anywhere.

This module is the projection that was missing. It is deliberately pure
geometry with no Blender dependency, so it can be tested without a renderer --
which is also why the gap survived: nothing could exercise the old code
outside Blender.

THE MODEL
---------
A pinhole camera, matching Blender's conventions so the labels describe the
images Blender actually produced:

  * The camera looks down its local **-Z** axis with **+Y** up, which is what
    `direction.to_track_quat('-Z', 'Y')` in `setup_camera` constructs.
  * Focal length is in millimetres on a sensor of `sensor_width_mm`
    (Blender's default is 36 mm, the 35 mm film standard).
  * With `sensor_fit='AUTO'`, Blender fits the sensor to the LARGER image
    dimension, so for a 1920x1080 render the 36 mm maps across the width.
    Pixels are square, so one focal length in pixels serves both axes.

A sphere of radius r whose centre is at distance d from the pinhole subtends a
half-angle with sin(theta) = r/d, so its projected radius is

    r_px = f_px * tan(theta) = f_px * r / sqrt(d^2 - r^2)

which is used exactly rather than as the small-angle approximation f*r/d. The
difference is negligible for a 2 mm rotifer at 0.5 m and exact when it is not.

The rotifer mesh in `inject_rotifer` is a UV sphere of radius `scale`,
non-uniformly scaled by (1.0, 0.5, 0.3) and then rotated by three independent
random Euler angles. Because the rotation is arbitrary and unknown to the
label writer, the tight bound on its extent in any direction is the LARGEST
semi-axis, `scale * 1.0`. This module therefore brackets the particle with a
sphere of radius `scale`, which is correct but conservative: a real box would
be at most that size and usually smaller. That is the right way round for a
training label -- a box slightly too large is a worse fit, a box too small
clips the object and teaches the detector to find a fragment.

WHAT THIS MODULE DOES NOT DO, AND WILL NOT PRETEND TO
-----------------------------------------------------
**Visibility is not modelled.** This returns where a particle WOULD appear if
the line of sight to it were clear. The reactor is full of dense, strongly
absorbing algal culture: a rotifer deep in the volume may be invisible in the
rendered frame even though its projection lands inside the image. Labelling an
invisible object is not a harmless error -- it teaches a detector to report
contamination from texture alone, which for a biosecurity model is the
failure that matters.

Deciding visibility needs the optical depth along each ray. That cannot be
computed from this config: `chlorella_density_absorption = 5.0` is a Blender
shader density in arbitrary units, not an extinction coefficient with units of
inverse length, so Beer-Lambert cannot be applied to it honestly. What it
would take is stated in ``VISIBILITY_NOT_MODELLED``: a measured extinction
coefficient for the culture at the camera's wavelengths and at the operating
cell density, which would then give a per-ray optical depth and a defensible
cutoff. Until then ``project_particle`` reports geometry only, and
``annotate_frame`` passes every geometrically visible particle through.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

Vec3 = tuple[float, float, float]

#: Blender's default sensor width, the 35 mm film standard.
DEFAULT_SENSOR_WIDTH_MM: float = 36.0

VISIBILITY_NOT_MODELLED: str = (
    "This projection is geometric only: it reports where a particle would "
    "appear if the line of sight were clear. It does NOT decide whether the "
    "particle is visible through the algal volume. A rotifer deep in a dense "
    "culture can project inside the frame and still be invisible in the "
    "render, and labelling an invisible object teaches a biosecurity detector "
    "to report contamination from texture alone. Settling visibility needs a "
    "measured extinction coefficient for the culture at the camera's "
    "wavelengths and at the operating cell density, giving an optical depth "
    "per ray and a defensible cutoff. It cannot be derived from "
    "RenderConfig.chlorella_density_absorption, which is a Blender shader "
    "density in arbitrary units, not a coefficient with units of 1/length."
)


def _subtract(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a: Vec3) -> float:
    return math.sqrt(_dot(a, a))


def _normalise(a: Vec3) -> Vec3:
    length = _norm(a)
    if length == 0.0:
        raise ValueError("cannot normalise a zero-length vector")
    return (a[0] / length, a[1] / length, a[2] / length)


@dataclass(frozen=True)
class Camera:
    """A pinhole camera in Blender's convention.

    Attributes:
        location: the camera's world position.
        target: the point it is aimed at; -Z is aligned to (target - location).
        focal_length_mm: Blender's `camera.data.lens`.
        resolution_x, resolution_y: the render resolution in pixels.
        sensor_width_mm: Blender's `camera.data.sensor_width`.

    NOTE on a mislabel in RenderConfig, carried here so it is not repeated:
    `camera_fov_range = (35, 55)` is assigned to `camera.data.lens`, which is a
    FOCAL LENGTH in millimetres, not a field of view in degrees. The values are
    plausible focal lengths, so the renders are not wrong -- but the name says
    the wrong thing, and 35-55 degrees would be a very different camera. This
    class names the quantity for what it is.
    """

    location: Vec3
    target: Vec3
    focal_length_mm: float
    resolution_x: int = 1920
    resolution_y: int = 1080
    sensor_width_mm: float = DEFAULT_SENSOR_WIDTH_MM

    def __post_init__(self) -> None:
        if self.focal_length_mm <= 0:
            raise ValueError("focal length must be positive")
        if self.resolution_x <= 0 or self.resolution_y <= 0:
            raise ValueError("resolution must be positive")
        if self.sensor_width_mm <= 0:
            raise ValueError("sensor width must be positive")
        if _norm(_subtract(self.target, self.location)) == 0.0:
            raise ValueError(
                "camera target coincides with its location, so there is no "
                "viewing direction")

    @property
    def focal_length_px(self) -> float:
        """Focal length in pixels.

        Blender's AUTO sensor fit maps `sensor_width_mm` across the LARGER
        image dimension, and pixels are square, so a single value applies to
        both axes.
        """
        longer = max(self.resolution_x, self.resolution_y)
        return self.focal_length_mm / self.sensor_width_mm * longer

    def basis(self) -> tuple[Vec3, Vec3, Vec3]:
        """The camera's world-space (x, y, z) axes.

        Reproduces `to_track_quat('-Z', 'Y')`: -Z along the view direction,
        +Y as close to world up as the direction allows.
        """
        forward = _normalise(_subtract(self.target, self.location))
        z_axis = (-forward[0], -forward[1], -forward[2])
        world_up: Vec3 = (0.0, 0.0, 1.0)
        if abs(_dot(z_axis, world_up)) > 1.0 - 1e-9:
            # Looking straight up or straight down: world up gives no
            # reference, so fall back to world +Y, as Blender's track-quat
            # does for the degenerate case.
            world_up = (0.0, 1.0, 0.0)
        x_axis = _normalise(_cross(world_up, z_axis))
        y_axis = _cross(z_axis, x_axis)
        return x_axis, y_axis, z_axis

    def to_camera_space(self, point: Vec3) -> Vec3:
        """World point to camera coordinates. In front of the camera: z < 0."""
        x_axis, y_axis, z_axis = self.basis()
        relative = _subtract(point, self.location)
        return (_dot(relative, x_axis),
                _dot(relative, y_axis),
                _dot(relative, z_axis))


@dataclass(frozen=True)
class BoundingBox:
    """A YOLO box: centre and size, normalised to the image, class id first."""

    class_id: int
    cx: float
    cy: float
    width: float
    height: float

    def to_yolo_line(self) -> str:
        return (f"{self.class_id} {self.cx:.6f} {self.cy:.6f} "
                f"{self.width:.6f} {self.height:.6f}")


def project_particle(
    camera: Camera,
    position: Vec3,
    radius_m: float,
    class_id: int = 0,
) -> Optional[BoundingBox]:
    """Project a spherical particle to a YOLO bounding box.

    Returns None when the particle cannot be labelled: behind the camera,
    enclosing the camera, or projecting entirely outside the frame. Returning
    None rather than a clamped box matters -- a particle behind the camera
    projects to a mathematically valid but geometrically meaningless point, and
    writing that as a label is how the random boxes looked plausible.

    Args:
        camera: the camera that rendered the frame.
        position: the particle's world position.
        radius_m: bounding radius; for the rotifer mesh this is `scale`, the
            largest semi-axis, since its rotation is arbitrary.
        class_id: YOLO class index.
    """
    if radius_m <= 0:
        raise ValueError("radius must be positive")

    x_cam, y_cam, z_cam = camera.to_camera_space(position)
    depth = -z_cam                      # positive in front of the camera

    if depth <= 0:
        return None                     # behind the camera or exactly on it

    distance = math.sqrt(x_cam ** 2 + y_cam ** 2 + z_cam ** 2)
    if distance <= radius_m:
        return None                     # the camera is inside the particle

    focal_px = camera.focal_length_px

    # Centre, in pixels from the image centre, then to top-left origin.
    px = focal_px * x_cam / depth + camera.resolution_x / 2.0
    py = -focal_px * y_cam / depth + camera.resolution_y / 2.0

    # Exact projected radius of a sphere: f * tan(asin(r/d)).
    radius_px = focal_px * radius_m / math.sqrt(distance ** 2 - radius_m ** 2)

    left = px - radius_px
    right = px + radius_px
    top = py - radius_px
    bottom = py + radius_px

    # Entirely outside the frame: not a label.
    if right <= 0 or left >= camera.resolution_x:
        return None
    if bottom <= 0 or top >= camera.resolution_y:
        return None

    # Clip to the frame, so a partly visible particle keeps a valid box.
    left = max(0.0, left)
    top = max(0.0, top)
    right = min(float(camera.resolution_x), right)
    bottom = min(float(camera.resolution_y), bottom)

    width = right - left
    height = bottom - top
    if width <= 0 or height <= 0:
        return None

    return BoundingBox(
        class_id=class_id,
        cx=(left + right) / 2.0 / camera.resolution_x,
        cy=(top + bottom) / 2.0 / camera.resolution_y,
        width=width / camera.resolution_x,
        height=height / camera.resolution_y,
    )


def annotate_frame(
    camera: Camera,
    contaminants: Iterable[dict],
    class_id: int = 0,
) -> list[BoundingBox]:
    """Project every contaminant of a frame, dropping those not labellable.

    `contaminants` are the dicts `inject_rotifer` already returns, carrying
    'x', 'y', 'z' and 'scale'. Those were present all along; only the
    projection was missing.

    Particles that fall outside the frame are DROPPED, not clamped. A YOLO
    label file for a frame containing no visible contaminant is correctly
    empty, and an empty file is a valid and necessary negative example.
    """
    boxes: list[BoundingBox] = []
    for contaminant in contaminants:
        try:
            position = (float(contaminant["x"]), float(contaminant["y"]),
                        float(contaminant["z"]))
            radius = float(contaminant["scale"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"contaminant record is missing the geometry needed to place "
                f"a box: {contaminant!r}") from exc
        box = project_particle(camera, position, radius,
                               class_id=int(contaminant.get("class", class_id)))
        if box is not None:
            boxes.append(box)
    return boxes


def write_yolo_labels(boxes: Sequence[BoundingBox], path) -> None:
    """Write a YOLO label file. An empty sequence writes an empty file."""
    with open(path, "w") as handle:
        for box in boxes:
            handle.write(box.to_yolo_line() + "\n")
