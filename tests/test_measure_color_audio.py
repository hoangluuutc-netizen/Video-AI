import numpy as np
import pytest

from kvai.measure import audio, color


def test_music_offset():
    sr = 16000
    t = np.arange(sr * 6) / sr
    x = 0.01 * np.sin(2 * np.pi * 220 * t)
    x[:sr * 4] += 0.3 * np.sin(2 * np.pi * 180 * t[:sr * 4])
    assert audio.music_offset_db(x, sr, [(0, 4)], -55) == pytest.approx(-29.5, abs=1.5)


def test_no_music_when_silent_gaps():
    sr = 16000
    x = np.zeros(sr * 6)
    x[:sr * 4] = 0.3
    assert audio.music_offset_db(x, sr, [(0, 4)], -55) is None


def test_signalstats_and_loudness(make_video, tmp_path):
    from kvai.measure import audio as audio_module
    wav = tmp_path / "audio.wav"
    from kvai.media import extract_audio
    extract_audio(make_video(seconds=2), wav)
    lufs, peak = audio_module.loudness(wav)
    stats = color.signalstats(make_video(seconds=2), 0, 1)
    assert lufs < 0 and peak > -100 and stats.yavg > 0
