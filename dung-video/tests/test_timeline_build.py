from pathlib import Path

from kvai.models import Band, ColorStats, FaceSample, ResolvedPlan, Sentence, Word
from kvai.prep.run import PrepResult
from kvai.timeline import audio, build, color


def test_color_clamped(dna):
    raw = ColorStats(yavg=40, ylow=5, yhigh=120, satavg=10, uavg=110, vavg=150)
    p = color.params(raw, dna.color, {
        "color_brightness": [-0.08, 0.08], "color_contrast": [0.85, 1.15],
        "color_saturation": [0.85, 1.25], "color_balance": [-0.08, 0.08],
    })
    assert -0.08 <= p.brightness <= 0.08 and 0.85 <= p.contrast <= 1.15 and 0.85 <= p.saturation <= 1.25
    assert -0.08 <= p.rm <= 0.08 and -0.08 <= p.bm <= 0.08


def test_no_music_without_file(dna_with_music, tmp_path):
    assert audio.plan(tmp_path / "v.wav", dna_with_music, None, tmp_path, 12, {"sfx": False, "sfx_gain_db": -10}, tmp_path, []).music is None


def test_no_music_when_dna_has_none(dna_no_music, tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"x")
    assert audio.plan(tmp_path / "v.wav", dna_no_music, "a.mp3", tmp_path, 12, {"sfx": False, "sfx_gain_db": -10}, tmp_path, []).music is None


def test_sfx_off_by_default_and_on_when_enabled(dna, tmp_path):
    (tmp_path / "pop.wav").write_bytes(b"x")
    off = {"sfx": False, "sfx_gain_db": -10}
    assert audio.plan(tmp_path / "v.wav", dna, None, tmp_path, 12, off, tmp_path, [1.0, 4.0]).sfx == []
    on = audio.plan(tmp_path / "v.wav", dna, None, tmp_path, 12, {**off, "sfx": True}, tmp_path, [1.0, 4.0])
    assert [h.t for h in on.sfx] == [1.0, 4.0] and all(h.gain_db == -10 for h in on.sfx)


def test_build_timeline_end_to_end(tmp_path, dna, monkeypatch):
    source = tmp_path / "source.mp4"; source.write_bytes(b"video")
    voice = tmp_path / "voice.wav"; voice.write_bytes(b"voice")
    words = [Word(id=i, start=i * .5, end=i * .5 + .3, text=t, prob=1) for i, t in enumerate(["Xin", "ch\u00e0o", "m\u1ecdi", "ng\u01b0\u1eddi", "h\u00f4m", "nay", "review", "vali", "n\u00e0y", "nh\u00e9"], 1)]
    sentence = Sentence(id=1, word_ids=[w.id for w in words], start=0, end=4.8, text=" ".join(w.text for w in words))
    prep = PrepResult(work=tmp_path, source=source, voice_wav=voice, words=words, sentences=[sentence],
                      faces=[FaceSample(t=0.5, box=(.45, .2, .1, .2))],
                      raw_color=ColorStats(yavg=110, ylow=16, yhigh=235, satavg=36, uavg=126, vavg=131),
                      fps=30, width=1920, height=1080, duration=30)
    resolved = ResolvedPlan(removed={9, 10}, fixes=[], keywords=set(), emphasis=[], title=None, music=None, number_warnings=[])
    monkeypatch.setattr(build, "_face_luma", lambda prep: 120.0)
    tl = build.build_timeline(prep, resolved, dna, __import__("kvai.config", fromlist=["load_config"]).load_config(tmp_path))
    assert tl.fps <= 30 and tl.segments and all(c.end > c.start for c in tl.captions)
    assert all(abs((seg.src_end - seg.src_start) * tl.fps -
                   round((seg.src_end - seg.src_start) * tl.fps)) < 1e-6 for seg in tl.segments)
    assert sum(s.src_end - s.src_start for s in tl.segments) < prep.words[-1].end
    assert tl.lut_file == dna.lut_file and tl.audio.music is None
    assert tl.audio.voice_wav == "voice.wav"


