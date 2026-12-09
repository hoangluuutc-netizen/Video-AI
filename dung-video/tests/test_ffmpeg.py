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
