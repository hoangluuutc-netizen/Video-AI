from kvai.models import CaptionEvent, Token
from kvai.render import ass


def test_ass_hidden_words_and_escape(tmp_path, style):
    event = CaptionEvent(start=0, end=1,
                         lines=[[Token(text="vali"), Token(text="{kéo}", highlight=True)]],
                         y_center=1300, visible_count=1)
    text = ass.write(tmp_path / "a.ass", style, [event], None).read_text(encoding="utf-8")
    assert r"{\alpha&HFF&}" in text and "{kéo}" not in text and r"\pos(540,1300)" in text
