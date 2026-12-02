import pytest

from kvai.qc import checks, score


def test_word_cut_detected(tl_fixture, prep_fixture, resolved_fixture):
    tl_fixture.segments[0].src_end = prep_fixture.words[2].start + 0.05
    result = checks.check_words_intact(tl_fixture, prep_fixture, resolved_fixture)
    assert result.name == "tu-nguyen-ven" and not result.ok and "từ 2" in result.detail


def test_caption_outside_safe_detected(tl_fixture):
    tl_fixture.captions[0].y_center = 1700
    assert not checks.check_safe_zone(tl_fixture).ok


def test_caption_over_face_detected(tl_fixture, faces_out_fixture):
    tl_fixture.captions[0].y_center = faces_out_fixture[0].y + 50
    assert not checks.check_face(tl_fixture, faces_out_fixture).ok


def test_loudness_check_bounds():
    assert checks.check_loudness(-14.8, -1.2, -14.0).ok
    assert not checks.check_loudness(-12.5, -1.2, -14.0).ok
    assert not checks.check_loudness(-14.0, -0.5, -14.0).ok


def test_score_excludes_speech_rate_and_counts(metrics_in_band, dna):
    result = score.conformance(metrics_in_band, dna, 0.15)
    assert result.score == 1.0 and all(item.name != "speech_rate" for item in result.items)


def test_score_tolerance_expands_percentile_band(metrics_in_band, dna):
    metrics_in_band.pauses = [0.15]
    result = score.conformance(metrics_in_band, dna, 0.15)
    item = next(item for item in result.items if item.name == "pause")
    assert item.ok
    assert item.band.p25 == pytest.approx(0.1125)
    assert item.band.p75 == pytest.approx(0.4375)


def test_score_uses_timeline_for_captions_and_broll(metrics_in_band, dna, timeline_for,
                                                   make_video, tmp_path):
    from kvai.models import Band, BrollOverlay, CaptionEvent, Rect, Token

    tl = timeline_for(make_video(seconds=10), tmp_path / "score-work",
                      [(0, 2), (2, 6), (6, 8), (8, 10)])
    tl.captions = [CaptionEvent(start=0, end=1, lines=[[Token(text="hello")]], y_center=1267)]
    tl.broll = [BrollOverlay(out_start=3, out_end=5, file="insert.mp4", src_start=0,
                             crop=Rect(x=0, y=0, w=608, h=1080))]
    dna.broll_shot_len = Band(p25=1, median=2, p75=3)
    tl.segments[0].crop = Rect(x=0, y=0, w=608, h=1000)
    tl.segments[1].crop = Rect(x=0, y=0, w=608, h=1800)
    tl.segments[2].crop = Rect(x=0, y=0, w=608, h=1600)
    tl.segments[3].crop = Rect(x=0, y=0, w=608, h=700)
    metrics_in_band.duration = 10
    metrics_in_band.shots = []  # Scene detector includes background inserts; timeline is authoritative.
    metrics_in_band.caption.y_center = [0.25]
    metrics_in_band.caption.height = [0.015]
    metrics_in_band.caption.words_per_chunk = [99]
    result = score.conformance(metrics_in_band, dna, 0.15, tl=tl, caption_heights=[0.04, 0.045])
    items = {item.name: item for item in result.items}
    assert items["caption_y_center"].value == pytest.approx(1267 / 1920)
    assert items["caption_height"].value == pytest.approx(0.0425)
    assert items["caption_words_per_chunk"].value == 1
    assert items["shot_len_mo_dau"].value == pytest.approx(1.5)
    assert items["shot_len_than"].value == pytest.approx(1.5)
    assert items["shot_len_ket"].value == pytest.approx(2)
    assert items["cut_framing_change_ratio"].value == pytest.approx(1)
    assert items["broll_shot_len"].value == pytest.approx(2)


def test_score_splits_speaker_shots_around_broll(metrics_in_band, dna, timeline_for,
                                                 make_video, tmp_path):
    from kvai.models import Band, BrollOverlay, Rect

    tl = timeline_for(make_video(seconds=10), tmp_path / "speaker-work", [(0, 2), (2, 6),
                                                                            (6, 8), (8, 10)])
    tl.broll = [BrollOverlay(out_start=3, out_end=5, file="insert.mp4", src_start=0,
                             crop=Rect(x=0, y=0, w=608, h=1080))]
    dna.broll_shot_len = Band(p25=1, median=2, p75=3)
    metrics_in_band.duration = 10
    result = score.conformance(metrics_in_band, dna, 0.15, tl=tl)
    item = next(item for item in result.items if item.name == "shot_len_than")
    assert item.value == pytest.approx(1.5)
    assert next(i.value for i in result.items if i.name == "broll_shot_len") == pytest.approx(2)


def test_check_broll_flags_foreign_clip(tl_with_broll, cat, cfg_with_root):
    tl_with_broll.broll[0].file = "kho-canh/vali-khac/.work/x.mp4"
    result = checks.check_broll(tl_with_broll, cat, cfg_with_root("." ).nhip_noi)
    assert result.name == "canh-phu" and not result.ok


def test_check_caption_text_uses_fixed_text(prep_fixture, resolved_fixture, tl_fixture):
    from kvai.models import CaptionEvent, Token
    fixed = {ids[0]: (set(ids), replacement) for ids, replacement in resolved_fixture.fixes if ids}
    consumed = set()
    tokens = []
    for word in sorted(prep_fixture.words, key=lambda item: (item.start, item.id)):
        if word.id in resolved_fixture.removed or word.id in consumed:
            continue
        if word.id in fixed:
            ids, replacement = fixed[word.id]
            consumed.update(ids)
            tokens.append(Token(text=replacement))
        else:
            tokens.append(Token(text=word.text))
    tl_fixture.captions = [CaptionEvent(start=0, end=15,
                                       lines=[tokens],
                                       y_center=1200)]
    result = checks.check_caption_text(tl_fixture, prep_fixture, resolved_fixture)
    assert result.ok



def test_face_check_ignores_segment_starting_exactly_at_caption_end(tl_fixture):
    # Video thật: phụ đề 8 kết thúc 13,40 s, đoạn kế bắt đầu 13,40 s (mặt thấp hơn) → báo nhầm do sai số số thực.
    from kvai.models import Rect
    seg = tl_fixture.segments[0]
    mid = (seg.src_start + seg.src_end) / 2
    tl_fixture.segments[:1] = [seg.model_copy(update={"src_end": mid}), seg.model_copy(update={"src_start": mid})]
    ev = tl_fixture.captions[0]
    ev.start, ev.end = 0.0, (mid - seg.src_start) + 1e-9            # kết thúc đúng mép đoạn 2 (+ sai số)
    faces = [None] * len(tl_fixture.segments); faces[1] = Rect(x=0, y=ev.y_center - 40, w=1080, h=80)
    assert checks.check_face(tl_fixture, faces).ok
    ev.end += 0.5                                                    # thật sự kéo sang đoạn 2 → phải báo
    assert not checks.check_face(tl_fixture, faces).ok
