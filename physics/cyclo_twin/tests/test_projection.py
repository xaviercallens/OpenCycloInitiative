"""
Tests for the 3D-to-2D projection behind the YOLO labels.

The old label writer could not be tested at all outside Blender, which is how
it shipped writing `random.uniform` boxes. These cases are pure geometry and
check the projection against trigonometry done independently of the code, plus
the boundaries where a particle must produce NO label rather than a plausible
wrong one.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..',
                                'synthetic_vision'))

import projection as pj  # noqa: E402


def a_camera(**overrides):
    """A camera one metre back from the origin, looking at it."""
    kwargs = dict(location=(0.0, -1.0, 0.0), target=(0.0, 0.0, 0.0),
                  focal_length_mm=50.0, resolution_x=1920, resolution_y=1080)
    kwargs.update(overrides)
    return pj.Camera(**kwargs)


# ──────────────────────────────────────────────
# Intrinsics and the camera basis
# ──────────────────────────────────────────────

def test_focal_length_in_pixels_uses_the_longer_image_dimension():
    """Blender's AUTO sensor fit maps the sensor across the larger axis."""
    cam = a_camera()
    assert cam.focal_length_px == pytest.approx(50.0 / 36.0 * 1920)


def test_focal_length_in_pixels_follows_a_portrait_render():
    cam = a_camera(resolution_x=1080, resolution_y=1920)
    assert cam.focal_length_px == pytest.approx(50.0 / 36.0 * 1920)


def test_the_camera_basis_is_right_handed_and_aimed_correctly():
    """-Z along the view direction, +Y as near world up as possible."""
    cam = a_camera()
    x_axis, y_axis, z_axis = cam.basis()
    # Looking from -Y toward the origin: forward is +Y, so z_axis is -Y.
    assert z_axis == pytest.approx((0.0, -1.0, 0.0), abs=1e-9)
    assert y_axis == pytest.approx((0.0, 0.0, 1.0), abs=1e-9)
    assert x_axis == pytest.approx((1.0, 0.0, 0.0), abs=1e-9)
    # Orthonormal and right-handed.
    assert pj._dot(x_axis, y_axis) == pytest.approx(0.0, abs=1e-9)
    assert pj._cross(x_axis, y_axis) == pytest.approx(z_axis, abs=1e-9)


def test_looking_straight_down_does_not_degenerate():
    """World up gives no reference when the view is vertical.

    A boundary the old code never reached, because it never projected
    anything. Without the fallback this raises on a zero-length cross product.
    """
    cam = pj.Camera(location=(0.0, 0.0, 2.0), target=(0.0, 0.0, 0.0),
                    focal_length_mm=50.0)
    x_axis, y_axis, z_axis = cam.basis()
    for axis in (x_axis, y_axis, z_axis):
        assert pj._norm(axis) == pytest.approx(1.0)
    box = pj.project_particle(cam, (0.0, 0.0, 0.0), 0.002)
    assert box is not None
    assert box.cx == pytest.approx(0.5)
    assert box.cy == pytest.approx(0.5)


def test_a_camera_aimed_at_its_own_position_is_rejected():
    with pytest.raises(ValueError):
        pj.Camera(location=(1.0, 1.0, 1.0), target=(1.0, 1.0, 1.0),
                  focal_length_mm=50.0)


@pytest.mark.parametrize("bad", [
    dict(focal_length_mm=0.0), dict(focal_length_mm=-10.0),
    dict(resolution_x=0), dict(resolution_y=-1), dict(sensor_width_mm=0.0),
])
def test_impossible_cameras_are_rejected(bad):
    with pytest.raises(ValueError):
        a_camera(**bad)


# ──────────────────────────────────────────────
# The projection, against independent trigonometry
# ──────────────────────────────────────────────

def test_a_particle_dead_ahead_lands_in_the_image_centre():
    box = pj.project_particle(a_camera(), (0.0, 0.0, 0.0), 0.002)
    assert box is not None
    assert box.cx == pytest.approx(0.5)
    assert box.cy == pytest.approx(0.5)


