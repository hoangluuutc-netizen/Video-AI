from __future__ import annotations

import math

from kvai.models import Rect, Segment


def _dimensions(src_w: int, src_h: int) -> tuple[int, int, int, int]:
    if src_w <= 0 or src_h <= 0:
        raise ValueError("source dimensions must be positive")
    max_h = min(src_h, int(src_w * 16 / 9))
    max_w = min(src_w, int(max_h * 9 / 16))
    return max_w, max_h, (src_w - max_w) // 2, (src_h - max_h) // 2


def crop_for(face: tuple[float, float, float, float] | None, level: float,
             src_w: int, src_h: int, eye_y: float, max_upscale: float,
             last_face: tuple[float, float, float, float] | None) -> Rect:
    """Return a bounded 9:16 crop, framing a normalized face box."""
    if level <= 0 or max_upscale < 1:
        raise ValueError("level must be positive and max_upscale at least 1")
    base_w, base_h, base_x, base_y = _dimensions(src_w, src_h)
    face = face if face is not None else last_face
    if face is None:
        return Rect(x=base_x, y=base_y, w=base_w, h=base_h)

    fx, fy, fw, fh = face
    crop_h = min(float(base_h), max(float(base_h) / max_upscale, fh * src_h / level))
    crop_w = min(float(base_w), crop_h * 9 / 16)
    # Round outward so integer conversion cannot exceed the upscale limit.
    crop_h = min(float(base_h), math.ceil(crop_h))
    crop_w = min(float(base_w), math.ceil(crop_h * 9 / 16))
    crop_h = min(float(base_h), crop_w * 16 / 9)
    cx = (fx + fw / 2) * src_w
    eye_px = (fy + fh * 0.35) * src_h
    x = min(max(cx - crop_w / 2, 0.0), src_w - crop_w)
    y = min(max(eye_px - eye_y * crop_h, 0.0), src_h - crop_h)
    return Rect(x=round(x), y=round(y), w=max(1, round(crop_w)), h=max(1, math.floor(crop_h)))


def assign_levels(n_cuts: int, change_ratio: float, levels: list[float], seed: int = 0) -> list[float]:
    if n_cuts < 0 or not levels:
        raise ValueError("n_cuts must be nonnegative and levels nonempty")
    if len(levels) == 1 or n_cuts == 0:
        return [levels[0]] * (n_cuts + 1)
    changes = min(n_cuts, max(0, round(n_cuts * change_ratio)))
    positions = {round(i * n_cuts / changes) for i in range(1, changes + 1)} if changes else set()
    result = []
    level_index = 0
    for boundary in range(n_cuts + 1):
        if boundary and boundary in positions:
            level_index = (level_index + 1) % len(levels)
        result.append(levels[level_index])
    return result


def choose_push_in(segments: list[Segment], ratio: float, min_len: float = 1.5) -> list[bool]:
    result = [False] * len(segments)
    eligible = [i for i, segment in enumerate(segments) if segment.src_end - segment.src_start >= min_len]
    count = min(len(eligible), max(0, round(len(eligible) * ratio)))
    if count == 0:
        return result
    # Choose spaced positions deterministically, including the middle for one pick.
    chosen = {eligible[min(len(eligible) - 1, math.floor((k + 0.5) * len(eligible) / count))]
              for k in range(count)}
    for index in chosen:
        result[index] = True
    return result


def emphasis_split(segments: list[Segment], emphasis_word_starts: list[float],
                   min_len: float) -> list[Segment]:
    result: list[Segment] = []
    for segment in segments:
        points = sorted({t for t in emphasis_word_starts
                         if segment.src_start + min_len <= t <= segment.src_end - min_len})
        cursor = segment.src_start
        for point in points:
            result.append(segment.model_copy(update={"src_start": cursor, "src_end": point}))
            cursor = point
        result.append(segment.model_copy(update={"src_start": cursor}))
    return result


def push_in(seg: Segment, face: tuple[float, float, float, float] | None,
            src_w: int, src_h: int, max_upscale: float) -> Segment:
    """Set an 8% tighter end crop around the subject, bounded by source and upscale limit."""
    if src_w <= 0 or src_h <= 0 or max_upscale < 1:
        raise ValueError("source dimensions must be positive and max_upscale at least 1")
    crop = seg.crop
    max_h = min(src_h, int(src_w * 16 / 9))
    max_w = min(src_w, int(max_h * 9 / 16))
    min_h = max_h / max_upscale
    width = max(round(crop.w * .92), round(min_h * 9 / 16))
    height = max(round(crop.h * .92), round(width * 16 / 9), math.ceil(min_h))
    height = min(height, max_h)
    width = min(width, max_w, round(height * 9 / 16))
    height = min(height, round(width * 16 / 9))
    if face is None:
        cx, cy = crop.x + crop.w / 2, crop.y + crop.h / 2
    else:
        cx = (face[0] + face[2] / 2) * src_w
        cy = (face[1] + face[3] / 2) * src_h
    x = round(min(max(cx - width / 2, 0), src_w - width))
    y = round(min(max(cy - height / 2, 0), src_h - height))
    end_crop = Rect(x=x, y=y, w=max(1, width), h=max(1, height))
    return seg.model_copy(update={"crop_end": end_crop})
