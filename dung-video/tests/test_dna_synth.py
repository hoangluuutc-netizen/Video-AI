import pytest

from kvai import dna
from kvai.config import load_config
from kvai.dna import consistency, synth
from kvai.models import Band, DnaOverrides


def test_band():
    assert dna.synth.band([1, 2, 3, 4, 5]) == Band(p25=2, median=3, p75=4)


def test_band_empty_raises():
    with pytest.raises(ValueError):
        dna.synth.band([])


def test_two_framing_levels():
    assert dna.synth.framing_levels([0.20, 0.21, 0.19, 0.28, 0.29, 0.30]) == pytest.approx([0.20, 0.29], abs=0.01)


def test_single_framing_level():
    assert len(dna.synth.framing_levels([0.20, 0.205, 0.21])) == 1


def test_synthesize_sections(fake_metrics):
    result = dna.synth.synthesize(fake_metrics, "s", 1)
    assert set(result.shot_len) == {"mo_dau", "than", "ket"} and result.n_refs == 3


def test_overrides_win(fake_metrics):
    result = dna.synth.apply_overrides(dna.synth.synthesize(fake_metrics, "s", 1),
                                       DnaOverrides(uppercase=True, font_file="a.ttf"))
    assert result.caption.uppercase and result.caption.font_file == "a.ttf"


def test_consistency_flags_outlier(fake_metrics_with_outlier):
    result = dna.consistency.check(fake_metrics_with_outlier)
    assert result.outliers == ["m6"] and result.needs_decision


def test_consistency_two_clusters(fake_metrics_two_groups):
    result = dna.consistency.check(fake_metrics_two_groups)
    assert result.clusters and sorted(map(len, result.clusters)) == [3, 3] and result.needs_decision


def test_consistency_finds_three_groups(tvc_metrics):
    looks = [(40, 15), (125, 6), (150, 20)]  # (yavg, satavg): tối / sáng ít màu / sáng nhiều màu
    group = {f"g{i}{j}": m.model_copy(update={"color": m.color.model_copy(update={"yavg": y, "satavg": s})}, deep=True)
             for i, (y, s) in enumerate(looks) for j, m in enumerate(tvc_metrics)}
    r = consistency.check(group)
    assert r.clusters and sorted(map(len, r.clusters)) == [3, 3, 3]


def test_push_in_ratio_ignores_no_face_shots(fake_metrics):
    from kvai.models import Shot
    base = synth.synthesize(fake_metrics, "s", 1).push_in_ratio
    extra = [m.model_copy(update={"shots": m.shots + [Shot(start=30, end=31, face_ratio=None, eye_y=None)]}, deep=True)
             for m in fake_metrics]
    assert synth.synthesize(extra, "s", 1).push_in_ratio == pytest.approx(base)


def test_caption_lines_robust_to_rare_split(fake_metrics):
    ms = [m.model_copy(deep=True) for m in fake_metrics]
    ms[0].caption.lines = [2, 2, 2, 2, 3]                        # một khung đếm nhầm 3 dòng
    assert synth.synthesize(ms, "s", 1).caption.lines == 2


def test_synthesize_huong3_uses_nhip(tvc_metrics):
    from kvai.config import load_config
    nhip = load_config().nhip_noi
    dna = synth.synthesize(tvc_metrics, "s", 1, nhip=nhip)
    assert dna.pause == Band(p25=0.15, median=0.25, p75=0.40)
    assert dna.shot_len["mo_dau"].median == 1.8 and dna.framing_levels == [0.22, 0.26]
    assert dna.caption.words_per_chunk.median == 4 and dna.caption.lines == 2 and dna.caption.mode == "cum"
    assert dna.audio.lufs == -14.0 and dna.audio.music_offset_db == -20.0 and dna.speech_rate is None
    assert dna.broll_shot_len.median == pytest.approx(1.75) and dna.audio.has_music
    assert dna.caption.highlight_color == "#0E7C86" and dna.text_style.box


def test_synthesize_huong3_without_text(tvc_metrics_no_text):
    from kvai.config import load_config
    dna = synth.synthesize(tvc_metrics_no_text, "s", 1, nhip=load_config().nhip_noi)
    assert dna.text_style is None and dna.caption.highlight_color == "#FFD400"
    assert dna.caption.font_file == "assets/fonts/BeVietnamPro-ExtraBold.ttf"


def test_consistency_splits_dark_and_bright(tvc_metrics):
    dark = [m.model_copy(update={"color": m.color.model_copy(update={"yavg": 40, "satavg": 20})}, deep=True) for m in tvc_metrics]
    bright = [m.model_copy(update={"color": m.color.model_copy(update={"yavg": 170, "satavg": 60})}, deep=True) for m in tvc_metrics]
    r = consistency.check({f"t{i}": m for i, m in enumerate(dark + bright)})
    assert r.clusters and sorted(map(len, r.clusters)) == [3, 3]


@pytest.mark.parametrize("text_color", ["#FBFCFF", "#C7C4C6", "#393A47"])
def test_highlight_ignores_near_white_and_grey_text(tvc_metrics, text_color):
    # Chữ đồ họa trắng-gần-trắng / xám không làm được màu nhấn: tô màu mà nhìn như chữ thường.
    ms = [m.model_copy(update={"text": m.text.model_copy(update={"color": text_color, "box": False, "box_color": None})}, deep=True)
          for m in tvc_metrics]
    dna = synth.synthesize(ms, "s", 1, nhip=load_config().nhip_noi)
    assert dna.caption.highlight_color == "#FFD400"


def test_highlight_keeps_saturated_text_color(tvc_metrics):
    ms = [m.model_copy(update={"text": m.text.model_copy(update={"color": "#E30613", "box": False, "box_color": None})}, deep=True)
          for m in tvc_metrics]
    assert synth.synthesize(ms, "s", 1, nhip=load_config().nhip_noi).caption.highlight_color == "#E30613"
