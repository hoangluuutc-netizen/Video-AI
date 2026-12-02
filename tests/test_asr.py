from pathlib import Path
from types import SimpleNamespace

from kvai import asr, bench
from kvai.config import load_config


def test_transcribe_maps_words_and_forces_vad(monkeypatch, tmp_path):
    calls = {}
    class FakeModel:
        def transcribe(self, path, **kw):
            calls.update(kw)
            seg = SimpleNamespace(words=[SimpleNamespace(start=0.1, end=0.4, word=" vali", probability=0.9), SimpleNamespace(start=0.5, end=0.9, word=" kéo", probability=0.3)])
            return iter([seg]), None
    monkeypatch.setattr(asr, "_load_model", lambda model_id, cfg: FakeModel())
    words = asr.transcribe(tmp_path / "a.wav", "m", ["TomCa"], load_config())
    assert [w.text for w in words] == ["vali", "kéo"] and [w.id for w in words] == [0, 1]
    assert calls["vad_filter"] is True and calls["word_timestamps"] is True and calls["language"] == "vi"
    assert "TomCa" in calls["initial_prompt"]


def test_load_vocab_skips_comments_and_blanks(tmp_path):
    p = tmp_path / "tu-dien.txt"
    p.write_text("# mỗi dòng một tên sản phẩm\n\nTomCa\n  vali nhôm  \n", encoding="utf-8")
    assert asr.load_vocab(p) == ["TomCa", "vali nhôm"]
    assert asr.load_vocab(tmp_path / "khong-co.txt") == []


def test_wer_identical_is_zero():
    assert bench.wer("cái vali này", "cái vali này") == 0.0


def test_transcribe_blocks_hallucination_in_silence(monkeypatch, tmp_path):
    # Video giọng thật: cả PhoWhisper lẫn large-v3-turbo bịa câu ("subscribe cho kênh…") vào 0,9 s lặng cuối;
    # hai tùy chọn này chặn được (đã thử trên bench/Video mẫu.mp4).
    calls = {}
    class FakeModel:
        def transcribe(self, path, **kw):
            calls.update(kw)
            return iter([]), None
    monkeypatch.setattr(asr, "_load_model", lambda model_id, cfg: FakeModel())
    asr.transcribe(tmp_path / "a.wav", "m", [], load_config())
    assert calls["condition_on_previous_text"] is False
    assert calls["hallucination_silence_threshold"] == 2.0


def test_transcribe_pins_cpu_and_restores(monkeypatch, tmp_path):
    # Khi bật cpu_affinity: ghim trong lúc nhận dạng, xong trả lại như cũ (mặc định tắt).
    calls = []
    monkeypatch.setattr(asr, "_get_affinity", lambda: (0x3FFFFF, 0x3FFFFF))
    monkeypatch.setattr(asr, "_set_affinity", lambda mask: calls.append(mask))
    class FakeModel:
        def transcribe(self, path, **kw):
            calls.append("nhan-dang")
            return iter([]), None
    monkeypatch.setattr(asr, "_load_model", lambda model_id, cfg: FakeModel())
    cfg = load_config(); cfg.asr["cpu_affinity"] = "0x3FF000"
    asr.transcribe(tmp_path / "a.wav", "m", [], cfg)
    assert calls == [0x3FF000, "nhan-dang", 0x3FFFFF]


def test_load_model_uses_threads_and_project_path(monkeypatch, tmp_path):
    import sys, types
    seen = {}
    class FakeWhisper:
        def __init__(self, model, **kw):
            seen.update(model=model, **kw)
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=FakeWhisper))
    monkeypatch.setattr(asr, "_MODEL_CACHE", {})
    (tmp_path / "assets" / "models" / "asr" / "pho").mkdir(parents=True)
    cfg = load_config(); cfg.root = tmp_path; cfg.asr["cpu_threads"] = 4
    asr._load_model("assets/models/asr/pho", cfg)
    assert seen["cpu_threads"] == 4 and Path(seen["model"]) == tmp_path / "assets" / "models" / "asr" / "pho"
