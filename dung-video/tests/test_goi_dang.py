import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from kvai.goi_dang import (_all_retained_words, _checks, _cover_filter, _cover_text_filter, _hashtags, _hook, _map_output_time,
                           _sentence_events, _drop_greeting, cat_theo_khoang_nghi,
                           _number_spans, _render_caption, _srt_time, _summary,
                           chon_thoi_diem_bia, create)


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


def test_hook_cuts_before_full_digit_and_spoken_price_clusters():
    hook = _hook({"title": {"text": "Sản phẩm rất bền, giá niêm yết chỉ 199 nghìn đồng"}})
    assert len(hook) <= 42
    assert "199" not in hook
    hook = _hook({"title": {"text": "Ưu đãi đặc biệt một triệu hai trăm nghìn đồng cho khách mới"}})
    assert "một triệu" not in hook
    assert "50%" in _hook({"title": {"text": "Giá chỉ 50% hôm nay, mua ngay"}})


def test_number_clusters_only_include_spoken_numbers_with_money_units():
    assert _number_spans("một chiếc ví, năm nay, ba mẹ") == []
    for text in ("hai trăm nghìn", "50%", "199k", "một trăm chín chín nghìn"):
        assert _number_spans(text)


def test_caption_empty_product_removes_extra_line_and_preserves_hashtags():
    template = "{hook}\n{ten_san_pham}\n👉 Bấm giỏ hàng\n{hashtag}"
    caption = _render_caption(template, {"hook": "Hook", "ten_san_pham": "", "tom_tat": "", "hashtag": "#review"}, 100)
    assert "\n\n" not in caption
    assert caption.endswith("#review")


def test_caption_hashtag_order_dedup_and_truncation_keeps_cta_and_tags():
    tags = _hashtags({"hashtag": ["SanPham", "review"]}, ["review", "muasam"], 3)
    assert tags == "#sanpham #review #muasam"
    template = "{hook}\n{tom_tat}\n👉 CTA cố định\n{hashtag}"
    caption = _render_caption(template, {"hook": "Hook mở", "tom_tat": "Một câu rất dài " * 20,
                                        "hashtag": "#review #muasam"}, 75)
    assert len(caption) <= 75
    assert "👉 CTA cố định" in caption
    assert caption.endswith("#review #muasam")


def test_checklist_uses_whole_sentence_for_advertising_terms():
    from pathlib import Path
    checklist = _checks([(1.0, "Đây là giá trị sử dụng tốt nhất hiện nay.")], {}, [], Path("missing-qc"))
    assert "CHẶN: “tốt nhất”" in checklist
    assert "CẢNH BÁO: “trị”" not in checklist
    checklist = _checks([(2.0, "Sản phẩm giúp điều trị mụn.")], {}, [], Path("missing-qc"))
    assert "CẢNH BÁO: “điều trị”" in checklist


def test_checklist_matches_terms_across_caption_event_boundaries():
    from pathlib import Path
    checklist = _checks([(1.0, "Sản phẩm này là tốt nhất hiện nay.")], {}, [], Path("missing-qc"))
    assert "CHẶN: “tốt nhất”" in checklist


def test_hook_and_summary_use_retained_sentences_and_caption_fixes():
    timeline = {
        "segments": [{"src_start": 0, "src_end": 10}],
        "captions": [
            {"start": 0.1, "end": 0.5, "lines": [[{"text": "Sản phẩm mới"}]]},
            {"start": 1.0, "end": 1.5, "lines": [[{"text": "Chất liệu mềm."}]]},
            {"start": 2.0, "end": 2.5, "lines": [[{"text": "Dễ mang theo."}]]},
        ],
    }
    sentences = [
        {"id": 1, "word_ids": [1, 2], "start": 0, "end": 0.8, "text": "sản phẩm mới"},
        {"id": 2, "word_ids": [3, 4], "start": 0.9, "end": 1.7, "text": "chất liệu mềm."},
        {"id": 3, "word_ids": [5, 6, 7], "start": 1.8, "end": 2.7, "text": "dễ mang theo."},
    ]
    resolved = {"removed": [1, 2], "fixes": [[[3, 4], "Chất liệu mềm."]]}
    assert _hook(timeline, 100, sentences, resolved) == "Chất liệu mềm."
    assert _summary(timeline, sentences, resolved) == "Dễ mang theo."


