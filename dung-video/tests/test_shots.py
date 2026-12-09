import pytest

from kvai.measure import shots
from kvai.models import FaceSample


def F(t, h):
    return FaceSample(t=t, box=(0.4, 0.2, h * 0.56, h))


def test_face_jump_is_cut():
    samples = [F(i / 5, 0.20) for i in range(10)] + [F(2 + i / 5, 0.27) for i in range(10)]
    assert shots.cuts_from_faces(samples, 0.12) == pytest.approx([2.0], abs=0.2)


def test_merge_close_cuts():
    assert shots.merge_cuts([1.0, 3.0], [1.1, 5.0], 0.2) == [1.0, 3.0, 5.0]


def test_push_in_detected_and_no_face_shot():
    s = [F(i / 5, 0.20 + i * 0.004) for i in range(15)] + [FaceSample(t=3 + i / 5, box=None) for i in range(10)]
    out = shots.build_shots([3.0], s, 5.0, 0.08)
    assert out[0].push_in and out[1].face_ratio is None


def test_sections():
    assert [shots.section_of(t, 20.0) for t in (1.0, 10.0, 18.0)] == ["mo_dau", "than", "ket"]
