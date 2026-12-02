import json
import re
import shutil
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from kvai import asr, cache, denoise, media, text
from kvai.config import Config
from kvai.measure import color, faces
from kvai.models import ColorStats, FaceSample, Sentence, Word
from kvai.prep import transcript_md
from kvai.plan import draft


class PrepError(RuntimeError):
    pass


@dataclass
class PrepResult:
    work: Path
    source: Path
    voice_wav: Path
    words: list[Word]
    sentences: list[Sentence]
    faces: list[FaceSample]
    raw_color: ColorStats
    fps: float
    width: int
    height: int
    duration: float
    san_pham: str | None = None


def slug(name: str) -> str:
    name = name.replace("Đ", "D").replace("đ", "d")
    value = unicodedata.normalize("NFD", name)
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _model_rows(path: Path, model_type):
    return [model_type.model_validate(row) for row in json.loads(path.read_text(encoding="utf-8"))]


def _cached(work: Path, stage: str, paths: list[Path], params: dict, output: Path, make) -> None:
    fp = cache.fingerprint(paths, params)
    if output.is_file() and cache.is_fresh(work, stage, fp):
        return
    make()
    if not output.is_file():
        raise RuntimeError(f"Bước {stage} không tạo được tệp: {output}")
    cache.mark(work, stage, fp)


def run(raw: Path, style: str, cfg: Config, san_pham: str | None = None,
        transcript: Path | None = None) -> PrepResult:
    raw = Path(raw).resolve()
    if not raw.is_file():
        raise FileNotFoundError(f"Không tìm thấy video đầu vào: {raw}")
    work = cfg.root / "thanh-pham" / slug(raw.stem) / "work"
    work.mkdir(parents=True, exist_ok=True)
    source = work / "source.mp4"
    raw_audio = work / "audio_raw.wav"
    voice = work / "voice.wav"
    voice16k = work / "voice16k.wav"
    transcript_path = work / "transcript.json"
    faces_path = work / "faces.json"

    _cached(work, "normalize", [raw], {"max_fps": cfg.render.get("max_fps", 30)}, source,
            lambda: media.normalize(raw, source, max_fps=cfg.render.get("max_fps", 30)))

    if not raw_audio.is_file() or raw_audio.stat().st_mtime_ns < source.stat().st_mtime_ns:
        media.extract_audio(source, raw_audio, sr=48000, mono=True)
    fp_denoise = cache.fingerprint([raw_audio], {"denoise": cfg.denoise})
    if not voice.is_file() or not cache.is_fresh(work, "denoise", fp_denoise):
        denoise.denoise(raw_audio, voice, cfg)
        cache.mark(work, "denoise", fp_denoise)
    media.extract_audio(voice, voice16k, sr=16000, mono=True)

    transcript_path = work / "transcript.json"
    if transcript is not None:
        transcript_source = Path(transcript)
        if not transcript_source.is_file():
            raise FileNotFoundError(f"Không tìm thấy bản chép lời đã lưu: {transcript_source}")
        if transcript_source.resolve() != transcript_path.resolve():
            shutil.copy2(transcript_source, transcript_path)
    else:
        vocab = asr.load_vocab(cfg.root / "assets" / "tu-dien.txt")
        model_id = str(cfg.asr.get("model", "")).strip()
        # asr.VERSION + compute_type: đổi thuật toán/tùy chọn nhận dạng thì bản chép lời cũ không còn được dùng lại.
        asr_fp = cache.fingerprint([voice], {"model": model_id, "vocab": vocab, "asr": asr.VERSION,
                                             "compute_type": cfg.asr.get("compute_type")})
        if not transcript_path.is_file() or not cache.is_fresh(work, "asr", asr_fp):
            words = asr.transcribe(voice16k, model_id, vocab, cfg)
            _write_json(transcript_path, [word.model_dump(mode="json") for word in words])
            cache.mark(work, "asr", asr_fp)
    words = _model_rows(transcript_path, Word)
    if not words:
        raise PrepError(f"Không nhận được lời nói nào trong video {raw.name}")

    sentences = text.flag_sentences(text.split_sentences(words, cfg.params.get("sentence_gap_s", 0.6)), words, cfg.params)
    _write_json(work / "sentences.json", [sentence.model_dump(mode="json") for sentence in sentences])

    face_fp = cache.fingerprint([source], {"model": cfg.faces.get("model"),
                                          "sample_fps": cfg.params.get("face_sample_fps", 5)})
    if not faces_path.is_file() or not cache.is_fresh(work, "faces", face_fp):
        tracked = faces.track(source, cfg)
        smoothed = faces.smooth(tracked)
        _write_json(faces_path, [sample.model_dump(mode="json") for sample in smoothed])
        cache.mark(work, "faces", face_fp)
    face_samples = _model_rows(faces_path, FaceSample)

    info = media.ffmpeg.probe(source)
    video = next(stream for stream in info["streams"] if stream.get("codec_type") == "video")
    from fractions import Fraction
    fps = float(Fraction(video.get("avg_frame_rate", "30/1")))
    duration = float(info["format"].get("duration", 0.0))
    raw_color = color.signalstats(source, 0.0, duration)
    _write_json(work / "raw_color.json", raw_color.model_dump(mode="json"))
    (work / "transcript_for_claude.md").write_text(
        transcript_md.render(sentences, duration, style), encoding="utf-8")
    draft_plan = draft.make(sentences, words, cfg.params).model_copy(update={"style": style})
    (work / "edit_plan.draft.json").write_text(
        draft_plan.model_dump_json(indent=2) + "\n", encoding="utf-8")
    brief_path = work / "canh_phu.md"
    if san_pham:
        from kvai.broll import catalog
        broll_catalog = catalog.load(san_pham, cfg)
        if broll_catalog is not None:
            brief_path.write_text(
                f"# Kho cảnh phụ — {san_pham}\n\n"
                "Chèn khi người nói nhắc tính năng; ≤ 40%, cách ≥ 3 s, không trước 2 s; "
                "nhãn ≤ 5 từ lấy từ câu neo\n\n"
                f"{catalog.brief(broll_catalog)}\n", encoding="utf-8")
        else:
            brief_path.unlink(missing_ok=True)
    else:
        brief_path.unlink(missing_ok=True)
    return PrepResult(work=work, source=source, voice_wav=voice, words=words, sentences=sentences,
                      faces=face_samples, raw_color=raw_color, fps=fps, width=media.display_size(video)[0],
                      height=media.display_size(video)[1], duration=duration, san_pham=san_pham)