def test_last_segment_is_capped_to_last_complete_source_frame_without_changing_regular_end():
    from kvai.models import Rect, Segment

    regular = [Segment(src_start=0, src_end=22.8, crop=Rect(x=0, y=0, w=10, h=10))]
    assert build._cap_source_end(regular, 22.8, 30)[0].src_end == 22.8
    rounded_up = [Segment(src_start=0, src_end=22.833333, crop=Rect(x=0, y=0, w=10, h=10))]
    assert build._cap_source_end(rounded_up, 22.801, 30)[0].src_end == 22.8


def test_audio_picks_first_music_file_by_name_when_dna_has_music(dna_with_music, tmp_path):
    (tmp_path / "z.mp3").write_bytes(b"z"); (tmp_path / "a.wav").write_bytes(b"a")
    result = audio.plan(tmp_path / "v.wav", dna_with_music, None, tmp_path, 12, {"sfx": False}, tmp_path, [])
    assert Path(result.music.path).name == "a.wav"
    assert result.music.gain_db == dna_with_music.audio.music_offset_db and result.true_peak == -2.0


def _prep(tmp_path, words, faces):
    source = tmp_path / "source.mp4"; source.write_bytes(b"video")
    voice = tmp_path / "voice.wav"; voice.write_bytes(b"voice")
    sentence = Sentence(id=1, word_ids=[w.id for w in words], start=words[0].start, end=words[-1].end,
                        text=" ".join(w.text for w in words))
    return PrepResult(work=tmp_path, source=source, voice_wav=voice, words=words, sentences=[sentence], faces=faces,
                      raw_color=ColorStats(yavg=110, ylow=16, yhigh=235, satavg=36, uavg=126, vavg=131),
                      fps=30, width=1080, height=1920, duration=30)


def test_pause_over_dna_max_is_trimmed(tmp_path, dna):
    # Khoảng nghỉ 1,5 s > pause.p75 (0,40) phải rút về ~0,25 s. Lỗi cũ: lấy nhầm scene_adaptive_threshold (2,0)
    # làm ngưỡng → mọi khoảng nghỉ dưới 2 s được giữ nguyên.
    words = [Word(id=1, start=0.2, end=0.8, text="ví", prob=1), Word(id=2, start=2.3, end=2.9, text="da", prob=1)]
    resolved = ResolvedPlan(removed=set(), fixes=[], keywords=set(), emphasis=[], title=None, music=None, number_warnings=[])
    tl = build.build_timeline(_prep(tmp_path, words, []), resolved, dna,
                              __import__("kvai.config", fromlist=["load_config"]).load_config(tmp_path))
    kept = sum(s.src_end - s.src_start for s in tl.segments)
    assert kept < (2.9 - 0.2) - 1.0                       # đã bỏ ít nhất 1 s im lặng


def test_long_continuous_sentence_is_split_at_word_boundaries(tmp_path, dna):
    # Sentence starts alone cannot bound a 30-second utterance; split_long must
    # still consider safe word boundaries to honor the DNA shot-length ceiling.
    words = [Word(id=i, start=0.2 + i * 0.5, end=0.45 + i * 0.5, text=f"w{i}", prob=1)
             for i in range(120)]
    sentences = [Sentence(id=i // 60 + 1, word_ids=[w.id for w in words[i:i + 60]],
                          start=words[i].start, end=words[i + 59].end,
                          text=f"sentence {i // 60 + 1}") for i in (0, 60)]
    prep = _prep(tmp_path, words, [])
    prep.sentences = sentences
    resolved = ResolvedPlan(removed=set(), fixes=[], keywords=set(), emphasis=[], title=None,
                            music=None, number_warnings=[])
    tl = build.build_timeline(prep, resolved, dna,
                              __import__("kvai.config", fromlist=["load_config"]).load_config(tmp_path))
    assert len(tl.segments) > 5
    assert all(sum(seg.src_start <= word.start + 1e-8 and seg.src_end >= word.end - 1e-8
                   for seg in tl.segments) == 1 for word in prep.words)
    assert tl.segments[0].src_end - tl.segments[0].src_start <= dna.shot_len["mo_dau"].p75 + 1 / tl.fps
    assert max(seg.src_end - seg.src_start for seg in tl.segments) <= dna.shot_len["than"].p75 + 1 / tl.fps


