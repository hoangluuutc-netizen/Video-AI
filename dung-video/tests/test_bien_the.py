import pytest

from kvai.bien_the import (BienTheError, BienTheFile, coalesce_to_sound, find_phrase,
                           validate_variants, _variant_warnings, _clip_words_to_span)
from kvai.models import (AudioPlan, BrollOverlay, CaptionEvent, ColorParams, LabelEvent,
                         Rect, Segment, Timeline, Token, Word)
from kvai.render.bien_the import build_video_filter, transform_timeline, _cta_layout, _title_y


def _item(code="A", **extra):
    result = dict(ma=code, hook="Quà tặng thủ công", cta="Nhắn tin xem mẫu", tieu_de="Ví may tay",
                  van_ban="Ví da may thủ công.")
    result.update(extra)
    return result


def _file(*items):
    return BienTheFile.model_validate({"version": 1, "bien_the": list(items)})


def test_model_requires_two_to_five_and_forbids_unknown_fields():
    with pytest.raises(Exception):
        _file(_item())
    with pytest.raises(Exception):
        BienTheFile.model_validate({"version": 1, "extra": 1, "bien_the": [_item(), _item("B")]})
    with pytest.raises(Exception):
        BienTheFile.model_validate({"version": 1, "bien_the": [_item("A"), *[_item(str(i)) for i in range(5)]]})


def test_toml_reader_checks_version_unknown_and_duplicate_codes(tmp_path):
    from kvai.bien_the import doc_bien_the
    source = tmp_path / "bien_the.toml"
    block = '[[bien_the]]\nma="A"\nhook="Quà"\ncta="Nhắn tin"\ntieu_de="Ví"\nvan_ban=""\n'
    source.write_text("version=2\n" + block + block.replace('ma="A"', 'ma="B"'), encoding="utf-8")
    with pytest.raises(BienTheError, match="version"):
        doc_bien_the(source)
    source.write_text("version=1\n" + block + block, encoding="utf-8")
    with pytest.raises(BienTheError, match="trùng"):
        doc_bien_the(source)
    source.write_text("version=1\nextra=1\n" + block + block.replace('ma="A"', 'ma="B"'), encoding="utf-8")
    with pytest.raises(BienTheError, match="extra"):
        doc_bien_the(source)


def test_cli_missing_toml_and_invalid_ratio_exit_two(tmp_path, monkeypatch, capsys):
    from kvai import cli
    from kvai.config import load_config
    cfg = load_config(); cfg.root = tmp_path
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    assert cli.main(["bien-the", "clip", "--work-root", str(tmp_path)]) == 2
    assert "nhờ Claude viết biến thể" in capsys.readouterr().out
    folder = tmp_path / "thanh-pham" / "clip"
    work = folder / "work"; work.mkdir(parents=True)
    (work / "bien_the.toml").write_text("", encoding="utf-8")
    assert cli.main(["bien-the", "clip", "--style", "thuong-mai", "--ti-le", "1x1",
                     "--work-root", str(tmp_path)]) == 2
    assert "Tỉ lệ không hợp lệ" in capsys.readouterr().out


def test_phrase_matching_folds_diacritics_punctuation_and_rejects_ambiguous():
    words = [Word(id=i, start=i, end=i + .2, text=text, prob=1)
             for i, text in enumerate(["Da", "thật,", "một", "trăm"])]
    assert find_phrase(words, "da that mot tram") == (0, 3.2)
    with pytest.raises(ValueError, match="không tìm thấy"):
        find_phrase(words, "da bo")
    with pytest.raises(ValueError, match="xuất hiện"):
        find_phrase(words + [Word(id=4, start=4, end=4.2, text="da that", prob=1)], "da that")