def test_all_retained_words_includes_later_sentences_and_excludes_removed_words():
    timeline = {
        "segments": [{"src_start": 0, "src_end": 4}],
        "captions": [
            {"start": 0.1, "end": 0.8, "lines": [[{"text": "Mở đầu."}]]},
            {"start": 1.1, "end": 1.8, "lines": [[{"text": "Da"}, {"text": "bò"}, {"text": "một"}, {"text": "trăm"}, {"text": "phần"}, {"text": "trăm."}]]},
            {"start": 2.1, "end": 2.8, "lines": [[{"text": "Giá"}, {"text": "999k."}]]},
        ],
    }
    sentences = [
        {"word_ids": [1], "start": 0, "end": 0.9, "text": "Mở đầu."},
        {"word_ids": [2, 3, 4, 5, 8, 9], "start": 1, "end": 1.9, "text": "Da bò một trăm phần trăm."},
        {"word_ids": [6, 7], "start": 2, "end": 2.9, "text": "Giá 999k."},
    ]
    from kvai.chu_dang import ChuDang, kiem_chu_dang
    words = _all_retained_words(timeline, sentences, {"removed": [7], "fixes": []})
    spoken = " ".join(word["text"] for word in words)
    assert spoken == "Mở đầu. Da bò một trăm phần trăm. Giá"
    assert kiem_chu_dang(ChuDang(version=1, chu_bia="100%"), spoken, {"chan": {"cum": []}}) == []
    assert any('Số "999k"' in error for error in
               kiem_chu_dang(ChuDang(version=1, chu_bia="Giá 999k"), spoken, {"chan": {"cum": []}}))


def _words(text, gaps):
    result, cursor = [], 0.0
    for index, word in enumerate(text.split()):
        result.append({"text": word, "start": cursor, "end": cursor + 0.1})
        cursor += 0.1 + (gaps[index] if index < len(gaps) else 0)
    return result


def test_cut_by_pause_selects_largest_gap_and_later_gap_on_tie():
    words = _words("mở đầu sản phẩm thật tốt", [0, 1, 0, 4, 0])
    chunk, rest = cat_theo_khoang_nghi(words, 8, 16)
    assert " ".join(word["text"] for word in chunk) == "mở đầu sản phẩm"
    assert rest[0]["text"] == "thật"
    tied = _words("đây là sản phẩm rất tốt", [0, 0, 2, 2, 0])
    chunk, rest = cat_theo_khoang_nghi(tied, 8, 16)
    assert " ".join(word["text"] for word in chunk) == "đây là sản phẩm"
    assert rest[0]["text"] == "rất"


def test_cut_by_pause_keeps_number_clusters_and_returns_short_text():
    words = _words("giá chỉ 1 triệu 2 hôm nay", [0, 0, 0, 4, 0, 0])
    chunk, rest = cat_theo_khoang_nghi(words, 8, 18)
    assert " ".join(word["text"] for word in chunk) == "giá chỉ 1 triệu 2"
    short = _words("câu quá ngắn", [0, 0, 0])
    chunk, rest = cat_theo_khoang_nghi(short, 18, 42)
    assert len(chunk) == 3 and not rest


def test_drop_greeting_uses_longest_prefix_and_requires_three_words_left():
    words = _words("Hôm nay tôi xin gửi đến quý vị và các bạn siêu phẩm ví da bò", [0] * 10)
    retained = _drop_greeting(words, ["hôm nay tôi xin gửi", "hôm nay tôi xin gửi đến quý vị và các bạn"])
    assert " ".join(word["text"] for word in retained).startswith("siêu phẩm")
    almost = _words("xin chào các bạn ví", [0] * 4)
    assert _drop_greeting(almost, ["xin chào các bạn"]) == almost
    middle = _words("hôm nay xin chào các bạn", [0] * 4)
    assert _drop_greeting(middle, ["xin chào các bạn"]) == middle


