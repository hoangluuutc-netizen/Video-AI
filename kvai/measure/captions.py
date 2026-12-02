from dataclasses import dataclass
from collections import Counter
from functools import lru_cache

import numpy as np

from kvai.models import CaptionMetrics, Word

Box = tuple[int, int, int, int]


@dataclass
class Track:
    times: list[float]
    boxes: list[Box]


@lru_cache(maxsize=1)
def _ocr_engine():
    from rapidocr import RapidOCR
    # Mặc định RapidOCR ("min" 736) phóng khung 405x720 lên 736x1308 → 1,56 s/khung; "max" 960 giữ nguyên cỡ → 0,27 s/khung, hộp chữ như nhau.
    return RapidOCR(params={"Det.limit_type": "max", "Det.limit_side_len": 960})


def detect_boxes(frame: np.ndarray) -> list[Box]:
    engine = _ocr_engine()
    out = engine(frame, use_det=True, use_cls=False, use_rec=False)
    polygons = getattr(out, "boxes", None)
    if polygons is None:
        return []
    result = []
    for polygon in polygons:
        pts = np.asarray(polygon)
        x1, y1 = np.floor(pts.min(axis=0)).astype(int)
        x2, y2 = np.ceil(pts.max(axis=0)).astype(int)
        result.append((int(x1), int(y1), int(x2 - x1), int(y2 - y1)))
    return result


def _iou(a: Box, b: Box) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    union = a[2] * a[3] + b[2] * b[3] - intersection
    return intersection / union if union else 0.0


def _tracks(frames_boxes: list[tuple[float, list[Box]]]) -> list[Track]:
    tracks: list[Track] = []
    active: list[Track] = []
    for t, boxes in frames_boxes:
        used = set()
        next_active = []
        for box in boxes:
            choices = [(max(_iou(box, tr.boxes[-1]) for tr in [track]), track) for track in active if id(track) not in used]
            best = max(choices, key=lambda pair: pair[0], default=(0.0, None))
            if best[0] >= 0.9:
                track = best[1]
                track.times.append(t)
                track.boxes.append(box)
                used.add(id(track))
            else:
                track = Track([t], [box])
                tracks.append(track)
            next_active.append(track)
        active = next_active
    return tracks


def split_fixed(tracks: list[Track], fixed_s: float) -> tuple[list[Track], list[Track]]:
    fixed, moving = [], []
    for track in tracks:
        (fixed if track.times[-1] - track.times[0] >= fixed_s else moving).append(track)
    return fixed, moving


def _change_times(frames_boxes: list[tuple[float, list[Box]]]) -> list[float]:
    """Thời điểm bắt đầu mỗi cụm phụ đề: số hộp đổi, hoặc một hộp không còn khớp (IoU < 0.5) hộp nào của khung trước."""
    result, prev = [], []
    for t, boxes in frames_boxes:
        if boxes and (len(boxes) != len(prev) or any(max(_iou(b, p) for p in prev) < 0.5 for b in boxes)):
            result.append(t)
        prev = boxes
    return result


def _line_count(boxes: list[Box]) -> int:
    """Số dòng chữ: hộp có tâm dọc gần nhau (< nửa chiều cao) là cùng một dòng — bộ dò hay tách một dòng thành nhiều hộp."""
    if not boxes:
        return 0
    centers = sorted(b[1] + b[3] / 2 for b in boxes)
    half_h = float(np.median([b[3] for b in boxes])) / 2
    return 1 + sum(1 for a, b in zip(centers, centers[1:]) if b - a > half_h)


def _words_per_chunk(change_times: list[float], words: list[Word]) -> list[float]:
    if len(change_times) < 2:
        return []
    return [sum(a <= (w.start + w.end) / 2 < b for w in words) for a, b in zip(change_times, change_times[1:])]


def dominant_colors(frame: np.ndarray, boxes: list[Box]) -> tuple[str, str | None]:
    h, w = frame.shape[:2]
    regions = []
    for x, y, bw, bh in boxes:
        crop = frame[max(0, y):min(h, y + bh), max(0, x):min(w, x + bw)]
        if crop.size:
            regions.append(crop.reshape(-1, 3))
    pixels = np.concatenate(regions) if regions else frame.reshape(-1, 3)
    bright = pixels[(pixels.min(axis=1) > 190) & ((pixels.max(axis=1) - pixels.min(axis=1)) < 45)]
    if len(bright):
        main_rgb = np.median(bright, axis=0)[::-1].astype(int)
    else:
        main_rgb = np.median(pixels, axis=0)[::-1].astype(int)
    yellow = pixels[(pixels[:, 2] > 150) & (pixels[:, 1] > 120) & (pixels[:, 0] < 130)]
    hi = np.median(yellow, axis=0)[::-1].astype(int) if len(yellow) else None
    main = "#%02X%02X%02X" % tuple(main_rgb)
    highlight = "#%02X%02X%02X" % tuple(hi) if hi is not None else None
    return main, highlight


def analyze(frames: list[tuple[float, np.ndarray]], words: list[Word], frame_h: int, fixed_s: float) -> tuple[CaptionMetrics | None, bool]:
    detected = [(t, detect_boxes(frame)) for t, frame in frames]
    tracks = _tracks(detected)
    fixed, moving = split_fixed(tracks, fixed_s)
    title = any(np.mean([b[1] for b in tr.boxes]) < frame_h * 0.35 and tr.times[0] <= 3 for tr in fixed)
    if not moving:
        return None, title
    fixed_boxes = {(t, b) for tr in fixed for t, b in zip(tr.times, tr.boxes)}
    caption_only = [(t, [b for b in boxes if (t, b) not in fixed_boxes]) for t, boxes in detected]
    change_times = _change_times(caption_only)
    if len(change_times) < 2:
        return None, title
    moving_boxes = [b for track in moving for b in track.boxes]
    heights = [b[3] / frame_h for b in moving_boxes]
    ycenters = [(b[1] + b[3] / 2) / frame_h for b in moving_boxes]
    chunks = _words_per_chunk(change_times, words)
    growing = sum(b[2] >= a[2] * 1.1 for a, b in zip(moving_boxes, moving_boxes[1:]))
    mode = "tung-tu" if len(moving_boxes) > 1 and growing / (len(moving_boxes) - 1) >= 0.3 and max(b[2] for b in moving_boxes) >= 2 * max(1, min(b[2] for b in moving_boxes)) else "cum"
    colors = [dominant_colors(frame, boxes) for (_, frame), (_, boxes) in zip(frames, caption_only) if boxes]
    main = Counter(c[0] for c in colors).most_common(1)[0][0] if colors else "#FFFFFF"
    highlight = Counter(c[1] for c in colors if c[1]).most_common(1)[0][0] if any(c[1] for c in colors) else None
    lines = [_line_count(boxes) for _, boxes in caption_only if boxes]
    metrics = CaptionMetrics(y_center=ycenters, height=heights, words_per_chunk=chunks, lines=lines,
                             mode=mode, main_color=main, highlight_color=highlight)
    return metrics, title
