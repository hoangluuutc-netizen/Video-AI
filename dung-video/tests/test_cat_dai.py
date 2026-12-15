from types import SimpleNamespace
import json
from pathlib import Path

import pytest


def _segments(rows):
    from kvai.cat_dai.chon import TranscriptSegment
    return [TranscriptSegment(start=a, end=b, text=text) for a, b, text in rows]


def test_sentence_grouping_respects_punctuation_and_real_gap():
    from kvai.cat_dai.chon import group_sentences

    rows = _segments([(0, 1, "Giá tốt."), (1.2, 2, "Da thật"), (3.1, 4, "Mất mạng")])
    sentences = group_sentences(rows)
    assert [item.text for item in sentences] == ["Giá tốt.", "Da thật", "Mất mạng"]


def test_phone_numbers_are_private_but_prices_are_allowed():
    from kvai.cat_dai.chon import select_candidates

    rows = _segments([
        (0, 2, "Giá chiếc ví 199.000 đồng, da thật."),
        (3, 6, "Số của em 0987 654 321 nhé."),
        (7, 10, "Số điện thoại không chín tám bảy sáu năm bốn ba hai một."),
        (11, 14, "Một trăm chín mươi chín nghìn đồng, chất liệu da thật."),
    ])
    result = select_candidates(rows, duration=20, so_clip=5, tho_min_s=1, tho_max_s=10,
                               config={"gia": {"trong_so": 3, "cum": ["giá"]},
                                       "chat_lieu": {"trong_so": 2, "cum": ["da thật"]}})
    assert result.discarded_private >= 1
    assert all("0987" not in item.text for item in result.candidates)
    assert any("199.000" in item.text for item in result.candidates)
    assert any("chín mươi chín nghìn" in item.text for item in result.candidates)


def test_keyword_matching_keeps_diacritics_and_word_boundaries():
    from kvai.cat_dai.chon import match_phrase

    assert match_phrase("Giá tốt", "giá")
    assert not match_phrase("gia tốt", "giá")
    assert not match_phrase("da thật", "gia")
    assert not match_phrase("giáo viên", "giá")


def test_candidates_are_deterministic_non_overlapping_and_deduplicate_repeated_ideas():
    from kvai.cat_dai.chon import select_candidates

    rows = _segments([
        (0, 4, "Chiếc vali này bánh xe xoay rất êm, mua ngay nhé."),
        (4.1, 8, "Chiếc vali này bánh xe xoay rất êm, mua ngay nhé."),
        (12, 16, "Giá rất tốt, chất liệu bền đẹp, xem ngay nhé."),
    ])
    config = {"gia": {"trong_so": 3, "cum": ["giá"]},
              "loi_ich": {"trong_so": 2, "cum": ["bánh xe xoay", "bền đẹp"]},
              "keu_goi": {"trong_so": 1, "cum": ["mua ngay", "xem ngay"]}}
    a = select_candidates(rows, duration=30, so_clip=5, tho_min_s=3, tho_max_s=8, config=config)
    b = select_candidates(rows, duration=30, so_clip=5, tho_min_s=3, tho_max_s=8, config=config)
    assert [c.model_dump() for c in a.candidates] == [c.model_dump() for c in b.candidates]
    assert all(x.end <= y.start or y.end <= x.start
               for i, x in enumerate(a.candidates) for y in a.candidates[i + 1:])
    assert a.discarded_repeated >= 1


def test_no_content_keywords_produces_no_candidate():
    from kvai.cat_dai.chon import select_candidates

    result = select_candidates(_segments([(0, 3, "Chào bạn, đợi em một chút.")]), duration=10,
                               so_clip=2, tho_min_s=1, tho_max_s=5,
                               config={"gia": {"trong_so": 3, "cum": ["giá"]}})
    assert result.candidates == []


def test_product_name_alone_counts_as_content():
    from kvai.cat_dai.chon import select_candidates

    rows = _segments([(0, 4, "Mẫu Vali Luna này vừa về, mọi người xem nha.")])
    result = select_candidates(rows, duration=10, so_clip=1, tho_min_s=1, tho_max_s=8,
                               config={}, product_names=["Vali Luna"])
    assert len(result.candidates) == 1


def test_candidate_warnings_include_time_sensitive_price_and_blocked_phrase():
    from kvai.cat_dai.chon import select_candidates

    result = select_candidates(_segments([(0, 4, "Giá hôm nay tốt, duy nhất còn hàng, mua ngay.")]),
                               duration=10, so_clip=1, tho_min_s=1, tho_max_s=8,
                               config={"gia": {"trong_so": 3, "cum": ["giá"]},
                                       "keu_goi": {"trong_so": 1, "cum": ["mua ngay"]},
                                       "canh_bao": {"chan": ["duy nhất"], "canh_bao": []}})
    warnings = " ".join(result.candidates[0].warnings)
    assert "kiểm còn đúng" in warnings
    assert "duy nhất" in warnings
    assert "nên bỏ câu này khi dựng" in warnings


