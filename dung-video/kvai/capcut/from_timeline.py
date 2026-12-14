from __future__ import annotations

from pathlib import Path

from kvai import ffmpeg, media
from kvai.capcut.spec import (
    AudioClipSpec,
    CapCutSpec,
    ColorAdjustSpec,
    RectSpec,
    TextClipSpec,
    TextSpanSpec,
    VideoClipSpec,
)
from kvai.models import CaptionEvent, Timeline

IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp"})


def _probe_video_meta(path: Path, fallback_w: int, fallback_h: int) -> tuple[int, int, float | None]:
    if not path.is_file():
        return fallback_w, fallback_h, None
    try:
        info = ffmpeg.probe(path)
        vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
        w, h = media.display_size(vstream) if vstream else (fallback_w, fallback_h)
        dur = float(info.get("format", {}).get("duration", 0) or 0)
        return w, h, (dur if dur > 0 else None)
    except Exception:
        return fallback_w, fallback_h, None


def _probe_audio_duration(path: Path) -> float | None:
    if not path.is_file():
        return None
    try:
        info = ffmpeg.probe(path)
        dur = float(info.get("format", {}).get("duration", 0) or 0)
        return dur if dur > 0 else None
    except Exception:
        return None


def _db_to_linear(gain_db: float) -> float:
    return max(0.01, min(2.0, 10.0 ** (float(gain_db) / 20.0)))


def _px_to_capcut_font_size(px: int, canvas_h: int) -> float:
    # Quy đổi cỡ chữ pixel ASS (trên khung 1920px) sang thang cỡ chữ CapCut (~5.0–14.0)
    ratio = (float(px) / max(1, canvas_h)) * 1920.0
    return round(max(4.5, min(18.0, ratio / 8.5)), 2)


def _caption_to_spans(ev: CaptionEvent, main_color: str, highlight_color: str, uppercase: bool) -> tuple[str, list[TextSpanSpec]]:
    spans: list[TextSpanSpec] = []
    remaining = ev.visible_count
    lines_out: list[str] = []

    for line_idx, line in enumerate(ev.lines):
        if remaining is not None and remaining <= 0:
            break
        line_tokens = []
        for tok in line:
            if remaining is not None and remaining <= 0:
                break
            txt = tok.text.upper() if uppercase else tok.text
            line_tokens.append((txt, tok.highlight))
            if remaining is not None:
                remaining -= 1
        if not line_tokens:
            continue
        if line_idx > 0 and lines_out:
            spans.append(TextSpanSpec(text="\n", color=main_color, bold=True))
        for tok_idx, (txt, is_hl) in enumerate(line_tokens):
            piece = (" " + txt) if tok_idx > 0 else txt
            spans.append(TextSpanSpec(text=piece, color=highlight_color if is_hl else main_color, bold=True))
        lines_out.append(" ".join(t for t, _ in line_tokens))

    return "\n".join(lines_out), spans


