import pytest

from kvai import denoise, ffmpeg, media
from kvai.config import load_config


def test_denoise_uses_deepfilter_across_drives(make_video, tmp_path, monkeypatch):
    # tmp_path nằm trên ổ D: (dự án), thư mục tạm hệ thống trên ổ C: → tái hiện việc chuyển tệp khác ổ.
    cfg = load_config()
    if not (cfg.root / cfg.denoise["deepfilter_exe"]).is_file():
        pytest.skip("chưa có tools/deep-filter.exe")
    wav = media.extract_audio(make_video(seconds=1.0), tmp_path / "a.wav", mono=True)

    def no_fallback(args):
        raise AssertionError("đã rơi về arnndn dù DeepFilterNet có sẵn")

    monkeypatch.setattr(ffmpeg, "run", no_fallback)
    out = denoise.denoise(wav, tmp_path / "b.wav", cfg)
    assert out.exists() and out.stat().st_size > 0


def test_denoise_falls_back_to_arnndn(make_video, tmp_path):
    cfg = load_config()
    cfg.denoise["deepfilter_exe"] = "khong/ton/tai.exe"
    wav = media.extract_audio(make_video(seconds=1.0), tmp_path / "a.wav")
    out = denoise.denoise(wav, tmp_path / "b.wav", cfg)
    assert out.exists() and out.stat().st_size > 0
