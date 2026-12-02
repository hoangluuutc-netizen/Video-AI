from __future__ import annotations

import math
from collections.abc import Iterable

from kvai.models import Segment, Sentence, StyleDNA, Word

Span = tuple[float, float]


def kept_spans(words: list[Word], removed: set[int], pause_target: float,
               pause_max: float, pad_before: float, pad_after: float) -> list[Span]:
    """Build source spans around retained words, trimming long pauses."""
    all_ordered = sorted(words, key=lambda w: (w.start, w.end, w.id))
    ordered = [word for word in all_ordered if word.id not in removed]
    deleted = [word for word in all_ordered if word.id in removed]
    if not ordered:
        return []

    result: list[Span] = []
    group_start = ordered[0].start
    group_end = ordered[0].end
    previous = ordered[0]
    for word in ordered[1:]:
        gap = word.start - previous.end
        deleted_between = [item for item in deleted
                           if item.start < word.start and item.end > previous.end]
        if deleted_between:
            first_deleted = min(item.start for item in deleted_between)
            last_deleted = max(item.end for item in deleted_between)
            result.append((max(0.0, group_start - pad_before),
                           min(previous.end + pad_after, first_deleted)))
            group_start = max(word.start, last_deleted + pad_before)
            group_end = word.end
        elif gap > pause_max:
            # Tổng khoảng nghỉ giữ lại = pause_target, chia đôi hai bên; đệm nằm TRONG khoảng đó
            # (trước đây cộng đệm ra ngoài và trừ đệm trước hai lần → còn ~0,45 s thay vì 0,25 s).
            half = pause_target / 2
            left_end = previous.end + max(pad_after, half)
            right_start = word.start - max(pad_before, half)
            result.append((max(0.0, group_start - pad_before), left_end))
            group_start = right_start + pad_before   # lần append sau trừ lại pad_before
            group_end = word.end
        else:
            group_end = max(group_end, word.end)
        previous = word

    result.append((max(0.0, group_start - pad_before), group_end + pad_after))
    # Padding may not cross the trimmed join between neighboring output spans.
    return [(start, end) for start, end in result if end > start]


def quantize(spans: list[Span], fps: float) -> list[Span]:
    if fps <= 0:
        raise ValueError("fps must be positive")
    return [(math.floor(start * fps + 1e-9) / fps,
             math.ceil(end * fps - 1e-9) / fps) for start, end in spans]


def _section(t: float, duration_out: float) -> str:
    if t < 3.0:
        return "mo_dau"
    if duration_out > 0 and t >= duration_out * 0.85:
        return "ket"
    return "than"


def _boundaries(start: float, end: float, words: list[Word], sentences: list[Sentence]) -> list[tuple[float, bool]]:
    sentence_starts = sorted({s.start for s in sentences if start + 1e-6 < s.start < end - 1e-6})
    if sentence_starts:
        return [(point, True) for point in sentence_starts]
    ordered = sorted((w for w in words if start < w.start < end), key=lambda w: w.start)
    candidates: list[tuple[float, float]] = []
    for left, right in zip(ordered, ordered[1:]):
        candidates.append(((left.end + right.start) / 2, max(0.0, right.start - left.end)))
    return [(point, False) for point, _ in sorted(candidates, key=lambda item: (-item[1], item[0]))]


def split_long(spans: list[Span], words: list[Word], sentences: list[Sentence],
               dna: StyleDNA, duration_out: float) -> list[tuple[Span, bool]]:
    result: list[tuple[Span, bool]] = []
    for span_start, span_end in spans:
        cursor = span_start
        first = True
        while span_end - cursor > dna.shot_len[_section((cursor + span_end) / 2, duration_out)].p75:
            section = _section((cursor + span_end) / 2, duration_out)
            target = dna.shot_len[section].median
            candidates = [point for point, _ in _boundaries(cursor, span_end, words, sentences)
                         if point > cursor + 1e-6 and point < span_end - 1e-6]
            if not candidates:
                break
            viable = [point for point in candidates if point - cursor <= target * 1.5]
            point = min(viable or candidates, key=lambda p: (abs((p - cursor) - target), p))
            # Sentence boundaries are explicitly marked as content-safe reframing points.
            sentence_boundary = any(abs(point - sentence.start) <= 1e-6 for sentence in sentences)
            result.append(((cursor, point), False if first else sentence_boundary))
            cursor = point
            first = False
        result.append(((cursor, span_end), False if first else True))
    return result


def enforce_min(spans: list[Span], min_len: float) -> list[Span]:
    if not spans or min_len <= 0:
        return list(spans)
    result = list(spans)
    i = 0
    while i < len(result):
        start, end = result[i]
        if end - start < min_len and len(result) > 1:
            if i > 0 and abs(result[i - 1][1] - start) <= 1e-6:
                result[i - 1] = (result[i - 1][0], end)
                result.pop(i)
                i = max(i - 1, 0)
            elif i + 1 < len(result) and abs(end - result[i + 1][0]) <= 1e-6:
                result[i] = (start, result[i + 1][1])
                result.pop(i + 1)
            else:
                i += 1
        else:
            i += 1
    return result


def map_time(t_src: float, segments: list[Segment]) -> float | None:
    out_start = 0.0
    for segment in segments:
        duration = segment.src_end - segment.src_start
        if segment.src_start <= t_src <= segment.src_end:
            return out_start + (t_src - segment.src_start)
        out_start += duration
    return None
