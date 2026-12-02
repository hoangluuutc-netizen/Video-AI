import string
import time
import unicodedata

from kvai import asr, ffmpeg


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    text = "".join(ch for ch in text if ch not in string.punctuation + "“”‘’…")
    return " ".join(text.split())


def wer(reference: str, hypothesis: str) -> float:
    try:
        from jiwer import wer as jiwer_wer
        return float(jiwer_wer(_normalize(reference), _normalize(hypothesis)))
    except ImportError:
        ref, hyp = _normalize(reference).split(), _normalize(hypothesis).split()
        previous = list(range(len(hyp) + 1))
        for i, a in enumerate(ref, 1):
            current = [i]
            for j, b in enumerate(hyp, 1):
                current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (a != b)))
            previous = current
        return previous[-1] / max(1, len(ref))


def run_bench(wav, ref_text: str, model_ids: list[str], cfg) -> list[dict]:
    duration = float(ffmpeg.probe(wav).get("format", {}).get("duration", 0))
    vocab = asr.load_vocab(cfg.root / "assets/tu-dien.txt")
    rows = []
    for model_id in model_ids:
        started = time.perf_counter()
        words = asr.transcribe(wav, model_id, vocab, cfg)
        elapsed = time.perf_counter() - started
        rows.append({"model": model_id, "wer": wer(ref_text, " ".join(w.text for w in words)), "rtf": elapsed / max(duration, 1e-9)})
    return rows
