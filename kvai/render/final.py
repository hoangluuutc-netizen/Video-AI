from pathlib import Path

from kvai import ffmpeg
from kvai.config import load_config
from kvai.render import ass, audio, broll, video
from kvai.models import Timeline


def render(tl: Timeline, work: Path, out: Path, preview: bool = False) -> Path:
    work, out = Path(work), Path(out)
    work.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    video_path = video.render_segments(tl, work)
    audio_path = audio.render(tl, work)
    overlay_paths = broll.render_overlays(tl, work)
    ass_path = work / "captions.ass"
    ass.write(ass_path, tl.caption_style, tl.captions, tl.title,
              labels=tl.labels, label_style=tl.text_style)

    inputs = ["-i", str(video_path), "-i", str(audio_path)]
    filters = ["[0:v]setpts=PTS-STARTPTS[v0]"]
    current = "v0"
    for index, (overlay, path) in enumerate(zip(tl.broll, overlay_paths), start=2):
        inputs.extend(["-i", str(path)])
        shifted = f"br{index}"
        combined = f"v{index - 1}"
        filters.append(f"[{index}:v]setpts=PTS-STARTPTS+{overlay.out_start}/TB[{shifted}]")
        filters.append(f"[{current}][{shifted}]overlay=enable='between(t,{overlay.out_start},{overlay.out_end})':"
                       f"eof_action=pass[{combined}]")
        current = combined
    subtitle_filter = (f"ass={ffmpeg.filter_path(ass_path)}:"
                       f"fontsdir={ffmpeg.filter_path(cfg.root / 'assets' / 'fonts')}")
    chain = subtitle_filter
    if preview:
        chain += ",scale=540:960:flags=lanczos"
    filters.append(f"[{current}]{chain}[vout]")
    encoder = "libx264" if preview else ffmpeg.pick_encoder(cfg.render.get("encoder", "auto"))
    args = [*inputs, "-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "1:a",
            "-c:v", encoder]
    if preview:
        args.extend(["-preset", "ultrafast", "-crf", "28"])
    elif encoder == "h264_qsv":
        args.extend(["-global_quality", "20"])
    else:
        args.extend(["-crf", "18"])
    total = sum(segment.src_end - segment.src_start for segment in tl.segments)
    args.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", str(total),
                 "-movflags", "+faststart", str(out)])
    ffmpeg.run(args)
    return out