def test_color_face_floor_limits_darkening_without_style_specific_branch(dna):
    raw = ColorStats(yavg=140, ylow=77, yhigh=195, satavg=10, uavg=124, vavg=134)
    limits = {"color_brightness": [-0.20, 0.08], "color_contrast": [0.85, 1.15],
              "color_saturation": [0.85, 1.25], "color_balance": [-0.08, 0.08],
              "color_yavg_floor": 95, "color_face_floor": 90}
    dark_target = dict(dna.color)
    dark_target.update({"yavg": Band(p25=60, median=64, p75=68),
                        "ylow": Band(p25=28, median=31, p75=33),
                        "yhigh": Band(p25=104, median=107, p75=110)})
    result = color.params(raw, dark_target, limits, face_yavg=120)
    predicted_face_y = (120 - 127.5) * result.contrast + 127.5 + result.brightness * 255
    assert 90 <= predicted_face_y
    assert 95 <= (raw.yavg - 127.5) * result.contrast + 127.5 + result.brightness * 255 <= 110


def test_face_luma_uses_prep_face_boxes(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"placeholder")
    prep = _prep(tmp_path, [Word(id=1, start=0.2, end=0.4, text="hi", prob=1)],
                 [FaceSample(t=0.2, box=(0.25, 0.25, 0.5, 0.5))])
    frames = [__import__("numpy").full((40, 40, 3), 100, dtype="uint8")]
    monkeypatch.setattr(build.media, "frames_at", lambda src, times, max_side: frames)
    assert build._face_luma(prep) == 100


def test_emphasis_cut_is_aligned_to_render_frame_grid(tmp_path, dna):
    words = [Word(id=i, start=0.2 + i * 0.37, end=0.5 + i * 0.37, text=f"w{i}", prob=1)
             for i in range(10)]
    resolved = ResolvedPlan(removed=set(), fixes=[], keywords=set(), emphasis=[6], title=None,
                            music=None, number_warnings=[])
    tl = build.build_timeline(_prep(tmp_path, words, []), resolved, dna,
                              __import__("kvai.config", fromlist=["load_config"]).load_config(tmp_path))
    assert all(abs((seg.src_end - seg.src_start) * tl.fps -
                   round((seg.src_end - seg.src_start) * tl.fps)) < 1e-6 for seg in tl.segments)
    assert all(sum(seg.src_start <= word.start + 1e-8 and seg.src_end >= word.end - 1e-8
                   for seg in tl.segments) == 1 for word in words)


def test_captions_avoid_face_in_built_timeline(tmp_path, dna, monkeypatch):
    # faces_out phải theo ĐOẠN HÌNH ở cả timeline lẫn QC: mặt thấp (y 0,55–0,80) → phụ đề không được nằm trong vùng đó.
    words = [Word(id=i, start=0.2 + i * 0.35, end=0.45 + i * 0.35, text=t, prob=1)
             for i, t in enumerate("cái ví da bò này rất đẹp".split(), 1)]
    faces = [FaceSample(t=t / 5, box=(0.3, 0.55, 0.4, 0.25)) for t in range(16)]
    resolved = ResolvedPlan(removed=set(), fixes=[], keywords=set(), emphasis=[], title=None, music=None, number_warnings=[])
    monkeypatch.setattr(build, "_face_luma", lambda prep: 120.0)
    tl = build.build_timeline(_prep(tmp_path, words, faces), resolved, dna,
                              __import__("kvai.config", fromlist=["load_config"]).load_config(tmp_path))
    half = (tl.caption_style.font_size + tl.caption_style.outline_px * 2) // 2
    for ev in tl.captions:
        assert ev.y_center + half <= 0.55 * 1920 - 24 or ev.y_center - half >= 0.80 * 1920 + 24
