from pathlib import Path
import json
import subprocess
from typing import NamedTuple
from types import SimpleNamespace

import pytest


class ResolveContext(NamedTuple):
    sentences: list
    words: list
    dna: object
    music_dir: Path

    def word_id(self, text, lan=1):
        from kvai.text import norm
        first_sentence = next(sentence for sentence in self.sentences if sentence.id == 1)
        matches = [word.id for word in self.words
                   if word.id in first_sentence.word_ids and norm(word.text) == norm(text)]
        return matches[lan - 1]


@pytest.fixture
def make_video(tmp_path):
    def _make_video(seconds=3.0, size="1080x1920", fps=30, audio="sine"):
        path = tmp_path / "synthetic.mp4"
        args = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}"]
        if audio:
            args += ["-f", "lavfi", "-i", f"{audio}=frequency=440:sample_rate=48000"]
        args += ["-t", str(seconds), "-pix_fmt", "yuv420p", str(path)]
        subprocess.run(args, check=True, capture_output=True)
        return path
    return _make_video


@pytest.fixture
def cfg_with_root(tmp_path):
    from kvai.config import load_config
    def _cfg(root):
        cfg = load_config()
        cfg.root = Path(root)
        return cfg
    return _cfg


@pytest.fixture
def timeline_for(tmp_path, caption_style):
    """Build a small render timeline from source-time ranges."""
    from kvai import ffmpeg, media
    from kvai.models import AudioPlan, ColorParams, Rect, Segment, Timeline

    def _timeline(src, work, segments, with_captions=False, lufs=-14.0):
        src, work = Path(src), Path(work)
        work.mkdir(parents=True, exist_ok=True)
        info = ffmpeg.probe(src)
        stream = next(s for s in info["streams"] if s.get("codec_type") == "video")
        width, height = int(stream["width"]), int(stream["height"])
        # Largest 9:16 crop that fits inside the source frame.
        if width / height >= 9 / 16:
            crop_h = height
            crop_w = min(width, round(crop_h * 9 / 16))
        else:
            crop_w = width
            crop_h = min(height, round(crop_w * 16 / 9))
        crop = Rect(x=(width - crop_w) // 2, y=(height - crop_h) // 2,
                    w=crop_w, h=crop_h)
        voice_wav = work / "voice.wav"
        media.extract_audio(src, voice_wav)
        caption_events = []
        if with_captions:
            from kvai.models import CaptionEvent, Token
            caption_events = [CaptionEvent(start=0, end=0.5,
                                           lines=[[Token(text="Thử nghiệm")]], y_center=1200)]
        return Timeline(
            fps=30, source=str(src),
            segments=[Segment(src_start=start, src_end=end, crop=crop)
                      for start, end in segments],
            captions=caption_events, title=None, color=ColorParams(),
            audio=AudioPlan(voice_wav=str(voice_wav), fade_ms=12, lufs=lufs,
                            true_peak=-1.5, music=None, sfx=[]),
            caption_style=caption_style,
        )
    return _timeline


@pytest.fixture
def vali_words():
    from kvai.models import Word
    path = Path(__file__).parent / "fixtures" / "vali.json"
    return [Word.model_validate(row) for row in json.loads(path.read_text(encoding="utf-8"))]


@pytest.fixture
def words_fixture(vali_words):
    return vali_words


@pytest.fixture
def vali_sentences(vali_words):
    from kvai import text
    from kvai.config import load_config
    return text.flag_sentences(text.split_sentences(vali_words, 0.6), vali_words, load_config().params)


@pytest.fixture
def sentences_fixture(vali_sentences):
    return vali_sentences


@pytest.fixture
def long_span_fixture(dna):
    from types import SimpleNamespace

    from kvai.models import Sentence, Word

    words = []
    sentences = []
    starts = []
    for sentence_id in range(4):
        start = sentence_id * 4.0
        starts.append(start)
        word_ids = []
        for offset, text in enumerate(("mot", "hai", "ba", "bon")):
            word_id = sentence_id * 4 + offset
            word_ids.append(word_id)
            word_start = start + offset * 0.9
            words.append(Word(id=word_id, start=word_start, end=word_start + 0.5,
                              text=text, prob=1.0))
        sentences.append(Sentence(id=sentence_id, word_ids=word_ids, start=start,
                                  end=start + 3.5, text="mot hai ba bon", flags=[]))
    return SimpleNamespace(spans=[(0.0, 16.0)], words=words, sentences=sentences,
                           sentence_starts=starts)


