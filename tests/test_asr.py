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
