from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import time

from kvai import asr, ffmpeg
from kvai.cat_dai import VERSION
from kvai.cat_dai.chon import TranscriptSegment, match_phrase, select_candidates
from kvai.cat_dai.thoi_gian import seconds_to_sample

SR = 16000
MAX_DURATION_S = 4 * 60 * 60


def _atomic_json(path: Path, data: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _inspect_source(source: Path, *_):
    info = ffmpeg.probe(source)
    streams = info.get("streams", [])
    if not any(s.get("codec_type") == "video" for s in streams):
        raise ValueError("Đầu vào không có hình video.")
    if not any(s.get("codec_type") == "audio" for s in streams):
        raise ValueError("Đầu vào không có tiếng để nhận dạng lời.")
    duration = float(info.get("format", {}).get("duration") or 0)
    if duration < 120:
        raise ValueError("Video ngắn hơn 120 giây; hãy dùng luồng dựng thường.")
    if duration > MAX_DURATION_S:
        raise ValueError("Video dài hơn giới hạn 4 giờ.")
    return duration, streams


def _extract_audio(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.stem + ".tmp.wav")
    ffmpeg.run(["-i", str(source), "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(temporary)])
    os.replace(temporary, destination)


def _find_silences(wav: Path, duration: float) -> list[tuple[float, float]]:
    result = ffmpeg.run(["-i", str(wav), "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"])
    intervals = []
    open_start = None
    for value in re.finditer(r"silence_(start|end): ([\d.]+)", result.stderr):
        if value.group(1) == "start":
            open_start = float(value.group(2))
        elif open_start is not None:
            intervals.append((open_start, float(value.group(2))))
            open_start = None
    if open_start is not None:
        intervals.append((open_start, duration))
    return [(max(0.0, a), min(duration, b)) for a, b in intervals if b > a]


def make_chunks(duration: float, chunk_s: float = 600,
                silences: list[tuple[float, float]] | None = None) -> list[tuple[float, float]]:
    if duration <= 0 or chunk_s <= 0:
        return []
    silences = silences or []
    boundaries = [0.0]
    target = chunk_s
    while target < duration:
        nearby = [(a, b) for a, b in silences if abs((a + b) / 2 - target) <= 15]
        if nearby:
            a, b = max(nearby, key=lambda pair: (pair[1] - pair[0], -abs((sum(pair) / 2) - target), -pair[0]))
            boundary = (a + b) / 2
        else:
            boundary = target
        if boundary <= boundaries[-1] + 1:
            boundary = target
        boundaries.append(boundary)
        target += chunk_s
    boundaries.append(duration)
    return [(float(a), float(b)) for a, b in zip(boundaries, boundaries[1:])]


def _load_fast_model(model_id: str, cfg, cpu_threads: int = 8, compute_type: str = "int8"):
    model_path = Path(model_id)
    if not model_path.is_absolute():
        model_path = Path(cfg.root) / model_path
    if not model_path.exists():
        raise ValueError(f"Không tìm thấy mô hình quét nhanh: {model_path}")
    return asr._load_model(str(model_path), cfg, cpu_threads=cpu_threads, compute_type=compute_type)


def _transcribe_chunk(model, wav: Path, start: float, end: float):
    # Whisper large-v3-turbo có sẵn trên máy; không dùng mốc của nó để cắt clip.
    from faster_whisper import decode_audio
    audio = decode_audio(str(wav), sampling_rate=SR)
    first = int(seconds_to_sample(start, SR))
    last = int(seconds_to_sample(end, SR))
    samples = audio[first:last]
    segments, _ = model.transcribe(samples, language="vi", beam_size=1, vad_filter=True,
                                   condition_on_previous_text=False, word_timestamps=False)
    return [{"start": float(item.start), "end": float(item.end), "text": str(item.text).strip(),
             "compression_ratio": float(getattr(item, "compression_ratio", 0.0) or 0.0)}
            for item in segments]


def _fingerprint(source: Path, stat, model: str, compute_type: str, threads: int,
                 start: float, end: float) -> str:
    payload = [str(source.resolve()), stat.st_size, stat.st_mtime_ns, model, compute_type,
               threads, start, end, VERSION]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode("utf-8")).hexdigest()


def scan(source: Path, work: Path, cfg, san_pham: str | None = None,
         selection_config: dict | None = None) -> dict:
    source, work = Path(source).resolve(), Path(work).resolve()
    if not source.is_file():
        raise ValueError(f"Không tìm thấy video: {source}")
    if san_pham and not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", san_pham):
        raise ValueError("Mã sản phẩm chỉ được gồm chữ Latin, số, gạch ngang hoặc gạch dưới (tối đa 40 ký tự).")
    duration, _ = _inspect_source(source)
    settings = getattr(cfg, "cat_dai", {})
    model_id = str(settings.get("model", "assets/models/asr/large-v3-turbo"))
    compute_type = str(settings.get("compute_type", "int8"))
    threads = int(settings.get("cpu_threads", 8))
    chunk_s = float(settings.get("khoi_s", 600))
    if not 1 <= int(settings.get("so_clip", 8)) <= 20:
        raise ValueError("so_clip phải trong khoảng 1–20.")
    work.mkdir(parents=True, exist_ok=True)
    source_file = work / "nguon.json"
    stat = source.stat()
    source_info = {"raw_path": str(source), "kich_thuoc": stat.st_size, "mtime_ns": stat.st_mtime_ns,
                   "thoi_luong": duration, "san_pham": san_pham}
    if source_file.is_file():
        old = json.loads(source_file.read_text(encoding="utf-8"))
        if old.get("raw_path") != str(source):
            raise ValueError("Trùng tên với video dài đã quét; đổi tên tệp rồi chạy lại.")
        if old.get("kich_thuoc") != stat.st_size or old.get("mtime_ns") != stat.st_mtime_ns:
            for cached in (work / "loi").glob("khoi-*.json") if (work / "loi").is_dir() else []:
                cached.unlink()
    _atomic_json(source_file, source_info)
    audio = work / "tieng16k.wav"
    if not audio.is_file() or not (work / "audio-source.json").is_file() or json.loads(
            (work / "audio-source.json").read_text(encoding="utf-8")).get("fingerprint") != [stat.st_size, stat.st_mtime_ns]:
        _extract_audio(source, audio)
        _atomic_json(work / "audio-source.json", {"fingerprint": [stat.st_size, stat.st_mtime_ns]})
    silences = _find_silences(audio, duration)
    chunks = make_chunks(duration, chunk_s, silences)
    model = None
    cached_seconds = 0.0
    started = time.monotonic()
    elapsed_samples: list[float] = []
    all_segments: list[dict] = []
    for index, (start, end) in enumerate(chunks):
        destination = work / "loi" / f"khoi-{index:03d}.json"
        fingerprint = _fingerprint(source, stat, model_id, compute_type, threads, start, end)
        try:
            cached = json.loads(destination.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cached = None
        if cached and cached.get("fingerprint") == fingerprint:
            rows = cached.get("segments", [])
            cached_seconds += end - start
        else:
            if model is None:
                try:
                    model = _load_fast_model(model_id, cfg, threads, compute_type)
                except (OSError, RuntimeError, ValueError) as exc:
                    raise ValueError(f"Không tải được mô hình quét nhanh: {exc}") from exc
            tick = time.monotonic()
            rows = _transcribe_chunk(model, audio, start, end)
            elapsed_samples.append(max(0.001, time.monotonic() - tick))
            _atomic_json(destination, {"fingerprint": fingerprint, "start": start, "end": end,
                                       "segments": rows})
        for row in rows:
            absolute_start = start + float(row["start"])
            absolute_end = start + float(row["end"])
            if absolute_end > duration or absolute_start >= duration:
                continue
            row["start"], row["end"] = absolute_start, min(duration, absolute_end)
            if float(row.get("compression_ratio", 0)) > 2.4:
                continue
            all_segments.append(row)
        elapsed_done = sum(b - a for a, b in chunks[:index + 1])
        if elapsed_samples:
            rate = sum(elapsed_samples) / len(elapsed_samples)
            remaining = max(0, len(chunks) - index - 1) * rate
            print(f"Khối {index + 1}/{len(chunks)} · đã nghe {elapsed_done / 60:.0f}/{duration / 60:.0f} phút · còn khoảng {remaining / 60:.0f} phút")
    config = selection_config if selection_config is not None else _load_selection_config(Path(cfg.root), san_pham)
    ignored = config.get("bo_qua", {}).get("cum", [])
    all_segments = [row for row in all_segments if not any(match_phrase(row["text"], phrase) for phrase in ignored)]
    if not all_segments:
        raise ValueError("Không nhận dạng được lời thoại nào trong video.")
    all_segments.sort(key=lambda item: (item["start"], item["end"]))
    _atomic_json(work / "loi-nhanh.json", {"thoi_luong": duration, "segments": all_segments})
    lines = [f"[{int(item['start'] // 60):02d}:{item['start'] % 60:05.2f}] {item['text']}" for item in all_segments]
    (work / "loi-nhanh.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    from kvai.cat_dai.chon import TranscriptSegment
    segments = [TranscriptSegment(**item) for item in all_segments]
    product_names, dictionary = _load_product_words(Path(cfg.root), san_pham)
    result = select_candidates(segments, duration, int(settings.get("so_clip", 8)),
                               float(settings.get("tho_min_s", 20)), float(settings.get("tho_max_s", 75)),
                               config, product_names=[*product_names, *dictionary])
    _atomic_json(work / "ung-vien.json", {"thoi_luong": duration, "discarded_repeated": result.discarded_repeated,
                                          "discarded_private": result.discarded_private,
                                          "candidates": [item.model_dump() for item in result.candidates]})
    _write_candidates_md(work / "ung-vien.md", duration, result)
    return {"work": work, "duration": duration, "segments": all_segments,
            "candidates": result.candidates, "elapsed_s": time.monotonic() - started,
            "cached_s": cached_seconds}


def _load_selection_config(root: Path, san_pham: str | None = None) -> dict:
    import tomllib
    path = root / "mau-dang" / "cat-dai.toml"
    if not path.is_file():
        return {}
    with path.open("rb") as stream:
        return tomllib.load(stream)


def _load_product_words(root: Path, san_pham: str | None) -> tuple[list[str], list[str]]:
    import tomllib
    names, words = [], []
    product_file = root / "mau-dang" / "san-pham.toml"
    if san_pham and product_file.is_file():
        try:
            with product_file.open("rb") as stream:
                value = tomllib.load(stream).get(san_pham, {})
            if value.get("ten"):
                names.append(str(value["ten"]))
        except (OSError, tomllib.TOMLDecodeError):
            pass
    dictionary = root / "assets" / "tu-dien.txt"
    if dictionary.is_file():
        words = [line.strip() for line in dictionary.read_text(encoding="utf-8-sig").splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
    return names, words


def _write_candidates_md(path: Path, duration: float, result) -> None:
    def stamp(value: float) -> str:
        minutes, seconds = divmod(max(0.0, value), 60)
        return f"{int(minutes):02d}:{seconds:05.2f}"
    lines = [f"Video dài {duration:.1f} giây · {len(result.candidates)} đoạn · bỏ {result.discarded_repeated} đoạn lặp, {result.discarded_private} đoạn riêng tư",
             "Lời thô do máy nghe nhanh, có thể sai chữ", ""]
    for index, item in enumerate(result.candidates, 1):
        fixed = [f"## {index}. {stamp(item.start)}–{stamp(item.end)} · {item.duration:.1f} giây · {item.score:.1f} điểm",
                 f"Lý do: {', '.join(item.reasons)[:300]}",
                 f"Cảnh báo: {'; '.join(item.warnings)[:300] or 'Không có'}"]
        used = len(("\n".join(lines) + "\n").encode("utf-8"))
        fixed_bytes = len(("\n".join(fixed) + "\n\n").encode("utf-8"))
        text_budget = 19_900 - used - fixed_bytes - 1
        if text_budget <= 0:
            break
        speech = item.text.encode("utf-8")[:text_budget].decode("utf-8", errors="ignore")
        lines.extend([*fixed, speech, ""])
    path.write_text("\n".join(lines), encoding="utf-8")
