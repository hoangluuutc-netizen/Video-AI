from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from kvai import ffmpeg
from kvai.models import BrollCatalog, Rect, ResolvedPlan, Timeline
from kvai.text import norm
from kvai.timeline.captions import SAFE, text_width


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def check_duration(out_dur: float, tl: Timeline, src_dur: float) -> CheckResult:
    expected = sum(segment.src_end - segment.src_start for segment in tl.segments)
    ok = abs(out_dur - expected) <= 1 / max(1, tl.fps) + 1e-6 and out_dur <= src_dur + 1 / max(1, tl.fps) + 1e-6
    return CheckResult("thoi-luong", ok, f"video {out_dur:.3f}s; timeline {expected:.3f}s; gốc {src_dur:.3f}s")


def check_words_intact(tl: Timeline, prep, resolved: ResolvedPlan) -> CheckResult:
    failures = []
    for word in prep.words:
        if word.id in resolved.removed:
            continue
        containers = [seg for seg in tl.segments if seg.src_start <= word.start + 1e-8 and seg.src_end >= word.end - 1e-8]
        if len(containers) != 1:
            failures.append(f"từ {word.id}")
    return CheckResult("tu-nguyen-ven", not failures,
                       "Mọi từ giữ nằm trọn trong một đoạn." if not failures else "Bị cắt: " + ", ".join(failures))


def check_loudness(lufs: float, tp: float, target: float) -> CheckResult:
    ok = abs(lufs - target) <= 1.0 and tp <= -1.0
    return CheckResult("do-to", ok, f"{lufs:.1f} LUFS (mục tiêu {target:.1f}); đỉnh {tp:.1f} dBTP")


def _inside(rect: Rect, safe: Rect) -> bool:
    return rect.x >= safe.x and rect.y >= safe.y and rect.x + rect.w <= safe.x + safe.w and rect.y + rect.h <= safe.y + safe.h