def test_shared_gate_checks_numbers_blocked_opening_and_time_limits():
    words = [Word(id=i, start=i, end=i + .4, text=text, prob=1)
             for i, text in enumerate(["da", "that", "mot", "tram", "phan", "tram", "xem", "ngay"])]
    text = _file(_item("A", mo_dau="da that mot tram phan tram duy nhat"),
                 _item("B", hook="199k"))
    with pytest.raises(BienTheError) as err:
        validate_variants(text, words, {"chan": {"cum": ["duy nhat"]}}, duration=10)
    assert any("A.mo_dau" in line for line in err.value.errors)
    assert any("B.hook" in line and "Số" in line for line in err.value.errors)
    short = _file(_item("A", mo_dau="da that"), _item("B"))
    with pytest.raises(BienTheError, match="1.5"):
        validate_variants(short, words, {"chan": {"cum": []}}, duration=10)


def test_cut_phrase_must_be_unique_and_in_last_thirty_percent():
    words = [Word(id=i, start=i, end=i + .4, text=f"tu{i}", prob=1) for i in range(10)]
    too_early = _file(_item("A", cat_tu="tu2"), _item("B"))
    with pytest.raises(BienTheError, match="30% cuối"):
        validate_variants(too_early, words, {"chan": {"cum": []}}, duration=10)


def _timeline(caption_style):
    return Timeline(fps=30, source="source.mp4",
        segments=[Segment(src_start=0, src_end=10, crop=Rect(x=0, y=0, w=1080, h=1920))],
        captions=[CaptionEvent(start=1, end=2, lines=[[Token(text="body")]], y_center=1200),
                  CaptionEvent(start=5.2, end=6.8, lines=[[Token(text="open")]], y_center=1000)],
        title=None, color=ColorParams(), audio=AudioPlan(voice_wav="voice.wav", fade_ms=10,
        lufs=-14, true_peak=-2, music=None), caption_style=caption_style,
        broll=[BrollOverlay(out_start=2, out_end=4, file="broll.mp4", src_start=0,
                 crop=Rect(x=0, y=0, w=1080, h=1920))],
        labels=[LabelEvent(text="label", start=3, end=4, y_center=800)])


def test_pure_timeline_shift_cut_hook_broll_and_total(caption_style):
    result, open_len, total = transform_timeline(_timeline(caption_style), 5.2, 6.8, 8, "Hook mới", "CTA")
    assert open_len == pytest.approx(1.8)
    assert result.title.text == "Hook mới" and result.title.start == 0
    assert result.captions[0].start == pytest.approx(.08)  # preserve subtitle offset inside padded cold open
    assert result.captions[1].start == pytest.approx(open_len + 1)  # body subtitles shift
    assert result.broll[0].out_start == pytest.approx(open_len + 2)
    assert result.labels[0].start == pytest.approx(open_len + 3)
    assert total == pytest.approx(open_len + 8 + 2)


def test_opening_subtitles_use_only_matched_quote_and_cut_drops_removed_words(caption_style):
    tl = _timeline(caption_style)
    tl.captions = [CaptionEvent(start=1, end=3, lines=[[Token(text="outside"), Token(text="trăm", highlight=True)]],
                                y_center=1200),
                   CaptionEvent(start=7, end=9, lines=[[Token(text="kept"), Token(text="removed")]], y_center=1200)]
    opening = [Word(id=i, start=5.2 + i * .2, end=5.35 + i * .2,
                    text=text, prob=1) for i, text in enumerate(["Da", "thật", "da", "bò", "một", "trăm"])]
    spoken = [Word(id=20, start=7.4, end=7.8, text="kept", prob=1),
              Word(id=21, start=7.8, end=8.2, text="removed", prob=1)]
    result, _, _ = transform_timeline(tl, 5.2, 6.4, 8, "Hook", "CTA", opening, spoken)
    opening_events = [event for event in result.captions if event.start < 1]
    assert [token.text for event in opening_events for line in event.lines for token in line] == [
        "Da", "thật", "da", "bò", "một", "trăm"]
    assert sum(token.highlight for event in opening_events for line in event.lines for token in line) == 1
    body = next(event for event in result.captions
                if any(token.text == "kept" for line in event.lines for token in line))
    assert [token.text for line in body.lines for token in line] == ["kept"]


