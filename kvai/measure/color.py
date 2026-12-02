import re
from pathlib import Path

from kvai import ffmpeg
from kvai.models import ColorStats


def signalstats(src: Path, start: float, end: float) -> ColorStats:
    result = ffmpeg.run(["-ss", str(start), "-i", str(src), "-t", str(max(0.05, end - start)), "-vf",
                         "signalstats,metadata=print:file=-", "-an", "-f", "null", "-"])
    values = {key: [] for key in ("YAVG", "YLOW", "YHIGH", "SATAVG", "UAVG", "VAVG")}
    output = result.stdout + "\n" + result.stderr
    for key, value in re.findall(r"lavfi\.signalstats\.([A-Z]+)=(-?[\d.]+)", output):
        if key in values:
            values[key].append(float(value))
    if not all(values.values()):
        raise ffmpeg.FfmpegError("FFmpeg không trả đủ signalstats")
    avg = lambda key: sum(values[key]) / len(values[key])
    return ColorStats(yavg=avg("YAVG"), ylow=avg("YLOW"), yhigh=avg("YHIGH"), satavg=avg("SATAVG"),
                      uavg=avg("UAVG"), vavg=avg("VAVG"))
