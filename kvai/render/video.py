from pathlib import Path

from kvai import ffmpeg
from kvai.models import ColorParams, Rect, Timeline


def _filter_color(color: ColorParams) -> str:
    return (f"eq=brightness={color.brightness}:contrast={color.contrast}:saturation={color.saturation},"
            f"colorbalance=rm={color.rm}:bm={color.bm}")


def _crop_filter(start: Rect, end: Rect | None, duration: float) -> str:
    if end is None:
        return f"crop={start.w}:{start.h}:{start.x}:{start.y}"
    # Crop expressions are evaluated per frame, which gives a linear pan/zoom.
    def expr(a: int, b: int) -> str:
        return f"({a}+({b}-{a})*t/{duration:.9f})"
    return (f"crop=w='{expr(start.w, end.w)}':h='{expr(start.h, end.h)}':"
            f"x='{expr(start.x, end.x)}':y='{expr(start.y, end.y)}':eval=frame")


def render_segments(tl: Timeline, work: Path) -> Path:
    work = Path(work)
    segment_dir = work / "segments"
    segment_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    source = Path(tl.source)
    if not source.is_absolute():
        from kvai.config import load_config
        source = load_config().root / source
    for index, segment in enumerate(tl.segments):
        duration = segment.src_end - segment.src_start
        if duration <= 0:
            raise ValueError("Đoạn hình phải có thời lượng dương")
        count = max(1, round(duration * tl.fps))
        filters = [_crop_filter(segment.crop, segment.crop_end, duration),
                   "scale=1080:1920:flags=lanczos", _filter_color(tl.color)]
        if tl.lut_file:
            lut = Path(tl.lut_file)
            if not lut.is_absolute():
                from kvai.config import load_config
                lut = load_config().root / lut
            filters.append(f"lut3d=file={ffmpeg.filter_path(lut)}")
        filters.extend(["setsar=1", f"fps={tl.fps}"])
        output = segment_dir / f"{index:04d}.mp4"
        ffmpeg.run(["-ss", str(segment.src_start), "-i", str(source),
                    "-frames:v", str(count), "-vf", ",".join(filters), "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
                    "-pix_fmt", "yuv420p", str(output)])
        outputs.append(output)
    if not outputs:
        raise ValueError("Timeline không có đoạn hình")
    listing = work / "segments.txt"
    lines = ["file '" + str(path.resolve()).replace("\\", "/").replace("'", "'\\''") + "'\n"
             for path in outputs]
    listing.write_text("".join(lines), encoding="utf-8")
    result = work / "video_noaudio.mp4"
    ffmpeg.run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(result)])
    return result
