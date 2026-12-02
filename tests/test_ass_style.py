from kvai.render import ass


def test_ass_color_bgr():
    assert ass.color("#FFD400") == "&H0000D4FF"


def test_ass_header_playres(caption_style):
    header = ass.header(caption_style, title_size=None)
    assert "PlayResX: 1080" in header and "PlayResY: 1920" in header and "Style: Cap," in header


def test_skillblock_idempotent(tmp_path, dna):
    from kvai.dna import skillblock
    path = tmp_path / "SKILL.md"
    path.write_text("a\n<!-- DNA:BAT-DAU -->\ncu\n<!-- DNA:KET-THUC -->\nb\n", encoding="utf-8")
    skillblock.update(path, dna)
    first = path.read_text(encoding="utf-8")
    skillblock.update(path, dna)
    assert path.read_text(encoding="utf-8") == first and "cu" not in first and first.startswith("a\n")


def test_ass_label_style_with_box(caption_style):
    from kvai.models import Band, TextStyle
    style = TextStyle(y_center=Band(p25=.2, median=.2, p75=.2), height=Band(p25=.05, median=.05, p75=.05),
                      color="#FFFFFF", box=True, box_color="#0E7C86",
                      font_file="assets/fonts/BeVietnamPro-Bold.ttf", font_size=90)
    header = ass.header(caption_style, None, label=style)
    line = next(l for l in header.splitlines() if l.startswith("Style: Label,"))
    assert ",3," in line and ass.color("#0E7C86") in line