def check_safe_zone(tl: Timeline) -> CheckResult:
    failures = []
    for i, event in enumerate(tl.captions, 1):
        h = max(1, tl.caption_style.font_size + 2 * tl.caption_style.outline_px) * max(1, len(event.lines))
        width = min(SAFE.w, round(max((text_width(" ".join(token.text for token in line),
                                                Path(tl.caption_style.font_file), tl.caption_style.font_size)
                                       for line in event.lines), default=1) + 2 * tl.caption_style.outline_px))
        rect = Rect(x=SAFE.x + (SAFE.w - width) // 2, y=event.y_center - h // 2, w=width, h=h)
        if not _inside(rect, SAFE):
            failures.append(f"phụ đề {i} ({rect.x},{rect.y},{rect.w},{rect.h})")
    if tl.title is not None:
        h = round(tl.caption_style.font_size * 1.3 + 2 * tl.caption_style.outline_px)
        size = round(tl.caption_style.font_size * 1.3)
        width = min(SAFE.w, round(text_width(tl.title.text, Path(tl.caption_style.font_file), size)) +
                    2 * tl.caption_style.outline_px)
        rect = Rect(x=SAFE.x + (SAFE.w - width) // 2, y=SAFE.y, w=width, h=h)
        if not _inside(rect, SAFE):
            failures.append("tiêu đề")
    return CheckResult("vung-an-toan", not failures,
                       "Phụ đề/tiêu đề nằm trong vùng an toàn." if not failures else "Ngoài vùng an toàn: " + ", ".join(failures))


def check_face(tl: Timeline, faces_out: list[Rect | None]) -> CheckResult:
    collisions = []
    for index, event in enumerate(tl.captions, 1):
        height = max(1, tl.caption_style.font_size + tl.caption_style.outline_px * 2) * max(1, len(event.lines))
        top, bottom = event.y_center - height // 2, event.y_center + height // 2
        relevant = []
        cursor = 0.0
        for seg_index, segment in enumerate(tl.segments):
            end = cursor + segment.src_end - segment.src_start
            # Dung sai 1 ms: đoạn bắt đầu ĐÚNG lúc phụ đề kết thúc không tính là trùng (sai số số thực).
            if event.start < end - 1e-3 and event.end > cursor + 1e-3 and seg_index < len(faces_out) and faces_out[seg_index]:
                relevant.append(faces_out[seg_index])
            cursor = end
        if any(top < face.y + face.h + 24 and bottom > face.y - 24 for face in relevant):
            collisions.append(f"phụ đề {index}")
    return CheckResult("khong-che-mat", not collisions,
                       "Phụ đề không chồng mặt." if not collisions else "Có thể chồng mặt: " + ", ".join(collisions))


def check_caption_text(tl: Timeline, prep, resolved: ResolvedPlan) -> CheckResult:
    fixes = {ids[0]: (set(ids), replacement) for ids, replacement in resolved.fixes if ids}
    expected = []
    consumed = set()
    for word in sorted(prep.words, key=lambda item: (item.start, item.id)):
        if word.id in resolved.removed or word.id in consumed:
            continue
        if word.id in fixes:
            ids, replacement = fixes[word.id]
            consumed.update(ids)
            expected.extend(norm(replacement).split())
        else:
            expected.extend(norm(word.text).split())
    actual = []
    for event in tl.captions:
        tokens = [norm(token.text) for line in event.lines for token in line]
        if tl.caption_style.mode == "tung-tu" and event.visible_count is not None:
            if tokens and 0 < event.visible_count <= len(tokens):
                actual.extend(tokens[event.visible_count - 1].split())
        else:
            actual.extend(word for token in tokens for word in token.split())
    ok = actual == expected
    return CheckResult("chu-khop-loi", ok,
                       "Chữ phụ đề khớp lời đã giữ/sửa." if ok else f"Lệch chữ: phụ đề {actual!r}; lời {expected!r}")


def check_black_freeze(out: Path, tl: Timeline) -> CheckResult:
    joins = []
    cursor = 0.0
    for segment in tl.segments[:-1]:
        cursor += segment.src_end - segment.src_start
        joins.append(cursor)
    if not joins:
        return CheckResult("den-dung-hinh", True, "Không có mối nối cần kiểm tra.")
    result = ffmpeg.run(["-i", str(out), "-vf", "blackdetect=d=0.1:pix_th=0.10,freezedetect=n=0.003:d=0.5", "-an", "-f", "null", "-"])
    stderr = result.stderr or ""
    intervals = []
    for match in re.finditer(r"black_start:([\d.]+)\s+black_end:([\d.]+)", stderr):
        intervals.append((float(match.group(1)), float(match.group(2)), "đen"))
    for match in re.finditer(r"freeze_start:\s*([\d.]+).*?freeze_duration:\s*([\d.]+)", stderr):
        start, duration = map(float, match.groups())
        intervals.append((start, start + duration, "đứng hình"))
    failures = [f"{kind} tại {join:.2f}s" for join in joins for start, end, kind in intervals
                if end >= join - .2 and start <= join + .2]
    return CheckResult("den-dung-hinh", not failures,
                       "Không phát hiện đen/đứng hình quanh mối nối." if not failures else "; ".join(failures))


def check_broll(tl: Timeline, catalog: BrollCatalog | None, nhip: dict) -> CheckResult:
    errors = []
    allowed = set()
    if catalog is not None:
        allowed = {Path(scene.file).as_posix().casefold() for scene in catalog.scenes}
    previous = None
    total = 0.0
    for overlay in sorted(tl.broll, key=lambda item: item.out_start):
        if Path(overlay.file).as_posix().casefold() not in allowed:
            errors.append(f"tệp ngoài danh mục: {overlay.file}")
        if overlay.out_start + 1e-9 < float(nhip.get("broll_start_after_s", 2.0)):
            errors.append(f"cảnh bắt đầu trước {nhip.get('broll_start_after_s', 2.0)}s")
        if previous is not None and overlay.out_start - previous < float(nhip.get("broll_min_gap_s", 3.0)) - 1e-9:
            errors.append(f"khoảng cách cảnh dưới {nhip.get('broll_min_gap_s', 3.0)}s")
        previous = overlay.out_start
        total += overlay.out_end - overlay.out_start
    duration = sum(segment.src_end - segment.src_start for segment in tl.segments)
    ratio = total / duration if duration else 0.0
    if ratio > float(nhip.get("broll_max_ratio", .4)) + 1e-9:
        errors.append(f"tổng cảnh phụ {ratio:.1%} vượt giới hạn")
    for label in tl.labels:
        height = max(1, round((tl.text_style.height.median if tl.text_style else .04) * 1920))
        rect = Rect(x=SAFE.x, y=label.y_center - height // 2, w=SAFE.w, h=height)
        if not _inside(rect, SAFE):
            errors.append(f"nhãn ngoài vùng an toàn: {label.text}")
        if any(caption.start < label.end and caption.end > label.start and
               abs(caption.y_center - label.y_center) < (height + tl.caption_style.font_size) / 2
               for caption in tl.captions):
            errors.append(f"nhãn chồng phụ đề: {label.text}")
    return CheckResult("canh-phu", not errors, "Cảnh phụ đạt luật." if not errors else "; ".join(errors))


def run_all(out: Path, tl: Timeline, prep, resolved: ResolvedPlan,
            metrics=None, faces_out: list[Rect | None] | None = None,
            catalog: BrollCatalog | None = None, nhip: dict | None = None) -> list[CheckResult]:
    from kvai import ffmpeg
    info = ffmpeg.probe(out)
    video = next(s for s in info["streams"] if s.get("codec_type") == "video")
    out_dur = float(video.get("duration", info["format"].get("duration", 0)))
    results = [check_duration(out_dur, tl, prep.duration), check_words_intact(tl, prep, resolved)]
    if metrics is not None:
        results.append(check_loudness(metrics.audio.lufs, metrics.audio.true_peak, tl.audio.lufs))
    results.extend([check_safe_zone(tl), check_face(tl, faces_out or []),
                    check_caption_text(tl, prep, resolved), check_black_freeze(out, tl)])
    if tl.broll:
        results.append(check_broll(tl, catalog, nhip or {}))
    return results
