from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from kvai import asr, bench
from kvai.config import load_config
from kvai.models import Word


@pytest.fixture(autouse=True)
def _no_real_audio(monkeypatch, request):
    # Các test dùng tệp wav giả: không đọc âm thanh/không chạy VAD thật (test lấp lỗ tự đặt vùng tiếng nói).
    if "real_regions" not in request.keywords:
        monkeypatch.setattr(asr, "_speech_regions", lambda wav: (np.zeros(16000, dtype=np.float32), []))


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


def _w(i, s, e, text="a"):
    return Word(id=i, start=s, end=e, text=text, prob=0.9)


def test_uncovered_holes_between_words_with_speech():
    words = [_w(0, 1.0, 1.5), _w(1, 1.6, 2.0), _w(2, 8.0, 8.4)]
    # Lỗ = khoảng giữa hai từ đã có (và đầu/cuối tệp); chỉ giải mã lại khi trong lỗ có ≥ 1 s tiếng nói theo VAD.
    # (0–1): không có tiếng; (1,5–1,6): 0,1 s; (2–8): 6 s; (8,4–21): 1,6 + 0,5 s.
    assert asr._uncovered([(1.0, 10.0), (20.0, 20.5)], words, 1.0, 21.0) == [(2.0, 8.0), (8.4, 21.0)]


def test_fill_gaps_decodes_whole_hole_and_keeps_words_inside():
    # Video giọng thật: cửa sổ giải mã cuối dừng sớm ở "…sẽ là." → mất 5 s lời kêu gọi; khâu cắt coi là lặng và cắt mất.
    # VAD chặt chia đoạn cuối thành nhiều vùng (66,91–67,72; 69,24–72,55) → lỗ phải tính giữa hai từ, không theo vùng
    # (theo vùng thì "mời" 68,96–69,48 rơi ra ngoài).
    words = [_w(0, 60.0, 66.4, "sẽ"), _w(1, 67.26, 67.54, "là")]
    calls = []
    def decode(start, end):
        calls.append((round(start, 2), round(end, 2)))
        # Giải mã lại có lề: trả cả từ đã có ("là", tâm 67,4 nằm ngoài lỗ) lẫn lời bị sót.
        return [_w(0, 67.26, 67.54, "là"), _w(1, 68.96, 69.48, "mời"), _w(2, 69.48, 69.6, "các"), _w(3, 72.3, 72.44, "ơn.")]
    merged = asr._fill_gaps(words, [(60.0, 66.56), (66.91, 67.72), (69.24, 72.55)], decode, 73.27, min_gap=1.0, pad=0.3)
    assert calls == [(67.24, 73.27)]
    assert [w.text for w in merged] == ["sẽ", "là", "mời", "các", "ơn."] and [w.id for w in merged] == [0, 1, 2, 3, 4]


def test_fill_gaps_no_holes_no_decode():
    words = [_w(0, 0.5, 1.0), _w(1, 1.2, 2.0)]
    assert asr._fill_gaps(words, [(0.5, 2.0)], lambda s, e: pytest.fail("không được giải mã lại"), 2.0, 1.0, 0.3) == words


def test_plausible_rejects_zero_length_hallucination():
    # Giải mã lại đoạn ngắn: Whisper bịa câu vào khoảng lặng cuối, các từ bịa dồn vào một thời điểm (dài 0 s).
    real = SimpleNamespace(words=[SimpleNamespace(start=68.96, end=69.48, word=" mời", probability=1.0),
                                  SimpleNamespace(start=69.48, end=69.60, word=" các", probability=1.0)])
    fake = SimpleNamespace(words=[SimpleNamespace(start=72.44, end=72.44, word=w, probability=0.4)
                                  for w in (" ngoài", " tình", " yêu")] +
                                 [SimpleNamespace(start=72.44, end=72.72, word=" cực", probability=0.99)])
    assert asr._plausible(real) and not asr._plausible(fake) and not asr._plausible(SimpleNamespace(words=[]))


def test_transcribe_fills_hole_with_offset_times(monkeypatch, tmp_path):
    class FakeModel:
        def __init__(self): self.n = 0
        def transcribe(self, audio, **kw):
            self.n += 1
            if self.n == 1:   # lượt chính: chỉ có từ đầu
                return iter([SimpleNamespace(words=[SimpleNamespace(start=0.5, end=1.0, word=" chào", probability=0.9)])]), None
            # lượt lấp lỗ: giờ tính từ đầu đoạn cắt; kèm một đoạn bịa (từ dài 0 s) phải bị loại
            assert isinstance(audio, np.ndarray) and kw["vad_filter"] is True
            real = SimpleNamespace(words=[SimpleNamespace(start=0.5, end=0.9, word=" cảm", probability=0.9),
                                          SimpleNamespace(start=0.9, end=1.2, word=" ơn", probability=0.9)])
            fake = SimpleNamespace(words=[SimpleNamespace(start=1.3, end=1.3, word=w, probability=0.5) for w in (" a", " b")])
            return iter([real, fake]), None
    monkeypatch.setattr(asr, "_load_model", lambda model_id, cfg: FakeModel())
    monkeypatch.setattr(asr, "_speech_regions", lambda wav: (np.zeros(16000 * 6, dtype=np.float32), [(0.5, 5.0)]))
    words = asr.transcribe(tmp_path / "a.wav", "m", [], load_config())
    # Lỗ 1,0–6,0 → cắt từ 0,7 s; "cảm" 1,2–1,6, "ơn" 1,6–1,9; đoạn bịa bị loại.
    assert [w.text for w in words] == ["chào", "cảm", "ơn"]
    assert abs(words[1].start - 1.2) < 1e-6 and abs(words[2].end - 1.9) < 1e-6


def test_transcribe_filters_hallucinated_segments_from_main_decode(monkeypatch, tmp_path):
    class FakeModel:
        def transcribe(self, audio, **kwargs):
            real = SimpleNamespace(words=[SimpleNamespace(start=.2, end=.8, word=" lời thật", probability=.9)])
            fake = SimpleNamespace(words=[SimpleNamespace(start=22.8, end=22.8, word=f" từ{i}", probability=.4)
                                          for i in range(18)])
            return iter([real, fake]), None

    monkeypatch.setattr(asr, "_load_model", lambda model_id, cfg: FakeModel())
    monkeypatch.setattr(asr, "_speech_regions", lambda wav: (np.zeros(23 * 16000, dtype=np.float32), [(0, 1)]))

    words = asr.transcribe(tmp_path / "clip.wav", "m", [], load_config())

    assert [word.text for word in words] == ["lời thật"]
    assert [word.id for word in words] == [0]