def test_existing_real_fixture_generates_complete_hook_and_nonduplicated_summary():
    base = Path(__file__).resolve().parents[1] / ".pytest_tmp" / "tu-dong-that" / "goc" / "thanh-pham" / "video-mau-toi-gian" / "work"
    paths = [base / name for name in ("timeline.json", "sentences.json", "resolved_plan.json")]
    if not all(path.is_file() for path in paths):
        import pytest
        pytest.skip("Chưa có dữ liệu vòng chạy thật trong .pytest_tmp")
    timeline, sentences, resolved = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    hook = _hook(timeline, 42, sentences, resolved)
    summary = _summary(timeline, sentences, resolved)
    assert hook.startswith("Siêu phẩm")
    assert len(hook) <= 42
    caption_hook = _hook(timeline, 140, sentences, resolved, min_chars=50, prefer_title=False)
    assert len(caption_hook) <= 140
    assert summary and len(summary) <= 300
    assert caption_hook.rstrip("…") not in summary
    sentence_with_value = next((row for row in sentences if "giá trị" in row.get("text", "").lower()), None)
    if sentence_with_value:
        whole_sentence = _sentence_events(timeline, sentence_with_value, resolved)
        checklist = _checks([(1.0, whole_sentence)], {}, [], Path("missing-qc"))
        assert "CẢNH BÁO: “trị”" not in checklist


def test_cover_time_short_video():
    assert chon_thoi_diem_bia({"segments": [{"src_start": 0, "src_end": 0.6}]}) == 0.0


def test_cover_time_maps_across_cuts_and_reuses_video_filter_without_subtitles(tmp_path):
    timeline = {"fps": 30, "color": {}, "segments": [
        {"src_start": 3, "src_end": 5, "crop": {"x": 0, "y": 0, "w": 720, "h": 1280}},
        {"src_start": 10, "src_end": 13, "crop": {"x": 20, "y": 0, "w": 700, "h": 1280}},
    ]}
    assert _map_output_time(timeline, 2.5) == (1, 10.5, 0.5)
    filters = _cover_filter(timeline, 1, 0.5, tmp_path)
    assert "crop=700:1280:20:0" in filters
    assert "eq=brightness=0:contrast=1:saturation=1" in filters
    assert "ass=" not in filters and "subtitles=" not in filters
    assert _cover_text_filter(tmp_path / "hook.ass", tmp_path / "fonts").startswith("ass=")


def test_create_builds_all_seven_files_and_checklist(tmp_path, monkeypatch):
    folder = tmp_path / "thanh-pham" / "clip"; work = folder / "work"
    work.mkdir(parents=True)
    (folder / "clip__thuong-mai.mp4").write_bytes(b"video")
    timeline = {"fps": 30, "color": {}, "segments": [{"src_start": 0, "src_end": 10,
                "crop": {"x": 0, "y": 0, "w": 720, "h": 1280}}], "broll": [],
                "captions": [
                    {"start": 0.2, "end": 0.4, "lines": [[{"text": "{\\c&HFFFFFF&}Tốt{\\b1}"}]]},
                    {"start": 0.4, "end": 0.6, "lines": [[]]},
                    {"start": 0.6, "end": 1.2, "lines": [[{"text": "nhất giá 100%"}]]},
                ],
                "title": {"text": "Tốt nhất giá 100%"}}
    (work / "timeline.json").write_text(json.dumps(timeline), encoding="utf-8")
    (work / "source.mp4").write_bytes(b"source")
    (work / "edit_plan.json").write_text('{"remove": []}', encoding="utf-8")
    (work / "edit_plan.draft.json").write_text('{ "remove": [] }', encoding="utf-8")
    (work / "qc_report.md").write_text("| Âm thanh | ĐẠT | Bình thường |\n", encoding="utf-8")
    cfg = SimpleNamespace(root=tmp_path)
    import kvai.goi_dang as module
    def fake_ffmpeg(args, **kwargs):
        Path(args[-1]).write_bytes(b"png")
    monkeypatch.setattr(module.subprocess, "run", fake_ffmpeg)
    pack = create("clip", "thuong-mai", None, tmp_path, cfg, ["cảnh báo test"], ti_le=[])
    assert {p.name for p in pack.iterdir()} == {"video-9x16.mp4", "phu-de.srt", "anh-bia.png", "anh-bia-tron.png", "caption-tiktok.txt", "caption-facebook.txt", "kiem-tra.md"}
    srt = (pack / "phu-de.srt").read_text(encoding="utf-8")
    assert "00:00:00,200 --> 00:00:00,400" in srt
    assert "{\\" not in srt and "Tốt" in srt
    assert "2\n00:00:00,600" in srt and "3\n" not in srt
    assert "CHẶN" in (pack / "kiem-tra.md").read_text(encoding="utf-8")
    assert "100%" in (pack / "kiem-tra.md").read_text(encoding="utf-8")
    checklist = (pack / "kiem-tra.md").read_text(encoding="utf-8")
    automatic_warning = "Bản tự động: chưa qua biên tập (chưa bỏ câu vấp, chưa sửa chữ nhận sai)"
    assert checklist.count(automatic_warning) == 1
    assert "Chữ đăng bài: máy tự cắt từ lời nói (bản nháp)" in checklist
    create("clip", "thuong-mai", None, tmp_path, cfg, ["cảnh báo test", automatic_warning], ti_le=[])
    assert (pack / "kiem-tra.md").read_text(encoding="utf-8").count(automatic_warning) == 1


