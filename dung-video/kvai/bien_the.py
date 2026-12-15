"""Validate Claude-authored Facebook variants and render each in isolation."""
from __future__ import annotations

import csv
import json
import os
import re
import struct
import shutil
import tempfile
import tomllib
import unicodedata
import wave
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kvai import ffmpeg
from kvai.chu_dang import kiem_cac_truong
from kvai.models import ResolvedPlan, Timeline, Word
from kvai.pipeline import _word_times
from kvai.render import bien_the as renderer
from kvai.render.ti_le import KHUNG, chon_y, source_geometry

SILENCE_THRESHOLD_DBFS = -40.0
SILENCE_WINDOW_MS = 20


class BienThe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ma: str
    hook: str
    mo_dau: str | None = None
    cat_tu: str | None = None
    cta: str
    tieu_de: str
    van_ban: str


class BienTheFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    bien_the: list[BienThe] = Field(min_length=2, max_length=5)


class BienTheError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def doc_bien_the(path: Path) -> BienTheFile:
    try:
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        result = BienTheFile.model_validate(data)
    except OSError as exc:
        raise BienTheError([f"Không đọc được work/bien_the.toml: {exc}"]) from exc
    except tomllib.TOMLDecodeError as exc:
        raise BienTheError([f"work/bien_the.toml sai cú pháp TOML ở dòng {exc.lineno}: {exc.msg}"]) from exc
    except ValidationError as exc:
        errors = []
        for issue in exc.errors():
            field = ".".join(str(part) for part in issue["loc"]) or "tệp"
            errors.append(f"work/bien_the.toml: trường {field} sai kiểu, thiếu hoặc ngoài giới hạn.")
        raise BienTheError(errors) from exc
    if result.version != 1:
        raise BienTheError([f"version ({result.version}) phải bằng 1."])
    errors = []
    seen = set()
    for item in result.bien_the:
        if not re.fullmatch(r"[A-Z0-9-]{1,12}", item.ma):
            errors.append(f"{item.ma}.ma phải theo mẫu [A-Z0-9-]{{1,12}}.")
        if item.ma in seen:
            errors.append(f"{item.ma}.ma bị trùng.")
        seen.add(item.ma)
        for field, text, limit in (("hook", item.hook, 42), ("cta", item.cta, 42),
                                   ("tieu_de", item.tieu_de, 40), ("van_ban", item.van_ban, 500)):
            if len(text) > limit:
                errors.append(f"{item.ma}.{field} dài quá {limit} ký tự.")
        if item.hook:
            from kvai.goi_dang import _cover_line
            lines = _cover_line(item.hook).split(r"\N")
            if len(lines) > 2 or " ".join(lines) != " ".join(item.hook.split()):
                errors.append(f"{item.ma}.hook không vừa tối đa 2 dòng, không rơi chữ.")
        if item.cta:
            from kvai.goi_dang import _cover_line
            lines = _cover_line(item.cta).split(r"\N")
            if len(lines) > 2 or " ".join(lines) != " ".join(item.cta.split()):
                errors.append(f"{item.ma}.cta không vừa tối đa 2 dòng, không rơi chữ.")
    if errors:
        raise BienTheError(errors)
    return result


def _fold_words(text: str) -> list[str]:
    folded = "".join(ch for ch in unicodedata.normalize("NFD", text.lower())
                     if unicodedata.category(ch) != "Mn").replace("đ", "d")
    return re.findall(r"[a-z0-9]+", folded)


def find_phrase(words: list[Word], phrase: str) -> tuple[float, float]:
    selected = _phrase_words(words, phrase)
    return selected[0].start, selected[-1].end


def _phrase_words(words: list[Word], phrase: str) -> list[Word]:
    target = _fold_words(phrase)
    tokens = []
    for word in words:
        tokens.extend((token, word) for token in _fold_words(word.text))
    matches = []
    for start in range(len(tokens) - len(target) + 1):
        if [token for token, _ in tokens[start:start + len(target)]] == target:
            selected = [word for _, word in tokens[start:start + len(target)]]
            matches.append((start, start + len(target), selected))
    if not matches:
        raise ValueError(f'cụm "{phrase}" không tìm thấy; thêm từ đầu/cuối để xác định rõ hơn.')
    if len(matches) > 1:
        raise ValueError(f'cụm "{phrase}" xuất hiện {len(matches)} lần; thêm từ đầu/cuối để phân biệt.')
    _, _, matched = matches[0]
    selected, seen = [], set()
    for word in matched:
        if id(word) not in seen:
            selected.append(word); seen.add(id(word))
    return selected


