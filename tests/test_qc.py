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
