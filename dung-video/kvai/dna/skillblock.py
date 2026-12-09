from pathlib import Path


START = "<!-- DNA:BAT-DAU -->"
END = "<!-- DNA:KET-THUC -->"


def _summary(dna) -> list[str]:
    cap = dna.caption
    mode = "từng từ" if cap.mode == "tung-tu" else "nối tiếp"
    music = "có" if dna.audio.has_music else "không"
    broll = getattr(dna, "broll_shot_len", None)
    broll_text = f"; cảnh phụ ~{broll.median:.1f} s" if broll is not None else ""
    return [f"- `{dna.style}` v{dna.version} ({dna.n_refs} video mẫu): phụ đề {mode} {cap.main_color}/{cap.highlight_color}, "
            f"{cap.words_per_chunk.median:g} từ/cụm, y={cap.y_center.median:.3f}, "
            f"font {Path(cap.font_file).name if cap.font_file else 'chưa chọn'} cỡ {cap.font_size}"
            f"{', VIẾT HOA' if cap.uppercase else ''}; {dna.audio.lufs:.1f} LUFS, nhạc {music}{broll_text}."]


def _replace(skill_md: Path, lines: list[str]) -> None:
    path = Path(skill_md)
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError("SKILL.md cần đúng một cặp dấu DNA theo đúng thứ tự")
    updated = text[:text.index(START)] + "\n".join([START, *lines, END]) + text[text.index(END) + len(END):]
    path.write_text(updated, encoding="utf-8")


def update(skill_md: Path, dna) -> None:
    """Ghi tóm tắt MỘT DNA (giữ cho tương thích)."""
    _replace(skill_md, _summary(dna))


def update_all(skill_md: Path, root: Path) -> None:
    """Ghi tóm tắt MỌI phong cách đã duyệt (có dna/<style>/current.txt), xếp theo tên."""
    from kvai.models import StyleDNA
    lines: list[str] = []
    for pointer in sorted((Path(root) / "dna").glob("*/current.txt")):
        version_dir = pointer.parent / pointer.read_text(encoding="utf-8").strip()
        dna_file = version_dir / "style_dna.json"
        if dna_file.is_file():
            lines += _summary(StyleDNA.model_validate_json(dna_file.read_text(encoding="utf-8")))
    _replace(skill_md, lines or ["- Chưa có phong cách nào được duyệt."])


def refresh(root: Path) -> None:
    """Cập nhật khối DNA trong SKILL.md của dự án nếu tệp có mặt."""
    skill_path = Path(root) / ".claude" / "skills" / "auto-style-video-editor" / "SKILL.md"
    if skill_path.exists():
        update_all(skill_path, root)
