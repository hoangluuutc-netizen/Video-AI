from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from kvai import ffmpeg, media
from kvai.models import FaceSample, Timeline
from kvai.render import ass, audio, broll, video
from kvai.timeline.build import _face_in_output, _median_face

KHUNG = {"4x5": 1350, "1x1": 1080}
VUNG_AN_TOAN = {1350: (80, 120), 1080: (60, 90)}
DINH_DAU_TY_LE_MAT = 0.30
DINH_DAU_LECH_AN_TOAN = 0.04
DINH_DAU_PHAN_VI = 0.10


def _even_clamp(value: float, maximum: int) -> int:
    value = min(max(round(value), 0), maximum)
    return min(max(round(value / 2) * 2, 0), maximum)


def _segment_faces(timeline: Timeline, faces: list[FaceSample], src_w: int, src_h: int):
    for seg in timeline.segments:
        face = _face_in_output(_median_face(faces, seg.src_start, seg.src_end), seg.crop, src_w, src_h)
        yield seg, face


def chon_y(timeline: Timeline, faces: list[FaceSample], src_w: int, src_h: int, H: int) -> int:
    """Choose one stable vertical crop, keeping high close-up heads in frame."""
    if H not in KHUNG.values():
        raise ValueError(f"Chiều cao khung không hỗ trợ: {H}")
    weighted = []
    weighted_heads = []
    for segment, face in _segment_faces(timeline, faces, src_w, src_h):
        duration = max(0.0, segment.src_end - segment.src_start)
        if face is not None and duration > 0:
            weighted.append((face.y + face.h / 2, duration))
            weighted_heads.append((face.y - DINH_DAU_TY_LE_MAT * face.h, duration))
    if not weighted:
        return (1920 - H) // 2
    weighted.sort(key=lambda item: item[0])
    cutoff = sum(weight for _, weight in weighted) / 2
    total = 0.0
    center = weighted[-1][0]
    for value, weight in weighted:
        total += weight
        if total >= cutoff:
            center = value
            break
    y_center = center - .40 * H
    weighted_heads.sort(key=lambda item: item[0])
    head_cutoff = sum(weight for _, weight in weighted_heads) * DINH_DAU_PHAN_VI
    total = 0.0
    head_top = weighted_heads[-1][0]
    for value, weight in weighted_heads:
        total += weight
        if total >= head_cutoff:
            head_top = value
            break
    y_head = head_top - DINH_DAU_LECH_AN_TOAN * H
    return _even_clamp(min(y_center, y_head), 1920 - H)


def mat_trong_khung(timeline: Timeline, faces: list[FaceSample], src_w: int, src_h: int,
                    H: int, Y: int) -> float:
    if H not in KHUNG.values() or Y < 0 or Y + H > 1920:
        raise ValueError("Khung cắt không hợp lệ")
    total = included = 0.0
    for segment, face in _segment_faces(timeline, faces, src_w, src_h):
        duration = max(0.0, segment.src_end - segment.src_start)
        if face is None or duration <= 0:
            continue
        total += duration
        if face.y >= Y and face.y + face.h <= Y + H:
            included += duration
    return included / total if total else 0.0


def _bo_loc(tl: Timeline, ratio: str, y: int, overlay_paths: list[Path],
            ass_path: Path, fonts_dir: Path) -> str:
    if ratio not in KHUNG:
        raise ValueError(f"Tỉ lệ không hợp lệ: {ratio}")
    height = KHUNG[ratio]
    filters = [f"[0:v]setpts=PTS-STARTPTS,crop=1080:{height}:0:{y}[v0]"]
    current = "v0"
    for index, (overlay, _) in enumerate(zip(tl.broll, overlay_paths), start=2):
        shifted, combined = f"br{index}", f"v{index - 1}"
        center_y = (1920 - height) // 2
        filters.append(f"[{index}:v]setpts=PTS-STARTPTS+{overlay.out_start}/TB,"
                       f"crop=1080:{height}:0:{center_y}[{shifted}]")
        filters.append(f"[{current}][{shifted}]overlay=enable='between(t,{overlay.out_start},{overlay.out_end})':"
                       f"eof_action=pass[{combined}]")
        current = combined
    subtitle = (f"ass={ffmpeg.filter_path(ass_path)}:fontsdir={ffmpeg.filter_path(fonts_dir)}")
    filters.append(f"[{current}]{subtitle}[vout]")
    return ";".join(filters)


