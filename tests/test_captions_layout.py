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