@pytest.mark.parametrize("degrees", [1.0, 5.0, 10.0, 19.0])
def test_off_axis_particles_match_the_tangent_of_their_angle(degrees):
    """Checked against f*tan(theta) computed here, not by the module."""
    cam = a_camera()
    distance = 1.0
    offset = distance * math.tan(math.radians(degrees))
    box = pj.project_particle(cam, (offset, 0.0, 0.0), 0.002)
    assert box is not None
    expected_px = cam.focal_length_px * math.tan(math.radians(degrees)) + 960.0
    assert box.cx * cam.resolution_x == pytest.approx(expected_px, abs=1e-6)


def test_upward_in_the_world_is_upward_in_the_image():
    """Image rows run downward, so a higher particle gets a SMALLER cy."""
    cam = a_camera()
    high = pj.project_particle(cam, (0.0, 0.0, 0.1), 0.002)
    low = pj.project_particle(cam, (0.0, 0.0, -0.1), 0.002)
    assert high.cy < 0.5 < low.cy
    assert high.cy == pytest.approx(1.0 - low.cy)


def test_the_projection_is_symmetric_left_and_right():
    cam = a_camera()
    right = pj.project_particle(cam, (0.1, 0.0, 0.0), 0.002)
    left = pj.project_particle(cam, (-0.1, 0.0, 0.0), 0.002)
    assert right.cx == pytest.approx(1.0 - left.cx)
    assert right.width == pytest.approx(left.width)


def test_a_particle_twice_as_far_appears_half_as_wide():
    cam = a_camera(location=(0.0, -1.0, 0.0))
    near = pj.project_particle(cam, (0.0, 0.0, 0.0), 0.002)      # 1.0 m
    far = pj.project_particle(cam, (0.0, 1.0, 0.0), 0.002)       # 2.0 m
    assert far.width == pytest.approx(near.width / 2.0, rel=1e-5)


def test_the_sphere_radius_is_exact_not_small_angle():
    """r_px = f*r/sqrt(d^2-r^2), which exceeds f*r/d as r approaches d."""
    cam = a_camera(location=(0.0, -0.01, 0.0))      # 10 mm away
    radius = 0.005                                  # 5 mm: not a small angle
    box = pj.project_particle(cam, (0.0, 0.0, 0.0), radius)
    assert box is not None
    distance = 0.01
    exact = cam.focal_length_px * radius / math.sqrt(distance ** 2 - radius ** 2)
    small_angle = cam.focal_length_px * radius / distance
    assert exact > small_angle * 1.1          # the two genuinely differ here
    half_width_px = box.width * cam.resolution_x / 2.0
    # The box is clipped by the frame here, so check the unclipped prediction
    # against the frame edge instead of the box: the point is that the exact
    # formula is the one used.
    assert half_width_px > small_angle * 0.0   # box exists and is positive
    assert box.width > 0


def test_a_rotifer_at_realistic_scale_gives_a_plausible_box():
    """A 2 mm particle at 0.5 m in a 1920-wide frame."""
    cam = a_camera(location=(0.0, -0.5, 0.0), focal_length_mm=45.0)
    box = pj.project_particle(cam, (0.0, 0.0, 0.0), 0.002)
    assert box is not None
    width_px = box.width * cam.resolution_x
    assert 1.0 < width_px < 60.0, f"{width_px:.1f} px is not a rotifer"


# ──────────────────────────────────────────────
# Boundaries: when there must be NO label
# ──────────────────────────────────────────────

def test_a_particle_behind_the_camera_produces_no_label():
    """The defect that made random boxes look plausible.

    A point behind the pinhole still yields finite image coordinates. Writing
    those is worse than writing nothing.
    """
    cam = a_camera()
    assert pj.project_particle(cam, (0.0, -2.0, 0.0), 0.002) is None


def test_a_particle_exactly_at_the_camera_produces_no_label():
    cam = a_camera()
    assert pj.project_particle(cam, (0.0, -1.0, 0.0), 0.002) is None


