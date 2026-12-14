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


def _map_output_time(timeline: dict, output_time: float) -> tuple[int, float, float]:
    cursor = 0.0
    segments = timeline.get("segments", [])
    for index, segment in enumerate(segments):
        start, end = float(segment["src_start"]), float(segment["src_end"])
        duration = max(0.0, end - start)
        if output_time < cursor + duration or index == len(segments) - 1:
            local = min(max(0.0, output_time - cursor), duration)
            return index, start + local, local
        cursor += duration
    raise ValueError("Timeline không có đoạn để chọn ảnh bìa")


def _cover_filter(timeline: dict, index: int, local_time: float, work: Path) -> str:
    from kvai.render.video import _crop_filter, _filter_color
    from kvai.models import ColorParams, Rect
    segment = timeline["segments"][index]
    crop = Rect.model_validate(segment["crop"])
    crop_end = Rect.model_validate(segment["crop_end"]) if segment.get("crop_end") else None
    duration = float(segment["src_end"]) - float(segment["src_start"])
    filters = ["setpts=PTS-STARTPTS", _crop_filter(crop, crop_end, duration), "scale=1080:1920:flags=lanczos",
               _filter_color(ColorParams.model_validate(timeline["color"]))]
    if timeline.get("lut_file"):
        from kvai.ffmpeg import filter_path
        lut = Path(timeline["lut_file"])
        if not lut.is_absolute():
            lut = Path(work).parent.parent / lut
        filters.append(f"lut3d=file={filter_path(lut)}")
    filters.extend(["setsar=1", f"fps={timeline.get('fps', 30)}", f"select='gte(t,{local_time:.6f})'", "select='eq(n,0)'", "format=yuv420p"])
    return ",".join(filters)


def _cover_text_filter(ass: Path, fonts_dir: Path) -> str:
    from kvai.ffmpeg import filter_path
    return f"ass={filter_path(ass)}:fontsdir={filter_path(fonts_dir)}"


def _events(timeline: dict) -> list[tuple[float, str]]:
    out = []
    for event in timeline.get("captions", []):
        text = _caption_text(event)
        if text:
            out.append((float(event.get("start", 0)), text))
    return out


_NUM_WORD = r"(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|mươi|trăm|nghìn|ngàn|triệu|tỷ)"
_MONEY_UNIT = r"(?:k|nghìn|ngàn|triệu|tỷ|vnđ|đồng|đ|%|phần\s+trăm)"
_DIGIT_UNIT = r"(?:k|nghìn|ngàn|triệu|tỷ|vnđ|đồng|đ|%|phần\s+trăm)(?:\s+đồng)?"
_NUMBER_PATTERNS = [
    re.compile(r"(?<!\w)\d[\d.,]*(?:\s*" + _DIGIT_UNIT + r")?(?:\s+(?:\d[\d.,]*|" + _NUM_WORD + r"))?(?!\w)", re.I),
    re.compile(r"(?<!\w)" + _NUM_WORD + r"(?:\s+" + _NUM_WORD + r")*\s+" + _MONEY_UNIT + r"(?!\w)", re.I),
]


def _number_spans(text: str, words_only_with_unit: bool = False) -> list[tuple[int, int]]:
    spans = []
    for index, pattern in enumerate(_NUMBER_PATTERNS):
        if words_only_with_unit and index == 0:
            continue
        spans.extend((match.start(), match.end()) for match in pattern.finditer(text))
    return sorted(set(spans))


def _cut_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 0, limit + 1)
    if cut <= 0:
        cut = limit
    for start, end in _number_spans(text):
        if start < cut < end:
            cut = start
            break
    return text[:cut].rstrip(" ,;:-.")


def _sentence_ranges(timeline: dict, sentence: dict) -> list[tuple[float, float]]:
    source_start, source_end = float(sentence.get("start", 0)), float(sentence.get("end", 0))
    output_ranges = []
    cursor = 0.0
    for segment in timeline.get("segments", []):
        start, end = float(segment.get("src_start", 0)), float(segment.get("src_end", 0))
        overlap = max(0.0, min(source_end, end) - max(source_start, start))
        if overlap:
            output_ranges.append((cursor + max(0.0, source_start - start), cursor + min(end, source_end) - start))
        cursor += max(0.0, end - start)
    return output_ranges