@pytest.fixture
def font():
    return Path("assets/fonts/BeVietnamPro-Bold.ttf")


@pytest.fixture
def resolved_fixture(words_fixture):
    from kvai.models import ResolvedPlan

    return ResolvedPlan(removed=set(), fixes=[([38, 39, 40, 41, 42], "360°")],
                        keywords={26}, emphasis=[], title=None, music=None,
                        number_warnings=[])


@pytest.fixture
def resolved_ctx(words_fixture, resolved_fixture, caption_style, font):
    from kvai.models import Rect, Segment

    segments = [Segment(src_start=0.0, src_end=15.0,
                        crop=Rect(x=0, y=0, w=1080, h=1920))]
    faces_out = [None] * len(words_fixture)
    return words_fixture, resolved_fixture, segments, caption_style, font, faces_out


@pytest.fixture
def dna():
    from kvai.models import StyleDNA
    path = Path(__file__).parent / "fixtures" / "dna_min.json"
    return StyleDNA.model_validate_json(path.read_text(encoding="utf-8"))


@pytest.fixture
def ctx(vali_sentences, vali_words, dna, tmp_path):
    music_dir = tmp_path / "music"
    music_dir.mkdir()
    return ResolveContext(vali_sentences, vali_words, dna, music_dir)


@pytest.fixture
def caption_style(dna):
    return dna.caption


@pytest.fixture
def style(caption_style):
    return caption_style


@pytest.fixture
def fake_metrics():
    from kvai.models import (AudioStats, CaptionMetrics, ColorStats, HookStats,
                             Shot, VideoMetrics)
    result = []
    for i in range(3):
        result.append(VideoMetrics(
            duration=30, fps=30, width=1080, height=1920,
            shots=[Shot(start=0, end=2, face_ratio=.2, eye_y=.33),
                   Shot(start=2, end=10, face_ratio=.28, eye_y=.34),
                   Shot(start=10, end=30, face_ratio=.25, eye_y=.32, push_in=True)],
            pauses=[.2, .3], speech_rate=4.5, cut_framing_change_ratio=.6,
            caption=CaptionMetrics(y_center=[.66], height=[.04], words_per_chunk=[4],
                                   lines=[2], mode="cum", main_color="#FFFFFF",
                                   highlight_color="#FFD400"),
            color=ColorStats(yavg=110, ylow=16, yhigh=235, satavg=36, uavg=126, vavg=131),
            audio=AudioStats(lufs=-14 + i * .1, true_peak=-1.5,
                             music_offset_db=-20 if i > 1 else None),
            broll_ratio=.1, hook=HookStats(first_sentence_s=2, caption_from_zero=True,
                                            has_title=i > 1)))
    return result


@pytest.fixture
def fake_metrics_with_outlier(fake_metrics):
    from copy import deepcopy
    m = deepcopy(fake_metrics)
    m = {f"m{i+1}": item for i, item in enumerate(m)}
    base = m["m3"]
    m["m4"] = base.model_copy(deep=True)
    m["m5"] = base.model_copy(deep=True)
    out = base.model_copy(deep=True)
    out.shots = [shot.model_copy(update={"end": shot.end * 3}) for shot in out.shots]
    out.audio = out.audio.model_copy(update={"lufs": -24})
    m["m6"] = out
    return m


@pytest.fixture
def fake_metrics_two_groups(fake_metrics):
    m = {f"m{i+1}": item.model_copy(deep=True) for i, item in enumerate(fake_metrics)}
    # Each group differs consistently in shot pace and speech rate.
    for i in range(3, 6):
        base = fake_metrics[i % 3].model_copy(deep=True)
        base.shots = [shot.model_copy(update={"end": shot.end * 3}) for shot in base.shots]
        base.speech_rate = 12.0
        base.pauses = [1.2, 1.4]
        base.caption = base.caption.model_copy(update={"y_center": [.82]})
        base.audio = base.audio.model_copy(update={"lufs": -19.0})
        base.color = base.color.model_copy(update={"satavg": 58.0})
        base.cut_framing_change_ratio = .95
        m[f"m{i+1}"] = base
    return m


