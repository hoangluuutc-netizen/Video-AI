import pytest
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


@pytest.mark.parametrize("font_file, family, bold", [
    ("assets/fonts/Montserrat-Bold.ttf", "Montserrat", "-1"),                  # họ chuẩn + kiểu Bold
    ("assets/fonts/BeVietnamPro-ExtraBold.ttf", "Be Vietnam Pro ExtraBold", "0"),  # họ riêng, không đậm thêm giả
])
def test_header_uses_font_family_not_path(caption_style, font_file, family, bold):
    # libass chọn font theo TÊN HỌ; ghi đường dẫn tệp thì nó lặng lẽ thay bằng font mặc định của Windows.
    h = ass.header(caption_style.model_copy(update={"font_file": font_file}), None)
    cap = next(l for l in h.splitlines() if l.startswith("Style: Cap,")).split(",")
    assert cap[1] == family and cap[7] == bold


def test_label_outline_scales_with_size(caption_style):
    # Viền nhãn tỉ lệ theo cỡ chữ như phụ đề (6 px cho 65 px) — nhãn 43 px viền 4 px, không dày như phụ đề.
    from kvai.models import Band, TextStyle
    cap = caption_style.model_copy(update={"font_size": 65, "outline_px": 6})
    ts = TextStyle(y_center=Band(p25=.3, median=.3, p75=.3), height=Band(p25=.02, median=.02, p75=.02),
                   color="#FFFFFF", box=False, box_color=None, font_file=cap.font_file, font_size=43)
    line = next(l for l in ass.header(cap, None, label=ts).splitlines() if l.startswith("Style: Label,")).split(",")
    assert line[16] == "4"
