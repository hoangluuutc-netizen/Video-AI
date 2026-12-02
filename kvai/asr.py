import os
from pathlib import Path
import unicodedata

from kvai.config import Config
from kvai.models import Word


_MODEL_CACHE = {}


def _load_model(model_id: str, cfg: Config):
    key = (model_id, cfg.asr["compute_type"])
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from faster_whisper import WhisperModel
    model = WhisperModel(model_id, device="cpu", compute_type=cfg.asr["compute_type"])
    _MODEL_CACHE[key] = model
    return model


def load_vocab(path: Path) -> list[str]:
    path = Path(path)
    if not path.exists():
        return []
    lines = (line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def transcribe(wav: Path, model_id: str, vocab: list[str], cfg: Config) -> list[Word]:
    if not str(model_id).strip():
        raise ValueError("Chưa chọn mô hình nhận dạng giọng — chạy python -m kvai asr-bench rồi ghi [asr] model trong kvai.toml.")
    model = _load_model(str(model_id), cfg)
    # condition_on_previous_text=False + hallucination_silence_threshold: chặn Whisper "bịa" câu vào khoảng lặng
    # (đã gặp trên video giọng thật: "subscribe cho kênh…", lặp lại câu cuối).
    segments, _ = model.transcribe(str(wav), language="vi", word_timestamps=True, vad_filter=True,
                                   initial_prompt=", ".join(vocab), beam_size=5,
                                   condition_on_previous_text=False, hallucination_silence_threshold=2.0)
    result = []
    for segment in segments:
        for item in (getattr(segment, "words", None) or []):
            text = unicodedata.normalize("NFC", item.word).strip()
            if not text:
                continue
            result.append(Word(id=len(result), start=float(item.start), end=float(item.end), text=text, prob=float(item.probability)))
    return result
