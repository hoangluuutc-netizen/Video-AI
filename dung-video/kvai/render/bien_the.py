"""Pure timeline transforms and ffmpeg rendering for Facebook ad variants."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from kvai import ffmpeg
from kvai.models import LabelEvent, Timeline, TitleEvent
from kvai.render import ass
from kvai.render.ti_le import KHUNG, _concat_source

CARD_S = 2.0
JOIN_S = .020


def transform_timeline(tl: Timeline, a: float | None, b: float | None, c: float,
                       hook: str, cta: str) -> tuple[Timeline, float, float]:
    """Return shifted/clipped overlay events, open duration and expected total duration."""
    body = sum(seg.src_end - seg.src_start for seg in tl.segments)
    cut = min(body, max(0.0, c))
    open_start = max(0.0, (a or 0.0) - .08) if a is not None and b is not None else None
    open_end = min(body, b + .12) if b is not None else None
    open_len = max(0.0, open_end - open_start) if open_start is not None else 0.0
    captions = []
    if open_start is not None:
        for event in tl.captions:
            start, end = max(event.start, a), min(event.end, b)
            if end > start:
                captions.append(event.model_copy(update={"start": start - open_start, "end": end - open_start}))
    for event in tl.captions:
        start, end = max(0.0, event.start), min(cut, event.end)
        if end > start:
            captions.append(event.model_copy(update={"start": start + open_len, "end": end + open_len}))
    title_duration = max(2.0, min(3.5, open_len)) if open_len else 3.0
    title = TitleEvent(text=hook, start=0, end=title_duration)
    labels = []
    for event in tl.labels:
        start, end = max(0.0, event.start), min(cut, event.end)
        if end > start:
            labels.append(event.model_copy(update={"start": start + open_len, "end": end + open_len}))
    broll = []
    for event in tl.broll:
        start, end = max(0.0, event.out_start), min(cut, event.out_end)
        if end > start:
            broll.append(event.model_copy(update={"out_start": start + open_len, "out_end": end + open_len}))
    result = tl.model_copy(update={"captions": captions, "title": title, "labels": labels, "broll": broll})
    return result, open_len, open_len + cut + CARD_S


def build_video_filter(open_span: tuple[float, float] | None, cut: float, total_body: float,
                       ratio: str, y: int, ass_path: Path, fonts_dir: Path, cta: str,
                       broll=None) -> tuple[str, str]:
    """Build a filter graph from flattened-source trims; no ffmpeg invocation."""
    if ratio not in {"9x16", "4x5"}:
        raise ValueError(f"Tỉ lệ không hợp lệ: {ratio}")
    height = 1920 if ratio == "9x16" else KHUNG["4x5"]
    pieces = []
    if open_span is not None:
        pieces.append(f"[0:v]trim=start={open_span[0]:.6f}:end={open_span[1]:.6f},setpts=PTS-STARTPTS[vopen]")
    pieces.append(f"[0:v]trim=start=0:end={cut:.6f},setpts=PTS-STARTPTS[vbody]")
    labels = "".join(f"[{name}]" for name in (["vopen", "vbody"] if open_span is not None else ["vbody"]))
    count = 2 if open_span is not None else 1
    pieces.append(f"{labels}concat=n={count}:v=1:a=0[vcat]")
    current = "vcat"
    for index, (overlay, _) in enumerate(broll or [], start=2):
        shifted, combined = f"br{index}", f"vpre{index}"
        crop_y = 0 if ratio == "9x16" else (1920-height)//2
        pieces.append(f"[{index}:v]setpts=PTS-STARTPTS+{overlay.out_start:.6f}/TB,crop=1080:{height}:0:{crop_y}[{shifted}]")
        pieces.append(f"[{current}][{shifted}]overlay=enable='between(t,{overlay.out_start:.6f},{overlay.out_end:.6f})':eof_action=pass[{combined}]")
        current = combined
    y_expr = "0" if ratio == "9x16" else str(y)
    pieces.append(f"[{current}]crop=1080:{height}:0:{y_expr},tpad=stop_mode=clone:stop_duration={CARD_S:.3f},"
                  f"eq=brightness=-0.15:enable='gte(t,{total_body:.6f})',"
                  f"boxblur=20:2:enable='gte(t,{total_body:.6f})',"
                  f"ass={ffmpeg.filter_path(ass_path)}:fontsdir={ffmpeg.filter_path(fonts_dir)}[vout]")
    audio_parts = []
    audio_labels = []
    index = 0
    if open_span is not None:
        start, end = open_span
        audio_parts.append(f"[1:a]atrim=start={start:.6f}:end={end:.6f},asetpts=PTS-STARTPTS,"
                           f"afade=t=in:st=0:d={JOIN_S},afade=t=out:st={max(0, end-start-JOIN_S):.6f}:d={JOIN_S}[a{index}]")
        audio_labels.append(f"[a{index}]"); index += 1
    audio_parts.append(f"[1:a]atrim=start=0:end={cut:.6f},asetpts=PTS-STARTPTS,"
                       f"afade=t=in:st=0:d={JOIN_S},afade=t=out:st={max(0, cut-JOIN_S):.6f}:d={JOIN_S}[a{index}]")
    audio_labels.append(f"[a{index}]")
    audio_parts.append(f"{''.join(audio_labels)}concat=n={len(audio_labels)}:v=0:a=1,"
                       f"apad=pad_dur={CARD_S:.3f},atrim=duration={total_body+CARD_S:.6f}[aout]")
    # End card audio is silent: fade the spoken stream out at the body boundary.
    audio_parts[-1] = audio_parts[-1].replace(
        f"apad=pad_dur={CARD_S:.3f},atrim=duration={total_body+CARD_S:.6f}",
        f"apad=pad_dur={CARD_S:.3f},afade=t=out:st={max(0,total_body-JOIN_S):.6f}:d={JOIN_S},atrim=duration={total_body+CARD_S:.6f}")
    return ";".join(pieces + audio_parts), "[vout]"


def render(tl: Timeline, work: Path, out: Path, ratio: str, y: int,
           open_span: tuple[float, float] | None, cut: float, hook: str, cta: str,
           expected: float, encoder: str = "auto") -> Path:
    work, out = Path(work), Path(out)
    video_path = _concat_source(work, tl)
    from kvai.render import broll
    overlay_paths = broll.render_overlays(tl, work) if tl.broll else []
    audio_path = work / "audio_final.wav"
    if not audio_path.is_file():
        raise FileNotFoundError(f"Thiếu tiếng đã dựng: {audio_path}")
    height = 1920 if ratio == "9x16" else KHUNG["4x5"]
    from kvai.models import TitleEvent
    title_duration = max(2.0, min(3.5, open_span[1] - open_span[0])) if open_span else 3.0
    ass_path = work / f"bien-the-{ratio}.ass"
    from kvai.goi_dang import _cover_line
    safe_hook = hook.replace("\\", "").replace("{", "(").replace("}", ")")
    title = tl.title.model_copy(update={"text": _cover_line(safe_hook)}) if tl.title else None
    ass.write(ass_path, tl.caption_style, tl.captions, title,
              labels=tl.labels, label_style=tl.text_style, canvas_h=height, y_offset=y,
              title_y=round(250 * height / 1920))
    # Centered CTA, faded in for the first 200 ms of the silent end card.
    safe_cta = _cover_line(cta.replace("\\", "").replace("{", "(").replace("}", ")"))
    with ass_path.open("a", encoding="utf-8") as stream:
        stream.write(f"Dialogue: 2,{ass._time(expected- CARD_S)},{ass._time(expected)},Title,,0,0,0,,"
                     f"{{\\fad(200,0)\\an5\\pos(540,{height//2})}}{safe_cta}\n")
    body = (open_span[1] - open_span[0] if open_span else 0.0) + cut
    project_root = Path(__file__).resolve().parents[2]
    graph, _ = build_video_filter(open_span, cut, body, ratio, y, ass_path,
                                  project_root / "assets" / "fonts", cta, list(zip(tl.broll, overlay_paths)))
    # build_video_filter's graph is purely inspectable; render sends the audio chain separately
    # because its first output label is shared with the later concat graph.
    video_graph, audio_graph = graph.split(";[1:a]", 1)
    full_graph = video_graph + ";[1:a]" + audio_graph
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{out.stem}.", suffix=".mp4", dir=out.parent)
    os.close(fd); Path(temp_name).unlink(missing_ok=True)
    temp = Path(temp_name)
    try:
        selected = ffmpeg.pick_encoder(encoder)
        inputs = ["-i", str(video_path), "-i", str(audio_path)]
        for overlay_path in overlay_paths:
            inputs.extend(["-i", str(overlay_path)])
        ffmpeg.run([*inputs, "-filter_complex", full_graph,
                    "-map", "[vout]", "-map", "[aout]", "-c:v", selected,
                    *ffmpeg.encoder_quality_args(selected), "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-t", f"{expected:.6f}", "-movflags", "+faststart", str(temp)])
        os.replace(temp, out)
    finally:
        temp.unlink(missing_ok=True)
    return out