def _write_pcm(path, seconds, active_start=None, active_end=None, rate=1000):
    import math
    import wave
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(rate)
        samples = []
        for index in range(round(seconds * rate)):
            t = index / rate
            value = round(10000 * math.sin(2 * math.pi * 100 * t)) if active_start <= t < active_end else 0
            samples.append(value)
        wav.writeframes(__import__("struct").pack("<" + "h" * len(samples), *samples))


def test_opening_coalesces_silence_and_checks_duration_after_coalescing(tmp_path):
    audio = tmp_path / "audio.wav"
    _write_pcm(audio, 5, 1.8, 3.8)
    assert coalesce_to_sound(audio, 0, 5) == pytest.approx((1.8, 3.8), abs=.02)
    words = [Word(id=1, start=0, end=5, text="da that da bo mot tram", prob=1)]
    result = validate_variants(_file(_item("A", mo_dau="da that da bo mot tram"), _item("B")),
                               words, {"chan": {"cum": []}}, duration=10, audio_path=audio)
    assert result["A"][:2] == pytest.approx((1.8, 3.8), abs=.02)


def test_coalesce_keeps_absolute_audio_time_for_nonzero_start(tmp_path):
    audio = tmp_path / "audio.wav"
    _write_pcm(audio, 20, 10.5, 12.5)
    start, end = coalesce_to_sound(audio, 10, 15)
    assert start == pytest.approx(10.5, abs=.02)
    assert end == pytest.approx(12.5, abs=.02)
    assert 10 <= start <= end <= 15


@pytest.mark.parametrize("start,end", [(12.379999999999995, 14.559999999999995), (1 / 3, 3.1), (0.56, 2.58)])
def test_coalesce_accepts_phrase_with_sound_from_the_first_sample(tmp_path, start, end):
    """Mốc từ không tròn mẫu + có tiếng ngay từ đầu: không được báo nhầm là nằm ngoài câu trích."""
    audio = tmp_path / "audio.wav"
    _write_pcm(audio, 20, 0, 20)
    result = coalesce_to_sound(audio, start, end)
    assert start <= result[0] < result[1] <= end
    assert result == pytest.approx((start, end), abs=.02)


def test_coalesced_opening_beyond_body_is_rejected(tmp_path):
    audio = tmp_path / "audio.wav"
    _write_pcm(audio, 12, 10, 12)
    words = [Word(id=1, start=8, end=12, text="da that da bo mot tram", prob=1)]
    with pytest.raises(BienTheError, match="vượt thời lượng thân video"):
        validate_variants(_file(_item("A", mo_dau="da that da bo mot tram"), _item("B")),
                          words, {"chan": {"cum": []}}, duration=10, audio_path=audio)


def test_clip_words_to_span_preserves_absolute_times_and_drops_disjoint_words():
    words = [Word(id=1, start=4, end=5.9, text="các", prob=1),
             Word(id=2, start=6, end=6.2, text="đường", prob=1),
             Word(id=3, start=8.1, end=8.3, text="ngoài", prob=1)]
    clipped = _clip_words_to_span(words, 5.8, 8)
    assert [(word.text, word.start, word.end) for word in clipped] == [
        ("các", 5.8, 5.9), ("đường", 6, 6.2)]


def test_all_silent_opening_is_a_clear_error(tmp_path):
    audio = tmp_path / "silent.wav"
    _write_pcm(audio, 4, 5, 6)
    with pytest.raises(BienTheError, match="toàn khoảng lặng"):
        coalesce_to_sound(audio, 0, 4)


def test_variant_warnings_and_hook_cta_layout_are_scoped_and_safe():
    variants = _file(_item("DA-BO", tieu_de="Da thật 100%"), _item("KHAC"))
    warnings = _variant_warnings(variants, {"canh_bao": {"cum": ["100%", "da thật"]}})
    assert warnings == ['- CẢNH BÁO: "100%" — DA-BO.tieu_de',
                        '- CẢNH BÁO: "da thật" — DA-BO.tieu_de']
    size, text = _cta_layout("Nhắn tin để được tư vấn lựa chọn sản phẩm phù hợp nhất", 90)
    assert size >= 90 and len(text.split(r"\N")) <= 2
    assert all(len(line) * size * .58 <= 960 for line in text.split(r"\N"))
    assert _title_y("4x5") == 90 and _title_y("9x16") == 250


