from pathlib import Path


def write(path: Path, dna, consistency=None, sheet_links: list[str] | None = None,
          nhip_noi: dict | None = None) -> Path:
    path = Path(path)
    rows = ["# Báo cáo DNA phong cách", "", f"- Phong cách: **{dna.style}** v{dna.version}",
            f"- Video mẫu: {dna.n_refs}", "", "## Chỉ số", "", "| Chỉ số | p25 | Trung vị | p75 |", "|---|---:|---:|---:|"]
    def row(name, b):
        rows.append(f"| {name} | {b.p25:.3f} | {b.median:.3f} | {b.p75:.3f} |")
    for name, value in dna.shot_len.items(): row(f"Độ dài cú máy — {name}", value)
    row("Khoảng nghỉ", dna.pause)
    if dna.speech_rate: row("Tốc độ nói", dna.speech_rate)
    row("Vị trí mắt", dna.eye_y); row("Thay đổi khung hình", dna.cut_framing_change_ratio)
    rows.append(f"| Mức khung hình | {', '.join(f'{x:.3f}' for x in dna.framing_levels)} | — | — |")
    rows.append(f"| Tỉ lệ cú máy đẩy gần | {dna.push_in_ratio:.3f} | — | — |")
    rows.append(f"| Tỉ lệ hình không có mặt | {dna.broll_ratio:.3f} | — | — |")
    row("Phụ đề — vị trí", dna.caption.y_center); row("Phụ đề — chiều cao", dna.caption.height)
    row("Phụ đề — số từ/cụm", dna.caption.words_per_chunk)
    for name, value in dna.color.items(): row(f"Màu — {name}", value)
    row("Âm thanh — LUFS", type(dna.pause)(p25=dna.audio.lufs, median=dna.audio.lufs, p75=dna.audio.lufs))
    rows += ["", "## Phụ đề", "", f"Màu chính: <span style=\"color:{dna.caption.main_color}\">■</span> {dna.caption.main_color} · "
             f"màu nhấn: <span style=\"color:{dna.caption.highlight_color}\">■</span> {dna.caption.highlight_color}",
              "", "## Âm thanh", "", f"{dna.audio.lufs:.1f} LUFS · nhạc: {'có' if dna.audio.has_music else 'không'} · "
              f"mức nhạc: {dna.audio.music_offset_db if dna.audio.music_offset_db is not None else 'không đo được'} dB", "",
             "## Đồng nhất", "", consistency.table_md if consistency else "Chưa có báo cáo đồng nhất.", "", "## Ảnh mẫu", ""]
    if nhip_noi is not None:
        marker = rows.index("## Đồng nhất")
        section = ["## Nhịp nói (mặc định, `kvai.toml [nhip_noi]`)", "", "| Thông số | Giá trị |", "|---|---|"]
        section.extend(f"| `{name}` | `{value}` |" for name, value in nhip_noi.items())
        rows[marker:marker] = section + [""]
    marker = rows.index("## Đồng nhất")
    visual = ["## Chất hình (từ TVC)", "", "| Chỉ số | Giá trị |", "|---|---|"]
    visual.extend(f"| Màu — {name} | {value.median:.3f} |" for name, value in dna.color.items())
    if dna.broll_shot_len is not None:
        visual.append(f"| Độ dài cú máy TVC | {dna.broll_shot_len.p25:.3f} / {dna.broll_shot_len.median:.3f} / {dna.broll_shot_len.p75:.3f} s |")
    if dna.text_style is None:
        visual.append("| Chữ đồ họa | Không đo được |")
    else:
        ts = dna.text_style
        swatches = f"<span style=\"color:{ts.color}\">■</span> {ts.color}"
        if ts.box_color:
            swatches += f" · nền <span style=\"color:{ts.box_color}\">■</span> {ts.box_color}"
        visual.append(f"| Chữ đồ họa | {swatches} · khối nền: {'có' if ts.box else 'không'} · y={ts.y_center.median:.3f} · cao={ts.height.median:.3f} |")
    rows[marker:marker] = visual + [""]
    rows += [f"- [{link}]({link})" for link in (sheet_links or [])]
    path.write_text("\n".join(rows).rstrip() + "\n", encoding="utf-8")
    return path
