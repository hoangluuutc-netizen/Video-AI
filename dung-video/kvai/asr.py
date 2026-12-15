from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
import unicodedata

from kvai.config import Config
from kvai.models import Word


_MODEL_CACHE = {}


def _load_model(model_id: str, cfg: Config, cpu_threads: int | None = None,
                compute_type: str | None = None):
    effective_compute = compute_type or cfg.asr["compute_type"]
    effective_threads = int(cfg.asr.get("cpu_threads", 0) if cpu_threads is None else cpu_threads)
    key = (model_id, effective_compute, effective_threads)
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from faster_whisper import WhisperModel
    path = Path(model_id)
    if not path.is_absolute() and (Path(cfg.root) / path).exists():
        path = Path(cfg.root) / path          # đường dẫn trong kvai.toml tính từ thư mục dự án
    model = WhisperModel(str(path), device="cpu", compute_type=effective_compute,
                         cpu_threads=effective_threads)
    _MODEL_CACHE[key] = model
    return model


def _kernel32():
    """kernel32 có khai báo kiểu: không khai báo thì handle 64-bit bị cắt cụt và lệnh gọi lỗi âm thầm."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.GetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    k32.GetProcessAffinityMask.restype = ctypes.c_int
    k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k32.SetProcessAffinityMask.restype = ctypes.c_int
    return k32


def _get_affinity() -> tuple[int, int]:
    """(mặt nạ nhân của tiến trình, mặt nạ nhân của hệ thống) — chỉ Windows."""
    proc, system = ctypes.c_size_t(), ctypes.c_size_t()
    k32 = _kernel32()
    if not k32.GetProcessAffinityMask(k32.GetCurrentProcess(), ctypes.byref(proc), ctypes.byref(system)):
        return 0, 0
    return proc.value, system.value


def _set_affinity(mask: int) -> None:
    k32 = _kernel32()
    k32.SetProcessAffinityMask(k32.GetCurrentProcess(), mask)


@contextmanager
def _pinned(mask_text: str):
    """Ghim tiến trình vào nhóm nhân CPU trong lúc nhận dạng rồi trả lại như cũ.

    Tắt mặc định: đo A/B trên máy chủ dự án, ghim không nhanh hơn để hệ điều hành tự xếp.
    Mặt nạ rỗng hoặc không phải Windows → không làm gì.
    """
    if not str(mask_text or "").strip() or os.name != "nt":
        yield
        return
    old, system = _get_affinity()
    mask = int(str(mask_text), 16) & system
    if not mask:
        yield
        return
    _set_affinity(mask)
    try:
        yield
    finally:
        _set_affinity(old)


def load_vocab(path: Path) -> list[str]:
    path = Path(path)
    if not path.exists():
        return []
    lines = (line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def transcribe(wav: Path, model_id: str, vocab: list[str], cfg: Config) -> list[Word]:
    if not str(model_id).strip():
        raise ValueError("Chưa chọn mô hình nhận dạng giọng — chạy python -m kvai asr-bench rồi ghi [asr] model trong kvai.toml.")
    with _pinned(cfg.asr.get("cpu_affinity", "")):
        return _transcribe(wav, str(model_id), vocab, cfg)


# Đổi khi thay thuật toán/tùy chọn nhận dạng → bộ nhớ đệm bản chép lời tự làm mới (xem prep/run.py).
VERSION = 2
SR = 16000
GAP_MIN_S = 1.0   # khoảng có tiếng nói mà không có từ nào, dài hơn mức này → giải mã lại riêng
GAP_PAD_S = 0.3


def _options(vocab: list[str]) -> dict:
    # condition_on_previous_text=False + hallucination_silence_threshold: chặn Whisper "bịa" câu vào khoảng lặng
    # (đã gặp trên video giọng thật: "subscribe cho kênh…", lặp lại câu cuối).
    return dict(language="vi", word_timestamps=True, vad_filter=True, initial_prompt=", ".join(vocab), beam_size=5,
                condition_on_previous_text=False, hallucination_silence_threshold=2.0)


def _to_words(segments, offset: float = 0.0) -> list[Word]:
    result = []
    for segment in segments:
        for item in (getattr(segment, "words", None) or []):
            text = unicodedata.normalize("NFC", item.word).strip()
            if not text:
                continue
            result.append(Word(id=len(result), start=float(item.start) + offset, end=float(item.end) + offset,
                               text=text, prob=float(item.probability)))
    return result


def _speech_regions(wav: Path):
    """(âm thanh 16 kHz, các vùng có tiếng nói theo VAD chặt — lặng ≥ 0,5 s mới tách vùng)."""
    from faster_whisper import decode_audio
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    audio = decode_audio(str(wav), sampling_rate=SR)
    chunks = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=500, speech_pad_ms=100))
    return audio, [(chunk["start"] / SR, chunk["end"] / SR) for chunk in chunks]


def _uncovered(regions: list[tuple[float, float]], words: list[Word], min_gap: float,
               duration: float) -> list[tuple[float, float]]:
    """Lỗ giữa hai từ đã nhận (và đầu/cuối tệp) mà trong đó VAD thấy ≥ min_gap giây tiếng nói.
    Lỗ tính giữa hai từ chứ không theo từng vùng VAD: VAD chặt chia một câu thành nhiều vùng, cắt theo vùng làm rơi từ ở mép."""
    ordered = sorted(words, key=lambda word: word.start)
    edges = [0.0, *[x for word in ordered for x in (word.start, word.end)], duration]
    holes = []
    for hole_start, hole_end in zip(edges[0::2], edges[1::2]):
        speech = sum(max(0.0, min(hole_end, b) - max(hole_start, a)) for a, b in regions)
        if hole_end > hole_start and speech >= min_gap:
            holes.append((hole_start, hole_end))
    return holes


def _plausible(segment) -> bool:
    """Loại đoạn bịa khi giải mã lại đoạn ngắn: Whisper bịa câu vào khoảng lặng cuối đoạn cắt, các từ bịa không căn được
    thời gian nên dồn vào một thời điểm (dài ~0 s). Lời thật mỗi từ dài ≥ 0,1 s. Đã gặp trên video giọng thật."""
    words = [w for w in (getattr(segment, "words", None) or []) if w.word.strip()]
    if not words:
        return False
    short = sum(1 for w in words if w.end - w.start < 0.05)
    return short * 2 < len(words)


def _fill_gaps(words: list[Word], regions, decode, duration: float, min_gap: float = GAP_MIN_S,
               pad: float = GAP_PAD_S) -> list[Word]:
    """Lấp lời bị sót: Whisper giải mã theo cửa sổ 30 s đôi khi dừng sớm rồi nhảy qua phần còn lại của cửa sổ
    (video giọng thật: mất 5 s lời kêu gọi cuối) — khâu cắt sẽ coi chỗ đó là lặng và cắt mất lời thật.
    `decode(start, end)` trả từ theo giờ tuyệt đối; chỉ nhận từ có tâm nằm trong lỗ."""
    extra = []
    for hole_start, hole_end in _uncovered(regions, words, min_gap, duration):
        for word in decode(max(0.0, hole_start - pad), min(duration, hole_end + pad)):
            middle = (word.start + word.end) / 2
            if hole_start <= middle <= hole_end:
                extra.append(word)
    if not extra:
        return words
    merged = sorted([*words, *extra], key=lambda word: word.start)
    return [word.model_copy(update={"id": index}) for index, word in enumerate(merged)]


def _transcribe(wav: Path, model_id: str, vocab: list[str], cfg: Config) -> list[Word]:
    model = _load_model(model_id, cfg)
    options = _options(vocab)
    segments, _ = model.transcribe(str(wav), **options)
    words = _to_words(segment for segment in segments if _plausible(segment))
    audio, regions = _speech_regions(wav)

    def decode(start: float, end: float) -> list[Word]:
        clip = audio[int(start * SR):int(end * SR)]
        if len(clip) < int(0.3 * SR):
            return []
        found, _ = model.transcribe(clip, **options)
        return _to_words([segment for segment in found if _plausible(segment)], offset=start)

    return _fill_gaps(words, regions, decode, len(audio) / SR)