def test_pure_filter_graph_contains_trim_concat_fade_blur_and_crop(tmp_path):
    graph, output = build_video_filter((1, 3), 7, 9, "4x5", 222,
        tmp_path / "x.ass", tmp_path / "fonts", "CTA")
    assert "trim=start=1.000000:end=3.000000" in graph
    assert "concat=n=2:v=1:a=0" in graph and "afade=t=in" in graph
    assert "d=0.02" in graph and "boxblur=20:2" in graph and "brightness=-0.15" in graph
    assert "crop=1080:1350:0:222" in graph
    assert output == "[vout]"


def _create_fixture(tmp_path, caption_style):
    import json
    from kvai.models import AudioPlan, ColorParams, Rect, Segment
    root = tmp_path
    folder = root / "thanh-pham" / "clip"
    work = folder / "work"
    work.mkdir(parents=True)
    tl = Timeline(fps=30, source="source.mp4", segments=[Segment(src_start=0, src_end=10,
        crop=Rect(x=0, y=0, w=1080, h=1920))], captions=[], title=None, color=ColorParams(),
        audio=AudioPlan(voice_wav="voice.wav", fade_ms=10, lufs=-14, true_peak=-2, music=None),
        caption_style=caption_style)
    (work / "timeline.json").write_text(tl.model_dump_json(), encoding="utf-8")
    (work / "transcript.json").write_text("[]", encoding="utf-8")
    from kvai.models import ResolvedPlan
    (work / "resolved_plan.json").write_text(ResolvedPlan(removed=set(), fixes=[], keywords=set(),
        emphasis=[], title=None, music=None, number_warnings=[]).model_dump_json(), encoding="utf-8")
    _write_pcm(work / "audio_final.wav", 10, 0, 10)
    (work / "bien_the.toml").write_text('version=1\n' + ''.join(
        f'[[bien_the]]\nma="{code}"\nhook="Quà {code}"\ncta="Nhắn tin xem"\ntieu_de="Ví may tay"\nvan_ban="Ví da."\n'
        for code in ("A", "B")), encoding="utf-8")
    (folder / "clip__thuong-mai.mp4").write_bytes(b"source")
    return folder, work, tl


