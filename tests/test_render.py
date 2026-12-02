import pytest

from kvai import ffmpeg, media
from kvai.measure import audio as measure_audio
from kvai.render import final


def test_render_unicode_space_drive_path(tmp_path, make_video, timeline_for, monkeypatch):
    monkeypatch.setattr(ffmpeg, "pick_encoder", lambda pref="auto": "libx264")
    work = tmp_path / "Video bán vali" / "work"
    work.mkdir(parents=True)
    src = make_video(seconds=6.0, size="1920x1080")
    tl = timeline_for(src, work, segments=[(0.5, 1.5), (2.0, 3.0), (4.0, 5.5)],
                      with_captions=True)
    out = final.render(tl, work, work.parent / "kq.mp4")
    streams = ffmpeg.probe(out)["streams"]
    video = next(x for x in streams if x["codec_type"] == "video")
    audio_stream = next(x for x in streams if x["codec_type"] == "audio")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert float(video["duration"]) == pytest.approx(3.5, abs=1 / 30 + 1e-3)
    assert abs(float(video["duration"]) - float(audio_stream["duration"])) <= 1 / 30 + 0.025


def test_render_loudness_on_target(tmp_path, make_video, timeline_for, monkeypatch):
    monkeypatch.setattr(ffmpeg, "pick_encoder", lambda pref="auto": "libx264")
    tl = timeline_for(make_video(seconds=6.0), tmp_path, segments=[(0, 5)], lufs=-14.0)
    out = final.render(tl, tmp_path, tmp_path / "o.mp4")
    wav = media.extract_audio(out, tmp_path / "o.wav")
    lufs, tp = measure_audio.loudness(wav)
    assert abs(lufs + 14.0) <= 1.0 and tp <= -1.0