def test_create_applies_valid_claude_copy_to_cover_and_captions(tmp_path, monkeypatch):
    folder = tmp_path / "thanh-pham" / "clip"; work = folder / "work"
    work.mkdir(parents=True)
    (folder / "clip__thuong-mai.mp4").write_bytes(b"video")
    (work / "timeline.json").write_text(json.dumps({"fps": 30, "color": {},
        "segments": [{"src_start": 0, "src_end": 10, "crop": {"x": 0, "y": 0, "w": 720, "h": 1280}}],
        "captions": [{"start": 0.2, "end": 0.4, "lines": [[{"text": "Ví da may tay"}]]}], "title": {"text": "Máy không dùng"}}), encoding="utf-8")
    (work / "source.mp4").write_bytes(b"source")
    (work / "chu_dang.toml").write_text('version = 1\nchu_bia = "Món quà thủ công"\nhook = "Ví da may tay tỉ mỉ"\ntom_tat = "Gọn nhẹ, nhiều ngăn thẻ."\nten_san_pham = "Ví da nữ"\nhashtag = ["vidabo"]\n', encoding="utf-8")
    cfg = SimpleNamespace(root=tmp_path)
    import kvai.goi_dang as module
    cover_text = []
    def fake_ffmpeg(args, **kwargs):
        if args[-1].endswith("anh-bia.png"):
            ass = next(folder.joinpath("goi-dang").glob("cover.ass"))
            cover_text.append(ass.read_text(encoding="utf-8"))
        Path(args[-1]).write_bytes(b"png")
    monkeypatch.setattr(module.subprocess, "run", fake_ffmpeg)
    pack = create("clip", "thuong-mai", None, tmp_path, cfg)
    assert "Món quà thủ công" in cover_text[0]
    assert "Ví da may tay tỉ mỉ" in (pack / "caption-tiktok.txt").read_text(encoding="utf-8")
    assert "Gọn nhẹ, nhiều ngăn thẻ." in (pack / "caption-facebook.txt").read_text(encoding="utf-8")
    assert "#vidabo" in (pack / "caption-tiktok.txt").read_text(encoding="utf-8")
    assert "Chữ đăng bài: do Claude viết" in (pack / "kiem-tra.md").read_text(encoding="utf-8")


def test_create_rejects_invalid_claude_copy_without_changing_existing_pack(tmp_path):
    from kvai.chu_dang import ChuDangError
    folder = tmp_path / "thanh-pham" / "clip"; work = folder / "work"
    work.mkdir(parents=True)
    (folder / "clip__thuong-mai.mp4").write_bytes(b"video")
    (work / "timeline.json").write_text(json.dumps({"segments": [], "captions": []}), encoding="utf-8")
    (work / "chu_dang.toml").write_text('version = 1\nchu_bia = "Giá 999k"\n', encoding="utf-8")
    pack = folder / "goi-dang"; pack.mkdir()
    (pack / "caption-tiktok.txt").write_bytes("caption cũ\r\n".encode("utf-8"))
    (pack / "kiem-tra.md").write_bytes("phiếu cũ\n".encode("utf-8"))
    original = {path.name: path.read_bytes() for path in pack.iterdir()}
    with pytest.raises(ChuDangError, match="không có trong lời nói"):
        create("clip", "thuong-mai", None, tmp_path, SimpleNamespace(root=tmp_path), ti_le=["4x5"])
    assert {path.name: path.read_bytes() for path in pack.iterdir()} == original