def test_candidate_scores_reward_opening_benefit_and_final_call_to_action():
    from kvai.cat_dai.chon import select_candidates

    rows = _segments([(0, 3, "Bền đẹp, bảo hành hai năm."), (3, 6, "Mua ngay nhé!")])
    result = select_candidates(rows, duration=10, so_clip=1, tho_min_s=1, tho_max_s=8,
                               config={"loi_ich": {"trong_so": 2, "cum": ["bền đẹp", "bảo hành"]},
                                       "keu_goi": {"trong_so": 1, "cum": ["mua ngay"]}})
    assert result.candidates[0].reasons.count("lợi ích hoặc câu hỏi ở câu đầu") == 1
    assert "kêu gọi ở câu cuối" in result.candidates[0].reasons


def test_sample_time_conversions_keep_fractional_seconds_without_rounding():
    from kvai.cat_dai.thoi_gian import seconds_to_sample, sample_to_seconds

    seconds = 4.00003125
    sample = seconds_to_sample(seconds, 16000)
    assert sample == 64000.5
    assert sample_to_seconds(sample, 16000) == seconds


def test_candidate_report_stays_below_twenty_kilobytes(tmp_path):
    from types import SimpleNamespace
    from kvai.cat_dai.quet import _write_candidates_md

    candidate = SimpleNamespace(start=1.0, end=50.0, duration=49.0, score=2.0,
                                reasons=["lợi ích"], warnings=[], text="tốt " * 5000)
    result = SimpleNamespace(candidates=[candidate] * 20, discarded_repeated=0, discarded_private=0)
    path = tmp_path / "ung-vien.md"
    _write_candidates_md(path, 2000, result)
    assert path.stat().st_size < 20_000


def test_quick_scan_chunks_move_to_longest_silence_and_keep_absolute_offsets():
    from kvai.cat_dai.quet import make_chunks

    chunks = make_chunks(1250.25, chunk_s=600, silences=[(595, 598), (1180, 1181)])
    assert chunks == [(0.0, 596.5), (596.5, 1200.0), (1200.0, 1250.25)]


def test_quick_scan_resumes_valid_chunks_and_recomputes_changed_source(tmp_path, monkeypatch):
    from kvai.cat_dai import quet

    source = tmp_path / "long.mp4"
    source.write_bytes(b"original")
    calls = []
    monkeypatch.setattr(quet, "_inspect_source", lambda *_: (700.0, [(0, 700)]))
    monkeypatch.setattr(quet, "_extract_audio", lambda *_: None)
    monkeypatch.setattr(quet, "_find_silences", lambda *_: [])
    monkeypatch.setattr(quet, "_load_fast_model", lambda *_: object())
    interrupted = False
    def fake_transcribe(*args, **kwargs):
        nonlocal interrupted
        calls.append(args[2])
        if len(calls) == 2 and not interrupted:
            interrupted = True
            raise KeyboardInterrupt()
        return [{"start": 1.25, "end": 2.0, "text": "Giá tốt.", "compression_ratio": 1.0}]
    monkeypatch.setattr(quet, "_transcribe_chunk", fake_transcribe)
    root = tmp_path / "work"
    with pytest.raises(KeyboardInterrupt):
        quet.scan(source, root, cfg=SimpleNamespace(cat_dai={"model": "model", "compute_type": "int8", "cpu_threads": 8,
                                                              "khoi_s": 600, "so_clip": 4, "tho_min_s": 20, "tho_max_s": 75}))
    assert (root / "loi" / "khoi-000.json").is_file()
    cfg = SimpleNamespace(root=tmp_path, cat_dai={"model": "model", "compute_type": "int8", "cpu_threads": 8,
                                                   "khoi_s": 600, "so_clip": 4, "tho_min_s": 20, "tho_max_s": 75})
    result = quet.scan(source, root, cfg=cfg)
    assert calls == [0.0, 600.0, 600.0]
    assert [row["start"] for row in result["segments"]] == [1.25, 601.25]
    source.write_bytes(b"changed source")
    calls.clear()
    quet.scan(source, root, cfg=cfg)
    assert calls == [0.0, 600.0]