def coalesce_to_sound(audio_path: Path, start: float, end: float) -> tuple[float, float]:
    """Trim leading/trailing silence with a named RMS threshold and window."""
    with wave.open(str(audio_path), "rb") as wav:
        rate, channels, width = wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
        if wav.getcomptype() != "NONE" or width not in (1, 2, 3, 4):
            raise BienTheError(["work/audio_final.wav có định dạng không hỗ trợ để kiểm tra khoảng lặng."])
        first = max(0, int(start * rate)); last = min(wav.getnframes(), int(end * rate))
        if last <= first:
            raise BienTheError(["mo_dau không có khung âm thanh để kiểm tra."])
        wav.setpos(first); data = wav.readframes(last - first)
    samples = _pcm_samples(data, width)
    frame_n = max(1, round(rate * SILENCE_WINDOW_MS / 1000))
    window_samples = frame_n * channels
    peak = {1: 128, 2: 32768, 3: 8388608, 4: 2147483648}[width]
    threshold = peak * 10 ** (SILENCE_THRESHOLD_DBFS / 20)
    active = []
    for offset in range(0, len(samples), window_samples):
        chunk = samples[offset:offset + window_samples]
        if chunk and (sum(value * value for value in chunk) / len(chunk)) ** .5 >= threshold:
            active.append((offset, min(offset + len(chunk), len(samples))))
    if not active:
        raise BienTheError([f"mo_dau toàn khoảng lặng (ngưỡng {SILENCE_THRESHOLD_DBFS:g} dBFS, cửa sổ {SILENCE_WINDOW_MS} ms)."])
    result = (first / rate + active[0][0] / channels / rate,
              first / rate + active[-1][1] / channels / rate)
    # Mốc khung mẫu bị làm tròn xuống nên có thể lệch dưới 1 mẫu so với câu trích; kẹp lại trước khi kiểm.
    result = (max(start, result[0]), min(end, result[1]))
    if result[1] <= result[0]:
        raise BienTheError(["Khoảng tiếng mở đầu tính được nằm ngoài câu trích."])
    return result


def _clip_words_to_span(words: list[Word], start: float, end: float) -> list[Word]:
    """Clip each transcript word to an audio span without shifting its timeline."""
    clipped = []
    for word in words:
        word_start, word_end = max(start, word.start), min(end, word.end)
        if word_end > word_start:
            clipped.append(word.model_copy(update={"start": word_start, "end": word_end}))
    return clipped