def _ratio_fixture(tmp_path, monkeypatch):
    from kvai.models import (AudioPlan, Band, CaptionStyle, ColorParams, Rect, Segment,
                             Timeline)
    folder = tmp_path / "thanh-pham" / "clip"; work = folder / "work"
    work.mkdir(parents=True)
    source_video = folder / "clip__thuong-mai.mp4"; source_video.write_bytes(b"video")
    (work / "source.mp4").write_bytes(b"source")
    style = CaptionStyle(y_center=Band(p25=.6, median=.65, p75=.7),
                         height=Band(p25=.03, median=.04, p75=.05),
                         words_per_chunk=Band(p25=3, median=4, p75=5), lines=2, mode="cum",
                         main_color="#FFFFFF", highlight_color="#FFD400", uppercase=False,
                         font_file="Arial", font_size=60, outline_px=4, outline_color="#000000", shadow_px=1)
    timeline = Timeline(fps=30, source="source.mp4", segments=[Segment(src_start=0, src_end=2,
        crop=Rect(x=0, y=0, w=720, h=1280))], captions=[], title=None, color=ColorParams(),
        audio=AudioPlan(voice_wav="voice.wav", fade_ms=10, lufs=-14, true_peak=-1.5, music=None),
        caption_style=style)
    (work / "timeline.json").write_text(timeline.model_dump_json(), encoding="utf-8")
    (work / "faces.json").write_text("[]", encoding="utf-8")
    (work / "qc_report.md").write_text("", encoding="utf-8")
    import kvai.goi_dang as module
    def fake_ffmpeg(args, **kwargs):
        Path(args[-1]).write_bytes(b"image")
    monkeypatch.setattr(module.subprocess, "run", fake_ffmpeg)
    import kvai.render.ti_le as ratio_module
    monkeypatch.setattr(ratio_module, "source_geometry", lambda _work: (720, 1280, []))
    monkeypatch.setattr(ratio_module, "chon_y", lambda *args: 285)
    monkeypatch.setattr(ratio_module, "_atomic_ffmpeg", lambda args, out: Path(out).write_bytes(b"ratio") or Path(out))
    def fake_render(tl, render_work, out, ratio, y):
        Path(out).write_bytes(b"ratio")
        return Path(out)
    monkeypatch.setattr(ratio_module, "render_ti_le", fake_render)
    monkeypatch.setattr(ratio_module, "render_web", lambda src, out: Path(out).write_bytes(b"web") or Path(out))
    monkeypatch.setattr(module, "_ratio_probe", lambda path: {"format": {"duration": "2"}, "streams": [
        {"codec_type": "video", "width": 720 if str(path).endswith("web.mp4") else 1080,
         "height": 900 if str(path).endswith("web.mp4") else (1920 if "9x16" in str(path) else (1350 if "4x5" in str(path) else 1080))},
        {"codec_type": "audio"}]})
    from kvai import ffmpeg
    monkeypatch.setattr(ffmpeg, "run", lambda args: Path(args[-1]).write_bytes(b"image"))
    return folder, work, module


def test_create_web_only_uses_work_4x5_but_excludes_4x5_video(tmp_path, monkeypatch):
    folder, work, module = _ratio_fixture(tmp_path, monkeypatch)
    pack = create("clip", "thuong-mai", None, tmp_path, SimpleNamespace(root=tmp_path), ti_le=["web"])
    assert (pack / "video-web.mp4").is_file()
    assert not (pack / "video-4x5.mp4").exists()
    assert (work / "video-4x5-web.mp4").is_file()
    assert (pack / "poster-web.jpg").is_file()
    assert (work / "cover-4x5.ass").is_file()
    assert not list(pack.glob("*.ass"))
    assert "## Đa tỉ lệ" in (pack / "kiem-tra.md").read_text(encoding="utf-8")


