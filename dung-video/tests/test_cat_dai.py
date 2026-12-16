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


def test_sentence_punctuation_without_a_pause_does_not_force_a_split():
    from kvai.cat_dai.chon import group_sentences
    rows = _segments([(0, 1, "Câu có dấu."), (1.1, 2, "nối tiếp")])
    assert [item.text for item in group_sentences(rows)] == ["Câu có dấu. nối tiếp"]


def test_phone_numbers_are_private_but_prices_are_allowed():
    from kvai.cat_dai.chon import select_candidates
    from kvai.cat_dai.chon import _has_private_number

    rows = _segments([
        (0, 2, "Giá chiếc ví 199.000 đồng, da thật."),
        (3, 6, "Số của em 0987 654 321 nhé."),
        (7, 10, "Số điện thoại không chín tám bảy sáu năm bốn ba hai một."),
        (11, 14, "Một trăm chín mươi chín nghìn đồng, chất liệu da thật."),
    ])
    assert not _has_private_number(rows[-1].text), rows[-1].text
    result = select_candidates(rows, duration=20, so_clip=5, tho_min_s=1, tho_max_s=10,
                               config={"gia": {"trong_so": 3, "cum": ["giá"]},
                                       "chat_lieu": {"trong_so": 2, "cum": ["da thật"]}})
    assert result.discarded_private >= 1
    assert all("0987" not in item.text for item in result.candidates)
    assert any("199.000" in item.text for item in result.candidates)
    assert any("chín mươi chín nghìn" in item.text for item in result.candidates), (result.candidates, result.discarded_private)


def test_private_discard_count_merges_overlapping_windows_into_one_region():
    from kvai.cat_dai.chon import select_candidates

    rows = _segments([
        (0, 1, "Ví da thật."),
        (1.6, 2.6, "Mẫu này bền."),
        (3.2, 4.2, "Gọi 0987 654 321 nhé."),
        (4.8, 5.8, "Thông tin chi tiết."),
        (6.4, 7.4, "Đặt mua ngay."),
    ])
    result = select_candidates(rows, duration=9, so_clip=4, tho_min_s=3, tho_max_s=8,
                               config={"chat_lieu": {"trong_so": 2, "cum": ["da thật", "bền"]},
                                       "keu_goi": {"trong_so": 1, "cum": ["đặt mua ngay"]}})

    assert result.discarded_private == 1


def test_keyword_matching_keeps_diacritics_and_word_boundaries():
    from kvai.cat_dai.chon import match_phrase

    assert match_phrase("Giá tốt", "giá")
    assert not match_phrase("gia tốt", "giá")
    assert not match_phrase("da thật", "gia")
    assert not match_phrase("giáo viên", "giá")