def _pcm_samples(data: bytes, width: int) -> list[int]:
    if width == 1:
        return [value - 128 for value in data]
    if width == 2:
        return list(struct.unpack("<" + "h" * (len(data) // 2), data))
    if width == 3:
        values = []
        for index in range(0, len(data) - 2, 3):
            value = int.from_bytes(data[index:index + 3], "little")
            values.append(value - (1 << 24) if value & (1 << 23) else value)
        return values
    return list(struct.unpack("<" + "i" * (len(data) // 4), data))


def _load_spoken(work: Path, tl: Timeline):
    words_raw = json.loads((work / "transcript.json").read_text(encoding="utf-8"))
    prep_words = [Word.model_validate(row) for row in words_raw]
    resolved = ResolvedPlan.model_validate_json((work / "resolved_plan.json").read_text(encoding="utf-8"))
    mapped = _word_times(type("Prep", (), {"words": prep_words})(), resolved, tl.segments)
    return mapped, resolved


def validate_variants(items: BienTheFile, words: list[Word], terms: dict,
                      duration: float | None = None, audio_path: Path | None = None) -> dict[str, tuple[float | None, float | None, float]]:
    errors = []
    spoken = " ".join(word.text for word in words)
    ranges = {}
    for item in items.bien_the:
        fields = [(f"{item.ma}.{name}", value, limit) for name, value, limit in
                  (("hook", item.hook, 42), ("cta", item.cta, 42), ("tieu_de", item.tieu_de, 40),
                   ("van_ban", item.van_ban, 500))]
        if item.mo_dau:
            fields.append((f"{item.ma}.mo_dau", item.mo_dau, 10_000))
        errors.extend(kiem_cac_truong(fields, spoken, terms))
        try:
            a = b = None
            if item.mo_dau:
                a, b = find_phrase(words, item.mo_dau)
                if audio_path is not None:
                    a, b = coalesce_to_sound(audio_path, a, b)
                if duration is not None and (a < 0 or b > duration):
                    raise BienTheError([f"{item.ma}.mo_dau vượt thời lượng thân video ({b:.3f}s / {duration:.3f}s)."])
                if not 1.5 <= b - a <= 6.0:
                    errors.append(f"{item.ma}.mo_dau phải dài 1.5–6 giây; hiện {b-a:.3f}s.")
            cut = duration if duration is not None else max((word.end for word in words), default=0.0)
            if item.cat_tu:
                cut = find_phrase(words, item.cat_tu)[0]
                # Mapped spoken-word output times use the same output clock as timeline events.
                full = duration if duration is not None else max((word.end for word in words), default=0.0)
                if cut < full * .70:
                    errors.append(f"{item.ma}.cat_tu phải nằm trong 30% cuối video (mốc {cut:.3f}s / {full:.3f}s).")
            ranges[item.ma] = (a, b, float(cut))
        except BienTheError as exc:
            errors.extend(f"{item.ma}.mo_dau: {line}" for line in exc.errors)
        except ValueError as exc:
            field = "mo_dau" if item.mo_dau and str(item.mo_dau) in str(exc) else "cat_tu"
            errors.append(f"{item.ma}.{field}: {exc}")
    if errors:
        raise BienTheError(errors)
    return ranges


def _variant_warnings(items: BienTheFile, terms: dict) -> list[str]:
    phrases = terms.get("canh_bao", {}).get("cum", [])
    found = []
    for item in items.bien_the:
        for field in ("hook", "mo_dau", "cta", "tieu_de", "van_ban"):
            value = getattr(item, field)
            if not value:
                continue
            for phrase in phrases:
                if phrase and phrase.casefold() in value.casefold():
                    row = f'- CẢNH BÁO: "{phrase}" — {item.ma}.{field}'
                    if row not in found:
                        found.append(row)
    return found


def create(slug: str, work_root: Path | None = None, ti_le: list[str] | None = None,
           cfg=None, renderer_fn=None, style: str | None = None) -> Path:
    cfg = cfg or __import__("kvai.config", fromlist=["load_config"]).load_config()
    root = Path(work_root or cfg.root).resolve()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise BienTheError(["slug không hợp lệ."])
    folder = root / "thanh-pham" / slug
    work = folder / "work"
    source_toml = work / "bien_the.toml"
    if not source_toml.is_file():
        raise BienTheError(['Thiếu work/bien_the.toml — nhờ Claude viết biến thể quảng cáo trước.'])
    variants = doc_bien_the(source_toml)
    tl = Timeline.model_validate_json((work / "timeline.json").read_text(encoding="utf-8"))
    words, resolved = _load_spoken(work, tl)
    term_path = Path(__file__).resolve().parent.parent / "mau-dang" / "tu-quang-cao.toml"
    terms = tomllib.loads(term_path.read_text(encoding="utf-8")) if term_path.is_file() else {"chan": {"cum": []}}
    audio_path = work / "audio_final.wav"
    if not audio_path.is_file():
        raise BienTheError(["Thiếu work/audio_final.wav — không thể kiểm tra khoảng lặng của câu mở đầu."])
    ranges = validate_variants(variants, words, terms, duration=sum(s.src_end-s.src_start for s in tl.segments),
                               audio_path=audio_path)  # validate before output mutation
    ratios = list(dict.fromkeys(ti_le or cfg.__dict__.get("bien_the", {}).get("ti_le", ["9x16", "4x5"])))
    if not ratios or any(ratio not in {"9x16", "4x5"} for ratio in ratios):
        raise BienTheError(["Tỉ lệ không hợp lệ. Chọn 9x16, 4x5 hoặc cả hai."])
    destination = folder / "bien-the"
    stage = Path(tempfile.mkdtemp(prefix=".bien-the-", dir=folder))
    style = style or _style_for(folder, slug)
    source_916 = folder / f"{slug}__{style}.mp4" if style else None
    cache_inputs = [source_toml, work / "timeline.json", source_916] if source_916 else [source_toml, work / "timeline.json"]
    warnings = _variant_warnings(variants, terms)
    csv_rows, report_rows = [], []
    render_fn = renderer_fn or renderer.render
    try:
        try:
            src_w, src_h, faces = source_geometry(work)
            y45 = chon_y(tl, faces, src_w, src_h, KHUNG["4x5"])
        except Exception:
            y45 = (1920 - KHUNG["4x5"]) // 2
        for item in variants.bien_the:
            a, b, cut = ranges[item.ma]
            span = (max(0.0, a - .08), min(sum(s.src_end-s.src_start for s in tl.segments), b + .12)) if a is not None else None
            open_len = span[1] - span[0] if span else 0.0
            expected = open_len + cut + renderer.CARD_S
            errors = []
            for ratio in ratios:
                filename = f"{slug}_{item.ma}_{ratio}.mp4"
                out = stage / filename
                cached_from = destination / filename
                newest = max(p.stat().st_mtime for p in cache_inputs if p.is_file()) if all(p and p.is_file() for p in cache_inputs) else 0
                if cached_from.is_file() and cached_from.stat().st_mtime >= newest:
                    shutil.copy2(cached_from, out)
                else:
                    try:
                        opening_words = _phrase_words(words, item.mo_dau) if item.mo_dau else []
                        if opening_words and a is not None:
                            opening_words = _clip_words_to_span(opening_words, a, b)
                        shifted, _, _ = renderer.transform_timeline(tl, a, b, cut, item.hook, item.cta,
                                                                   opening_words=opening_words,
                                                                   spoken_words=words)
                        render_fn(shifted, work, out, ratio, y45 if ratio == "4x5" else 0,
                                  span, cut, item.hook, item.cta, expected,
                                  cfg.render.get("encoder", "auto"))
                    except Exception as exc:
                        errors.append(f"{filename}: {str(exc).splitlines()[0][:250]}")
                        continue
                duration = expected
                try:
                    probe = ffmpeg.probe(out)
                    duration = float(probe.get("format", {}).get("duration", expected))
                    streams = probe.get("streams", [])
                    has_audio = any(s.get("codec_type") == "audio" for s in streams)
                    width, height = next((s.get("width"), s.get("height")) for s in streams if s.get("codec_type") == "video")
                    want_h = 1920 if ratio == "9x16" else 1350
                    okay = width == 1080 and height == want_h and abs(duration - expected) <= .15 and has_audio
                    report_rows.append(f"- {'ĐẠT' if okay else 'LỖI'} `{filename}`: {width}×{height}, {duration:.3f}s (dự kiến {expected:.3f}s), {'có tiếng' if has_audio else 'thiếu tiếng'}.")
                    if not okay:
                        errors.append(f"{filename}: QC kích thước/thời lượng/tiếng không đạt.")
                except Exception as exc:
                    errors.append(f"{filename}: không kiểm được đầu ra: {str(exc).splitlines()[0][:200]}")
                csv_rows.append({"ten_quang_cao": Path(filename).stem, "tep": filename, "ti_le": ratio,
                                 "ma": item.ma, "hook": item.hook, "mo_dau": item.mo_dau or "",
                                 "cat_tu": item.cat_tu or "", "cta": item.cta, "tieu_de": item.tieu_de,
                                 "van_ban": item.van_ban, "thoi_luong_s": f"{duration:.3f}"})
            if errors:
                report_rows.append(f"- LỖI `{item.ma}`: " + "; ".join(errors))
            else:
                report_rows.append(f"- ĐẠT `{item.ma}`: đã dựng {len(ratios)} tỉ lệ.")
        with (stage / "quang-cao.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            columns = ["ten_quang_cao", "tep", "ti_le", "ma", "hook", "mo_dau", "cat_tu", "cta", "tieu_de", "van_ban", "thoi_luong_s"]
            writer = csv.DictWriter(stream, fieldnames=columns); writer.writeheader(); writer.writerows(csv_rows)
        (stage / "kiem-tra.md").write_text("# Kiểm tra biến thể quảng cáo\n\n" + "\n".join(warnings + report_rows) +
            "\n\nMáy không tự chạy quảng cáo. Tải tệp lên Ads Manager, đặt tên quảng cáo đúng cột `ten_quang_cao` để so kết quả.\n\n"
            "Video có người thật: dùng cho quảng cáo cần người trong video đồng ý.\n\n"
            "Nghe lại đoạn mở đầu: ý câu khi đứng một mình vẫn đúng.\n", encoding="utf-8")
        backup = folder / ".bien-the-old"
        if backup.exists(): shutil.rmtree(backup)
        if destination.exists(): os.replace(destination, backup)
        try:
            os.replace(stage, destination)
        except Exception:
            if backup.exists() and not destination.exists(): os.replace(backup, destination)
            raise
        if backup.exists(): shutil.rmtree(backup)
        return destination
    finally:
        if stage.exists(): shutil.rmtree(stage, ignore_errors=True)


def _style_for(folder: Path, slug: str) -> str:
    candidates = sorted(path for path in folder.glob(f"{slug}__*.mp4") if not path.stem.endswith("-preview"))
    return candidates[0].stem[len(slug)+2:] if len(candidates) == 1 else ""
