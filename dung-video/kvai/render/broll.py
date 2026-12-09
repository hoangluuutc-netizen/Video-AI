from pathlib import Path

from kvai import ffmpeg
from kvai.models import BrollOverlay
from kvai.render.video import _crop_filter, _filter_color


def render_overlays(tl, work: Path) -> list[Path]:
    work = Path(work)
    out_dir = work / "broll"
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    from kvai.config import load_config
    root = load_config().root
    for index, overlay in enumerate(tl.broll):
        duration = overlay.out_end - overlay.out_start
        if duration <= 0:
            raise ValueError("Cảnh phụ phải có thời lượng dương")
        count = max(1, round(duration * tl.fps))
        filters = [_crop_filter(overlay.crop, overlay.crop_end, duration),
                   "scale=1080:1920:flags=lanczos", _filter_color(overlay.color),
                   "setsar=1", f"fps={tl.fps}"]
        output = out_dir / f"{index:04d}.mp4"
        source = Path(overlay.file)
        if not source.is_absolute():
            source = root / source
        ffmpeg.run(["-ss", str(overlay.src_start), "-i", str(source),
                    "-frames:v", str(count), "-vf", ",".join(filters), "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
                    "-pix_fmt", "yuv420p", str(output)])
        outputs.append(output)
    return outputs
