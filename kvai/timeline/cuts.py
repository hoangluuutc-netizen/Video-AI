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


def _frame_safe_point(left: float, right: float, desired: float, fps: int) -> float | None:
    low = math.ceil(left * fps - 1e-9)
    high = math.floor(right * fps + 1e-9)
    if low > high:
        return None
    frame = min(high, max(low, round(desired * fps)))
    return frame / fps


def _boundary_words(t: float, words: list[Word]):
    left = [word for word in words if word.end <= t + 1e-9]
    right = [word for word in words if word.start >= t - 1e-9]
    if not left or not right:
        return None
    before = max(left, key=lambda word: (word.end, word.id))
    after = min(right, key=lambda word: (word.start, word.id))
    return (before, after) if before.end <= after.start else None


def _boundaries(start: float, end: float, words: list[Word], sentences: list[Sentence],
                fps: int | None = None) -> list[tuple[float, bool]]:
    sentence_starts = sorted({s.start for s in sentences if start + 1e-6 < s.start < end - 1e-6})
    ordered = sorted((w for w in words if start < w.start < end), key=lambda w: (w.start, w.id))
    candidates: list[tuple[float, float]] = []
    for left, right in zip(ordered, ordered[1:]):
        desired = (left.end + right.start) / 2
        point = (_frame_safe_point(left.end, right.start, desired, fps) if fps else desired)
        if point is not None:
            candidates.append((point, max(0.0, right.start - left.end)))
    if fps:
        safe_sentences = []
        for sentence_start in sentence_starts:
            pair = _boundary_words(sentence_start, words)
            if pair is None:
                continue
            point = _frame_safe_point(pair[0].end, pair[1].start, sentence_start, fps)
            if point is not None:
                safe_sentences.append(point)
        sentence_starts = safe_sentences
    # Sentence boundaries are preferred when they are near the target, but a
    # sparse sentence list must not force a shot to run for an entire sentence.
    return ([(point, True) for point in sentence_starts] +
            [(point, False) for point, _ in sorted(candidates, key=lambda item: (-item[1], item[0]))])


def split_long(spans: list[Span], words: list[Word], sentences: list[Sentence],
               dna: StyleDNA, duration_out: float, fps: int | None = None) -> list[tuple[Span, bool]]:
    result: list[tuple[Span, bool]] = []
    output_offset = 0.0
    for span_start, span_end in spans:
        cursor = span_start
        first = True
        while True:
            output_cursor = output_offset + cursor - span_start
            section = _section(output_cursor, duration_out)
            if span_end - cursor <= dna.shot_len[section].p75:
                break
            target = dna.shot_len[section].median
            boundaries = [(point, is_sentence) for point, is_sentence in
                          _boundaries(cursor, span_end, words, sentences, fps)
                          if point > cursor + 1e-6 and point < span_end - 1e-6]
            candidates = [point for point, _ in boundaries]
            if not candidates:
                break
            viable = [(point, is_sentence) for point, is_sentence in boundaries
                      if point - cursor <= target * 1.5]
            preferred = [point for point, is_sentence in boundaries
                         if is_sentence and point - cursor <= max(
                             dna.shot_len[section].p75, dna.shot_len["than"].p75)]
            options = preferred or [point for point, _ in viable]
            point = min(options or candidates, key=lambda p: (abs((p - cursor) - target), p))
            # Sentence boundaries are explicitly marked as content-safe reframing points.
            sentence_boundary = any(abs(point - sentence.start) <= 1e-6 for sentence in sentences)
            result.append(((cursor, point), False if first else sentence_boundary))
            cursor = point
            first = False
        result.append(((cursor, span_end), False if first else True))
        output_offset += span_end - span_start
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
