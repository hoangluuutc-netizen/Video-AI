from kvai.models import Rect, Word
from kvai.timeline import captions


def test_caption_moves_below_face():
    y = captions.place(0.55, 160, Rect(x=300, y=700, w=480, h=500), 24)
    assert y - 80 >= 700 + 500 + 24 and y + 80 <= 1440


def test_caption_always_inside_safe():
    y = captions.place(0.90, 160, None, 24)
    assert 120 <= y - 80 and y + 80 <= 1440


def test_chunk_wraps_within_safe_width(style, font):
    words = [(Word(id=i, start=i, end=i + .5, text="chốngtrầyxướcsiêubền", prob=1),
              "chốngtrầyxướcsiêubền", False) for i in range(4)]
    for lines in captions.chunk(words, style, font):
        assert len(lines) <= style.lines
        for line in lines:
            assert captions.text_width(" ".join(token.text for token in line), font,
                                       style.font_size) <= 870


def test_keyword_highlight_and_fix_applied(resolved_ctx):
    events = captions.build_events(*resolved_ctx)
    tokens = [token for event in events for line in event.lines for token in line]
    assert any(token.text == "360°" for token in tokens)
    assert any(token.highlight for token in tokens)


def test_caption_avoids_faces_of_all_segments_it_spans(caption_style, font):
    # faces_out là danh sách THEO ĐOẠN HÌNH (không theo từ). Cụm phụ đề vắt qua vết cắt phải né mặt của cả hai đoạn.
    from kvai.models import ResolvedPlan, Rect, Segment, Word
    R = Rect(x=0, y=0, w=608, h=1080)
    segs = [Segment(src_start=0.0, src_end=1.0, crop=R), Segment(src_start=1.0, src_end=2.0, crop=R)]
    words = [Word(id=i, start=0.2 + i * 0.3, end=0.4 + i * 0.3, text=t, prob=1) for i, t in enumerate("ví da bò thật".split())]
    resolved = ResolvedPlan(removed=set(), fixes=[], keywords=set(), emphasis=[], title=None, music=None, number_warnings=[])
    faces_out = [None, Rect(x=300, y=900, w=480, h=500)]       # đoạn 2 (khung sát) mặt thấp: 900–1400 px
    (ev,) = captions.build_events(words, resolved, segs, caption_style.model_copy(update={"words_per_chunk": caption_style.words_per_chunk.model_copy(update={"median": 4})}), font, faces_out)
    half = (caption_style.font_size + caption_style.outline_px * 2) // 2
    assert ev.y_center - half >= 900 + 500 + 24 or ev.y_center + half <= 900 - 24
