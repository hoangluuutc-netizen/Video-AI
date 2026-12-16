from pathlib import Path
import subprocess
import threading
from typing import Iterator

import numpy as np

from kvai import ffmpeg
from kvai.ffmpeg import CREATE_NO_WINDOW
from kvai.models import Rect


def extract_audio(src: Path, dst: Path, sr: int = 48000, mono: bool = False) -> Path:
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    args = ["-i", str(src), "-vn", "-ar", str(sr), "-ac", "1" if mono else "2", "-c:a", "pcm_s16le", str(dst)]
    ffmpeg.run(args)
    return dst


def is_hdr(probe: dict) -> bool:
    return any(s.get("codec_type") == "video" and s.get("color_transfer") in {"smpte2084", "arib-std-b67"}
               for s in probe.get("streams", []))


def _video_stream(info: dict) -> dict:
    try:
        return next(s for s in info["streams"] if s.get("codec_type") == "video")
    except (KeyError, StopIteration) as exc:
        raise ValueError("Không tìm thấy luồng video") from exc


def display_size(stream: dict) -> tuple[int, int]:
    """Kích thước HIỂN THỊ (sau khi xoay) của luồng video.

    Video điện thoại thường lưu khung ngang kèm cờ xoay ±90° (ví dụ MOV iPhone 3840x2160, rotation=-90).
    FFmpeg tự xoay khi giải mã, nên mọi phép tính kích thước phải dùng kích thước sau xoay — nếu không
    hình dọc bị ép vào khung ngang (méo).
    """
    width, height = int(stream["width"]), int(stream["height"])
    rotation = 0.0
    for item in stream.get("side_data_list") or []:
        if "rotation" in item:
            rotation = float(item["rotation"])
    if not rotation and (stream.get("tags") or {}).get("rotate"):
        rotation = float(stream["tags"]["rotate"])
    if int(round(abs(rotation))) % 180 == 90:
        width, height = height, width
    return width, height


def _fps(stream: dict) -> float:
    from fractions import Fraction
    for key in ("avg_frame_rate", "r_frame_rate"):
        try:
            value = float(Fraction(stream[key]))
            if value > 0:
                return value
        except (KeyError, ValueError, ZeroDivisionError):
            pass
    return 30.0


