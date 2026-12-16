import inspect
import subprocess
import sys

import numpy as np
import pytest

from kvai import ffmpeg, media


def test_normalize_vfr_keeps_av_sync(make_video, tmp_path):
    src = make_video(seconds=6.0)
    vfr = tmp_path / "vfr.mp4"
    ffmpeg.run(["-i", str(src), "-vf", "setpts='if(mod(N,3),PTS,PTS+0.013/TB)'", "-fps_mode", "vfr", "-c:a", "copy", str(vfr)])
    out = media.normalize(vfr, tmp_path / "n.mp4")
    s = ffmpeg.probe(out)["streams"]
    v = next(x for x in s if x["codec_type"] == "video")
    a = next(x for x in s if x["codec_type"] == "audio")
    assert v["r_frame_rate"] == v["avg_frame_rate"]
    assert abs(float(v["duration"]) - float(a["duration"])) <= 1 / 30 + 1e-3


def test_normalize_hdr_tagged_to_bt709(tmp_path):
    hdr = tmp_path / "hdr.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=640x360:d=1", "-pix_fmt", "yuv420p10le", "-c:v", "libx265",
                "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", str(hdr)])
    v = next(s for s in ffmpeg.probe(media.normalize(hdr, tmp_path / "n.mp4"))["streams"] if s["codec_type"] == "video")
    assert v["color_transfer"] == "bt709" and v["pix_fmt"] == "yuv420p"


def test_is_hdr():
    assert media.is_hdr({"streams": [{"codec_type": "video", "color_transfer": "arib-std-b67"}]})
    assert media.is_hdr({"streams": [{"codec_type": "video", "color_transfer": "smpte2084"}]})
    assert not media.is_hdr({"streams": [{"codec_type": "video", "color_transfer": "bt709"}]})


def test_iter_frames_is_generator(make_video):
    it = media.iter_frames(make_video(seconds=2.0), fps=5, max_side=320)
    assert inspect.isgenerator(it) and next(it)[1].shape[0] == 320


def test_iter_frames_does_not_deadlock_when_real_child_fills_stderr(monkeypatch, tmp_path):
    monkeypatch.setattr(media.ffmpeg, "probe", lambda *_: {"streams": [{"codec_type": "video", "width": 2, "height": 2}]})
    script = tmp_path / "flood_stderr.py"
    script.write_text("import sys; sys.stderr.write('x' * 300000); sys.stderr.flush(); raise SystemExit(7)", encoding="utf-8")
    real_popen = subprocess.Popen
    monkeypatch.setattr(media.subprocess, "Popen", lambda _args, **kwargs: real_popen([sys.executable, str(script)], **kwargs))
    with pytest.raises(ffmpeg.FfmpegError):
        list(media.iter_frames(tmp_path / "unused.mp4", fps=1, max_side=2))


def test_frames_at(make_video):
    frames = media.frames_at(make_video(seconds=2), [0.2, 1.0], max_side=100)
    assert len(frames) == 2 and frames[0].shape[0] <= 100


def test_cropdetect_finds_letterbox(tmp_path):
    src = tmp_path / "lb.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=1920x800:d=2", "-vf",
                "pad=1920:1080:0:140:black", str(src)])
    r = media.cropdetect(src, 2.0)
    assert r is not None and r.h == pytest.approx(800, abs=8) and r.y == pytest.approx(140, abs=8)


def test_cropdetect_none_without_bars(make_video):
    assert media.cropdetect(make_video(seconds=2.0, size="1920x1080"), 2.0) is None


def test_normalize_max_side(make_video, tmp_path):
    out = media.normalize(make_video(seconds=1.0, size="1920x1080"), tmp_path / "n.mp4", max_side=1280)
    v = next(s for s in ffmpeg.probe(out)["streams"] if s["codec_type"] == "video")
    assert (int(v["width"]), int(v["height"])) == (1280, 720)


def _rotated_clip(tmp_path):
    # Video điện thoại kiểu iPhone: khung lưu ngang 320x180 + cờ xoay 90° → hiển thị dọc 180x320.
    flat = tmp_path / "flat.mp4"; rot = tmp_path / "rot.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=320x180:d=1", "-pix_fmt", "yuv420p", str(flat)])
    ffmpeg.run(["-display_rotation", "90", "-i", str(flat), "-c", "copy", str(rot)])
    return rot


def test_display_size_swaps_for_rotation(tmp_path):
    v = next(s for s in ffmpeg.probe(_rotated_clip(tmp_path))["streams"] if s["codec_type"] == "video")
    assert media.display_size(v) == (180, 320)


def test_normalize_max_side_keeps_portrait_of_rotated_clip(tmp_path):
    out = media.normalize(_rotated_clip(tmp_path), tmp_path / "n.mp4", max_side=160)
    v = next(s for s in ffmpeg.probe(out)["streams"] if s["codec_type"] == "video")
    assert (int(v["width"]), int(v["height"])) == (90, 160)


def test_frames_of_rotated_clip_are_portrait(tmp_path):
    rot = _rotated_clip(tmp_path)
    assert next(media.iter_frames(rot, fps=2, max_side=160))[1].shape[:2] == (160, 90)
    assert media.frames_at(rot, [0.5], 160)[0].shape[:2] == (160, 90)
