from pathlib import Path


def write(work: Path, checks, score, resolved, sheet: Path) -> Path:
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    cfg_warn = .70
    try:
        from kvai.config import load_config
        cfg_warn = float(load_config().params.get("score_warn_below", .70))
    except Exception:
        pass
    lines = ["# Báo cáo tự kiểm", "", "## Kiểm bắt buộc", "", "| Kiểm | Kết quả | Chi tiết |",
             "|---|---|---|"]
    for result in checks:
        detail = result.detail.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {result.name} | {'ĐẠT' if result.ok else 'TRƯỢT'} | {detail} |")
    lines.extend(["", "## Điểm khớp phong cách", "", f"Điểm: **{score.score:.1%}**"])
    if score.score < cfg_warn:
        lines.append(f"\nCảnh báo: điểm thấp hơn ngưỡng {cfg_warn:.0%}.")
    lines.extend(["", "| Chỉ số | Giá trị | Dải đạt | Kết quả |", "|---|---:|---:|---|"])
    for item in score.items:
        lines.append(f"| {item.name} | {item.value:.3f} | {item.band.p25:.3f}–{item.band.p75:.3f} | {'ĐẠT' if item.ok else 'LỆCH'} |")
    lines.extend(["", "## Cần soát số/giá", ""])
    lines.extend(f"- {warning}" for warning in resolved.number_warnings)
    if not resolved.number_warnings:
        lines.append("Không có cảnh báo số/giá.")
    try:
        link = Path(sheet).resolve().relative_to(work.resolve()).as_posix()
    except ValueError:
        link = Path(sheet).as_posix()
    lines.extend(["", "## Ảnh soát", "", f"![Ảnh soát 12 khung]({link})", ""])
    path = work / "qc_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
