from kvai import models
from kvai.timeline import framing


def test_crop_is_9x16_and_inside_source():
    rect = framing.crop_for((0.4, 0.2, 0.1, 0.18), 0.22, 1920, 1080, 0.33, 1.35, None)
    assert abs(rect.w / rect.h - 9 / 16) < 0.01
    assert rect.x >= 0 and rect.y >= 0
    assert rect.x + rect.w <= 1920 and rect.y + rect.h <= 1080


def test_upscale_capped():
    rect = framing.crop_for((0.45, 0.3, 0.03, 0.05), 0.40, 1080, 1920, 0.33, 1.35, None)
    assert 1920 / rect.h <= 1.35 + 1e-6


def test_no_face_uses_last_then_center():
    last = (0.1, 0.2, 0.1, 0.18)
    assert framing.crop_for(None, 0.22, 1920, 1080, 0.33, 1.35, last) == framing.crop_for(
        last, 0.22, 1920, 1080, 0.33, 1.35, None)
    center = framing.crop_for(None, 0.22, 1920, 1080, 0.33, 1.35, None)
    assert abs((center.x + center.w / 2) - 960) <= 1


def test_assign_levels_ratio_and_deterministic():
    first = framing.assign_levels(10, 0.6, [0.2, 0.28])
    second = framing.assign_levels(10, 0.6, [0.2, 0.28])
    changes = sum(1 for x, y in zip(first, first[1:]) if x != y)
    assert first == second and len(first) == 11 and changes == 6


def test_choose_push_in_ratio_skips_short():
    segments = [models.Segment(src_start=i * 3, src_end=i * 3 + (1.0 if i % 2 else 2.5),
                               crop=models.Rect(x=0, y=0, w=9, h=16)) for i in range(10)]
    selected = framing.choose_push_in(segments, 0.4)
    assert sum(selected) == 2
    assert not any(pick for pick, segment in zip(selected, segments) if segment.src_end - segment.src_start < 1.5)