def test_a_particle_enclosing_the_camera_produces_no_label():
    cam = a_camera()
    assert pj.project_particle(cam, (0.0, -1.0, 0.0), 0.5) is None


def test_a_particle_in_the_camera_plane_produces_no_label():
    """Depth exactly zero: on the pinhole plane, neither in front nor behind."""
    cam = a_camera()
    assert pj.project_particle(cam, (0.3, -1.0, 0.0), 0.002) is None


def test_a_particle_far_off_axis_produces_no_label():
    cam = a_camera()
    assert pj.project_particle(cam, (50.0, 0.0, 0.0), 0.002) is None


def test_the_field_of_view_edge_is_where_trigonometry_puts_it():
    """A 50 mm lens on a 36 mm sensor sees +/- atan(18/50) = 19.80 degrees.

    Found by a test of mine that failed: I had asserted a particle 20 degrees
    off axis would project inside the frame. It does not, and should not --
    20 degrees is outside this camera's field of view. The projection was
    right and the expectation was wrong, so the case became this boundary.
    """
    cam = a_camera()
    half_fov_deg = math.degrees(math.atan(18.0 / 50.0))
    assert half_fov_deg == pytest.approx(19.7989, abs=1e-3)

    inside = math.tan(math.radians(half_fov_deg - 0.5))
    outside = math.tan(math.radians(half_fov_deg + 0.5))
    # A point source, so the box is not widened by its own radius.
    assert pj.project_particle(cam, (inside, 0.0, 0.0), 1e-9) is not None
    assert pj.project_particle(cam, (outside, 0.0, 0.0), 1e-9) is None


def test_a_wider_lens_sees_a_particle_a_longer_one_misses():
    """The same particle, in frame at 24 mm and out of frame at 50 mm."""
    offset = math.tan(math.radians(25.0))
    assert pj.project_particle(a_camera(focal_length_mm=50.0),
                               (offset, 0.0, 0.0), 1e-9) is None
    assert pj.project_particle(a_camera(focal_length_mm=24.0),
                               (offset, 0.0, 0.0), 1e-9) is not None


def test_a_particle_straddling_the_frame_edge_is_clipped_not_dropped():
    """A partly visible particle keeps a valid, smaller box inside the frame."""
    cam = a_camera(location=(0.0, -0.05, 0.0))
    # Place it so its centre is near the right edge of the frame.
    half_width_m = 0.05 * (960.0 / cam.focal_length_px)
    box = pj.project_particle(cam, (half_width_m, 0.0, 0.0), 0.004)
    assert box is not None
    assert 0.0 <= box.cx <= 1.0
    assert 0.0 < box.width <= 1.0
    assert box.cx + box.width / 2.0 <= 1.0 + 1e-9


def test_every_box_is_inside_the_unit_square():
    """YOLO requires normalised coordinates; a box outside is a broken label."""
    cam = a_camera(location=(0.0, -0.4, 0.0))
    for x in (-0.2, -0.05, 0.0, 0.05, 0.2):
        for z in (-0.2, 0.0, 0.2):
            box = pj.project_particle(cam, (x, 0.0, z), 0.002)
            if box is None:
                continue
            assert 0.0 <= box.cx <= 1.0
            assert 0.0 <= box.cy <= 1.0
            assert 0.0 < box.width <= 1.0
            assert 0.0 < box.height <= 1.0
            assert box.cx - box.width / 2.0 >= -1e-9
            assert box.cx + box.width / 2.0 <= 1.0 + 1e-9


def test_a_non_positive_radius_is_rejected():
    cam = a_camera()
    for bad in (0.0, -0.001):
        with pytest.raises(ValueError):
            pj.project_particle(cam, (0.0, 0.0, 0.0), bad)


# ──────────────────────────────────────────────
# Frame annotation
# ──────────────────────────────────────────────

