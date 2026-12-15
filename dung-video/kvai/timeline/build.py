from __future__ import annotations

import math
import statistics
from pathlib import Path

import numpy as np

from kvai import media
from kvai.broll import catalog as broll_catalog
from kvai.models import FaceSample, Rect, Timeline
from kvai.timeline import audio, broll, captions, cuts, framing, color
from kvai.models import Segment


def _median_face(samples: list[FaceSample], start: float, end: float):
    boxes = [sample.box for sample in samples if start <= sample.t <= end and sample.box is not None]
    if not boxes:
        return None
    return tuple(statistics.median(box[i] for box in boxes) for i in range(4))


def _project_path(value: str, root: Path) -> str:
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(root.resolve()))
    except ValueError:
        return str(resolved)


def _cap_source_end(segments: list[Segment], source_duration: float, fps: int) -> list[Segment]:
    """Keep a final quantized segment on the last complete source frame."""
    if not segments or fps <= 0:
        return segments
    last = segments[-1]
    if last.src_end <= source_duration or last.src_end - source_duration > 1 / fps + 1e-9:
        return segments
    cap = math.floor(source_duration * fps + 1e-9) / fps
    return [*segments[:-1], last.model_copy(update={"src_end": max(last.src_start, min(last.src_end, cap))})]


def _face_in_output(face, crop: Rect, src_w: int, src_h: int) -> Rect | None:
    if face is None:
        return None
    x, y, w, h = face
    left = round((x * src_w - crop.x) * 1080 / crop.w)
    top = round((y * src_h - crop.y) * 1920 / crop.h)
    return Rect(x=max(0, left), y=max(0, top),
                w=max(1, round(w * src_w * 1080 / crop.w)),
                h=max(1, round(h * src_h * 1920 / crop.h)))


def _face_luma(prep) -> float | None:
    """Measure representative source luma inside detected face boxes."""
    samples = [sample for sample in prep.faces if sample.box is not None]
    if not samples:
        return None
    count = min(12, len(samples))
    selected = [samples[round(i * (len(samples) - 1) / max(1, count - 1))] for i in range(count)]
    frames = media.frames_at(prep.source, [sample.t for sample in selected], 360)
    values = []
    for sample, frame in zip(selected, frames):
        x, y, w, h = sample.box
        left = max(0, min(frame.shape[1] - 1, round(x * frame.shape[1])))
        top = max(0, min(frame.shape[0] - 1, round(y * frame.shape[0])))
        right = max(left + 1, min(frame.shape[1], round((x + w) * frame.shape[1])))
        bottom = max(top + 1, min(frame.shape[0], round((y + h) * frame.shape[0])))
        roi = frame[top:bottom, left:right]
        if roi.size:
            bgr = roi.astype(np.float32)
            values.append(float(np.mean(0.114 * bgr[:, :, 0] + 0.587 * bgr[:, :, 1] + 0.299 * bgr[:, :, 2])))
    return float(statistics.median(values)) if values else None


