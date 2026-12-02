from __future__ import annotations

import statistics
from dataclasses import dataclass

from kvai.models import Band, StyleDNA, VideoMetrics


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


def conformance(m: VideoMetrics, dna: StyleDNA, tol_frac: float) -> ScoreReport:
    measured = []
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
        ("cut_framing_change_ratio", [m.cut_framing_change_ratio] if m.cut_framing_change_ratio is not None else [], dna.cut_framing_change_ratio),
        ("caption_y_center", m.caption.y_center if m.caption else [], dna.caption.y_center),
        ("caption_height", m.caption.height if m.caption else [], dna.caption.height),
        ("caption_words_per_chunk", m.caption.words_per_chunk if m.caption else [], dna.caption.words_per_chunk),
        ("color_yavg", [m.color.yavg], dna.color["yavg"]),
        ("color_satavg", [m.color.satavg], dna.color["satavg"]),
        ("color_uavg", [m.color.uavg], dna.color["uavg"]),
        ("color_vavg", [m.color.vavg], dna.color["vavg"]),
        ("lufs", [m.audio.lufs], Band(p25=dna.audio.lufs, median=dna.audio.lufs, p75=dna.audio.lufs)),
    ):
        value = _median(values)
        if value is not None:
            measured.append((name, value, band))
    if dna.broll_shot_len is not None and m.broll_ratio > 0:
        lengths = [shot.end - shot.start for shot in m.shots if shot.face_ratio is None]
        value = _median(lengths)
        if value is not None:
            measured.append(("broll_shot_len", value, dna.broll_shot_len))
    items = []
    for name, value, source_band in measured:
        width = max(tol_frac * (source_band.p75 - source_band.p25), .05 * abs(source_band.median))
        band = Band(p25=source_band.median - width, median=source_band.median,
                    p75=source_band.median + width)
        items.append(ScoreItem(name=name, value=float(value), band=band,
                               ok=band.p25 - 1e-9 <= value <= band.p75 + 1e-9))
    score = sum(item.ok for item in items) / len(items) if items else 1.0
    return ScoreReport(score=score, items=items)
