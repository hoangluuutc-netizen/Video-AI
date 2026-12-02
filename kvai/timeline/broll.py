from __future__ import annotations

from kvai import media

import statistics
from pathlib import Path

from kvai import ffmpeg
from kvai.models import (BrollOverlay, ColorParams, LabelEvent, Rect, ResolvedPlan, Segment,
                         Sentence, StyleDNA, TextStyle, Word)
from kvai.plan.resolve import PlanError
from kvai.timeline import color as timeline_color, cuts
from kvai.timeline.captions import SAFE, text_width


def crop_for_scene(w: int, h: int, chu_the_x: float) -> Rect:
    if w <= 0 or h <= 0:
        raise ValueError("scene dimensions must be positive")
    crop_h = min(h, round(w * 16 / 9))
    crop_w = min(w, round(crop_h * 9 / 16))
    cx = min(1.0, max(0.0, chu_the_x)) * w
    x = round(min(max(cx - crop_w / 2, 0), w - crop_w))
    y = (h - crop_h) // 2
    return Rect(x=x, y=y, w=crop_w, h=crop_h)


def _scene_size(file: Path) -> tuple[int, int]:
    info = ffmpeg.probe(file)
    stream = next(s for s in info.get("streams", []) if s.get("codec_type") == "video")
    return media.display_size(stream)


def place(resolved: ResolvedPlan, segments: list[Segment], words: list[Word], sentences: list[Sentence],
          dna: StyleDNA, nhip: dict, out_duration: float) -> list[tuple[BrollOverlay, str | None]]:
    placed: list[tuple[BrollOverlay, str | None]] = []
    total = 0.0
    previous_start: float | None = None
    by_id = {w.id: w for w in words}
    sentence_by_word = {wid: sentence for sentence in sentences for wid in sentence.word_ids}
    for pick in resolved.broll:
        selected = [by_id[wid] for wid in pick.word_ids if wid in by_id]
        if not selected:
            continue
        sentence = sentence_by_word.get(selected[0].id)
        start = cuts.map_time(min(w.start for w in selected), segments)
        sentence_end = cuts.map_time(sentence.end, segments) if sentence is not None else start
        if start is None:
            continue
        if start + 1e-9 < float(nhip.get("broll_start_after_s", 2.0)):
            raise PlanError([f"canh_phu C{sentence.id if sentence else '?'} {pick.scene.id}: c\u1ea3nh ph\u1ee5 kh\u00f4ng tr\u01b0\u1edbc 2 s"])
        band = dna.broll_shot_len
        base = band.median if band is not None else float(nhip.get("broll_default_len_s", 2.0))
        length = min(band.p75, max(band.p25, base)) if band is not None else base
        end = min(start + length, (sentence_end + .5) if sentence_end is not None else start + length, out_duration)
        if end <= start:
            continue
        if previous_start is not None and start - previous_start + 1e-9 < float(nhip.get("broll_min_gap_s", 3.0)):
            raise PlanError([f"canh_phu C{sentence.id if sentence else '?'} {pick.scene.id}: kho\u1ea3ng c\u00e1ch c\u1ea3nh ph\u1ee5 d\u01b0\u1edbi 3 s"])
        duration = end - start
        if (total + duration) / max(out_duration, 1e-9) > float(nhip.get("broll_max_ratio", .4)) + 1e-9:
            raise PlanError([f"canh_phu C{sentence.id if sentence else '?'} {pick.scene.id}: t\u1ed5ng c\u1ea3nh ph\u1ee5 v\u01b0\u1ee3t 40% th\u1eddi l\u01b0\u1ee3ng"])
        file = Path(pick.scene.file)
        w, h = _scene_size(file)
        crop = crop_for_scene(w, h, pick.scene.chu_the_x)
        crop_end = None
        zoom = min(.5, max(0.0, float(nhip.get("broll_push_in", .05))))
        if zoom > 0:
            max_h = min(h, int(w * 16 / 9))
            min_h = max_h / 1.35
            end_h = max(round(crop.h * (1 - zoom)), round(min_h))
            end_w = min(crop.w, round(end_h * 9 / 16))
            end_h = round(end_w * 16 / 9)
            subject_x = min(w, max(0.0, pick.scene.chu_the_x * w))
            end_x = round(min(max(subject_x - end_w / 2, 0), w - end_w))
            end_y = round(min(max(crop.y + crop.h / 2 - end_h / 2, 0), h - end_h))
            crop_end = Rect(x=end_x, y=end_y, w=end_w, h=end_h)
        scene_color = timeline_color.params(pick.scene.color, dna.color, nhip) if pick.scene.color else ColorParams()
        placed.append((BrollOverlay(out_start=start, out_end=end, file=pick.scene.file,
                                    src_start=pick.scene.bat_dau, crop=crop,
                                    crop_end=crop_end, color=scene_color), pick.label))
        total += duration
        previous_start = start
    return placed


def label_events(placed: list[tuple[BrollOverlay, str | None]], text_style: TextStyle | None,
                 caption_events, font: Path, caption_style) -> list[LabelEvent]:
    if text_style is None:
        return []
    result=[]
    for overlay, text in placed:
        if not text:
            continue
        size = text_style.font_size or caption_style.font_size
        width = text_width(text, font, size)
        height = max(1, round((text_style.height.median or .04) * 1920))
        y = round(text_style.y_center.median * 1920)
        y = min(SAFE.y + SAFE.h - height // 2, max(SAFE.y + height // 2, y))
        overlaps = any(event.start < overlay.out_end and event.end > overlay.out_start
                       and abs(event.y_center - y) < (height + caption_style.font_size) / 2
                       for event in caption_events)
        if overlaps:
            y = SAFE.y + SAFE.h // 3
        result.append(LabelEvent(text=text, start=overlay.out_start, end=overlay.out_end, y_center=y))
    return result
