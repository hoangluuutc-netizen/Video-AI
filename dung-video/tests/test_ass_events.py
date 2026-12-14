from kvai.models import CaptionEvent, Token
from kvai.render import ass


def test_ass_hidden_words_and_escape(tmp_path, style):
    event = CaptionEvent(start=0, end=1,
                         lines=[[Token(text="vali"), Token(text="{kéo}", highlight=True)]],
                         y_center=1300, visible_count=1)
    text = ass.write(tmp_path / "a.ass", style, [event], None).read_text(encoding="utf-8")
    assert r"{\alpha&HFF&}" in text and "{kéo}" not in text and r"\pos(540,1300)" in text


def test_ass_label_events_written(tmp_path, style):
    from kvai.models import LabelEvent
    event = LabelEvent(text="B\u00e1nh xe", start=2, end=4, y_center=500)
    text = ass.write(tmp_path / "labels.ass", style, [], None, labels=[event]).read_text(encoding="utf-8")
    assert "Style: Label," in text and ",Label,,0,0,0,," in text and r"\pos(540,500)" in text and "B\u00e1nh xe" in text


def test_write_uses_text_style_for_labels(tmp_path, caption_style):
    # Nhãn tính năng phải theo kiểu chữ đồ họa học từ TVC (màu, khối nền, cỡ), không mượn kiểu phụ đề.
    from kvai.models import Band, LabelEvent, TextStyle
    ts = TextStyle(y_center=Band(p25=.2, median=.2, p75=.2), height=Band(p25=.03, median=.03, p75=.03),
                   color="#FFFFFF", box=True, box_color="#0E7C86", font_file=caption_style.font_file, font_size=52)
    txt = ass.write(tmp_path / "a.ass", caption_style, [], None,
                    labels=[LabelEvent(text="khóa kéo", start=1, end=2, y_center=400)], label_style=ts).read_text(encoding="utf-8")
    line = next(l for l in txt.splitlines() if l.startswith("Style: Label,")).split(",")
    assert line[2] == "52" and line[6] == ass.color("#0E7C86") and line[15] == "3"


def test_nonvertical_canvas_offsets_and_clamps_text(tmp_path, caption_style):
    from kvai.models import LabelEvent, TextStyle, Band, TitleEvent
    label_style = TextStyle(y_center=Band(p25=.1, median=.1, p75=.1),
                            height=Band(p25=.04, median=.04, p75=.04), color="#FFFFFF",
                            box=False, box_color=None, font_file=caption_style.font_file, font_size=40)
    event = CaptionEvent(start=0, end=1, lines=[[Token(text="a")], [Token(text="b")]], y_center=100)
    label = LabelEvent(text="feature", start=0, end=1, y_center=100)
    text = ass.write(tmp_path / "ratio.ass", caption_style, [event], TitleEvent(text="Title", start=0, end=1),
                     labels=[label], label_style=label_style, canvas_h=1350, y_offset=500).read_text(encoding="utf-8")
    assert "PlayResY: 1350" in text
    assert r"\pos(540,84)" in text
    assert "captions" not in text
    caption_half = 2 * caption_style.font_size * .65 + caption_style.outline_px
    assert rf"\pos(540,{round(80 + caption_half)})" in text
    assert rf"\pos(540,{round(80 + 40 * .65 + max(2, round(caption_style.outline_px * 40 / caption_style.font_size)) )})" in text
