from __future__ import annotations

import statistics
from dataclasses import dataclass

from kvai.models import Band, StyleDNA, Timeline, VideoMetrics


@dataclass
class ScoreItem:
    name: str
    value: float
    band: Band
    ok: bool


@dataclass
class ScoreReport:
    score: float
    items: list[ScoreItem]


def _median(values):
    return statistics.median(values) if values else None


def _visible_speech_intervals(tl: Timeline) -> list[tuple[float, float, int]]:
    intervals: list[tuple[float, float, int]] = []
    cursor = 0.0
    overlays = sorted((item.out_start, item.out_end) for item in tl.broll)
    for index, segment in enumerate(tl.segments):
        duration = max(0.0, segment.src_end - segment.src_start)
        start, end = cursor, cursor + duration
        cursor = end
        pieces = [(start, end)]
        for cover_start, cover_end in overlays:
            next_pieces = []
            for left, right in pieces:
                if cover_end <= left or cover_start >= right:
                    next_pieces.append((left, right))
                    continue
                if cover_start > left:
                    next_pieces.append((left, min(cover_start, right)))
                if cover_end < right:
                    next_pieces.append((max(cover_end, left), right))
            pieces = next_pieces
        intervals.extend((left, right, index) for left, right in pieces if right > left)
    return intervals


def _timeline_metrics(tl: Timeline, dna: StyleDNA, caption_heights: list[float] | None):
    intervals = _visible_speech_intervals(tl)
    measured = []
    duration = sum(max(0.0, segment.src_end - segment.src_start) for segment in tl.segments)
    for section, band in dna.shot_len.items():
        values = []
        for start, end, _ in intervals:
            midpoint = (start + end) / 2
            if ((midpoint < 3 if section == "mo_dau" else
                 midpoint >= duration * .85 if section == "ket" else
                 3 <= midpoint < duration * .85)):
                values.append(end - start)
        value = _median(values)
        if value is not None:
            measured.append((f"shot_len_{section}", value, band))

    framing_changes = []
    for (start, end, first_index), (next_start, _, next_index) in zip(intervals, intervals[1:]):
        # A b-roll interval breaks speaker-shot adjacency; only compare actual cuts.
        if abs(next_start - end) > 1e-6 or first_index == next_index:
            continue
        first_h = tl.segments[first_index].crop.h
        next_h = tl.segments[next_index].crop.h
        if first_h > 0 and next_h > 0:
            framing_changes.append(abs(next_h - first_h) / first_h >= .05)
    ratio = sum(framing_changes) / len(framing_changes) if framing_changes else None
    if ratio is not None:
        measured.append(("cut_framing_change_ratio", ratio, dna.cut_framing_change_ratio))

    y_centers = [event.y_center / 1920 for event in tl.captions]
    words_per_chunk = []
    for event in tl.captions:
        token_count = sum(len(line) for line in event.lines)
        if tl.caption_style.mode == "tung-tu" and event.visible_count != token_count:
            continue
        words_per_chunk.append(float(token_count))
    for name, values, band in (
        ("caption_y_center", y_centers, dna.caption.y_center),
        ("caption_height", caption_heights or [], dna.caption.height),
        ("caption_words_per_chunk", words_per_chunk, dna.caption.words_per_chunk),
    ):
        value = _median(values)
        if value is not None:
            measured.append((name, value, band))
    if dna.broll_shot_len is not None and tl.broll:
        value = _median([item.out_end - item.out_start for item in tl.broll])
        if value is not None:
            measured.append(("broll_shot_len", value, dna.broll_shot_len))
    return measured


def conformance(m: VideoMetrics, dna: StyleDNA, tol_frac: float, tl: Timeline | None = None,
                caption_heights: list[float] | None = None) -> ScoreReport:
    measured = []
    if tl is None:
        for section, band in dna.shot_len.items():
            values = [shot.end - shot.start for shot in m.shots
                      if (((shot.start + shot.end) / 2) < 3 if section == "mo_dau" else
                          ((shot.start + shot.end) / 2) >= m.duration * .85 if section == "ket" else
                          3 <= (shot.start + shot.end) / 2 < m.duration * .85)]
            value = _median(values)
            if value is not None:
                measured.append((f"shot_len_{section}", value, band))
    for name, values, band in (
        ("pause", m.pauses, dna.pause),
        ("cut_framing_change_ratio", [m.cut_framing_change_ratio] if tl is None and m.cut_framing_change_ratio is not None else [], dna.cut_framing_change_ratio),
        ("caption_y_center", m.caption.y_center if tl is None and m.caption else [], dna.caption.y_center),
        ("caption_height", m.caption.height if tl is None and m.caption else [], dna.caption.height),
        ("caption_words_per_chunk", m.caption.words_per_chunk if tl is None and m.caption else [], dna.caption.words_per_chunk),
        ("color_yavg", [m.color.yavg], dna.color["yavg"]),
        ("color_satavg", [m.color.satavg], dna.color["satavg"]),
        ("color_uavg", [m.color.uavg], dna.color["uavg"]),
        ("color_vavg", [m.color.vavg], dna.color["vavg"]),
        ("lufs", [m.audio.lufs], Band(p25=dna.audio.lufs, median=dna.audio.lufs, p75=dna.audio.lufs)),
    ):
        value = _median(values)
        if value is not None:
            measured.append((name, value, band))
    if tl is not None:
        measured.extend(_timeline_metrics(tl, dna, caption_heights))
    elif dna.broll_shot_len is not None and m.broll_ratio > 0:
        lengths = [shot.end - shot.start for shot in m.shots if shot.face_ratio is None]
        value = _median(lengths)
        if value is not None:
            measured.append(("broll_shot_len", value, dna.broll_shot_len))
    items = []
    for name, value, source_band in measured:
        width = max(tol_frac * (source_band.p75 - source_band.p25), .05 * abs(source_band.median))
        band = Band(p25=source_band.p25 - width, median=source_band.median,
                    p75=source_band.p75 + width)
        items.append(ScoreItem(name=name, value=float(value), band=band,
                               ok=band.p25 - 1e-9 <= value <= band.p75 + 1e-9))
    score = sum(item.ok for item in items) / len(items) if items else 1.0
    return ScoreReport(score=score, items=items)
