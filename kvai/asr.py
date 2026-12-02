from contextlib import contextmanager
import ctypes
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
    path = Path(model_id)
    if not path.is_absolute() and (Path(cfg.root) / path).exists():
        path = Path(cfg.root) / path          # đường dẫn trong kvai.toml tính từ thư mục dự án
    model = WhisperModel(str(path), device="cpu", compute_type=cfg.asr["compute_type"],
                         cpu_threads=int(cfg.asr.get("cpu_threads", 0)))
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


def _transcribe(wav: Path, model_id: str, vocab: list[str], cfg: Config) -> list[Word]:
    model = _load_model(model_id, cfg)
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