def normalize(src: Path, dst: Path, max_fps: int = 30, max_side: int | None = None,
              start: float | None = None, duration: float | None = None) -> Path:
    """Transcode a source to constant-frame-rate SDR BT.709 with AAC audio."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    info = ffmpeg.probe(src)
    stream = _video_stream(info)
    fps = max(1, min(round(_fps(stream)), max_fps))
    filters = []
    if is_hdr(info):
        filters.extend(["zscale=t=linear:npl=100", "format=gbrpf32le", "zscale=p=bt709",
                        "tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv"])
    filters.append(f"fps={fps}")
    if max_side is not None:
        width, height = _scaled_size(*display_size(stream), max_side)
        filters.append(f"scale={width}:{height}")
    filters.append("format=yuv420p")
    args = []
    if start is not None:
        args.extend(["-ss", str(max(0.0, float(start)))])
    args.extend(["-i", str(src)])
    if duration is not None:
        args.extend(["-t", str(max(0.0, float(duration)))])
    args.extend(["-vf", ",".join(filters), "-fps_mode", "cfr", "-c:v", "libx264"])
    if max_side is not None:
        args.extend(["-preset", "veryfast", "-crf", "20"])
    else:
        args.extend(["-crf", "16"])
    args.extend([
                "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(dst)])
    ffmpeg.run(args)
    return dst


def cropdetect(src: Path, duration: float) -> Rect | None:
    """Sample ten points with FFmpeg cropdetect and return a meaningful inner frame."""
    info = ffmpeg.probe(src)
    stream = _video_stream(info)
    width, height = display_size(stream)
    if duration <= 0:
        return None
    result = ffmpeg.run(["-i", str(src), "-vf", f"fps=10/{duration},cropdetect=limit=24:round=2",
                         "-an", "-f", "null", "-"])
    found = []
    for w, h, x, y in __import__("re").findall(r"crop=(\d+):(\d+):(\d+):(\d+)", result.stderr):
        found.append(Rect(x=int(x), y=int(y), w=int(w), h=int(h)))
    if not found:
        return None
    # Cropdetect emits one result per sampled frame; use the most frequent geometry.
    from collections import Counter
    crop = Counter((r.x, r.y, r.w, r.h) for r in found).most_common(1)[0][0]
    rect = Rect(x=crop[0], y=crop[1], w=crop[2], h=crop[3])
    threshold = 0.04
    try:
        from kvai.config import load_config
        threshold = load_config().params.get("letterbox_min_frac", threshold)
    except (OSError, KeyError):
        pass
    if (height - rect.h) / height >= threshold or (width - rect.w) / width >= threshold:
        return rect
    return None


def _scaled_size(width: int, height: int, max_side: int) -> tuple[int, int]:
    scale = min(1.0, max_side / max(width, height))
    return max(2, round(width * scale / 2) * 2), max(2, round(height * scale / 2) * 2)


def iter_frames(src: Path, fps: float, max_side: int, crop: Rect | None = None) -> Iterator[tuple[float, np.ndarray]]:
    info = ffmpeg.probe(src)
    stream = _video_stream(info)
    disp_w, disp_h = display_size(stream)
    source_w = crop.w if crop else disp_w
    source_h = crop.h if crop else disp_h
    width, height = _scaled_size(source_w, source_h, max_side)
    filters = ([f"crop={crop.w}:{crop.h}:{crop.x}:{crop.y}"] if crop else []) + [f"fps={fps}", f"scale={width}:{height}"]
    args = ["ffmpeg", "-v", "error", "-i", str(src), "-vf", ",".join(filters),
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=CREATE_NO_WINDOW)
    index = 0
    frame_bytes = width * height * 3
    stderr_data = bytearray()
    def drain_stderr():
        if proc.stderr:
            while True:
                chunk = proc.stderr.read(65536)
                if not chunk:
                    break
                stderr_data.extend(chunk)
    stderr_thread = threading.Thread(target=drain_stderr, daemon=True)
    stderr_thread.start()
    try:
        assert proc.stdout is not None
        while True:
            data = proc.stdout.read(frame_bytes)
            if len(data) != frame_bytes:
                break
            yield index / fps, np.frombuffer(data, dtype=np.uint8).reshape(height, width, 3).copy()
            index += 1
        stderr_thread.join()
        stderr = bytes(stderr_data).decode("utf-8", errors="replace")
        if proc.wait() != 0:
            raise ffmpeg.FfmpegError(stderr)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        stderr_thread.join(timeout=1)
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()


def frames_at(src: Path, times: list[float], max_side: int, crop: Rect | None = None) -> list[np.ndarray]:
    info = ffmpeg.probe(src)
    stream = _video_stream(info)
    disp_w, disp_h = display_size(stream)
    source_w = crop.w if crop else disp_w
    source_h = crop.h if crop else disp_h
    width, height = _scaled_size(source_w, source_h, max_side)
    result = []
    for t in times:
        filters = ([f"crop={crop.w}:{crop.h}:{crop.x}:{crop.y}"] if crop else []) + [f"scale={width}:{height}"]
        args = ["ffmpeg", "-v", "error", "-ss", str(max(0, t)), "-i", str(src), "-frames:v", "1",
                "-vf", ",".join(filters), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        run = subprocess.run(args, capture_output=True, creationflags=CREATE_NO_WINDOW)
        if run.returncode:
            raise ffmpeg.FfmpegError(run.stderr.decode("utf-8", errors="replace"))
        if len(run.stdout) != width * height * 3:
            raise ValueError(f"Không lấy được khung hình tại {t:.3f}s")
        result.append(np.frombuffer(run.stdout, dtype=np.uint8).reshape(height, width, 3).copy())
    return result