def build_timeline(prep, resolved, dna, cfg, catalog=None) -> Timeline:
    params = cfg.params
    nhip = cfg.nhip_noi or {}
    fps = max(1, min(round(prep.fps), int(cfg.render.get("max_fps", 30))))
    # pause_max = p75 khoảng nghỉ của DNA (0,40 s). Lỗi cũ: lấy nhầm scene_adaptive_threshold (2,0 — ngưỡng
    # dò cắt cảnh) → mọi khoảng nghỉ dưới 2 s được giữ nguyên, "rút khoảng nghỉ" gần như không chạy.
    spans = cuts.kept_spans(prep.words, resolved.removed, dna.pause.median, dna.pause.p75,
                            float(params.get("pad_before_s", .06)), float(params.get("pad_after_s", .08)))
    spans = cuts.quantize(spans, fps)
    spans = [item[0] for item in cuts.split_long(spans, prep.words, prep.sentences, dna,
                                                  sum(end-start for start, end in spans), fps=fps)]
    spans = cuts.enforce_min(spans, float(params.get("min_shot_floor_s", .6)))
    raw_segments = []
    last_face = None
    for start, end in spans:
        face = _median_face(prep.faces, start, end)
        if face is not None:
            last_face = face
        raw_segments.append((start, end, face if face is not None else last_face))
    levels = framing.assign_levels(max(0, len(raw_segments) - 1),
                                   dna.cut_framing_change_ratio.median, dna.framing_levels)
    segments = []
    segment_faces = []
    for index, (start, end, face) in enumerate(raw_segments):
        crop = framing.crop_for(face, levels[index], prep.width, prep.height, dna.eye_y.median,
                                float(params.get("max_upscale", 1.35)), last_face if face is None else None)
        segments.append(Segment(
            src_start=start, src_end=end, crop=crop))
        segment_faces.append(face)
    push_flags = framing.choose_push_in(segments, dna.push_in_ratio)
    emphasized = {word.id: word.start for word in prep.words if word.id in resolved.emphasis}
    safe_emphasis = []
    for timestamp in emphasized.values():
        pair = cuts._boundary_words(timestamp, prep.words)
        point = (cuts._frame_safe_point(pair[0].end, pair[1].start, timestamp, fps)
                 if pair is not None else None)
        if point is not None:
            safe_emphasis.append(point)
    split_segments = framing.emphasis_split(segments, safe_emphasis,
                                            float(params.get("min_shot_floor_s", .6)))
    # Every rendered segment gets an integral frame count; align new word cuts
    # so independent FFmpeg rounding cannot accumulate duration drift.
    segments = [segment.model_copy(update={
        "src_start": round(segment.src_start * fps) / fps,
        "src_end": round(segment.src_end * fps) / fps,
    }) for segment in split_segments]
    segments = _cap_source_end(segments, prep.duration, fps)
    # Reframe split pieces with the same source crop; mark emphasis halves for a bounded push-in.
    for i, segment in enumerate(segments):
        should_push = (i < len(push_flags) and push_flags[i]) or any(
            segment.src_start == t for t in emphasized.values())
        if should_push:
            face = _median_face(prep.faces, segment.src_start, segment.src_end)
            segments[i] = framing.push_in(segment, face, prep.width, prep.height,
                                          float(params.get("max_upscale", 1.35)))
    # faces_out THEO ĐOẠN HÌNH (cùng hợp đồng với captions.build_events và QC check_face).
    faces_out = [_face_in_output(_median_face(prep.faces, seg.src_start, seg.src_end), seg.crop,
                                 prep.width, prep.height) for seg in segments]
    caption_events = captions.build_events(prep.words, resolved, segments, dna.caption,
                                           Path(dna.caption.font_file), faces_out)
    duration_out = sum(segment.src_end - segment.src_start for segment in segments)
    first_sentence_end = cuts.map_time(prep.sentences[0].end, segments) if prep.sentences else 0.0
    title = captions.title_event(resolved.title, first_sentence_end or 0.0)
    emphasis_out = [mapped for word_id, start in emphasized.items()
                    if (mapped := cuts.map_time(start, segments)) is not None]
    audio_plan = audio.plan(prep.voice_wav, dna, resolved.music, cfg.root / "assets" / "music",
                            int(params.get("fade_ms", 12)), cfg.render, cfg.root / "assets" / "sfx", emphasis_out)
    audio_plan.voice_wav = _project_path(audio_plan.voice_wav, cfg.root)
    if audio_plan.music is not None:
        audio_plan.music.path = _project_path(audio_plan.music.path, cfg.root)
    for hit in audio_plan.sfx:
        hit.path = _project_path(hit.path, cfg.root)
    overlays = broll.place(resolved, segments, prep.words, prep.sentences, dna, nhip, duration_out)
    text_style = dna.text_style
    labels = broll.label_events(overlays, text_style, caption_events, Path(dna.caption.font_file), dna.caption)
    try:
        source = str(prep.source.resolve().relative_to(cfg.root.resolve()))
    except ValueError:
        source = str(prep.source.resolve())
    face_yavg = _face_luma(prep) if params.get("color_face_floor") is not None else None
    return Timeline(fps=fps, source=source, segments=segments, captions=caption_events, title=title,
                    color=color.params(prep.raw_color, dna.color, params, face_yavg=face_yavg), lut_file=dna.lut_file,
                    audio=audio_plan, caption_style=dna.caption, broll=[item[0] for item in overlays],
                    labels=labels, text_style=text_style)