def timeline_to_capcut_spec(tl: Timeline, work: Path, name: str | None = None) -> CapCutSpec:
    """Chuyển đổi Timeline của kvai sang CapCutSpec (chỉ dùng tính năng Free/Pro cục bộ)."""
    work = Path(work)
    source_path = Path(tl.source)
    if not source_path.is_absolute():
        source_path = (work / source_path).resolve()
    src_w, src_h, src_dur = _probe_video_meta(source_path, tl.width, tl.height)

    color_spec = ColorAdjustSpec(
        brightness=tl.color.brightness,
        contrast=tl.color.contrast,
        saturation=tl.color.saturation,
    )

    videos: list[VideoClipSpec] = []
    audios: list[AudioClipSpec] = []
    texts: list[TextClipSpec] = []

    voice_path = Path(tl.audio.voice_wav)
    if not voice_path.is_absolute():
        voice_path = (work / voice_path).resolve()
    has_separate_voice = voice_path.is_file()
    voice_dur = _probe_audio_duration(voice_path) if has_separate_voice else None

    cursor = 0.0
    for seg in tl.segments:
        seg_dur = max(0.0, seg.src_end - seg.src_start)
        if seg_dur <= 0:
            continue
        out_start = cursor
        out_end = cursor + seg_dur
        videos.append(
            VideoClipSpec(
                path=str(source_path),
                kind="video",
                out_start=out_start,
                out_end=out_end,
                src_start=seg.src_start,
                src_duration=src_dur,
                src_width=src_w,
                src_height=src_h,
                crop=RectSpec(x=seg.crop.x, y=seg.crop.y, w=seg.crop.w, h=seg.crop.h),
                crop_end=(
                    RectSpec(x=seg.crop_end.x, y=seg.crop_end.y, w=seg.crop_end.w, h=seg.crop_end.h)
                    if seg.crop_end is not None
                    else None
                ),
                volume=0.0 if has_separate_voice else 1.0,
                track=0,
                color=color_spec,
                name=source_path.name,
            )
        )
        if has_separate_voice:
            audios.append(
                AudioClipSpec(
                    path=str(voice_path),
                    out_start=out_start,
                    out_end=out_end,
                    src_start=seg.src_start,
                    src_duration=voice_dur,
                    volume=1.0,
                    fade_in_ms=tl.audio.fade_ms,
                    fade_out_ms=tl.audio.fade_ms,
                    track=0,
                    name=voice_path.name,
                )
            )
        cursor = out_end

    total_duration = cursor

    # Cảnh phụ B-roll trên Track 1 (overlay toàn khung theo crop đã tính)
    for ov in tl.broll:
        ov_path = Path(ov.file)
        if not ov_path.is_absolute():
            ov_path = (work / ov_path).resolve()
        is_photo = ov_path.suffix.lower() in IMAGE_EXTENSIONS
        ov_w, ov_h, ov_dur = _probe_video_meta(ov_path, tl.width, tl.height)
        videos.append(
            VideoClipSpec(
                path=str(ov_path),
                kind="photo" if is_photo else "video",
                out_start=ov.out_start,
                out_end=ov.out_end,
                src_start=0.0 if is_photo else ov.src_start,
                src_duration=ov_dur,
                src_width=ov_w,
                src_height=ov_h,
                crop=RectSpec(x=ov.crop.x, y=ov.crop.y, w=ov.crop.w, h=ov.crop.h),
                crop_end=(
                    RectSpec(x=ov.crop_end.x, y=ov.crop_end.y, w=ov.crop_end.w, h=ov.crop_end.h)
                    if ov.crop_end is not None
                    else None
                ),
                volume=0.0,
                track=1,
                color=ColorAdjustSpec(
                    brightness=ov.color.brightness,
                    contrast=ov.color.contrast,
                    saturation=ov.color.saturation,
                ),
                name=ov_path.name,
            )
        )

    # Nhạc nền tách riêng Track 1 (lặp sạch nếu nhạc ngắn hơn video)
    if tl.audio.music and total_duration > 0:
        music_path = Path(tl.audio.music.path)
        if not music_path.is_absolute():
            music_path = (work / music_path).resolve()
        music_vol = _db_to_linear(tl.audio.music.gain_db)
        music_dur = _probe_audio_duration(music_path) or total_duration
        t_pos = 0.0
        while t_pos + 0.05 < total_duration:
            chunk = min(music_dur, total_duration - t_pos)
            audios.append(
                AudioClipSpec(
                    path=str(music_path),
                    out_start=t_pos,
                    out_end=t_pos + chunk,
                    src_start=0.0,
                    src_duration=music_dur,
                    volume=music_vol,
                    fade_in_ms=300 if t_pos == 0.0 else 0,
                    fade_out_ms=600 if t_pos + chunk >= total_duration - 0.05 else 0,
                    track=1,
                    name=music_path.name,
                )
            )
            t_pos += chunk

    # SFX cục bộ (nếu có) trên Track 2
    for hit in tl.audio.sfx:
        sfx_path = Path(hit.path)
        if not sfx_path.is_absolute():
            sfx_path = (work / sfx_path).resolve()
        sfx_dur = _probe_audio_duration(sfx_path) or 0.6
        audios.append(
            AudioClipSpec(
                path=str(sfx_path),
                out_start=hit.t,
                out_end=min(total_duration, hit.t + sfx_dur) if total_duration > 0 else hit.t + sfx_dur,
                src_start=0.0,
                src_duration=sfx_dur,
                volume=_db_to_linear(hit.gain_db),
                track=2,
                name=sfx_path.name,
            )
        )

    # Phụ đề (Track chữ 0)
    cs = tl.caption_style
    cap_font_size = _px_to_capcut_font_size(cs.font_size, tl.height)
    stroke_w = round(min(0.2, max(0.0, cs.outline_px / 50.0)), 4)
    for ev in tl.captions:
        if ev.end <= ev.start:
            continue
        text_str, spans = _caption_to_spans(ev, cs.main_color, cs.highlight_color, cs.uppercase)
        if not text_str.strip():
            continue
        texts.append(
            TextClipSpec(
                text=text_str,
                spans=spans,
                out_start=ev.start,
                out_end=ev.end,
                y_center_px=ev.y_center,
                font_size=cap_font_size,
                color=cs.main_color,
                stroke_color=cs.outline_color if cs.outline_px > 0 else None,
                stroke_width=stroke_w,
                shadow=cs.shadow_px > 0,
                track=0,
                kind="subtitle",
            )
        )

    # Tiêu đề mở đầu & Nhãn thông số (Track chữ 1)
    ts = tl.text_style
    label_color = ts.color if ts else "#FFFFFF"
    label_box = ts.box_color if (ts and ts.box and ts.box_color) else None
    label_size = _px_to_capcut_font_size(ts.font_size if (ts and ts.font_size > 0) else 56, tl.height)

    if tl.title and tl.title.text.strip() and tl.title.end > tl.title.start:
        texts.append(
            TextClipSpec(
                text=tl.title.text.strip(),
                out_start=tl.title.start,
                out_end=tl.title.end,
                y_center_px=int(round(tl.height * 0.22)),
                font_size=round(label_size * 1.15, 2),
                color=label_color,
                stroke_color="#000000",
                stroke_width=0.08,
                shadow=True,
                box_color=label_box,
                track=1,
                kind="text",
            )
        )

    for lb in tl.labels:
        if lb.text.strip() and lb.end > lb.start:
            texts.append(
                TextClipSpec(
                    text=lb.text.strip(),
                    out_start=lb.start,
                    out_end=lb.end,
                    y_center_px=lb.y_center,
                    font_size=label_size,
                    color=label_color,
                    stroke_color="#000000",
                    stroke_width=0.06,
                    shadow=True,
                    box_color=label_box,
                    track=1,
                    kind="text",
                )
            )

    draft_name = (name or f"KVAI - {work.parent.name}").strip()
    return CapCutSpec(
        name=draft_name,
        width=tl.width,
        height=tl.height,
        fps=float(tl.fps),
        source_origin="kvai",
        videos=videos,
        audios=audios,
        texts=texts,
        lut_file=tl.lut_file,
    )
