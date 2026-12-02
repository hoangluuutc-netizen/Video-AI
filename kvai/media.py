from pathlib import Path

from kvai import ffmpeg


def extract_audio(src: Path, dst: Path, sr: int = 48000, mono: bool = False) -> Path:
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    args = ["-i", str(src), "-vn", "-ar", str(sr), "-ac", "1" if mono else "2", "-c:a", "pcm_s16le", str(dst)]
    ffmpeg.run(args)
    return dst
