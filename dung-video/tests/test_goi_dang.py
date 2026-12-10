import json
from pathlib import Path
from types import SimpleNamespace

from kvai.goi_dang import _hook, _srt_time, chon_thoi_diem_bia, create


def test_cover_time_avoids_broll_and_uses_longest_aroll_window():
    timeline = {
        "segments": [{"src_start": 0, "src_end": 10}],
        "broll": [{"out_start": 1, "out_end": 4}],
    }
    assert chon_thoi_diem_bia(timeline) == 5.0


def test_cover_hook_does_not_cut_inside_number():
    text = "Đây là sản phẩm rất hay có giá 199.000 đồng phù hợp mọi nhà"
    hook = _hook({"title": {"text": text}})
    assert len(hook) <= 42
    assert not hook.endswith("199")
    assert _srt_time(65.1234) == "00:01:05,123"


def test_cover_time_short_video():
    assert chon_thoi_diem_bia({"segments": [{"src_start": 0, "src_end": 0.6}]}) == 0.0


def test_create_builds_all_seven_files_and_checklist(tmp_path, monkeypatch):
    folder = tmp_path / "thanh-pham" / "clip"; work = folder / "work"
    work.mkdir(parents=True)
    (folder / "clip__thuong-mai.mp4").write_bytes(b"video")
    timeline = {"segments": [{"src_start": 0, "src_end": 10}], "broll": [],
                "captions": [{"start": 0.2, "end": 1.2, "lines": [[{"text": "Tốt nhất giá 100%"}]]}],
                "title": {"text": "Tốt nhất giá 100%"}}
    (work / "timeline.json").write_text(json.dumps(timeline), encoding="utf-8")
    (work / "qc_report.md").write_text("| Âm thanh | ĐẠT | Bình thường |\n", encoding="utf-8")
    cfg = SimpleNamespace(root=tmp_path)
    import kvai.goi_dang as module
    def fake_ffmpeg(args, **kwargs):
        Path(args[-1]).write_bytes(b"png")
    monkeypatch.setattr(module.subprocess, "run", fake_ffmpeg)
    pack = create("clip", "thuong-mai", None, tmp_path, cfg, ["cảnh báo test"])
    assert {p.name for p in pack.iterdir()} == {"video-9x16.mp4", "phu-de.srt", "anh-bia.png", "anh-bia-tron.png", "caption-tiktok.txt", "caption-facebook.txt", "kiem-tra.md"}
    assert "00:00:00,200 --> 00:00:01,200" in (pack / "phu-de.srt").read_text(encoding="utf-8")
    assert "CHẶN" in (pack / "kiem-tra.md").read_text(encoding="utf-8")
    assert "100%" in (pack / "kiem-tra.md").read_text(encoding="utf-8")