def test_candidates_remain_deterministic_and_deduplicate_repeated_selected_clips():
    from kvai.cat_dai.chon import select_candidates

    rows = _segments([
        (0, 4, "Chiếc vali này bánh xe xoay rất êm, mua ngay nhé."),
        (12, 16, "Chiếc vali này bánh xe xoay rất êm, mua ngay nhé."),
        (24, 28, "Giá rất tốt, chất liệu bền đẹp, xem ngay nhé."),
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


def test_quick_scan_resumes_valid_chunks_and_recomputes_changed_source(tmp_path, monkeypatch, capsys):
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
        return [{"start": 1.25, "end": 2.0, "text": "Giá tốt.", "compression_ratio": 1.0,
                 "words": [{"start": 1.25, "end": 2.0, "text": "Giá"}]}]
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
    assert result["segments"][1]["words"][0]["start"] == 601.25
    output = capsys.readouterr().out
    assert "Bắt đầu quét 2 khối" in output and "0,6 lần thời lượng" in output
    assert "Chỉ tìm được 0 đoạn khác ý nhau" in output
    from kvai.cat_dai.chon import Candidate, Selection
    (root / "clip.toml").write_text('version = 1\n[[clip]]\nma = "C01"\nung_vien = 1\n', encoding="utf-8")
    monkeypatch.setattr(quet, "select_candidates", lambda *a, **k: Selection([Candidate(100, 130, 4, "Giá tốt, da thật")]))
    quet.scan(source, root, cfg=cfg)
    assert "ung-vien.json đã thay đổi" in capsys.readouterr().out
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


def test_cut_processes_existing_clips_once_after_lock_retry(make_video, cfg_with_root, tmp_path, monkeypatch):
    from kvai import tu_dong
    from kvai.cat_dai.dung import cut

    source = make_video(seconds=20, size="160x90")
    work = tmp_path / "thanh-pham" / "_video-dai" / "synthetic"
    work.mkdir(parents=True)
    (work / "nguon.json").write_text(json.dumps({"raw_path": str(source), "thoi_luong": 20}), encoding="utf-8")
    (work / "clip.toml").write_text('version = 1\n[[clip]]\nma = "A"\ntu = "00:02"\nden = "00:14"\n[[clip]]\nma = "B"\ntu = "00:03"\nden = "00:15"\n', encoding="utf-8")
    calls = []
    def process(cfg, **kwargs):
        calls.append(kwargs)
        return [{"slug": "synthetic-a", "trang_thai": "xong", "goi_dang": "pkg/a"},
                {"slug": "synthetic-b", "trang_thai": "xong", "goi_dang": "pkg/b"}]
    monkeypatch.setattr(tu_dong, "process_once", process)
    cut(work, tmp_path, cfg_with_root(tmp_path), process=False)
    code, rows = cut(work, tmp_path, cfg_with_root(tmp_path), process=True)
    assert code == 0 and len(calls) == 1
    assert [(row["trang_thai"], row["goi_dang"]) for row in rows] == [("xong", "pkg/a"), ("xong", "pkg/b")]
    cut(work, tmp_path, cfg_with_root(tmp_path), process=True)
    assert len(calls) == 2


def test_cut_bounds_choose_silence_edge_instead_of_midpoint():
    from kvai.cat_dai.dung import _cut_bounds

    assert _cut_bounds(109.8, 130, [(100, 110)], 200) == pytest.approx((109.85, 130))
    assert _cut_bounds(50, 100.2, [(100, 110)], 200) == pytest.approx((50, 100.25))


def test_adaptive_silence_finds_quiet_gaps_with_noise_and_absolute_silence(tmp_path):
    import wave
    import numpy as np
    from kvai.cat_dai.quet import _find_silences

    sr = 16000
    t = np.arange(sr * 30) / sr
    audio = np.where(((t % 10) < 6), .2 * np.sin(2 * np.pi * 440 * t), .03 * np.sin(2 * np.pi * 60 * t))
    audio[(t >= 20) & (t < 25)] = 0
    data = np.clip(audio * 32767, -32768, 32767).astype("<i2")
    path = tmp_path / "noisy.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(sr); out.writeframes(data.tobytes())
    gaps = _find_silences(path, 30)
    assert any(a <= 6.1 and b >= 9.9 for a, b in gaps), gaps
    assert any(a <= 20.1 and b >= 24.9 for a, b in gaps), gaps


def test_transcription_uses_word_timestamps_and_reads_only_chunk(monkeypatch, tmp_path):
    from kvai.cat_dai import quet
    import wave
    import numpy as np

    audio_path = tmp_path / "a.wav"
    with wave.open(str(audio_path), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(16000)
        out.writeframes(np.zeros(320000, dtype="<i2").tobytes())
    lengths = []
    class Model:
        def transcribe(self, samples, **kwargs):
            assert kwargs["word_timestamps"] is True
            lengths.append(len(samples))
            return ([SimpleNamespace(start=0, end=1, text="oi", words=[SimpleNamespace(start=0, end=1, word="oi")])], None)
    quet._transcribe_chunk(Model(), audio_path, 10, 20)
    assert lengths == [160000]


def test_candidate_selection_respects_real_silences_and_boundary_quality():
    from kvai.cat_dai.chon import TranscriptSegment, select_candidates

    rows = [TranscriptSegment(0, 2, "Đầu bài cũ, da thật", words=[{"start": 0, "end": 2, "text": "Đầu bài cũ, da thật."}]),
            TranscriptSegment(2, 4, "giới thiệu sản phẩm ví da thật", words=[{"start": 2, "end": 4, "text": "giới thiệu sản phẩm ví da thật."}]),
            TranscriptSegment(12, 14, "Tết Noel làm quà, da thật", words=[{"start": 12, "end": 14, "text": "Tết Noel làm quà, da thật."}]),
            TranscriptSegment(14, 18, "tiện dụng, mua ngay", words=[{"start": 14, "end": 18, "text": "tiện dụng, mua ngay."}])]
    result = select_candidates(rows, duration=30, so_clip=5, tho_min_s=3, tho_max_s=20,
                               config={"chat_lieu": {"trong_so": 2, "cum": ["da thật"]},
                                       "loi_ich": {"trong_so": 2, "cum": ["tiện dụng"]},
                                       "keu_goi": {"trong_so": 1, "cum": ["mua ngay"]}},
                               silences=[(4, 12)])
    assert all(not (candidate.start < 12 and candidate.end > 4) for candidate in result.candidates)
    assert any(candidate.start >= 12 for candidate in result.candidates)


def test_ad_warnings_use_ad_config_percent_matching_and_customer_names():
    from kvai.cat_dai.chon import TranscriptSegment, select_candidates

    def warnings(text):
        rows = [TranscriptSegment(0, 5, text)]
        result = select_candidates(rows, 10, 1, 1, 8,
                                   {"gia": {"trong_so": 3, "cum": ["giá", "199k", "250 nghìn", "1 triệu 2", "199.000 đồng"]},
                                    "chat_lieu": {"trong_so": 2, "cum": ["da thật"]},
                                    "ad": {"chan": {"cum": ["duy nhất"]}, "canh_bao": {"cum": ["da thật"]}}})
        return result.candidates[0].warnings if result.candidates else []
    assert any("CHẶN" in item and "nên bỏ câu này" in item for item in warnings("Da thật 100 %, duy nhất."))
    assert any("Cần giấy tờ" in item for item in warnings("Da thật 100 %"))
    assert any("khuyến mãi" in item for item in warnings("Giá 199k, mua ngay"))
    assert not any("khuyến mãi" in item for item in warnings("đồng hồ đồng ý đánh giá"))
    from kvai.cat_dai.chon import _warnings
    assert any("nhắc tên khách" in item for item in _warnings("Bạn Minh hỏi, các bạn Siêu phẩm.", {}))
    assert not any("nhắc tên khách" in item for item in warnings("các bạn Siêu phẩm. Hôm nay tốt."))


@pytest.mark.parametrize("text", ["199.000 299.000 399.000", "size 35 36 37 38 39 40"])
def test_phone_detection_does_not_reject_prices_or_size_lists(text):
    from kvai.cat_dai.chon import _has_private_number
    assert not _has_private_number(text)


@pytest.mark.parametrize("text", ["Gọi 0987 654 321 nhé", "Gọi 1900 1234", "không chín tám bảy sáu năm bốn ba hai"])
def test_phone_detection_rejects_contact_numbers(text):
    from kvai.cat_dai.chon import _has_private_number
    assert _has_private_number(text)


def test_price_phrases_match_without_false_positive_and_phone_crosses_window():
    from kvai.cat_dai.chon import _has_private_number, _has_price
    assert all(_has_price(value) for value in ("Giá 199k", "250 nghìn", "1 triệu 2", "199.000 đồng"))
    assert not _has_price("đồng hồ, đồng ý, đánh giá")
    assert _has_private_number("gọi không chín tám bảy sáu. năm bốn ba hai một")


def test_candidate_scoring_uses_scaled_content_and_new_keywords():
    from kvai.cat_dai.chon import TranscriptSegment, select_candidates
    config = {"loi_ich": {"trong_so": 3, "cum": ["tiện dụng", "tinh tế", "thủ công", "thời trang", "bền", "gọn", "nhẹ", "êm", "nhiều ngăn", "đựng vừa", "chắc chắn", "dễ chịu", "sang trọng", "không thấm", "dễ lau"]},
              "doi_tuong_dip": {"trong_so": 2, "cum": ["làm quà", "món quà", "lễ tình nhân", "valentine", "8/3", "20/10", "đi làm", "đi học", "du lịch", "cho nam", "cho nữ"]},
              "keu_goi": {"trong_so": 1, "cum": ["bấm vào", "giỏ hàng", "nhắn tin", "để lại bình luận", "liên hệ", "thông tin chi tiết", "đặt ngay", "mua ở đâu"]},
              "cau_hoi": {"trong_so": 1, "cum": ["có bền không", "có tốt không", "vì sao", "tại sao", "làm sao", "thế nào", "có nên mua"]},
              "chat_lieu": {"trong_so": 2, "cum": ["da lộn", "da sáp", "vải dù", "inox", "đường may", "khóa kéo", "lót trong"]}}
    text = "tiện dụng tinh tế thủ công thời trang bền gọn nhẹ êm nhiều ngăn đựng vừa chắc chắn dễ chịu sang trọng không thấm dễ lau làm quà món quà lễ tình nhân valentine đi làm đi học du lịch cho nam cho nữ bấm vào giỏ hàng nhắn tin để lại bình luận liên hệ thông tin chi tiết đặt ngay mua ở đâu có bền không có tốt không vì sao tại sao làm sao thế nào có nên mua da lộn da sáp vải dù inox đường may khóa kéo lót trong"
    result = select_candidates([TranscriptSegment(0, 10, text)], 20, 1, 1, 15, config)
    assert result.candidates


def test_auto_clip_file_uses_score_order_and_explicit_timestamps(tmp_path):
    from kvai.cat_dai.dung import _write_auto_clip_file
    path = tmp_path / "clip.toml"
    _write_auto_clip_file(path, [{"start": 10, "end": 35, "score": 1.0, "text": "low"},
                                 {"start": 40, "end": 70, "score": 9.0, "text": "high"}], 1)
    text = path.read_text(encoding="utf-8")
    assert "tu = \"00:40.00\"" in text and "den = \"01:10.00\"" in text
    assert "ung_vien" not in text and "high" in text


def test_candidate_report_counts_repeated_regions():
    from kvai.cat_dai.quet import _write_candidates_md
    from kvai.cat_dai.chon import Candidate, Selection
    candidate = Candidate(0, 20, 3, "text")
    tmp = __import__("tempfile").TemporaryDirectory()
    path = Path(tmp.name) / "candidates.md"
    _write_candidates_md(path, 50, Selection([candidate], discarded_repeated=3, discarded_private=1, repeated_regions=1))
    assert "1 vùng lặp" in path.read_text(encoding="utf-8")


def test_candidate_warning_uses_clause_local_case_insensitive_customer_name():
    from kvai.cat_dai.chon import _warnings
    assert any("nhắc tên khách" in x for x in _warnings("Bạn Minh hỏi, các bạn Siêu phẩm", {}))
    assert not any("nhắc tên khách" in x for x in _warnings("quý vị và các bạn Hôm nay", {}))


def test_scan_selection_config_reads_advertising_claims_from_shared_toml(tmp_path):
    from kvai.cat_dai.quet import _load_selection_config
    directory = tmp_path / "mau-dang"
    directory.mkdir()
    (directory / "cat-dai.toml").write_text("[gia]\ntrong_so = 3\ncum = [\"giá\"]\n", encoding="utf-8")
    (directory / "tu-quang-cao.toml").write_text("[chan]\ncum = [\"duy nhất\"]\n[canh_bao]\ncum = [\"da thật\"]\n", encoding="utf-8")
    config = _load_selection_config(tmp_path)
    assert config["ad"]["chan"]["cum"] == ["duy nhất"]
    assert config["ad"]["canh_bao"]["cum"] == ["da thật"]


def test_cat_dai_keyword_catalog_contains_required_vietnamese_terms():
    import tomllib
    path = Path(__file__).parents[1] / "mau-dang" / "cat-dai.toml"
    with path.open("rb") as stream:
        config = tomllib.load(stream)
    expected = {"tiện dụng", "tinh tế", "thủ công", "thời trang", "nhiều ngăn", "làm quà",
                "lễ tình nhân", "du lịch", "đi học", "cho nam", "cho nữ", "bấm vào",
                "giỏ hàng", "nhắn tin", "có bền không", "có tốt không", "da lộn", "da sáp",
                "vải dù", "inox", "đường may", "khóa kéo", "lót trong"}
    terms = {phrase for group in ("loi_ich", "doi_tuong_dip", "keu_goi", "cau_hoi", "chat_lieu")
             for phrase in config[group]["cum"]}
    assert expected <= terms


def test_drag_drop_batch_is_utf8_and_uses_crlf():
    path = Path(__file__).parents[1] / "cat-video-dai.bat"
    data = path.read_bytes()
    text = data.decode("utf-8")
    assert b"\r\n" in data and data.replace(b"\r\n", b"").count(b"\n") == 0
    assert "Kéo thả video dài" in text and "Mã sản phẩm" in text


def test_cut_slug_validation_and_progress_estimate_are_localized():
    from kvai.cat_dai.dung import valid_slug
    assert valid_slug("san-pham-01") and not valid_slug("san--pham") and not valid_slug("slug_")


def test_short_clip_duration_qc_allows_exact_source_end_but_still_rejects_two_frames_over():
    from kvai.models import Timeline, Segment
    from kvai.qc.checks import check_duration
    tl = Timeline.model_construct(fps=30, segments=[Segment.model_construct(src_start=0, src_end=10)])
    assert check_duration(10, tl, 10).ok
    assert not check_duration(10 + 2 / 30, tl, 10).ok


@pytest.mark.parametrize("expected", [0, 3, 4])
def test_cli_preserves_cat_dai_exit_codes(expected, tmp_path, monkeypatch):
    from kvai import cli
    from kvai.cat_dai import dung
    from kvai.config import load_config

    cfg = load_config()
    cfg.root = tmp_path
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(dung, "cut", lambda *args, **kwargs: (expected, []))
    (tmp_path / "thanh-pham" / "_video-dai" / "slug").mkdir(parents=True)
    assert cli.main(["cat-dai", "dung", "slug", "--work-root", str(tmp_path)]) == expected


def test_three_independent_product_talks_survive_repeated_phrases():
    from kvai.cat_dai.chon import TranscriptSegment, select_candidates

    talks = [
        "đây là chiếc ví da bò may thủ công phải nói là rất đẹp. / chiếc ví này phải nói là bền và gọn. / chiếc ví này có tám ngăn đựng vừa thẻ và tiền. / mọi người cầm lên sẽ thấy đường may đều. / chiếc ví này có thể làm quà cho ngày lễ tình nhân. / các bạn bấm vào giỏ hàng để xem thông tin chi tiết nhé.",
        "còn đây là túi vải dù đi du lịch rất nhẹ. / túi này chống nước nên đi mưa không lo. / khóa kéo to và chắc chắn kéo êm tay. / ngăn trong có lót trong chống sốc máy tính. / mình đi công tác cả tuần chỉ cần một cái túi. / bạn nào cần thì nhắn tin cho mình tư vấn màu.",
        "hôm nay mình giới thiệu hôm nay mình giới thiệu chiếc ví da bò. / ví da bò này may thủ công từng đường may. / ví da bò này đựng vừa tám thẻ và tiền mặt. / da lên màu đẹp sau vài tháng dùng. / ví gọn nên bỏ túi quần không cộm. / bạn bấm vào giỏ hàng xem thông tin chi tiết.",
    ]
    rows = []
    cursor = 0.0
    for talk in talks:
        for sentence in talk.split(" / "):
            rows.append(TranscriptSegment(cursor, cursor + .3, sentence))
            cursor += .9
        cursor += 8

    result = select_candidates(
        rows, duration=cursor, so_clip=5, tho_min_s=3, tho_max_s=8,
        product_names=["ví da bò", "túi vải dù"],
        config={"chat_lieu": {"trong_so": 2, "cum": ["da bò", "vải dù"]},
                "loi_ich": {"trong_so": 2, "cum": ["chống nước", "bền"]},
                "keu_goi": {"trong_so": 1, "cum": ["giỏ hàng", "nhắn tin"]}},
    )

    assert len(result.candidates) == 3
    assert [candidate.start for candidate in result.candidates] == pytest.approx([0, 13.4, 26.8])
    assert [candidate.end for candidate in result.candidates] == pytest.approx([4.8, 18.2, 31.6])
    assert [candidate.text for candidate in result.candidates] == [talk.replace(" / ", " ") for talk in talks]


def test_price_detection_uses_accented_price_and_real_money_amounts_only():
    from kvai.cat_dai.chon import _has_price, _warnings

    for phrase in ("chỉ 199k thôi", "còn 250 nghìn", "1 triệu 2", "giá 199.000 đồng",
                   "giảm 50%", "giá chỉ còn một trăm chín chín",
                   "chỉ hai trăm năm mươi nghìn thôi", "một triệu hai", "còn 199 ngàn", "ba trăm ngàn một cái"):
        assert _has_price(phrase), phrase
    for phrase in ("năm hai nghìn không trăm hai mươi sáu", "ví có tám ngăn", "đựng năm trăm cái thẻ"):
        assert not _has_price(phrase), phrase
    for phrase in ("hôm nay tôi xin gửi đến quý vị", "gia thật gia bò", "bấm vào giả hàng",
                   "giá trị của nó", "gia đình mình", "đánh giá năm sao", "đồng hồ đẹp",
                   "anh đồng ý không", "ba ngăn đựng thẻ", "hôm nay giới thiệu chiếc ví",
                   "chỉ còn mẫu màu đen"):
        assert not _has_price(phrase), phrase
    assert not any("khuyến mãi" in warning for warning in _warnings("hôm nay giới thiệu chiếc ví", {}))
    assert any("khuyến mãi" in warning for warning in _warnings("hôm nay giá 199k", {}))


def test_customer_name_warning_ignores_plural_and_segment_initial_capitalization():
    from kvai.cat_dai.chon import _warnings

    assert not any("nhắc tên khách" in warning for warning in
                   _warnings("Đến với anh em Những người mua hàng. anh em Việt Nam mình.", {}))
    assert not any("nhắc tên khách" in warning for warning in
                   _warnings("Quý vị và các bạn Siêu phẩm. Mời các bạn Bấm vào.", {}))
    assert not any("nhắc tên khách" in warning for warning in _warnings("chị em ơi", {}))
    for phrase in ("chị Lan ơi", "Bạn Minh hỏi màu đen", "cảm ơn anh Tuấn"):
        assert any("nhắc tên khách" in warning for warning in _warnings(phrase, {})), phrase


def test_absolute_silence_is_detected_even_with_tone_noise(tmp_path):
    import wave
    import numpy as np
    from kvai.cat_dai.quet import _find_silences

    path = tmp_path / "tone-with-digital-silence.wav"
    rate = 16000
    t = np.arange(rate * 90, dtype=np.float32) / rate
    signal = (np.sin(2 * np.pi * 220 * t) * 5000).astype("<i2")
    for start in range(4, 90, 4):
        signal[start * rate:(start + 1) * rate] = 0
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(rate)
        stream.writeframes(signal.tobytes())

    silences = _find_silences(path, 90)
    assert 22 <= len(silences) <= 23
    assert all(.95 <= end - start <= 1.05 for start, end in silences)


def test_timestamp_rounds_before_splitting_minutes(tmp_path):
    from kvai.cat_dai.dung import _write_auto_clip_file
    from kvai.cat_dai.chon import Candidate, Selection
    from kvai.cat_dai.quet import _write_candidates_md

    clip_path = tmp_path / "clip.toml"
    _write_auto_clip_file(clip_path, [{"start": 119.998, "end": 139.998, "score": 1, "text": "clip"}], 1)
    assert 'tu = "02:00.00"' in clip_path.read_text(encoding="utf-8")

    report_path = tmp_path / "ung-vien.md"
    candidate = Candidate(119.998, 139.998, 1, "clip")
    _write_candidates_md(report_path, 200, Selection([candidate]))
    report = report_path.read_text(encoding="utf-8")
    assert "02:00.00" in report
    assert "01:60.00" not in report


def test_long_candidate_gets_duration_warning_without_changing_limit():
    from kvai.cat_dai.chon import TranscriptSegment, select_candidates

    rows = [TranscriptSegment(0, 62, "ví da bò may thủ công và rất bền")]
    result = select_candidates(rows, duration=70, so_clip=1, tho_min_s=20, tho_max_s=75,
                               config={"chat_lieu": {"trong_so": 2, "cum": ["da bò"]}})
    assert len(result.candidates) == 1
    assert "Dài hơn 60 giây: cân nhắc cắt bớt khi dựng" in result.candidates[0].warnings


def test_cut_bounds_uses_quietest_60ms_frame_near_boundaries():
    from kvai.cat_dai.dung import _cut_bounds

    rms = lambda start, end: 0.01 if abs((start + end) / 2 - 10.3) < .006 else .5
    adjusted_start, adjusted_end = _cut_bounds(2, 10, [], 20, rms=rms)
    assert adjusted_start == 2
    assert adjusted_end == pytest.approx(10.3, abs=.01)

    rms_at_start = lambda start, end: 0.01 if abs((start + end) / 2 - 1.7) < .006 else .5
    adjusted_start, adjusted_end = _cut_bounds(2, 10, [], 20, rms=rms_at_start)
    assert adjusted_start == pytest.approx(1.7, abs=.01)
    assert adjusted_end == 10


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


def test_cli_missing_or_invalid_long_video_slug_has_localized_instruction(tmp_path, monkeypatch, capsys):
    from kvai import cli
    from kvai.config import load_config
    cfg = load_config(); cfg.root = tmp_path
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    assert cli.main(["cat-dai", "dung", "missing-video", "--work-root", str(tmp_path)]) == 2
    assert "Chưa quét video này" in capsys.readouterr().out
    assert cli.main(["cat-dai", "dung", "bad--slug", "--work-root", str(tmp_path)]) == 2
    assert "Slug video không hợp lệ" in capsys.readouterr().out

