from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path


def _plain(value: str) -> str:
    return re.sub(r"\{\\[^}]*\}", "", re.sub(r"<[^>]+>", "", value or "")).strip()


def _caption_text(event: dict) -> str:
    return " ".join(_plain(token.get("text", "")) for line in event.get("lines", [])
                    for token in line if token.get("text", "")).strip()


def _srt_time(value: float) -> str:
    ms = max(0, round(float(value) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def chon_thoi_diem_bia(timeline: dict) -> float:
    duration = sum(max(0, float(s.get("src_end", 0)) - float(s.get("src_start", 0)))
                   for s in timeline.get("segments", []))
    if duration < 1:
        return 0.0
    lo, hi = 0.5, min(6.0, duration)
    if hi < lo:
        return min(1.0, duration / 2)
    overlays = timeline.get("broll", [])
    windows = []
    cursor = 0.0
    for segment in timeline.get("segments", []):
        length = max(0.0, float(segment.get("src_end", 0)) - float(segment.get("src_start", 0)))
        a, b = max(lo, cursor), min(hi, cursor + length)
        if b > a:
            free = [(a, b)]
            for overlay in overlays:
                start, end = float(overlay.get("out_start", 0)), float(overlay.get("out_end", 0))
                next_free = []
                for left, right in free:
                    if end <= left or start >= right:
                        next_free.append((left, right))
                    else:
                        if start > left:
                            next_free.append((left, start))
                        if end < right:
                            next_free.append((end, right))
                free = next_free
            windows.extend((right - left, (left + right) / 2) for left, right in free if right > left)
        cursor += length
    return max(windows, default=(0, min(max(1.0, lo), hi)), key=lambda item: item[0])[1]


def _events(timeline: dict) -> list[tuple[float, str]]:
    out = []
    for event in timeline.get("captions", []):
        text = _caption_text(event)
        if text:
            out.append((float(event.get("start", 0)), text))
    return out


def _hook(timeline: dict, max_chars: int = 42) -> str:
    title = timeline.get("title") or {}
    text = _plain(title.get("text", ""))
    if not text:
        parts, start = [], None
        for at, caption in _events(timeline):
            if start is None:
                start = at
            if at - start > 2.5:
                break
            parts.append(caption)
            if re.search(r"[.!?…]", caption):
                break
        text = " ".join(parts)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    words = list(re.finditer(r"\S+", text))
    kept = [match.group(0) for match in words if match.end() <= max_chars]
    return " ".join(kept).rstrip(" ,;:-")


def _cover_line(text: str, limit: int = 30) -> str:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) > limit and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return r"\N".join(lines[:2])


def _summary(events: list[tuple[float, str]]) -> str:
    pieces = []
    for _, text in events:
        pieces.append(text)
        joined = " ".join(pieces)
        if re.search(r"[.!?…]", text) and len(pieces) >= 2 or len(pieces) >= 3:
            break
    text = re.sub(r"\s+", " ", " ".join(pieces)).strip()
    if len(text) > 300:
        text = text[:300].rsplit(" ", 1)[0]
    return text


def _hashtags(product: dict, common: list[str], count: int) -> str:
    values = product.get("hashtag", []) + common
    result = []
    for item in values:
        clean = re.sub(r"[^a-z0-9]", "", str(item).lower())
        if clean and clean not in result:
            result.append(clean)
    return " ".join("#" + x for x in result[:count])


def _render_caption(template: str, values: dict, limit: int) -> str:
    rendered = template.format(**values)
    rendered = re.sub(r"\n{3,}", "\n\n", rendered).strip()
    hashtags, cta = values["hashtag"], ""
    for line in rendered.splitlines():
        if line.startswith("👉"):
            cta = line
            break
    while len(rendered) > limit and values.get("tom_tat"):
        old = values["tom_tat"]
        values["tom_tat"] = old[:max(0, len(old) - (len(rendered) - limit + 1))].rsplit(" ", 1)[0]
        rendered = re.sub(r"\n{3,}", "\n\n", template.format(**values)).strip()
        if values["tom_tat"] == old:
            break
    while len(rendered) > limit and values.get("hook"):
        values["hook"] = values["hook"][:-1].rsplit(" ", 1)[0]
        rendered = re.sub(r"\n{3,}", "\n\n", template.format(**values)).strip()
    if hashtags and hashtags not in rendered:
        rendered = f"{rendered}\n{cta}\n{hashtags}".strip()
    return rendered


def _checks(events: list[tuple[float, str]], captions: dict[str, str], warnings: list[str], qc_path: Path,
            status: str = "xong") -> str:
    rows = ["# Phiếu kiểm trước khi đăng", "", "## Tự kiểm"]
    qc = qc_path.read_text(encoding="utf-8", errors="replace") if qc_path.is_file() else ""
    checks = []
    for line in qc.splitlines():
        cells = [part.strip() for part in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and cells[1] in {"ĐẠT", "TRƯỢT", "Äáº T", "TRÆ¯á»¢T"}:
            checks.append(("ĐẠT" if "ĐẠT" in cells[1] or "Äáº T" in cells[1] else "TRƯỢT", cells[0], cells[2]))
    if checks:
        rows.extend(f"- {state}: {name.strip()} {detail.strip()}" for state, name, detail in checks)
    else:
        rows.append(f"- {'ĐẠT' if status == 'xong' else 'CẦN XEM'}: trạng thái việc — {status}.")
    rows += ["", "## Cảnh báo tự động"]
    rows.extend(f"- {item}" for item in warnings) if warnings else rows.append("- Không có.")
    numpat = re.compile(r"\b(?:\d[\d.,]*|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|trăm|nghìn|ngàn|triệu)\s*(?:k|nghìn|ngàn|triệu|đ|đồng|%)?\b", re.I)
    rows += ["", "## Số và giá", "Nghe lại, đối chiếu giá thật trước khi đăng."]
    found = False
    for at, text in events:
        for match in numpat.finditer(text):
            rows.append(f"- {_srt_time(at)} — {match.group(0)} (phụ đề)")
            found = True
    for name, text in captions.items():
        for match in numpat.finditer(text):
            rows.append(f"- {name}: {match.group(0)}")
            found = True
    if not found:
        rows.append("- Không phát hiện cụm số/giá.")
    terms_path = Path(__file__).resolve().parent.parent / "mau-dang" / "tu-quang-cao.toml"
    terms = tomllib.loads(terms_path.read_text(encoding="utf-8")) if terms_path.is_file() else {"chan": {"cum": []}, "canh_bao": {"cum": []}}
    sources = [(f"phụ đề {_srt_time(t)}", x) for t, x in events]
    sources += [(k, v) for k, v in captions.items()]
    rows += ["", "## Từ ngữ quảng cáo"]
    for section, level in (("chan", "CHẶN"), ("canh_bao", "CẢNH BÁO")):
        for term in terms.get(section, {}).get("cum", []):
            pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.I)
            for source, text in sources:
                for _ in pattern.finditer(text):
                    rows.append(f"- {level}: “{term}” — {source}")
    rows.append("- Máy chỉ đánh dấu, không tự sửa lời nói của bạn.")
    rows += ["", "Video quay thật, chỉ chỉnh kỹ thuật (cắt, phụ đề, màu, âm thanh). Nếu chèn hình/giọng do AI tạo thì phải gắn nhãn nội dung AI."]
    return "\n".join(rows) + "\n"


def create(slug: str, style: str, san_pham: str | None = None, work_root: Path | None = None,
           cfg=None, warnings: list[str] | None = None, status: str = "xong") -> Path:
    root = Path(work_root or cfg.root)
    folder = root / "thanh-pham" / slug
    work = folder / "work"
    timeline = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
    source_video = folder / f"{slug}__{style}.mp4"
    if not source_video.is_file():
        raise FileNotFoundError(f"Không có video dựng: {source_video}")
    out = folder / "goi-dang"
    out.mkdir(parents=True, exist_ok=True)
    link = out / "video-9x16.mp4"
    link.unlink(missing_ok=True)
    try:
        import os
        os.link(source_video, link)
    except OSError:
        shutil.copy2(source_video, link)

    events = _events(timeline)
    srt = []
    for index, event in enumerate(timeline.get("captions", []), 1):
        text = _caption_text(event)
        if text:
            srt.extend([str(len(srt) // 4 + 1), f"{_srt_time(event['start'])} --> {_srt_time(event['end'])}", text, ""])
    (out / "phu-de.srt").write_text("\n".join(srt), encoding="utf-8", newline="\n")

    hook = _hook(timeline)
    ass = out / "cover.ass"
    safe_hook = hook.replace("{", "").replace("}", "").replace("\\", "")
    from kvai.render.ass import _font_fields
    font_family, font_bold = _font_fields(timeline.get("caption_style", {}).get("font_file", "Arial"))
    ass.write_text("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n" + f"Style: Cover,{font_family},60,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,{font_bold},0,0,0,100,100,0,0,1,5,1,8,90,90,250,1\n" + "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\nDialogue: 0,0:00:00.00,0:00:30.00,Cover,,0,0,0,," + _cover_line(safe_hook) + "\n", encoding="utf-8")
    from kvai.ffmpeg import filter_path
    fonts = cfg.root / "assets" / "fonts" if cfg is not None else Path(__file__).resolve().parent.parent / "assets" / "fonts"
    cover_filter = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,ass={filter_path(ass)}:fontsdir={filter_path(fonts)}"
    plain_filter = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    timestamp = chon_thoi_diem_bia(timeline)
    subprocess.run(["ffmpeg", "-y", "-ss", str(timestamp), "-i", str(source_video), "-frames:v", "1", "-vf", cover_filter, str(out / "anh-bia.png")], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-ss", str(timestamp), "-i", str(source_video), "-frames:v", "1", "-vf", plain_filter, str(out / "anh-bia-tron.png")], check=True, capture_output=True)
    template_path = Path(__file__).resolve().parent.parent / "mau-dang" / "caption.toml"
    product_path = Path(__file__).resolve().parent.parent / "mau-dang" / "san-pham.toml"
    template = tomllib.loads(template_path.read_text(encoding="utf-8"))
    products = tomllib.loads(product_path.read_text(encoding="utf-8")) if product_path.is_file() else {}
    product = products.get(san_pham or "", {})
    common = template.get("chung", {}).get("hashtag", [])
    caps = {}
    for platform in ("tiktok", "facebook"):
        options = template[platform]
        values = {"hook": _hook(timeline, 10000), "tom_tat": _summary(events),
                  "ten_san_pham": str(product.get("ten", "")),
                  "hashtag": _hashtags(product, common, int(options.get("so_hashtag", 0)))}
        caps[platform] = _render_caption(options["mau"], values, int(options.get("toi_da_ky_tu", 2200)))
        (out / f"caption-{platform}.txt").write_text(caps[platform] + "\n", encoding="utf-8")
    (out / "kiem-tra.md").write_text(_checks(events, {k: v for k, v in (("TikTok", caps["tiktok"]), ("Facebook", caps["facebook"]))}, warnings or [], work / "qc_report.md", status), encoding="utf-8")
    ass.unlink(missing_ok=True)
    return out