@pytest.fixture
def tvc_metrics():
    from kvai.models import AudioStats, ColorStats, HookStats, Shot, TextMetrics, VideoMetrics
    result = []
    for _ in range(3):
        result.append(VideoMetrics(
            duration=7.0, fps=30, width=1080, height=1920,
            shots=[Shot(start=0.0, end=1.0, face_ratio=None, eye_y=None),
                   Shot(start=1.0, end=2.5, face_ratio=None, eye_y=None),
                   Shot(start=2.5, end=4.5, face_ratio=None, eye_y=None),
                   Shot(start=4.5, end=7.0, face_ratio=None, eye_y=None)],
            pauses=[], speech_rate=None, cut_framing_change_ratio=None, caption=None,
            color=ColorStats(yavg=110, ylow=16, yhigh=235, satavg=36, uavg=126, vavg=131),
            audio=AudioStats(lufs=-16, true_peak=-1.5, music_offset_db=None),
            broll_ratio=0.1,
            hook=HookStats(first_sentence_s=None, caption_from_zero=False, has_title=False),
            text=TextMetrics(y_center=[0.2], height=[0.05], color="#FFFFFF", box=True,
                             box_color="#0E7C86")))
    return result


@pytest.fixture
def tvc_metrics_no_text(tvc_metrics):
    return [metric.model_copy(update={"text": None}, deep=True) for metric in tvc_metrics]


@pytest.fixture
def measured_draft(tmp_path, dna):
    import json
    draft = tmp_path / "dna" / "s" / "v1" / "draft"
    draft.mkdir(parents=True)
    (draft / "dna_measured.json").write_text(dna.model_dump_json(indent=2), encoding="utf-8")
    (draft / "claude_overrides.json").write_text('{"font_file":"assets/fonts/BeVietnamPro-Bold.ttf"}', encoding="utf-8")
    return draft


@pytest.fixture
def cat():
    from kvai.models import BrollCatalog, BrollScene
    return BrollCatalog(san_pham="vali-a", scenes=[
        BrollScene(id="banh-xe-01", file="kho-canh/vali-a/.work/banh-xe.mp4", bat_dau=0,
                   ket_thuc=4, fingerprint="f1", mo_ta="bánh xe xoay", the=["banh-xe"]),
        BrollScene(id="mo-01", file="kho-canh/vali-a/.work/mo.mp4", bat_dau=0,
                   ket_thuc=4, fingerprint="f2", mo_ta="chi tiết bị mờ", the=["chi-tiet"], chat_luong="mo"),
    ])


