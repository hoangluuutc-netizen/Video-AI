import json
import re
from pathlib import Path

from kvai import ffmpeg
from kvai.models import Timeline


def _project_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    from kvai.config import load_config
    return load_config().root / path


def _loudnorm_measure(stderr: str) -> dict[str, float]:
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, flags=re.DOTALL)
    if not matches:
        raise ffmpeg.FfmpegError("Không đọc được thông số lượt đo loudnorm")
    data = json.loads(matches[-1])
    return {key: float(data[key]) for key in
            ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}


def render(tl: Timeline, work: Path) -> Path:
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    if not tl.segments:
        raise ValueError("Timeline không có đoạn tiếng")
    fade = max(0, tl.audio.fade_ms) / 1000
    pieces = []
    for index, segment in enumerate(tl.segments):
        length = segment.src_end - segment.src_start
        filters = [f"atrim=start={segment.src_start}:end={segment.src_end}", "asetpts=PTS-STARTPTS"]
        if fade and length > fade:
            filters.extend([f"afade=t=in:st=0:d={fade}", f"afade=t=out:st={max(0, length - fade)}:d={fade}"])
        pieces.append(f"[0:a]{','.join(filters)}[a{index}]")
    labels = "".join(f"[a{i}]" for i in range(len(pieces)))
    graph = ";".join(pieces + [f"{labels}concat=n={len(pieces)}:v=0:a=1[cut]"])
    cut_path = work / "audio_cut.wav"
    ffmpeg.run(["-i", str(_project_path(tl.audio.voice_wav)), "-filter_complex", graph,
                "-map", "[cut]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(cut_path)])

    target = tl.audio.lufs
    first = ffmpeg.run(["-i", str(cut_path), "-af",
                        f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    measured = _loudnorm_measure(first.stderr)
    loud_filter = (f"loudnorm=I={target}:TP=-1.5:LRA=11:"
                   f"measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
                   f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
                   f"offset={measured['target_offset']}:linear=true:print_format=summary")
    normalized = work / "audio_voice.wav"
    ffmpeg.run(["-i", str(cut_path), "-af", loud_filter, "-ar", "48000", "-ac", "2",
                "-c:a", "pcm_s16le", str(normalized)])

    total = sum(s.src_end - s.src_start for s in tl.segments)
    inputs = ["-i", str(normalized)]
    graph_parts: list[str] = []
    current = "v0"
    graph_parts.append("[0:a]anull[v0]")
    input_index = 1
    for hit in tl.audio.sfx:
        inputs.extend(["-i", str(_project_path(hit.path))])
        delay = max(0, round(hit.t * 1000))
        label = f"s{input_index}"
        graph_parts.append(f"[{input_index}:a]adelay={delay}:all=1,volume={hit.gain_db}dB[{label}]")
        mixed = f"mix{input_index}"
        graph_parts.append(f"[{current}][{label}]amix=inputs=2:duration=first:normalize=0[{mixed}]")
        current = mixed
        input_index += 1
    if tl.audio.music is not None:
        music_path = _project_path(tl.audio.music.path)
        inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])
        music_index = input_index
        gain = tl.audio.music.gain_db
        music_filter = f"volume={gain}dB,afade=t=out:st={max(0, total - 0.5)}:d={min(0.5, total)}"
        graph_parts.append(f"[{music_index}:a]{music_filter}[music]")
        graph_parts.append(f"[0:a][music]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=250[duck]")
        mixed = f"mix{input_index}"
        graph_parts.append(f"[{current}][duck]amix=inputs=2:duration=first:normalize=0[{mixed}]")
        current = mixed
    graph_parts.append(f"[{current}]alimiter=limit=0.891,atrim=duration={total}[out]")
    output = work / "audio_final.wav"
    ffmpeg.run([*inputs, "-filter_complex", ";".join(graph_parts), "-map", "[out]",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", "-t", str(total), str(output)])
    return output
