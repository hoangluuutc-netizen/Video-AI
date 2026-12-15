from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tomllib
import wave
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from kvai import asr, ffmpeg, media
from kvai.cat_dai import VERSION
from kvai.cat_dai.quet import _find_silences
from kvai.prep.run import slug as make_slug


class ClipItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ma: str
    ung_vien: int | None = None
    tu: str | None = None
    den: str | None = None
    ghi_chu: str | None = None


class ClipFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    clip: list[ClipItem] = Field(min_length=1, max_length=20)


def parse_time(value: str) -> float:
    parts = str(value).split(":")
    try:
        if len(parts) == 2:
            minutes, seconds = int(parts[0]), float(parts[1])
            if minutes < 0 or not 0 <= seconds < 60:
                raise ValueError
            return minutes * 60 + seconds
        if len(parts) == 3:
            hours, minutes, seconds = int(parts[0]), int(parts[1]), float(parts[2])
            if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
                raise ValueError
            return hours * 3600 + minutes * 60 + seconds
    except (TypeError, ValueError):
        pass
    raise ValueError(f'Mốc thời gian không hợp lệ: "{value}" (dùng mm:ss(.s) hoặc hh:mm:ss)')


def validate_clip_config(data: dict, duration: float, candidates: list[dict]) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["clip.toml phải là một bảng TOML."]
    if data.get("version") != 1 or isinstance(data.get("version"), bool):
        errors.append("version phải bằng 1.")
    for key in sorted(set(data) - {"version", "clip"}):
        errors.append(f"clip.toml: trường không được hỗ trợ: {key}.")
    raw_clips = data.get("clip")
    if not isinstance(raw_clips, list):
        errors.append("clip phải là danh sách [[clip]].")
        return errors
    if not 1 <= len(raw_clips) <= 20:
        errors.append("clip.toml cần từ 1 đến 20 clip.")
    ids = set()
    valid_items = []
    for index, raw in enumerate(raw_clips, 1):
        prefix = f"clip {index}"
        raw_id = raw.get("ma") if isinstance(raw, dict) else None
        if isinstance(raw_id, str):
            if not re.fullmatch(r"[A-Z0-9-]{1,12}", raw_id) or raw_id.startswith("-") or raw_id.endswith("-"):
                errors.append(f"{prefix}: mã phải khớp [A-Z0-9-]{{1,12}}, không mở/kết thúc bằng '-'.")
            if raw_id in ids:
                errors.append(f"{prefix}: mã {raw_id} bị trùng.")
            ids.add(raw_id)
        try:
            item = ClipItem.model_validate(raw)
        except Exception as exc:
            for error in getattr(exc, "errors", lambda: [])():
                field = ".".join(str(x) for x in error.get("loc", ())) or "dữ liệu"
                errors.append(f"{prefix}.{field}: {error.get('msg', 'không hợp lệ')}.")
            continue
        valid_items.append((index, item))
    for index, item in valid_items:
        prefix = f"clip {index}"
        by_candidate = item.ung_vien is not None
        by_time = item.tu is not None or item.den is not None
        if by_candidate == by_time:
            errors.append(f"{prefix}: cần đúng một cách chọn mốc (ung_vien hoặc cả tu và den).")
            continue
        if by_candidate:
            if item.ung_vien < 1 or item.ung_vien > len(candidates):
                errors.append(f"{prefix}: ung_vien phải từ 1 đến {len(candidates)}.")
                continue
            start = float(candidates[item.ung_vien - 1]["start"])
            end = float(candidates[item.ung_vien - 1]["end"])
        else:
            if not item.tu or not item.den:
                errors.append(f"{prefix}: phải có cả tu và den.")
                continue
            try:
                start, end = parse_time(item.tu), parse_time(item.den)
            except ValueError as exc:
                errors.append(f"{prefix}: {exc}")
                continue
        if start < 0 or end > duration:
            errors.append(f"{prefix}: mốc phải nằm trong video 0–{duration:.2f} giây.")
        if end <= start:
            errors.append(f"{prefix}: den phải sau tu.")
        elif not 10 <= end - start <= 120:
            errors.append(f"{prefix}: độ dài phải từ 10 đến 120 giây.")
    return errors