def test_asr_model_cache_key_includes_optional_thread_and_compute_settings(monkeypatch, tmp_path):
    from kvai import asr

    seen = []
    class Model:
        def __init__(self, path, **kwargs):
            seen.append((path, kwargs))
    monkeypatch.setitem(__import__("sys").modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))
    asr._MODEL_CACHE.clear()
    cfg = SimpleNamespace(root=tmp_path, asr={"compute_type": "int8", "cpu_threads": 4})
    a = asr._load_model("model-id", cfg, cpu_threads=8, compute_type="int8")
    b = asr._load_model("model-id", cfg, cpu_threads=8, compute_type="int8")
    c = asr._load_model("model-id", cfg, cpu_threads=4, compute_type="float32")
    assert a is b and c is not a
    assert len(seen) == 2
    assert seen[0][1] == {"device": "cpu", "compute_type": "int8", "cpu_threads": 8}


def test_cut_config_aggregates_errors_and_rejects_invalid_ids_and_spans(tmp_path):
    from kvai.cat_dai.dung import validate_clip_config

    errors = validate_clip_config({"version": 1, "clip": [
        {"ma": "-BAD", "tu": "00:10", "den": "00:05"},
        {"ma": "-BAD", "ung_vien": 1, "tu": "00:00"},
    ]}, duration=30, candidates=[])
    assert len(errors) >= 4
    assert any("trùng" in error.lower() for error in errors)


def test_cut_time_parser_supports_fractional_mmss_and_hhmmss():
    from kvai.cat_dai.dung import parse_time

    assert parse_time("12:34.5") == 754.5
    assert parse_time("01:02:03.25") == 3723.25


def test_cli_cat_dai_has_three_subcommands():
    from kvai.cli import build_parser

    parser = build_parser()
    args = parser.parse_args(["cat-dai", "quet", "sample.mp4"])
    assert args.command == "cat-dai" and args.cat_dai_action == "quet"


def test_cut_transcodes_requested_segment_and_keeps_audio(make_video, cfg_with_root, tmp_path):
    from kvai import ffmpeg
    from kvai.cat_dai.dung import cut

    source = make_video(seconds=20, size="160x90")
    work = tmp_path / "thanh-pham" / "_video-dai" / "synthetic"
    work.mkdir(parents=True)
    (work / "nguon.json").write_text(json.dumps({"raw_path": str(source), "thoi_luong": 20, "san_pham": None}),
                                      encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "TEST"\ntu = "00:02"\nden = "00:14"\n',
                                    encoding="utf-8")
    cfg = cfg_with_root(tmp_path)
    cfg.render["max_fps"] = 30
    code, rows = cut(work, tmp_path, cfg, process=False)
    output = work / "clip" / "synthetic-test.mp4"
    info = ffmpeg.probe(output)
    assert code == 0 and rows[0]["trang_thai"] == "đã cắt"
    assert 11.9 <= float(info["format"]["duration"]) <= 12.1
    assert any(stream.get("codec_type") == "audio" for stream in info["streams"])
    first_mtime = output.stat().st_mtime_ns
    code, rows = cut(work, tmp_path, cfg, process=False)
    assert rows[0]["trang_thai"] == "đã có"
    assert output.stat().st_mtime_ns == first_mtime


