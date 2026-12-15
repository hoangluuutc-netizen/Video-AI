from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import time
import wave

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
    import numpy as np

    frame_s, window_s = 0.02, 30.0
    with wave.open(str(wav), "rb") as stream:
        rate, channels, width = stream.getframerate(), stream.getnchannels(), stream.getsampwidth()
        frames = stream.getnframes()
        if width != 2:
            raise ValueError("Quét khoảng lặng yêu cầu WAV PCM 16-bit.")
        frame_samples = max(1, round(rate * frame_s))
        frame_s = frame_samples / rate
        total_frames = (frames + frame_samples - 1) // frame_samples
        per_window = max(1, round(window_s / frame_s))
        levels = np.empty(total_frames, dtype=np.float32)
        for left in range(0, total_frames, per_window):
            right = min(total_frames, left + per_window)
            read_left = max(0, left - per_window)
            read_right = min(total_frames, right + per_window)
            stream.setpos(min(frames, read_left * frame_samples))
            raw = stream.readframes(min(frames, read_right * frame_samples) - read_left * frame_samples)
            samples = np.frombuffer(raw, dtype="<i2").astype(np.float32).reshape(-1, channels) / 32768.0
            count = (len(samples) + frame_samples - 1) // frame_samples
            padded = np.zeros((count * frame_samples, channels), dtype=np.float32)
            padded[:len(samples)] = samples
            rms = np.sqrt(np.mean(padded.reshape(count, frame_samples, channels) ** 2, axis=(1, 2)))
            db = 20 * np.log10(np.maximum(rms, 1e-7))
            local_left, local_right = left - read_left, right - read_left
            neighborhood = db[max(0, local_left - per_window):min(len(db), local_right + per_window)]
            voiced_floor = neighborhood[neighborhood > -130]
            p10, p90 = np.percentile(voiced_floor, [10, 90]) if len(voiced_floor) else (-140, -140)
            if p90 < -130:
                levels[left:right] = -1.0
            elif p90 - p10 < 8:
                local_db = db[local_left:local_right]
                levels[left:right] = np.where(local_db <= -70, -1.0, np.inf)
            else:
                threshold = p10 + .3 * (p90 - p10)
                local_db = db[local_left:local_right]
                levels[left:right] = np.where(local_db <= -70, -1.0,
                                              np.where(local_db <= -130, -1.0, local_db - threshold))
    quiet = levels < 0
    minimum = max(1, int(np.ceil(.25 / frame_s)))
    padded = np.r_[False, quiet, False].astype(np.int8)
    changes = np.diff(padded)
    starts, ends = np.flatnonzero(changes == 1), np.flatnonzero(changes == -1)
    intervals = [(float(a * frame_s), float(min(duration, b * frame_s)))
                 for a, b in zip(starts, ends) if b - a >= minimum]
    merged = []
    for a, b in intervals:
        if merged and a <= merged[-1][1] + frame_s:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return merged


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
    # Đọc đúng lát WAV của khối, không giải mã/nạp cả video dài cho từng khối.
    import numpy as np
    first = int(np.floor(seconds_to_sample(start, SR)))
    last = int(np.ceil(seconds_to_sample(end, SR)))
    with wave.open(str(wav), "rb") as stream:
        stream.setpos(first)
        raw = stream.readframes(max(0, last - first))
        samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    segments, _ = model.transcribe(samples, language="vi", beam_size=1, vad_filter=True,
                                   vad_parameters={"min_silence_duration_ms": 700, "speech_pad_ms": 200},
                                   condition_on_previous_text=False, word_timestamps=True)
    return [{"start": float(item.start), "end": float(item.end), "text": str(item.text).strip(),
             "compression_ratio": float(getattr(item, "compression_ratio", 0.0) or 0.0),
             "words": [{"start": float(word.start), "end": float(word.end), "text": str(word.word)}
                       for word in (getattr(item, "words", None) or []) if word.start is not None and word.end is not None]}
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
    print(f"Bắt đầu quét {len(chunks)} khối; ước khoảng {duration * .6 / 60:.0f} phút (0,6 lần thời lượng video).")
    model = None
    cached_seconds = 0.0
    started = time.monotonic()
    elapsed_samples: list[float] = []
    transcribed_seconds = 0.0
    cached_indexes: set[int] = set()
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
            cached_indexes.add(index)
        else:
            if model is None:
                try:
                    model = _load_fast_model(model_id, cfg, threads, compute_type)
                except (OSError, RuntimeError, ValueError) as exc:
                    raise ValueError(f"Không tải được mô hình quét nhanh: {exc}") from exc
            tick = time.monotonic()
            rows = _transcribe_chunk(model, audio, start, end)
            elapsed_samples.append(max(0.001, time.monotonic() - tick))
            transcribed_seconds += end - start
            _atomic_json(destination, {"fingerprint": fingerprint, "start": start, "end": end,
                                       "segments": rows})
        for row in rows:
            absolute_start = start + float(row["start"])
            absolute_end = start + float(row["end"])
            if absolute_end > duration or absolute_start >= duration:
                continue
            row = dict(row)
            row["start"], row["end"] = absolute_start, min(duration, absolute_end)
            row["words"] = [{**word, "start": start + float(word["start"]),
                             "end": start + float(word["end"])} for word in row.get("words", [])]
            if float(row.get("compression_ratio", 0)) > 2.4:
                continue
            all_segments.append(row)
        elapsed_done = sum(b - a for a, b in chunks[:index + 1])
        pending = sum(b - a for j, (a, b) in enumerate(chunks[index + 1:], index + 1)
                      if j not in cached_indexes)
        remaining = pending * sum(elapsed_samples) / max(.001, transcribed_seconds) if elapsed_samples else 0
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
                               config, product_names=[*product_names, *dictionary], silences=silences)
    if len(result.candidates) < int(settings.get("so_clip", 8)):
        print(f"Chỉ tìm được {len(result.candidates)} đoạn khác ý nhau.")
    old_candidates = _load_old_candidates(work / "ung-vien.json")
    clip_file = work / "clip.toml"
    current_candidates = [item.model_dump() for item in result.candidates]
    if old_candidates != current_candidates and clip_file.is_file():
        try:
            import tomllib
            clip_config = tomllib.loads(clip_file.read_text(encoding="utf-8"))
            if any("ung_vien" in item for item in clip_config.get("clip", [])):
                print("CẢNH BÁO: ung-vien.json đã thay đổi; clip.toml dùng số ung_vien có thể trỏ sang đoạn khác. Hãy kiểm tra lại clip.toml.")
        except (OSError, ValueError):
            pass
    _atomic_json(work / "ung-vien.json", {"thoi_luong": duration, "discarded_repeated": result.discarded_repeated,
                                          "discarded_repeated_regions": result.repeated_regions,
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
        config = tomllib.load(stream)
    ad_path = root / "mau-dang" / "tu-quang-cao.toml"
    if ad_path.is_file():
        with ad_path.open("rb") as stream:
            config["ad"] = tomllib.load(stream)
    return config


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
        centiseconds = round(max(0.0, value) * 100)
        minutes, remainder = divmod(centiseconds, 6000)
        return f"{minutes:02d}:{remainder / 100:05.2f}"
    repeated_regions = getattr(result, "repeated_regions", result.discarded_repeated)
    lines = [f"Video dài {duration:.1f} giây · {len(result.candidates)} đoạn · bỏ {repeated_regions} vùng lặp, {result.discarded_private} đoạn riêng tư",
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


def _load_old_candidates(path: Path) -> list[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("candidates", [])
    except (OSError, ValueError):
        return []