def _atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _cut_bounds(start: float, end: float, silences: list[tuple[float, float]], duration: float,
                rms=None, rms_step_s: float = .05) -> tuple[float, float]:
    def nearest(value: float, is_start: bool) -> float:
        intervals = [(a, b) for a, b in silences
                     if (value - 1.0 <= b <= value + .3 if is_start else value - .3 <= a <= value + 1.0)]
        if not intervals:
            return value
        a, b = min(intervals, key=lambda pair: (abs((pair[1] if is_start else pair[0]) - value), pair[0]))
        return max(a, b - .15) if is_start else min(b, a + .25)
    def quietest(value: float, is_start: bool) -> float:
        lower, upper = ((value - .6, value) if is_start else (value, value + .6))
        lower, upper = max(0.0, lower), min(duration, upper)
        centers = []
        center = lower
        while center <= upper + 1e-9:
            if callable(rms):
                level = rms(center - .03, center + .03)
            elif rms is not None:
                index = round(center / rms_step_s)
                level = rms[index] if index < len(rms) else float("inf")
            else:
                return value
            centers.append((float(level), center))
            center = round(center + .01, 8)
        return min(centers, key=lambda item: (item[0], abs(item[1] - value), item[1]))[1] if centers else value

    adjusted_start = max(0.0, nearest(start, True))
    adjusted_end = min(duration, nearest(end, False))
    has_start_silence = any(start - 1.0 <= b <= start + .3 for _, b in silences)
    has_end_silence = any(end - .3 <= a <= end + 1.0 for a, _ in silences)
    if not has_start_silence and rms is not None:
        adjusted_start = quietest(start, True)
    if not has_end_silence and rms is not None:
        adjusted_end = quietest(end, False)
    if adjusted_end <= adjusted_start:
        return max(0.0, start), min(duration, end)
    return adjusted_start, adjusted_end


def _fingerprint(source: Path, stat, start: float, end: float) -> str:
    raw = json.dumps([str(source.resolve()), stat.st_size, stat.st_mtime_ns, start, end, VERSION])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _archive_old_work(root: Path, clip_slug: str) -> None:
    work = root / "thanh-pham" / clip_slug / "work"
    if not work.is_dir():
        return
    for name in ("edit_plan.json", "chu_dang.toml", "bien_the.toml"):
        source = work / name
        if source.is_file():
            archive = source.with_name(source.stem + ".cu" + source.suffix)
            archive.unlink(missing_ok=True)
            source.replace(archive)


def _read_candidates(work: Path) -> list[dict]:
    try:
        return json.loads((work / "ung-vien.json").read_text(encoding="utf-8")).get("candidates", [])
    except (OSError, ValueError):
        return []


def _write_auto_clip_file(path: Path, candidates: list[dict], count: int) -> None:
    items = sorted(candidates, key=lambda item: (-float(item.get("score", 0)), float(item["start"])))[:count]
    rows = ["version = 1", ""]
    for index, item in enumerate(items, 1):
        def stamp(seconds: float) -> str:
            centiseconds = round(max(0.0, float(seconds)) * 100)
            minutes, remainder = divmod(centiseconds, 6000)
            return f"{minutes:02d}:{remainder / 100:05.2f}"
        note = str(item.get("text", "")).replace("\r", " ").replace("\n", " ")[:120]
        rows.extend(["[[clip]]", f'ma = "C{index:02d}"', f'tu = "{stamp(item["start"])}"',
                     f'den = "{stamp(item["end"])}"', f"ghi_chu = {json.dumps(note, ensure_ascii=False)}", ""])
    path.write_text("\n".join(rows), encoding="utf-8")


def valid_slug(value: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(value)))


def _load_clip_data(path: Path) -> dict:
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Không đọc được clip.toml: {exc}") from exc


