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


def test_render_segment_with_push_in(tmp_path, make_video, timeline_for, monkeypatch):
    # Zoom trượt (crop_end): filter crop không có 'eval' — lần dựng video thật đầu tiên đã vấp lỗi này.
    from kvai.models import Rect
    monkeypatch.setattr(ffmpeg, "pick_encoder", lambda pref="auto": "libx264")
    tl = timeline_for(make_video(seconds=3.0, size="1920x1080"), tmp_path, segments=[(0.0, 2.0)])
    c = tl.segments[0].crop
    tl.segments[0].crop_end = Rect(x=c.x + 24, y=c.y + 40, w=c.w - 48, h=c.h - 86)
    out = final.render(tl, tmp_path, tmp_path / "zoom.mp4")
    v = next(s for s in ffmpeg.probe(out)["streams"] if s["codec_type"] == "video")
    assert (int(v["width"]), int(v["height"])) == (1080, 1920)
    assert float(v["duration"]) == pytest.approx(2.0, abs=1 / 30 + 1e-3)


def test_audio_uses_timeline_true_peak_with_aac_headroom(tmp_path, make_video, timeline_for, monkeypatch):
    # Video thật: đỉnh sau AAC −0,5 dBTP dù loudnorm TP −1,5 (ghi cứng). Phải theo tl.audio.true_peak và chừa đệm cho AAC.
    from kvai.render import audio as render_audio
    tl = timeline_for(make_video(seconds=2.0), tmp_path, segments=[(0.0, 1.5)])
    tl.audio.true_peak = -2.0
    seen = []
    real_run = ffmpeg.run
    def spy(args):
        seen.append(" ".join(map(str, args)))
        return real_run(args)
    monkeypatch.setattr(ffmpeg, "run", spy)
    render_audio.render(tl, tmp_path)
    graph = " ".join(seen)
    assert "TP=-2.0" in graph and "TP=-1.5" not in graph
    assert "alimiter=limit=0.750:level=0" in graph    # 10^((−2,0 − 0,5)/20); level=0: không tự khuếch đại


@pytest.mark.slow
def test_render_real_4x5_has_expected_dimensions_and_audio(tmp_path, make_video, timeline_for, monkeypatch):
    from kvai import media
    from kvai.render import ti_le
    monkeypatch.setattr(ffmpeg, "pick_encoder", lambda pref="auto": "libx264")
    source = make_video(seconds=2.0, size="1080x1920")
    work = tmp_path / "work"
    tl = timeline_for(source, work, segments=[(0, 1.5)])
    media.extract_audio(source, work / "audio_final.wav")
    monkeypatch.setattr("kvai.config.load_config", lambda: type("Cfg", (), {"root": tmp_path, "render": {"encoder": "libx264"}})())
    out = ti_le.render_ti_le(tl, work, tmp_path / "video-4x5.mp4", "4x5", 0)
    meta = ffmpeg.probe(out)
    video = next(stream for stream in meta["streams"] if stream.get("codec_type") == "video")
    assert (int(video["width"]), int(video["height"])) == (1080, 1350)
    assert any(stream.get("codec_type") == "audio" for stream in meta["streams"])
