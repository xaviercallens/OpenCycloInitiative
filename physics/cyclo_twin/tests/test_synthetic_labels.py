"""
Cyclo-Twin — Synthetic Label Integrity
=======================================

`render_vdb.generate_yolo_annotation` cannot produce real bounding boxes: the
3D-to-2D projection has never been written, so every box came from
`random.uniform`. A detector trained on that dataset learns noise, and the
validation report nonetheless described the pipeline as "capable of producing
bounding boxes for rotifers/ciliates".

Writing them is now an explicit opt-in, so a training set cannot be generated
by accident. These tests pin that.

Run: pytest physics/cyclo_twin/tests/test_synthetic_labels.py -q
"""

import importlib.util
import os
import sys

import pytest

_HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(_HERE, "..", "synthetic_vision"))

_spec = importlib.util.spec_from_file_location(
    "render_vdb",
    os.path.join(_HERE, "..", "synthetic_vision", "render_vdb.py"),
)
render_vdb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(render_vdb)


@pytest.fixture
def contaminants():
    return [{"kind": "rotifer"}, {"kind": "ciliate"}]


def test_labels_are_refused_by_default(tmp_path, contaminants):
    """The default must be a refusal, not a random training set."""
    config = render_vdb.RenderConfig()
    assert config.allow_fake_labels is False
    with pytest.raises(NotImplementedError, match="projection"):
        render_vdb.generate_yolo_annotation(contaminants, config, 0, tmp_path)


def test_the_refusal_says_why(tmp_path, contaminants):
    config = render_vdb.RenderConfig()
    with pytest.raises(NotImplementedError) as exc:
        render_vdb.generate_yolo_annotation(contaminants, config, 0, tmp_path)
    message = str(exc.value).lower()
    assert "random" in message
    assert "training set" in message


def test_opt_in_still_writes_the_file(tmp_path, contaminants):
    """Deliberate opt-in exercises the plumbing, and says so in its name."""
    config = render_vdb.RenderConfig(allow_fake_labels=True)
    render_vdb.generate_yolo_annotation(contaminants, config, 7, tmp_path)
    written = tmp_path / "labels" / "frame_000007.txt"
    assert written.exists()
    assert len(written.read_text().strip().splitlines()) == len(contaminants)


def test_opted_in_boxes_really_are_random(tmp_path, contaminants):
    """If this ever starts producing identical boxes for identical input,
    somebody has implemented the projection and should delete this test."""
    config = render_vdb.RenderConfig(allow_fake_labels=True)
    render_vdb.generate_yolo_annotation(contaminants, config, 1, tmp_path)
    render_vdb.generate_yolo_annotation(contaminants, config, 2, tmp_path)
    first = (tmp_path / "labels" / "frame_000001.txt").read_text()
    second = (tmp_path / "labels" / "frame_000002.txt").read_text()
    assert first != second, "same input, same output: projection implemented?"
