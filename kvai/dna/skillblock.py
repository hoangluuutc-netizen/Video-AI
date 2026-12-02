from pathlib import Path


START = "<!-- DNA:BAT-DAU -->"
END = "<!-- DNA:KET-THUC -->"


def update(skill_md: Path, dna) -> None:
    path = Path(skill_md)
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError("SKILL.md cần đúng một cặp dấu DNA theo đúng thứ tự")
    cap = dna.caption
    mode = "từng từ" if cap.mode == "tung-tu" else "nối tiếp"
    lines = [START, f"- DNA: {dna.style} v{dna.version}; {dna.n_refs} video mẫu.",
             f"- Nhịp cú máy (giây): mở {dna.shot_len['mo_dau'].median:.2f}, thân {dna.shot_len['than'].median:.2f}, kết {dna.shot_len['ket'].median:.2f}.",
             f"- Phụ đề: {mode}, {cap.main_color}/{cap.highlight_color}, {cap.words_per_chunk.median:g} từ mỗi nhóm, vị trí y={cap.y_center.median:.3f}.",
             f"- Chữ: {cap.font_file or 'chưa chọn font'}, cỡ {cap.font_size}, viết hoa={str(cap.uppercase).lower()}.",
             f"- Âm thanh: {dna.audio.lufs:.1f} LUFS; nhạc={'có' if dna.audio.has_music else 'không'}.", END]
    updated = text[:text.index(START)] + "\n".join(lines) + text[text.index(END) + len(END):]
    path.write_text(updated, encoding="utf-8")
