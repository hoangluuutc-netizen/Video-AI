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


def test_signalstats_crop_ignores_bars(tmp_path):
    from kvai import ffmpeg
    from kvai.models import Rect
    plain, lb = tmp_path / "p.mp4", tmp_path / "lb.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=1920x800:d=2", str(plain)])
    ffmpeg.run(["-i", str(plain), "-vf", "pad=1920:1080:0:140:black", str(lb)])
    a = color.signalstats(plain, 0, 2).yavg
    b = color.signalstats(lb, 0, 2, crop=Rect(x=0, y=140, w=1920, h=800)).yavg
    assert abs(a - b) <= 3