def _sentence_events(timeline: dict, sentence: dict, resolved: dict | None = None) -> str:
    output_ranges = _sentence_ranges(timeline, sentence)
    pieces = []
    for at, text in _events(timeline):
        if any(start - 0.08 <= at < end for start, end in output_ranges):
            pieces.append(text)
    text = re.sub(r"\s+", " ", " ".join(pieces)).strip()
    if sentence.get("word_ids"):
        ids = set(sentence["word_ids"])
        plan = resolved or {}
        removed = ids.intersection(plan.get("removed", []))
        expected = len(ids) - len(removed)
        for word_ids, replacement in plan.get("fixes", []):
            overlap = ids.intersection(word_ids)
            if overlap:
                expected -= len(overlap)
                expected += len(str(replacement).split())
        text = " ".join(text.split()[:max(0, expected)])
    original = str(sentence.get("text", "")).strip()
    if text and re.search(r"[.!?…]$", original) and not re.search(r"[.!?…]$", text):
        text += original[-1]
    return text


def _hook(timeline: dict, max_chars: int = 42, sentences: list[dict] | None = None,
          resolved: dict | None = None) -> str:
    title = timeline.get("title") or {}
    text = ""
    if sentences:
        removed = set((resolved or {}).get("removed", []))
        sentence = next((row for row in sentences if any(word_id not in removed for word_id in row.get("word_ids", []))), None)
        if sentence:
            text = _sentence_events(timeline, sentence, resolved) or _plain(sentence.get("text", ""))
    if not text:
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
    text = text[:1].upper() + text[1:] if text else text
    return _cut_text(text, max_chars)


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


def _summary(timeline: dict, sentences: list[dict] | None = None, resolved: dict | None = None) -> str:
    if sentences:
        removed = set((resolved or {}).get("removed", []))
        kept = [row for row in sentences if any(word_id not in removed for word_id in row.get("word_ids", []))]
        if len(kept) > 1:
            pieces = []
            for sentence in kept[1:]:
                text = _sentence_events(timeline, sentence, resolved) or _plain(sentence.get("text", ""))
                if text:
                    text = text[:1].upper() + text[1:]
                    candidate = " ".join([*pieces, text])
                    if len(candidate) > 300:
                        continue
                    pieces.append(text)
                if len(pieces) >= 3:
                    break
            return " ".join(piece.rstrip() for piece in pieces)
    return ""


def _hashtags(product: dict, common: list[str], count: int) -> str:
    values = product.get("hashtag", []) + common
    result = []
    for item in values:
        clean = re.sub(r"[^a-z0-9]", "", str(item).lower())
        if clean and clean not in result:
            result.append(clean)
    return " ".join("#" + x for x in result[:count])


