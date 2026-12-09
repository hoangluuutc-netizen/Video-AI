from pathlib import Path

import pytest

from kvai import asr
import kvai.prep.run as prep
from kvai.prep.run import PrepError, slug
from kvai.prep import transcript_md


def test_transcript_md_format(sentences_fixture):
    md = transcript_md.render(sentences_fixture, 192.0, "s")
    assert "C2 [00:03.9–00:06.0] cái vali này thì nó có ⚠gần-trùng:C3" in md


def test_prep_no_speech_stops(make_video, monkeypatch, tmp_path, cfg_with_root):
    monkeypatch.setattr("kvai.media.normalize", lambda src, dst, **kwargs: Path(dst).touch() or Path(dst))
    monkeypatch.setattr("kvai.media.extract_audio", lambda src, dst, **kwargs: Path(dst).touch() or Path(dst))
    monkeypatch.setattr("kvai.denoise.denoise", lambda src, dst, cfg: Path(dst).touch() or Path(dst))
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: [])
    with pytest.raises(PrepError, match="Không nhận được lời nói"):
        prep.run(make_video(seconds=2.0), "s", cfg_with_root(tmp_path))


def test_slug():
    assert slug("Video bán Vali 01") == "video-ban-vali-01"


def test_transcribe_requires_selected_model(tmp_path, cfg_with_root):
    cfg = cfg_with_root(tmp_path)
    cfg.asr["model"] = ""
    with pytest.raises(ValueError, match="Chưa chọn mô hình nhận dạng giọng"):
        asr.transcribe(tmp_path / "voice16k.wav", cfg.asr["model"], [], cfg)


def test_prep_cache_skips_asr_on_second_run(monkeypatch, tmp_path, cfg_with_root, words_fixture):
    from kvai.models import ColorStats
    from kvai import denoise, media
    from kvai.measure import color, faces

    raw = tmp_path / "clip.mp4"
    raw.write_bytes(b"video")
    cfg = cfg_with_root(tmp_path)
    cfg.asr["model"] = "local-model"
    calls = {"asr": 0}

    def touch(src, dst, *args, **kwargs):
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"audio")
        return Path(dst)

    def normalize(src, dst, **kwargs):
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"video")
        return Path(dst)

    monkeypatch.setattr(media, "normalize", normalize)
    monkeypatch.setattr(media, "extract_audio", touch)
    monkeypatch.setattr(denoise, "denoise", touch)
    def transcribe(*args, **kwargs):
        calls["asr"] += 1
        return words_fixture
    monkeypatch.setattr(asr, "transcribe", transcribe)
    monkeypatch.setattr(faces, "track", lambda *a: [])
    monkeypatch.setattr(faces, "smooth", lambda samples: samples)
    monkeypatch.setattr(media.ffmpeg, "probe", lambda path: {
        "format": {"duration": "15"},
        "streams": [{"codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "30/1"}],
    })
    monkeypatch.setattr(color, "signalstats", lambda *a: ColorStats(
        yavg=1, ylow=1, yhigh=1, satavg=1, uavg=1, vavg=1))

    prep.run(raw, "s", cfg)
    prep.run(raw, "s", cfg)
    assert calls["asr"] == 1


def test_prep_writes_broll_brief(prep_project_with_catalog):
    result = prep.run(prep_project_with_catalog.raw, "s", prep_project_with_catalog.cfg, san_pham="vali-a")
    md = (result.work / "canh_phu.md").read_text(encoding="utf-8")
    assert md.startswith("# Kho cảnh phụ — vali-a") and "banh-xe-01 [" in md
    assert "≤ 40%" in md and "nhãn ≤ 5 từ" in md


def test_prep_without_or_missing_catalog_does_not_write_brief(prep_project_with_catalog):
    cfg = prep_project_with_catalog.cfg
    result = prep.run(prep_project_with_catalog.raw, "s", cfg)
    assert not (result.work / "canh_phu.md").exists()
    result.work.joinpath("canh_phu.md").unlink(missing_ok=True)
    result2 = prep.run(prep_project_with_catalog.raw, "s", cfg, san_pham="missing")
    assert not (result2.work / "canh_phu.md").exists()