def test_ratio_render_failure_keeps_vertical_video_and_reports_error(tmp_path, monkeypatch):
    folder, work, module = _ratio_fixture(tmp_path, monkeypatch)
    import kvai.render.ti_le as ratio_module
    def fail_one(tl, render_work, out, ratio, y):
        if ratio == "1x1":
            raise RuntimeError("lỗi giả lập")
        Path(out).write_bytes(b"ratio")
        return Path(out)
    monkeypatch.setattr(ratio_module, "render_ti_le", fail_one)
    warnings = []
    pack = create("clip", "thuong-mai", None, tmp_path, SimpleNamespace(root=tmp_path), warnings=warnings,
                  ti_le=["4x5", "1x1"])
    assert (pack / "video-9x16.mp4").is_file()
    report = (pack / "kiem-tra.md").read_text(encoding="utf-8")
    assert "LỖI: Dựng tỉ lệ 1x1 lỗi" in report
    assert any("Dựng tỉ lệ 1x1 lỗi" in warning for warning in warnings)


def test_cli_infers_style_when_exactly_one_non_preview_video_exists(tmp_path, monkeypatch, capsys):
    import kvai.cli as cli
    folder = tmp_path / "thanh-pham" / "clip"; folder.mkdir(parents=True)
    (folder / "clip__thuong-mai-preview.mp4").write_bytes(b"preview")
    (folder / "clip__thuong-mai.mp4").write_bytes(b"video")
    monkeypatch.setattr(cli, "load_config", lambda: SimpleNamespace(root=tmp_path))
    calls = []
    monkeypatch.setattr("kvai.goi_dang.create", lambda *args, **kwargs: calls.append((args, kwargs)) or tmp_path / "pack")
    assert cli.main(["goi-dang", "clip", "--work-root", str(tmp_path)]) == 0
    assert calls[0][0][1] == "thuong-mai"
    assert "pack" in capsys.readouterr().out


@pytest.mark.parametrize("videos", [[], ["clip__toi-gian.mp4", "clip__dien-anh.mp4"]])
def test_cli_requires_explicit_style_if_inference_is_ambiguous(tmp_path, monkeypatch, capsys, videos):
    import kvai.cli as cli
    folder = tmp_path / "thanh-pham" / "clip"; folder.mkdir(parents=True)
    for name in videos:
        (folder / name).write_bytes(b"video")
    monkeypatch.setattr(cli, "load_config", lambda: SimpleNamespace(root=tmp_path))
    assert cli.main(["goi-dang", "clip", "--work-root", str(tmp_path)]) == 2
    output = capsys.readouterr().out
    assert "Không tìm thấy" in output or "Có nhiều" in output


def test_cli_prints_validation_errors_and_returns_two(tmp_path, monkeypatch, capsys):
    from kvai.chu_dang import ChuDangError
    import kvai.cli as cli
    monkeypatch.setattr(cli, "load_config", lambda: SimpleNamespace(root=tmp_path))
    monkeypatch.setattr("kvai.goi_dang.create", lambda *args, **kwargs: (_ for _ in ()).throw(ChuDangError(["Lỗi dòng 1", "Lỗi dòng 2"])))
    assert cli.main(["goi-dang", "clip", "--style", "thuong-mai"]) == 2
    assert capsys.readouterr().out.splitlines() == ["Lỗi dòng 1", "Lỗi dòng 2"]


@pytest.mark.parametrize("value,expected,code", [("4x5,web", ["4x5", "web"], 0), ("khong", [], 0), ("4x3", None, 2)])
def test_cli_ti_le_values(tmp_path, monkeypatch, capsys, value, expected, code):
    import kvai.cli as cli
    folder = tmp_path / "thanh-pham" / "clip"; folder.mkdir(parents=True)
    (folder / "clip__thuong-mai.mp4").write_bytes(b"video")
    monkeypatch.setattr(cli, "load_config", lambda: SimpleNamespace(root=tmp_path))
    calls = []
    monkeypatch.setattr("kvai.goi_dang.create", lambda *args, **kwargs: calls.append(kwargs) or tmp_path / "pack")
    result = cli.main(["goi-dang", "clip", "--style", "thuong-mai", "--ti-le", value, "--work-root", str(tmp_path)])
    assert result == code
    if code == 0:
        assert calls[0]["ti_le"] == expected
    else:
        assert "Tỉ lệ không hợp lệ" in capsys.readouterr().out
