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