def _render_caption(template: str, values: dict, limit: int) -> str:
    safe_template = template
    if not values.get("ten_san_pham"):
        safe_template = safe_template.replace("\n{ten_san_pham}\n", "\n")
    rendered = safe_template.format(**values)
    rendered = re.sub(r"\n{3,}", "\n\n", rendered).strip()
    hashtags, cta = values["hashtag"], ""
    for line in rendered.splitlines():
        if line.startswith("👉"):
            cta = line
            break
    while len(rendered) > limit and values.get("tom_tat"):
        old = values["tom_tat"]
        values["tom_tat"] = _cut_text(old, max(0, len(old) - (len(rendered) - limit + 1)))
        rendered = re.sub(r"\n{3,}", "\n\n", safe_template.format(**values)).strip()
        if values["tom_tat"] == old:
            break
    while len(rendered) > limit and values.get("hook"):
        values["hook"] = _cut_text(values["hook"], max(0, len(values["hook"]) - 1))
        rendered = re.sub(r"\n{3,}", "\n\n", safe_template.format(**values)).strip()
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
    rows += ["", "## Số và giá", "Nghe lại, đối chiếu giá thật trước khi đăng."]
    found = False
    for at, text in events:
        for start, end in _number_spans(text):
            rows.append(f"- {_srt_time(at)} — {text[start:end]} (phụ đề)")
            found = True
    for name, text in captions.items():
        for start, end in _number_spans(text):
            rows.append(f"- {name}: {text[start:end]}")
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
    sentences_path = work / "sentences.json"
    resolved_path = work / "resolved_plan.json"
    sentences = json.loads(sentences_path.read_text(encoding="utf-8")) if sentences_path.is_file() else []
    resolved = json.loads(resolved_path.read_text(encoding="utf-8")) if resolved_path.is_file() else {}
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

    hook = _hook(timeline, sentences=sentences, resolved=resolved)
    ass = out / "cover.ass"
    safe_hook = hook.replace("{", "").replace("}", "").replace("\\", "")
    from kvai.render.ass import _font_fields
    font_family, font_bold = _font_fields(timeline.get("caption_style", {}).get("font_file", "Arial"))
    ass.write_text("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n" + f"Style: Cover,{font_family},60,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,{font_bold},0,0,0,100,100,0,0,1,5,1,8,90,90,250,1\n" + "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\nDialogue: 0,0:00:00.00,0:00:30.00,Cover,,0,0,0,," + _cover_line(safe_hook) + "\n", encoding="utf-8")
    timestamp = chon_thoi_diem_bia(timeline)
    segment_index, source_time, local_time = _map_output_time(timeline, timestamp)
    source_frame = work / "source.mp4"
    if not source_frame.is_file():
        raise FileNotFoundError(f"Không có video nguồn trong work: {source_frame}")
    source_seek = source_time - local_time
    fonts = cfg.root / "assets" / "fonts" if cfg is not None else Path(__file__).resolve().parent.parent / "assets" / "fonts"
    plain_filter = _cover_filter(timeline, segment_index, local_time, work)
    cover_filter = f"{plain_filter},{_cover_text_filter(ass, fonts)}"
    subprocess.run(["ffmpeg", "-y", "-ss", str(source_seek), "-i", str(source_frame), "-frames:v", "1", "-vf", cover_filter, str(out / "anh-bia.png")], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-ss", str(source_seek), "-i", str(source_frame), "-frames:v", "1", "-vf", plain_filter, str(out / "anh-bia-tron.png")], check=True, capture_output=True)
    template_path = Path(__file__).resolve().parent.parent / "mau-dang" / "caption.toml"
    product_path = Path(__file__).resolve().parent.parent / "mau-dang" / "san-pham.toml"
    template = tomllib.loads(template_path.read_text(encoding="utf-8"))
    products = tomllib.loads(product_path.read_text(encoding="utf-8")) if product_path.is_file() else {}
    product = products.get(san_pham or "", {})
    common = template.get("chung", {}).get("hashtag", [])
    caps = {}
    for platform in ("tiktok", "facebook"):
        options = template[platform]
        values = {"hook": _hook(timeline, 10000, sentences, resolved), "tom_tat": _summary(timeline, sentences, resolved),
                  "ten_san_pham": str(product.get("ten", "")),
                  "hashtag": _hashtags(product, common, int(options.get("so_hashtag", 0)))}
        caps[platform] = _render_caption(options["mau"], values, int(options.get("toi_da_ky_tu", 2200)))
        (out / f"caption-{platform}.txt").write_text(caps[platform] + "\n", encoding="utf-8")
    check_events = events
    if sentences:
        check_events = []
        for sentence in sentences:
            resolved_removed = set(resolved.get("removed", []))
            if not any(word_id not in resolved_removed for word_id in sentence.get("word_ids", [])):
                continue
            text = _sentence_events(timeline, sentence, resolved)
            ranges = _sentence_ranges(timeline, sentence)
            if text and ranges:
                check_events.append((ranges[0][0], text))
    (out / "kiem-tra.md").write_text(_checks(check_events, {k: v for k, v in (("TikTok", caps["tiktok"]), ("Facebook", caps["facebook"]))}, warnings or [], work / "qc_report.md", status), encoding="utf-8")
    ass.unlink(missing_ok=True)
    return out
