import pytest

from kvai.measure.video import measure_video
from kvai.config import load_config
from kvai.models import FaceSample, Word
from kvai import asr


def test_measure_synthetic_with_given_words(make_video, tmp_path):
    src = make_video(seconds=4.0)
    ws = [Word(id=0, start=0.2, end=0.6, text="chào", prob=1), Word(id=1, start=1.5, end=1.9, text="bạn.", prob=1),
          Word(id=2, start=2.8, end=3.2, text="mua", prob=1)]
    m = measure_video(src, load_config(), words=ws, faces=[FaceSample(t=i / 5, box=None) for i in range(20)], work=tmp_path)
    assert m.duration == pytest.approx(4.0, abs=0.05) and m.broll_ratio == pytest.approx(1.0)
    assert m.pauses and m.audio.lufs < 0 and m.color.yavg > 0


def test_measure_video_without_speech_skips_asr(make_video, monkeypatch, tmp_path):
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được gọi ASR")))
    m = measure_video(make_video(seconds=2.0), load_config(), words=[], faces=[], work=tmp_path)
    assert m.pauses == [] and m.speech_rate is None