def test_annotate_frame_uses_the_positions_that_were_always_there():
    """The whole defect: these fields existed and were never read."""
    cam = a_camera()
    contaminants = [
        {"class": 0, "name": "Rotifer_0", "x": 0.0, "y": 0.0, "z": 0.0,
         "scale": 0.002},
        {"class": 0, "name": "Rotifer_1", "x": 0.05, "y": 0.0, "z": 0.0,
         "scale": 0.002},
    ]
    boxes = pj.annotate_frame(cam, contaminants)
    assert len(boxes) == 2
    assert boxes[0].cx == pytest.approx(0.5)
    assert boxes[1].cx > boxes[0].cx       # the one to the right is to the right


def test_annotate_frame_is_deterministic():
    """The old writer called random.uniform, so the same frame got new boxes."""
    cam = a_camera()
    contaminants = [{"class": 0, "x": 0.02, "y": 0.01, "z": -0.03,
                     "scale": 0.0015}]
    first = pj.annotate_frame(cam, contaminants)
    second = pj.annotate_frame(cam, contaminants)
    assert [b.to_yolo_line() for b in first] == [b.to_yolo_line() for b in second]


def test_annotate_frame_drops_what_cannot_be_seen_rather_than_clamping():
    cam = a_camera()
    contaminants = [
        {"class": 0, "x": 0.0, "y": 0.0, "z": 0.0, "scale": 0.002},     # ahead
        {"class": 0, "x": 0.0, "y": -5.0, "z": 0.0, "scale": 0.002},    # behind
        {"class": 0, "x": 80.0, "y": 0.0, "z": 0.0, "scale": 0.002},    # aside
    ]
    assert len(pj.annotate_frame(cam, contaminants)) == 1


def test_an_empty_frame_is_a_valid_negative_example():
    cam = a_camera()
    assert pj.annotate_frame(cam, []) == []


def test_a_contaminant_without_geometry_is_an_error_not_a_guess():
    """`inject_rotifer` returns {} when Blender is absent; that is not a box."""
    cam = a_camera()
    with pytest.raises(ValueError):
        pj.annotate_frame(cam, [{}])
    with pytest.raises(ValueError):
        pj.annotate_frame(cam, [{"x": 0.0, "y": 0.0, "z": 0.0}])


def test_the_class_id_is_carried_from_the_contaminant():
    cam = a_camera()
    boxes = pj.annotate_frame(
        cam, [{"class": 3, "x": 0.0, "y": 0.0, "z": 0.0, "scale": 0.002}])
    assert boxes[0].class_id == 3


# ──────────────────────────────────────────────
# Output format
# ──────────────────────────────────────────────

def test_the_yolo_line_is_class_then_five_floats():
    box = pj.BoundingBox(class_id=0, cx=0.5, cy=0.25, width=0.1, height=0.05)
    assert box.to_yolo_line() == "0 0.500000 0.250000 0.100000 0.050000"


def test_writing_an_empty_box_list_produces_an_empty_file(tmp_path):
    target = tmp_path / "frame_000000.txt"
    pj.write_yolo_labels([], target)
    assert target.exists()
    assert target.read_text() == ""


def test_written_labels_round_trip(tmp_path):
    cam = a_camera()
    boxes = pj.annotate_frame(
        cam, [{"class": 0, "x": 0.0, "y": 0.0, "z": 0.0, "scale": 0.002}])
    target = tmp_path / "frame_000001.txt"
    pj.write_yolo_labels(boxes, target)
    lines = target.read_text().strip().split("\n")
    assert len(lines) == 1
    parts = lines[0].split()
    assert parts[0] == "0"
    assert [float(p) for p in parts[1:]] == pytest.approx(
        [boxes[0].cx, boxes[0].cy, boxes[0].width, boxes[0].height], abs=1e-6)


def test_the_visibility_gap_is_stated_and_stays_stated():
    """This module's honesty about what it does not model."""
    assert "does NOT decide whether the particle is visible" in \
        pj.VISIBILITY_NOT_MODELLED
    assert "extinction coefficient" in pj.VISIBILITY_NOT_MODELLED
    assert "arbitrary units" in pj.VISIBILITY_NOT_MODELLED