@pytest.fixture
def prep_project_with_catalog(tmp_path, cfg_with_root, words_fixture, monkeypatch, cat):
    from kvai import asr, denoise, media
    from kvai.measure import color, faces
    from kvai.models import ColorStats

    raw = tmp_path / "input.mp4"
    raw.write_bytes(b"video")
    cfg = cfg_with_root(tmp_path)
    cfg.asr["model"] = "fixture-model"
    catalog_dir = tmp_path / "kho-canh" / "vali-a"
    catalog_dir.mkdir(parents=True)
    (catalog_dir / "danh-muc.json").write_text(cat.model_dump_json(indent=2), encoding="utf-8")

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
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: words_fixture)
    monkeypatch.setattr(faces, "track", lambda *a: [])
    monkeypatch.setattr(faces, "smooth", lambda samples: samples)
    monkeypatch.setattr(media.ffmpeg, "probe", lambda path: {
        "format": {"duration": "15"},
        "streams": [{"codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "30/1"}],
    })
    monkeypatch.setattr(color, "signalstats", lambda *a: ColorStats(
        yavg=1, ylow=1, yhigh=1, satavg=1, uavg=1, vavg=1))
    return SimpleNamespace(raw=raw, cfg=cfg)


@pytest.fixture
def dna_with_music(dna):
    return dna.model_copy(update={"audio": dna.audio.model_copy(update={"has_music": True, "music_offset_db": -20})})


@pytest.fixture
def dna_no_music(dna):
    return dna


@pytest.fixture
def prep_fixture(tmp_path, words_fixture, vali_sentences):
    from types import SimpleNamespace
    return SimpleNamespace(words=words_fixture, sentences=vali_sentences, duration=15.0)


@pytest.fixture
def faces_out_fixture():
    from kvai.models import Rect
    return [Rect(x=100, y=800, w=400, h=500)]


@pytest.fixture
def tl_fixture(tmp_path, make_video, timeline_for, faces_out_fixture):
    from kvai.models import CaptionEvent, Token
    tl = timeline_for(make_video(seconds=15.0), tmp_path / "qc-work", [(0.0, 15.0)], with_captions=True)
    tl.captions = [CaptionEvent(start=0.0, end=0.5, lines=[[Token(text="chào")]], y_center=1200)]
    return tl


@pytest.fixture
def tl_with_broll(tl_fixture):
    from kvai.models import BrollOverlay, Rect
    tl_fixture.broll = [BrollOverlay(out_start=3.0, out_end=5.0,
                                     file="kho-canh/vali-a/.work/banh-xe.mp4",
                                     src_start=0.0, crop=Rect(x=0, y=0, w=608, h=1080))]
    return tl_fixture


@pytest.fixture
def metrics_in_band(dna):
    from kvai.models import AudioStats, CaptionMetrics, ColorStats, HookStats, Shot, VideoMetrics
    color = {key: band.median for key, band in dna.color.items()}
    duration = 6.4
    shots = [Shot(start=0.0, end=1.5, face_ratio=.25, eye_y=.33),
             Shot(start=1.5, end=4.5, face_ratio=.25, eye_y=.33),
             Shot(start=4.5, end=6.4, face_ratio=.25, eye_y=.33)]
    return VideoMetrics(
        duration=duration, fps=30, width=1080, height=1920, shots=shots, pauses=[dna.pause.median],
        speech_rate=99.0, cut_framing_change_ratio=dna.cut_framing_change_ratio.median,
        caption=CaptionMetrics(y_center=[dna.caption.y_center.median], height=[dna.caption.height.median],
                               words_per_chunk=[dna.caption.words_per_chunk.median], lines=[dna.caption.lines],
                               mode=dna.caption.mode, main_color=dna.caption.main_color,
                               highlight_color=dna.caption.highlight_color),
        color=ColorStats(**color),
        audio=AudioStats(lufs=dna.audio.lufs, true_peak=-1.0, music_offset_db=None),
        broll_ratio=0.0, hook=HookStats(first_sentence_s=1.0, caption_from_zero=True, has_title=False))


@pytest.fixture
def golden_fixture():
    return SimpleNamespace(saved_metrics={
        "pause": 0.25, "shot_len_mo_dau": 1.5, "caption_y_center": 0.66,
        "color_yavg": 110.0, "lufs": -14.0, "broll_shot_len": 2.0,
        "caption_height": 0.04, "caption_words_per_chunk": 4.0,
        "cut_framing_change_ratio": 0.6, "shot_len_than": 3.0,
    })


@pytest.fixture
def tmp_project(tmp_path, cfg_with_root, make_video, monkeypatch):
    import shutil
    from types import SimpleNamespace

    from kvai import asr, denoise
    from kvai.measure import faces
    from kvai.models import Word

    raw = make_video(seconds=3.0, size="360x640", fps=10)
    cfg = cfg_with_root(tmp_path)
    cfg.asr["model"] = "fixture-model"
    shutil.copy(Path(__file__).parent / "fixtures" / "dna_min.json", tmp_path / "dna_min.json")
    dna_dir = tmp_path / "dna" / "s"
    dna_dir.mkdir(parents=True)
    (dna_dir / "current.txt").write_text("v1\n", encoding="utf-8")
    v1 = dna_dir / "v1"
    v1.mkdir()
    shutil.copy(Path(__file__).parent / "fixtures" / "dna_min.json", v1 / "style_dna.json")
    words = [Word(id=0, start=.1, end=.5, text="chào", prob=1),
             Word(id=1, start=.55, end=1.0, text="mọi", prob=1),
             Word(id=2, start=1.05, end=1.5, text="người", prob=1)]
    monkeypatch.setattr(asr, "transcribe", lambda *args, **kwargs: words)
    from kvai import ffmpeg
    monkeypatch.setattr(ffmpeg, "pick_encoder", lambda *args, **kwargs: "libx264")

    def fake_denoise(src, dst, cfg):
        import subprocess
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-c:a", "pcm_s16le", str(dst)],
                       check=True, capture_output=True)
        return Path(dst)

    monkeypatch.setattr(denoise, "denoise", fake_denoise)
    monkeypatch.setattr(faces, "track", lambda *args, **kwargs: [])
    slug = "synthetic"
    work = tmp_path / "thanh-pham" / slug / "work"
    output = work.parent / f"{slug}__s.mp4"
    return SimpleNamespace(raw=raw, cfg=cfg, work=work, output=output)