def test_cut_starts_at_the_requested_color_segment(tmp_path, cfg_with_root):
    import subprocess
    from kvai import media
    from kvai.cat_dai.dung import cut

    source = tmp_path / "colors.mp4"
    command = ["ffmpeg", "-y",
               "-f", "lavfi", "-i", "color=c=red:s=160x90:r=10:d=10",
               "-f", "lavfi", "-i", "color=c=green:s=160x90:r=10:d=10",
               "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10:d=10",
               "-f", "lavfi", "-i", "sine=frequency=440:duration=30:sample_rate=48000",
               "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map", "3:a",
               "-t", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", str(source)]
    subprocess.run(command, check=True, capture_output=True)
    work = tmp_path / "thanh-pham" / "_video-dai" / "colors"
    work.mkdir(parents=True)
    (work / "nguon.json").write_text(json.dumps({"raw_path": str(source), "thoi_luong": 30, "san_pham": None}),
                                      encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "GREEN"\ntu = "00:10"\nden = "00:20"\n',
                                    encoding="utf-8")
    cfg = cfg_with_root(tmp_path)
    cut(work, tmp_path, cfg, process=False)
    output = work / "clip" / "colors-green.mp4"
    frame = media.frames_at(output, [0.5], max_side=90)[0]
    means = frame.mean(axis=(0, 1))
    assert means[1] > means[2] * 1.5 and means[1] > means[0] * 1.5


def test_cut_move_stale_clips_and_archives_old_content_plan(make_video, cfg_with_root, tmp_path):
    from kvai.cat_dai.dung import cut

    source = make_video(seconds=20, size="160x90")
    work = tmp_path / "thanh-pham" / "_video-dai" / "synthetic"
    work.mkdir(parents=True)
    (work / "nguon.json").write_text(json.dumps({"raw_path": str(source), "thoi_luong": 20, "san_pham": None}),
                                      encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "OLD"\ntu = "00:02"\nden = "00:14"\n', encoding="utf-8")
    cfg = cfg_with_root(tmp_path)
    code, _ = cut(work, tmp_path, cfg, process=False)
    old = work / "clip" / "synthetic-old.mp4"
    clipwork = tmp_path / "thanh-pham" / "synthetic-new" / "work"
    clipwork.mkdir(parents=True)
    for name in ("edit_plan.json", "chu_dang.toml", "bien_the.toml"):
        (clipwork / name).write_text("old", encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "NEW"\ntu = "00:03"\nden = "00:15"\n', encoding="utf-8")
    cut(work, tmp_path, cfg, process=False)
    assert (work / "clip-cu" / "synthetic-old.mp4").is_file()
    assert all((clipwork / f"{Path(name).stem}.cu{Path(name).suffix}").is_file()
               for name in ("edit_plan.json", "chu_dang.toml", "bien_the.toml"))


def test_cut_lock_returns_exit_code_four(make_video, cfg_with_root, tmp_path, monkeypatch):
    from kvai import tu_dong
    from kvai.cat_dai.dung import cut

    source = make_video(seconds=20, size="160x90")
    work = tmp_path / "thanh-pham" / "_video-dai" / "synthetic"
    work.mkdir(parents=True)
    (work / "nguon.json").write_text(json.dumps({"raw_path": str(source), "thoi_luong": 20, "san_pham": None}),
                                      encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "TEST"\ntu = "00:02"\nden = "00:14"\n', encoding="utf-8")
    def locked(*args, **kwargs):
        raise RuntimeError("Thư mục tự động đang chạy")
    monkeypatch.setattr(tu_dong, "process_once", locked)
    code, _ = cut(work, tmp_path, cfg_with_root(tmp_path), process=True)
    assert code == 4


def test_cut_calls_process_once_and_releases_fast_asr_model(make_video, cfg_with_root, tmp_path, monkeypatch):
    from kvai import asr, tu_dong
    from kvai.cat_dai.dung import cut

    source = make_video(seconds=20, size="160x90")
    work = tmp_path / "thanh-pham" / "_video-dai" / "synthetic"
    work.mkdir(parents=True)
    (work / "nguon.json").write_text(json.dumps({"raw_path": str(source), "thoi_luong": 20, "san_pham": None}),
                                      encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "TEST"\ntu = "00:02"\nden = "00:14"\n', encoding="utf-8")
    called = []
    def fake_process(cfg, **kwargs):
        called.append((cfg, kwargs))
        return [{"slug": "synthetic-test", "trang_thai": "xong", "goi_dang": "thanh-pham/synthetic-test/goi-dang"}]
    monkeypatch.setattr(tu_dong, "process_once", fake_process)
    asr._MODEL_CACHE["fast-model"] = object()
    code, rows = cut(work, tmp_path, cfg_with_root(tmp_path), style="thuong-mai", process=True)
    assert code == 0 and rows[0]["trang_thai"] == "xong"
    assert rows[0]["goi_dang"] == "thanh-pham/synthetic-test/goi-dang"
    assert not asr._MODEL_CACHE
    assert called[0][1] == {"thu_muc": work / "clip", "work_root": tmp_path,
                            "style": "thuong-mai", "stable_s": 0}


@pytest.mark.parametrize("expected", [0, 3, 4])
def test_cli_preserves_cat_dai_exit_codes(expected, tmp_path, monkeypatch):
    from kvai import cli
    from kvai.cat_dai import dung
    from kvai.config import load_config

    cfg = load_config()
    cfg.root = tmp_path
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(dung, "cut", lambda *args, **kwargs: (expected, []))
    assert cli.main(["cat-dai", "dung", "slug", "--work-root", str(tmp_path)]) == expected


def test_cli_maps_invalid_cat_dai_input_to_exit_code_two(tmp_path, monkeypatch):
    from kvai import cli
    from kvai.cat_dai import dung
    from kvai.config import load_config

    cfg = load_config()
    cfg.root = tmp_path
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    def invalid(*args, **kwargs):
        raise ValueError("clip.toml sai")
    monkeypatch.setattr(dung, "cut", invalid)
    assert cli.main(["cat-dai", "dung", "slug", "--work-root", str(tmp_path)]) == 2

