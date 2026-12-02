import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path


class FfmpegError(RuntimeError):
    pass


def run(args: list[str]) -> subprocess.CompletedProcess:
    result = subprocess.run(["ffmpeg", "-y", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise FfmpegError(result.stderr)
    return result


def probe(path: Path) -> dict:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise FfmpegError(result.stderr)
    return json.loads(result.stdout)


def missing_filters(required: list[str]) -> list[str]:
    result = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    available = set()
    for line in result.stdout.splitlines():
        m = re.match(r"\s*[TSCN.]{1,3}\s+(\S+)\s", line)
        if m:
            available.add(m.group(1))
    return [name for name in required if name not in available]


@lru_cache(maxsize=1)
def _encoder_available() -> bool:
    result = subprocess.run(["ffmpeg", "-hide_banner", "-f", "lavfi", "-i", "color=s=1280x720:d=0.04", "-frames:v", "1", "-c:v", "h264_qsv", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.returncode == 0


def pick_encoder(pref: str = "auto") -> str:
    if pref == "libx264":
        return pref
    if pref == "h264_qsv":
        if _encoder_available():
            return pref
        raise FfmpegError("Bộ mã hóa h264_qsv không khả dụng")
    return "h264_qsv" if _encoder_available() else "libx264"


def filter_path(p: Path) -> str:
    val = str(p).replace("\\", "/")
    if re.match(r"^[A-Za-z]:", val):
        val = val[0] + r"\:" + val[2:]
    val = val.replace("'", "'\\''")
    return f"'{val}'"
