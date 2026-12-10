from pathlib import Path

import pytest

from kvai import ffmpeg


def test_filter_path_escapes_drive_and_quote():
    assert ffmpeg.filter_path(Path(r"D:\Kho Video AI\a'b.ass")) == r"'D\:/Kho Video AI/a'\''b.ass'"


def test_missing_filters_reports_unknown():
    assert ffmpeg.missing_filters(["ass", "khong_co_filter_nay"]) == ["khong_co_filter_nay"]


def test_probe_synthetic(make_video):
    info = ffmpeg.probe(make_video(seconds=2.0))
    assert any(s["codec_type"] == "audio" for s in info["streams"])


def test_encoder_preferences_and_quality(monkeypatch):
    monkeypatch.setattr(ffmpeg, "_encoder_available", lambda name: name == "h264_videotoolbox")
    monkeypatch.setattr(ffmpeg.sys, "platform", "darwin")
    assert ffmpeg.pick_encoder() == "h264_videotoolbox"
    assert ffmpeg.encoder_quality_args("h264_videotoolbox") == ["-b:v", "10M", "-maxrate", "14M", "-bufsize", "20M", "-pix_fmt", "yuv420p"]
    monkeypatch.setattr(ffmpeg.sys, "platform", "win32")
    monkeypatch.setattr(ffmpeg, "_encoder_available", lambda name: name == "h264_qsv")
    assert ffmpeg.pick_encoder() == "h264_qsv"
    assert ffmpeg.encoder_quality_args("h264_qsv") == ["-global_quality", "20"]
    monkeypatch.setattr(ffmpeg, "_encoder_available", lambda name: False)
    assert ffmpeg.pick_encoder() == "libx264"
    assert ffmpeg.encoder_quality_args("libx264") == ["-crf", "18"]


def test_encoder_explicit_missing_raises(monkeypatch):
    monkeypatch.setattr(ffmpeg, "_encoder_available", lambda name: False)
    with pytest.raises(ffmpeg.FfmpegError, match="h264_qsv"):
        ffmpeg.pick_encoder("h264_qsv")
