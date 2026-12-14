from types import SimpleNamespace

from kvai.models import FaceSample, Rect
from kvai.render import ti_le


def _timeline(durations):
    cursor = 0.0
    segments = []
    for duration in durations:
        segments.append(SimpleNamespace(src_start=cursor, src_end=cursor + duration,
                                        crop=Rect(x=0, y=0, w=720, h=1280)))
        cursor += duration
    return SimpleNamespace(segments=segments)


def _face(y_px, height_px=100):
    # crop maps source-normalized y to 1920 output pixels with scale 1.5.
    return FaceSample(t=1, box=(.4, y_px / 1920, .2, height_px / 1920))


def test_chon_y_uses_center_formula_and_even_coordinates():
    timeline = _timeline([2])
    # face center at 900 px; 4:5 => round(900 - 540) = 360.
    assert ti_le.chon_y(timeline, [_face(850, 100)], 720, 1280, 1350) == 360


def test_chon_y_clamps_at_top_bottom_and_centers_without_faces():
    timeline = _timeline([2])
    assert ti_le.chon_y(timeline, [_face(0, 100)], 720, 1280, 1350) == 0
    assert ti_le.chon_y(timeline, [_face(1800, 100)], 720, 1280, 1350) == 570
    assert ti_le.chon_y(timeline, [], 720, 1280, 1350) == 285


def test_chon_y_duration_weighted_median_favors_long_segment():
    timeline = _timeline([1, 8])
    faces = [FaceSample(t=.5, box=(.4, 500 / 1920, .2, 100 / 1920)),
             FaceSample(t=2, box=(.4, 850 / 1920, .2, 100 / 1920))]
    assert ti_le.chon_y(timeline, faces, 720, 1280, 1350) == 360


def test_chon_y_moves_up_for_high_closeup_head():
    timeline = _timeline([2])
    assert ti_le.chon_y(timeline, [_face(400, 800)], 720, 1280, 1350) == 106


def test_chon_y_keeps_center_formula_when_no_closeup_is_present():
    timeline = _timeline([2])
    assert ti_le.chon_y(timeline, [_face(700, 400)], 720, 1280, 1350) == 360


def test_chon_y_clamps_closeup_head_at_top():
    timeline = _timeline([2])
    assert ti_le.chon_y(timeline, [_face(100, 800)], 720, 1280, 1350) == 0


def test_mat_trong_khung_counts_only_segments_with_a_face():
    timeline = _timeline([2, 2, 4])
    faces = [FaceSample(t=.5, box=(.4, 500 / 1920, .2, 100 / 1920)),
             FaceSample(t=2.5, box=(.4, 1200 / 1920, .2, 100 / 1920))]
    assert ti_le.mat_trong_khung(timeline, faces, 720, 1280, 1350, 0) == 1
    assert ti_le.mat_trong_khung(timeline, faces, 720, 1280, 1350, 570) == .5


def test_filter_graph_crops_subject_and_centered_broll_and_adds_ass(tmp_path):
    overlay = SimpleNamespace(out_start=2.0, out_end=4.5)
    tl = SimpleNamespace(broll=[overlay])
    graph = ti_le._bo_loc(tl, "4x5", 218, [tmp_path / "broll.mp4"],
                           tmp_path / "captions-4x5.ass", tmp_path / "fonts")
    assert "crop=1080:1350:0:218" in graph
    assert "crop=1080:1350:0:285" in graph
    assert "enable='between(t,2.0,4.5)'" in graph
    assert "captions-4x5.ass" in graph and "[vout]" in graph


def test_ratio_cache_invalidates_for_new_main_video_or_timeline(tmp_path):
    from kvai.goi_dang import _ratio_cache_fresh, _web_cache_fresh
    main, timeline, ratio, web = [tmp_path / name for name in ("main.mp4", "timeline.json", "ratio.mp4", "web.mp4")]
    for path in (main, timeline, ratio, web):
        path.write_bytes(b"x")
    import os
    os.utime(main, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
    os.utime(timeline, ns=(1_000_000_000_000_000_100, 1_000_000_000_000_000_100))
    os.utime(ratio, ns=(1_000_000_000_000_000_200, 1_000_000_000_000_000_200))
    assert _ratio_cache_fresh(ratio, main, timeline)
    os.utime(timeline, ns=(1_000_000_000_000_000_300, 1_000_000_000_000_000_300))
    assert not _ratio_cache_fresh(ratio, main, timeline)
    os.utime(ratio, ns=(1_000_000_000_000_000_400, 1_000_000_000_000_000_400))
    os.utime(web, ns=(1_000_000_000_000_000_500, 1_000_000_000_000_000_500))
    assert _web_cache_fresh(web, ratio)
    os.utime(ratio, ns=(1_000_000_000_000_000_600, 1_000_000_000_000_000_600))
    assert not _web_cache_fresh(web, ratio)
