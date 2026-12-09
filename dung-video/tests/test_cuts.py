import pytest

from kvai import models
from kvai.timeline import cuts


def test_never_cuts_inside_kept_word(words_fixture):
    spans = cuts.quantize(cuts.kept_spans(words_fixture, {3, 4}, 0.25, 0.4, 0.06, 0.08), 30)
    for word in words_fixture:
        if word.id not in {3, 4}:
            assert any(start <= word.start and word.end <= end for start, end in spans)


def test_long_pause_trimmed_to_target():
    words = [models.Word(id=0, start=0, end=1, text="a", prob=1),
             models.Word(id=1, start=3, end=4, text="b", prob=1)]
    spans = cuts.kept_spans(words, set(), 0.25, 0.4, 0.0, 0.0)
    out_gap = (spans[0][1] - words[0].end) + (words[1].start - spans[1][0])
    assert len(spans) == 2 and out_gap == pytest.approx(0.25, abs=0.01)


def test_removed_word_stays_out_of_kept_spans():
    words = [models.Word(id=0, start=0, end=.5, text="a", prob=1),
             models.Word(id=1, start=.6, end=.9, text="b", prob=1),
             models.Word(id=2, start=1, end=1.5, text="c", prob=1)]
    spans = cuts.kept_spans(words, {1}, .25, .4, 0, 0)
    assert len(spans) == 2
    assert not any(start < .9 and end > .6 for start, end in spans)


def test_quantize_on_frame_grid():
    start, end = cuts.quantize([(0.517, 1.204)], 30)[0]
    assert round(start * 30, 6) == int(round(start * 30)) and start <= 0.517 and end >= 1.204


def test_split_long_prefers_sentence_boundary(long_span_fixture, dna):
    fixture = long_span_fixture
    parts = cuts.split_long(fixture.spans, fixture.words, fixture.sentences, dna, 60.0)
    assert len(parts) == 4 and not parts[0][1] and all(flag for _, flag in parts[1:])
    assert parts[1][0][0] == pytest.approx(fixture.sentence_starts[1], abs=0.1)


def test_map_time():
    rect = models.Rect(x=0, y=0, w=9, h=16)
    segments = [models.Segment(src_start=1, src_end=2, crop=rect),
                models.Segment(src_start=5, src_end=6, crop=rect)]
    assert cuts.map_time(5.5, segments) == pytest.approx(1.5)
    assert cuts.map_time(3.0, segments) is None


def _w(i, s, e):
    return models.Word(id=i, start=s, end=e, text="x", prob=1)


def test_long_pause_trimmed_to_target_with_real_padding():
    # Đệm thật (0,06 / 0,08 s) nằm TRONG khoảng nghỉ mục tiêu, không cộng thêm ra ngoài.
    ws = [_w(0, 0, 1), _w(1, 3, 4)]
    spans = cuts.kept_spans(ws, set(), 0.25, 0.4, 0.06, 0.08)
    out_gap = (spans[0][1] - ws[0].end) + (ws[1].start - spans[1][0])
    assert len(spans) == 2 and out_gap == pytest.approx(0.25, abs=0.01)


def test_silence_after_removed_stumble_is_trimmed():
    # nói (0–1) · vấp (1.2–1.6, bỏ) · im 1,4 s · nói lại (3–4): quãng im sau chỗ vấp không được giữ lại.
    ws = [_w(0, 0, 1), _w(1, 1.2, 1.6), _w(2, 3, 4)]
    spans = cuts.kept_spans(ws, {1}, 0.25, 0.4, 0.06, 0.08)
    out_gap = (spans[0][1] - ws[0].end) + (ws[2].start - spans[1][0])
    assert len(spans) == 2 and out_gap <= 0.25 + 0.01
    assert spans[0][1] <= 1.2 and spans[1][0] >= 1.6        # không lấy phần đã bỏ
