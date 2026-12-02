from kvai import ffmpeg, media
from kvai.models import BrollOverlay, Rect
from kvai.render import final


def test_overlay_replaces_picture_keeps_audio(tmp_path, make_video, timeline_for, monkeypatch):
    monkeypatch.setattr(ffmpeg, "pick_encoder", lambda pref="auto": "libx264")
    base = make_video(seconds=6.0, size="1920x1080")
    red = tmp_path / "red.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "color=c=red:s=1920x1080:d=4", str(red)])
    tl = timeline_for(base, tmp_path, segments=[(0, 1.5), (2.0, 3.5), (4.0, 5.5)])
    tl.broll = [BrollOverlay(out_start=1.0, out_end=3.0, file=str(red), src_start=0.0,
                             crop=Rect(x=656, y=0, w=608, h=1080))]
    out = final.render(tl, tmp_path, tmp_path / "o.mp4")
    mid, before = media.frames_at(out, [2.0, 0.5], 64)
    assert mid[..., 2].mean() > 180 and mid[..., 1].mean() < 60
    assert not (before[..., 2].mean() > 180 and before[..., 1].mean() < 60)
    streams = ffmpeg.probe(out)["streams"]
    video = next(x for x in streams if x["codec_type"] == "video")
    audio_stream = next(x for x in streams if x["codec_type"] == "audio")
    assert abs(float(video["duration"]) - float(audio_stream["duration"])) <= 1 / 30 + 0.025
