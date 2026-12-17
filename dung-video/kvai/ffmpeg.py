import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class FfmpegError(RuntimeError):
    pass


def run(args: list[str]) -> subprocess.CompletedProcess:
    result = subprocess.run(["ffmpeg", "-y", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    if result.returncode:
        raise FfmpegError(result.stderr)
    return result


def probe(path: Path) -> dict:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    if result.returncode:
        raise FfmpegError(result.stderr)
    return json.loads(result.stdout)


def missing_filters(required: list[str]) -> list[str]:
    result = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    available = set()
    for line in result.stdout.splitlines():
        m = re.match(r"\s*[TSCN.]{1,3}\s+(\S+)\s", line)
        if m:
            available.add(m.group(1))
    return [name for name in required if name not in available]


@lru_cache(maxsize=8)
def _encoder_available(name: str) -> bool:
    result = subprocess.run(["ffmpeg", "-hide_banner", "-f", "lavfi", "-i", "color=s=1280x720:d=0.04", "-frames:v", "1", "-c:v", name, "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    return result.returncode == 0


def pick_encoder(pref: str = "auto") -> str:
    if pref == "libx264":
        return pref
    if pref != "auto":
        if pref not in {"h264_qsv", "h264_videotoolbox"} or not _encoder_available(pref):
            raise FfmpegError(f"Bộ mã hóa {pref} không khả dụng")
        return pref
    preferred = "h264_videotoolbox" if sys.platform == "darwin" else "h264_qsv"
    return preferred if _encoder_available(preferred) else "libx264"


def encoder_quality_args(encoder: str) -> list[str]:
    if encoder == "h264_qsv":
        return ["-global_quality", "20"]
    if encoder == "h264_videotoolbox":
        return ["-b:v", "10M", "-maxrate", "14M", "-bufsize", "20M", "-pix_fmt", "yuv420p"]
    return ["-crf", "18"]


def filter_path(p: Path) -> str:
    val = str(p).replace("\\", "/")
    if re.match(r"^[A-Za-z]:", val):
        val = val[0] + r"\:" + val[2:]
    val = val.replace("'", "'\\''")
    return f"'{val}'"
