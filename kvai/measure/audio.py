import re
from pathlib import Path

import numpy as np

from kvai import ffmpeg


def loudness(wav: Path) -> tuple[float, float]:
    result = ffmpeg.run(["-i", str(wav), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    stderr = result.stderr
    integrated = re.findall(r"I:\s*(-?[\d.]+)\s*LUFS", stderr)
    peaks = re.findall(r"(?:True\s+)?Peak:\s*(-?[\d.]+)\s*dBFS", stderr, re.IGNORECASE)
    if not integrated or not peaks:
        raise ffmpeg.FfmpegError("Không đọc được LUFS hoặc true peak từ ebur128")
    return float(integrated[-1]), float(peaks[-1])


def _rms_db(x: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(x.astype(np.float64))))) if x.size else 0.0
    return 20 * np.log10(max(rms, 1e-12))


def music_offset_db(samples: np.ndarray, sr: int, speech: list[tuple[float, float]], floor_dbfs: float) -> float | None:
    mono = np.asarray(samples, dtype=np.float64)
    if mono.ndim > 1:
        mono = np.mean(mono, axis=1)
    duration = len(mono) / sr
    voice_levels, gap_levels = [], []
    intervals = sorted((max(0.0, a), min(duration, b)) for a, b in speech if b > a)
    cursor = 0.0
    for start, end in intervals:
        if end <= start:
            continue
        voice_levels.append(_rms_db(mono[int(start * sr):int(end * sr)]))
        if start > cursor:
            gap_levels.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < duration:
        gap_levels.append((cursor, duration))
    if sum(end - start for start, end in gap_levels) < 2.0 or not voice_levels:
        return None
    music_levels = [_rms_db(mono[int(a * sr):int(b * sr)]) for a, b in gap_levels if b > a]
    music_levels = [v for v in music_levels if v >= floor_dbfs]
    if not music_levels:
        return None
    return float(np.median(music_levels) - np.median(voice_levels))