def test_create_full_flow_clips_mid_video_opening_to_audio_span(tmp_path, monkeypatch, caption_style):
    from kvai.bien_the import create
    from kvai.config import load_config

    folder, work, tl = _create_fixture(tmp_path, caption_style)
    phrase = ["các", "đường", "may", "phải", "nói", "là", "tinh", "tế"]
    starts = [4, 6, 6.25, 6.5, 6.75, 7, 7.25, 7.5]
    ends = [6, 6.25, 6.5, 6.75, 7, 7.25, 7.5, 8]
    words = [Word(id=i, start=start, end=end, text=text, prob=1)
             for i, (text, start, end) in enumerate(zip(phrase, starts, ends))]
    # ASR places the first word 1.8 s before its actual audio; the matching text is mid-video.
    _write_pcm(work / "audio_final.wav", 10, 5.8, 8.0)
    tl.captions = [CaptionEvent(start=4, end=8, lines=[[Token(text="sai"),
                    *[Token(text=text, highlight=(text == "tinh")) for text in phrase]]], y_center=1100)]
    (work / "timeline.json").write_text(tl.model_dump_json(), encoding="utf-8")
    (work / "bien_the.toml").write_text(
        'version=1\n[[bien_the]]\nma="OPEN"\nhook="Hook"\n'
        'mo_dau="các đường may phải nói là tinh tế"\ncta="Nhắn tin xem"\n'
        'tieu_de="Ví may tay"\nvan_ban="Ví da."\n'
        '[[bien_the]]\nma="BODY"\nhook="Hook"\ncta="Nhắn tin xem"\n'
        'tieu_de="Ví may tay"\nvan_ban="Ví da."\n', encoding="utf-8")
    cfg = load_config(); cfg.root = tmp_path; cfg.bien_the = {"ti_le": ["9x16"]}
    monkeypatch.setattr("kvai.bien_the._load_spoken", lambda *_: (words, None))
    monkeypatch.setattr("kvai.bien_the.source_geometry", lambda *_: (1080, 1920, []))
    rendered = {}
    expected_by_path = {}

    def probe(path):
        return {"format": {"duration": expected_by_path[str(path)]}, "streams": [
            {"codec_type": "video", "width": 1080, "height": 1920}, {"codec_type": "audio"}]}

    monkeypatch.setattr("kvai.bien_the.ffmpeg.probe", probe)

    def renderer_fn(shifted, _work, out, _ratio, _y, span, _cut, _hook, _cta, expected, *_args):
        expected_by_path[str(out)] = expected
        if "_OPEN_" in out.name:
            rendered["span"] = span
            rendered["expected"] = expected
            rendered["captions"] = shifted.captions
        out.write_bytes(b"video")

    create("clip", cfg=cfg, renderer_fn=renderer_fn, style="thuong-mai", ti_le=["9x16"])
    assert rendered["span"] == pytest.approx((5.72, 8.12))
    assert rendered["expected"] == pytest.approx(14.4)
    opening = [event for event in rendered["captions"] if event.start < 2.4]
    tokens = [token.text for event in opening for line in event.lines for token in line]
    assert tokens == phrase
    assert opening[0].start == pytest.approx(.08)
    assert sum(token.highlight for event in opening for line in event.lines for token in line) == 1


def test_create_missing_audio_raises_clear_bien_the_error(tmp_path, monkeypatch, caption_style):
    from kvai.bien_the import create
    from kvai.config import load_config

    folder, work, _ = _create_fixture(tmp_path, caption_style)
    (work / "audio_final.wav").unlink()
    cfg = load_config(); cfg.root = tmp_path
    monkeypatch.setattr("kvai.bien_the._load_spoken", lambda *_: ([], None))
    with pytest.raises(BienTheError, match="Thiếu work/audio_final.wav"):
        create("clip", cfg=cfg, renderer_fn=lambda *_: pytest.fail("must not render"), style="thuong-mai")


def test_create_is_atomic_writes_bom_and_continues_after_single_render_error(tmp_path, monkeypatch, caption_style):
    from kvai.bien_the import create
    from kvai.config import load_config

    folder, work, _ = _create_fixture(tmp_path, caption_style)
    cfg = load_config(); cfg.root = tmp_path; cfg.bien_the = {"ti_le": ["9x16"]}
    monkeypatch.setattr("kvai.bien_the._load_spoken", lambda *_: ([], None))
    monkeypatch.setattr("kvai.bien_the.source_geometry", lambda *_: (1080, 1920, []))
    monkeypatch.setattr("kvai.bien_the.ffmpeg.probe", lambda *_: {"format": {"duration": 12}, "streams": [
        {"codec_type": "video", "width": 1080, "height": 1920}, {"codec_type": "audio"}]})
    old = folder / "bien-the"; old.mkdir(); (old / "keep.bin").write_bytes(b"old-output")
    def render(tl, work_dir, out, ratio, *_args):
        if "_A_" in out.name:
            raise RuntimeError("simulated render failure")
        out.write_bytes(b"video")
    result = create("clip", cfg=cfg, renderer_fn=render, style="thuong-mai", ti_le=["9x16"])
    assert not (result / "keep.bin").exists()
    report = (result / "kiem-tra.md").read_text(encoding="utf-8")
    assert "LỖI `A`" in report and "ĐẠT `B`" in report
    csv_bytes = (result / "quang-cao.csv").read_bytes()
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    assert b"ten_quang_cao,tep,ti_le,ma,hook,mo_dau,cat_tu,cta,tieu_de,van_ban,thoi_luong_s" in csv_bytes