def _concat_source(work: Path, tl: Timeline) -> Path:
    listing = work / "segments.txt"
    entries = []
    if listing.is_file():
        for line in listing.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("file '") and line.endswith("'"):
                entries.append(Path(line[6:-1].replace("'\\''", "'")))
    if len(entries) == len(tl.segments) and all(path.is_file() for path in entries):
        result = work / "video_noaudio.mp4"
        if not result.is_file():
            ffmpeg.run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(result)])
        return result
    return video.render_segments(tl, work)


def _atomic_ffmpeg(args: list[str], out: Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{out.stem}.", suffix=out.suffix, dir=out.parent)
    os.close(fd)
    temp = Path(temp_name)
    temp.unlink(missing_ok=True)
    try:
        ffmpeg.run([*args, str(temp)])
        os.replace(temp, out)
    finally:
        temp.unlink(missing_ok=True)
    return out


def render_ti_le(tl: Timeline, work: Path, out: Path, ratio: str, y: int) -> Path:
    if ratio not in KHUNG:
        raise ValueError(f"Tỉ lệ không hợp lệ: {ratio}")
    work, out = Path(work), Path(out)
    height = KHUNG[ratio]
    if y < 0 or y + height > 1920:
        raise ValueError("Vị trí cắt không hợp lệ")
    cfg = __import__("kvai.config", fromlist=["load_config"]).load_config()
    video_path = _concat_source(work, tl)
    audio_path = work / "audio_final.wav"
    if not audio_path.is_file():
        audio_path = audio.render(tl, work)
    overlay_paths = broll.render_overlays(tl, work)
    ass_path = work / f"captions-{ratio}.ass"
    ass.write(ass_path, tl.caption_style, tl.captions, tl.title, labels=tl.labels,
              label_style=tl.text_style, canvas_h=height, y_offset=y)
    inputs = ["-i", str(video_path), "-i", str(audio_path)]
    for path in overlay_paths:
        inputs.extend(["-i", str(path)])
    graph = _bo_loc(tl, ratio, y, overlay_paths, ass_path, cfg.root / "assets" / "fonts")
    encoder = ffmpeg.pick_encoder(cfg.render.get("encoder", "auto"))
    total = sum(segment.src_end - segment.src_start for segment in tl.segments)
    args = [*inputs, "-filter_complex", graph, "-map", "[vout]", "-map", "1:a",
            "-c:v", encoder, *ffmpeg.encoder_quality_args(encoder),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", str(total),
            "-movflags", "+faststart"]
    return _atomic_ffmpeg(args, out)


def render_web(src_4x5: Path, out: Path) -> Path:
    encoder_args = ["-i", str(Path(src_4x5)), "-vf", "scale=720:900:flags=lanczos",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "28",
                    "-maxrate", "1500k", "-bufsize", "3000k", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "96k", "-ar", "48000", "-movflags", "+faststart"]
    return _atomic_ffmpeg(encoder_args, Path(out))


def source_geometry(work: Path) -> tuple[int, int, list[FaceSample]]:
    """Read normalized source dimensions and face samples created during prep."""
    work = Path(work)
    source = work / "source.mp4"
    info = ffmpeg.probe(source)
    stream = next(item for item in info["streams"] if item.get("codec_type") == "video")
    width, height = media.display_size(stream)
    faces_path = work / "faces.json"
    faces = ([FaceSample.model_validate(row) for row in json.loads(faces_path.read_text(encoding="utf-8"))]
             if faces_path.is_file() else [])
    return width, height, faces