def cut(work: Path, root: Path, cfg, style: str | None = None,
        process: bool = True) -> tuple[int, list[dict]]:
    work, root = Path(work).resolve(), Path(root).resolve()
    if not valid_slug(work.name):
        raise ValueError("Slug video không hợp lệ; chỉ dùng chữ thường a-z, số và dấu gạch ngang đơn.")
    source_data = json.loads((work / "nguon.json").read_text(encoding="utf-8"))
    source = Path(source_data["raw_path"])
    duration = float(source_data["thoi_luong"])
    candidates = _read_candidates(work)
    settings = getattr(cfg, "cat_dai", {})
    clip_file = work / "clip.toml"
    if not clip_file.exists():
        _write_auto_clip_file(clip_file, candidates, int(settings.get("so_clip", 8)))
        print(f"Đã tạo clip.toml với {min(len(candidates), int(settings.get('so_clip', 8)))} ứng viên đầu.")
    else:
        print("Đã có clip.toml; dùng nguyên nội dung, không ghi đè.")
    data = _load_clip_data(clip_file)
    errors = validate_clip_config(data, duration, candidates)
    if errors:
        raise ValueError("\n".join(errors))
    model = ClipFile.model_validate(data)
    audio = work / "tieng16k.wav"
    silences = _find_silences(audio, duration) if audio.is_file() else []

    def rms(start_s: float, end_s: float) -> float:
        if not audio.is_file():
            return float("inf")
        import numpy as np
        with wave.open(str(audio), "rb") as stream:
            rate, channels = stream.getframerate(), stream.getnchannels()
            left_s, right_s = max(0.0, start_s), min(duration, end_s)
            left = round(left_s * rate)
            count = max(0, round((right_s - left_s) * rate))
            stream.setpos(min(stream.getnframes(), left))
            raw = stream.readframes(count)
        samples = np.frombuffer(raw, dtype="<i2").astype(np.float32)
        if channels > 1:
            samples = samples.reshape(-1, channels)
        return float(np.sqrt(np.mean((samples / 32768.0) ** 2))) if samples.size else float("inf")

    clip_root = work / "clip"
    clip_root.mkdir(parents=True, exist_ok=True)
    product = source_data.get("san_pham")
    output_dir = clip_root / product if product else clip_root
    output_dir.mkdir(parents=True, exist_ok=True)
    stat = source.stat()
    active: set[Path] = set()
    rows: list[dict] = []
    estimate_s = sum((parse_time(item.den) - parse_time(item.tu)) if item.tu is not None else
                     float(candidates[item.ung_vien - 1]["end"]) - float(candidates[item.ung_vien - 1]["start"])
                     for item in model.clip if item.ung_vien is not None or (item.tu and item.den))
    if process:
        print(f"Ước tính dựng trước khi chạy: khoảng {estimate_s * 11 / 60:.0f} phút.")
    for item in model.clip:
        if item.ung_vien is not None:
            candidate = candidates[item.ung_vien - 1]
            start, end = float(candidate["start"]), float(candidate["end"])
        else:
            start, end = parse_time(item.tu), parse_time(item.den)
        start, end = _cut_bounds(start, end, silences, duration, rms=rms if audio.is_file() else None)
        clip_slug = f"{make_slug(source.stem)[:40].rstrip('-')}-{item.ma.lower()}"
        output = output_dir / f"{clip_slug}.mp4"
        active.add(output)
        meta = output.with_suffix(".json")
        fingerprint = _fingerprint(source, stat, start, end)
        try:
            previous = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = {}
        if output.is_file() and previous.get("fingerprint") == fingerprint:
            rows.append({"ma": item.ma, "trang_thai": "đã có", "giay": end - start, "clip": output,
                         "goi_dang": None, "slug": clip_slug})
            continue
        _archive_old_work(root, clip_slug)
        temp = output.with_name(output.stem + ".tmp.mp4")
        try:
            media.normalize(source, temp, max_fps=int(cfg.render.get("max_fps", 30)),
                            start=start, duration=end - start)
            os.replace(temp, output)
        except Exception as exc:
            rows.append({"ma": item.ma, "trang_thai": "loi", "giay": end - start,
                         "clip": output, "goi_dang": None, "slug": clip_slug,
                         "loi": str(exc).splitlines()[0][:250]})
            continue
        finally:
            temp.unlink(missing_ok=True)
        _atomic_json(meta, {"fingerprint": fingerprint, "raw_path": str(source), "tu": start, "den": end,
                            "version": VERSION})
        rows.append({"ma": item.ma, "trang_thai": "đã cắt", "giay": end - start, "clip": output,
                     "goi_dang": None, "slug": clip_slug})
    stale_dir = work / "clip-cu"
    for old in clip_root.rglob("*.mp4"):
        if old not in active:
            stale_dir.mkdir(parents=True, exist_ok=True)
            destination = stale_dir / old.name
            duplicate = 1
            while destination.exists():
                destination = stale_dir / f"{old.stem}-{duplicate}{old.suffix}"
                duplicate += 1
            old.replace(destination)
            old_meta = old.with_suffix(".json")
            if old_meta.exists():
                old_meta.replace(destination.with_suffix(".json"))
    if process and any(row["trang_thai"] != "loi" for row in rows):
        try:
            asr._MODEL_CACHE.clear()
            from kvai.tu_dong import process_once
            records = process_once(cfg, thu_muc=clip_root, work_root=root, style=style, stable_s=0)
            for row in rows:
                if row["trang_thai"] == "loi":
                    continue
                matching = [record for record in records if record.get("slug") == row["slug"]]
                row["trang_thai"] = matching[-1].get("trang_thai", row["trang_thai"]) if matching else row["trang_thai"]
                row["goi_dang"] = matching[-1].get("goi_dang") if matching else None
        except RuntimeError as exc:
            if any(word in str(exc).lower() for word in ("khóa", "khoa", "đang chạy", "dang chay")):
                print("Thư mục tự động đang chạy. Đóng cửa sổ đó rồi chạy lại lệnh này; các clip đã cắt được giữ nguyên.")
                return 4, rows
            raise
        print("Mã | Trạng thái | Giây | Gói đăng")
        for row in rows:
            print(f"{row['ma']} | {row['trang_thai']} | {row['giay']:.1f} | {row.get('goi_dang') or '—'}")
    return (3 if any(row["trang_thai"] == "loi" for row in rows) else 0), rows
