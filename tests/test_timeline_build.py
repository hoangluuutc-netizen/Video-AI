from pathlib import Path

from kvai.models import ColorStats, FaceSample, ResolvedPlan, Sentence, Word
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


def test_build_timeline_end_to_end(tmp_path, dna):
    source = tmp_path / "source.mp4"; source.write_bytes(b"video")
    voice = tmp_path / "voice.wav"; voice.write_bytes(b"voice")
    words = [Word(id=i, start=i * .5, end=i * .5 + .3, text=t, prob=1) for i, t in enumerate(["Xin", "ch\u00e0o", "m\u1ecdi", "ng\u01b0\u1eddi", "h\u00f4m", "nay", "review", "vali", "n\u00e0y", "nh\u00e9"], 1)]
    sentence = Sentence(id=1, word_ids=[w.id for w in words], start=0, end=4.8, text=" ".join(w.text for w in words))
    prep = PrepResult(work=tmp_path, source=source, voice_wav=voice, words=words, sentences=[sentence],
                      faces=[FaceSample(t=0.5, box=(.45, .2, .1, .2))],
                      raw_color=ColorStats(yavg=110, ylow=16, yhigh=235, satavg=36, uavg=126, vavg=131),
                      fps=30, width=1920, height=1080, duration=30)
    resolved = ResolvedPlan(removed={9, 10}, fixes=[], keywords=set(), emphasis=[], title=None, music=None, number_warnings=[])
    tl = build.build_timeline(prep, resolved, dna, __import__("kvai.config", fromlist=["load_config"]).load_config(tmp_path))
    assert tl.fps <= 30 and tl.segments and all(c.end > c.start for c in tl.captions)
    assert sum(s.src_end - s.src_start for s in tl.segments) < prep.words[-1].end
    assert tl.lut_file == dna.lut_file and tl.audio.music is None
    assert tl.audio.voice_wav == "voice.wav"


def test_audio_picks_first_music_file_by_name_when_dna_has_music(dna_with_music, tmp_path):
    (tmp_path / "z.mp3").write_bytes(b"z"); (tmp_path / "a.wav").write_bytes(b"a")
    result = audio.plan(tmp_path / "v.wav", dna_with_music, None, tmp_path, 12, {"sfx": False}, tmp_path, [])
    assert Path(result.music.path).name == "a.wav"
    assert result.music.gain_db == dna_with_music.audio.music_offset_db and result.true_peak == -1.5