def test_create_text_error_preserves_existing_directory_byte_for_byte(tmp_path, monkeypatch, caption_style):
    from kvai.bien_the import create
    from kvai.config import load_config

    folder, work, _ = _create_fixture(tmp_path, caption_style)
    (work / "bien_the.toml").write_text('version=1\n[[bien_the]]\nma="A"\nhook="199k"\ncta="Nhắn tin"\ntieu_de="Ví"\nvan_ban=""\n'
        '[[bien_the]]\nma="B"\nhook="Quà"\ncta="Nhắn tin"\ntieu_de="Ví"\nvan_ban=""\n', encoding="utf-8")
    old = folder / "bien-the"; old.mkdir(); (old / "keep.bin").write_bytes(b"exact-original")
    cfg = load_config(); cfg.root = tmp_path
    monkeypatch.setattr("kvai.bien_the._load_spoken", lambda *_: ([], None))
    with pytest.raises(BienTheError):
        create("clip", cfg=cfg, renderer_fn=lambda *_: pytest.fail("must not render"), style="thuong-mai")
    assert (old / "keep.bin").read_bytes() == b"exact-original"


def test_cache_skips_render_when_all_inputs_are_older(tmp_path, monkeypatch, caption_style):
    import os
    from kvai.bien_the import create
    from kvai.config import load_config

    folder, work, _ = _create_fixture(tmp_path, caption_style)
    cfg = load_config(); cfg.root = tmp_path; cfg.bien_the = {"ti_le": ["9x16"]}
    monkeypatch.setattr("kvai.bien_the._load_spoken", lambda *_: ([], None))
    monkeypatch.setattr("kvai.bien_the.source_geometry", lambda *_: (1080, 1920, []))
    output = folder / "bien-the"; output.mkdir()
    cached = output / "clip_A_9x16.mp4"; cached.write_bytes(b"cached")
    (output / "clip_B_9x16.mp4").write_bytes(b"cached-b")
    newer = max((work / "bien_the.toml").stat().st_mtime, (work / "timeline.json").stat().st_mtime,
                (folder / "clip__thuong-mai.mp4").stat().st_mtime) + 10
    for path in output.glob("*.mp4"):
        os.utime(path, (newer, newer))
    monkeypatch.setattr("kvai.bien_the.ffmpeg.probe", lambda *_: {"format": {"duration": 12}, "streams": [
        {"codec_type": "video", "width": 1080, "height": 1920}, {"codec_type": "audio"}]})
    result = create("clip", cfg=cfg, renderer_fn=lambda *_: pytest.fail("cache should skip render"),
                    style="thuong-mai", ti_le=["9x16"])
    assert (result / "clip_A_9x16.mp4").read_bytes() == b"cached"


@pytest.mark.slow
def test_render_real_variant_has_duration_and_audio(tmp_path, make_video, timeline_for, caption_style):
    import shutil
    from kvai import ffmpeg
    from kvai.render.bien_the import render

    source = make_video(4)
    work = tmp_path / "thanh-pham" / "tiny" / "work"
    tl = timeline_for(source, work, [(0, 4)])
    video = tmp_path / "flat.mp4"
    ffmpeg.run(["-i", str(source), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)])
    shutil.copy2(video, work / "video_noaudio.mp4")
    shutil.copy2(work / "voice.wav", work / "audio_final.wav")
    shifted, _, total = transform_timeline(tl, None, None, 3, "Hook", "CTA")
    out = tmp_path / "variant.mp4"
    render(shifted, work, out, "9x16", 0, None, 3, "Hook", "CTA", total, "libx264")
    probe = ffmpeg.probe(out)
    assert float(probe["format"]["duration"]) == pytest.approx(total, abs=.15)
    assert any(stream.get("codec_type") == "audio" for stream in probe["streams"])
