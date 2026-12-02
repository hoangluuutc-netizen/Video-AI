import pytest

from kvai.models import (Band, BrollCatalog, BrollScene, CaptionEvent, ColorStats, ColorParams,
                         LabelEvent, Rect, ResolvedBroll, ResolvedPlan, Segment, Sentence,
                         TextStyle, Word)
from kvai.plan.resolve import PlanError
from kvai.timeline import broll


def _scene(color=None):
    return BrollScene(id="banh-xe-01", file="kho-canh/vali-a/.work/banh-xe.mp4", bat_dau=0, ket_thuc=8,
                      fingerprint="f", chu_the_x=.8, color=color)


def _place_ctx(anchor_out=None, anchors_out=None, sentence_end_out=None, out_duration=20.0):
    points = anchors_out if anchors_out is not None else [anchor_out if anchor_out is not None else 3.0]
    segments = [Segment(src_start=0, src_end=out_duration, crop=Rect(x=0, y=0, w=1080, h=1920))]
    words=[]; sentences=[]; picks=[]
    for i, point in enumerate(points, 1):
        wid=i
        words.append(Word(id=wid, start=point, end=point+.2, text="b\u00e1nh", prob=1))
        sentences.append(Sentence(id=i, word_ids=[wid], start=point, end=sentence_end_out if sentence_end_out is not None and len(points)==1 else point+3, text="b\u00e1nh xe"))
        picks.append(ResolvedBroll(word_ids=[wid], scene=_scene(), label="b\u00e1nh xe"))
    resolved=ResolvedPlan(removed=set(), fixes=[], keywords=set(), emphasis=[], title=None, music=None, number_warnings=[], broll=picks)
    from kvai.models import StyleDNA, AudioTarget, CaptionStyle
    from pathlib import Path
    dna=StyleDNA.model_validate_json(Path(__file__).parent.joinpath("fixtures/dna_min.json").read_text(encoding="utf-8"))
    dna.broll_shot_len=Band(p25=1.5, median=2, p75=2.5)
    nhip={"broll_start_after_s":2,"broll_min_gap_s":3,"broll_max_ratio":.4,"broll_push_in":.05,"broll_default_len_s":2}
    return resolved,segments,words,sentences,dna,nhip,out_duration


def test_broll_before_2s_rejected():
    with pytest.raises(PlanError, match="2"): broll.place(*_place_ctx(anchor_out=1.2))


def test_broll_gap_and_ratio(monkeypatch):
    monkeypatch.setattr(broll.ffmpeg, "probe", lambda path: {"streams": [{"codec_type":"video", "width":1920, "height":1080}]})
    with pytest.raises(PlanError, match="3"): broll.place(*_place_ctx(anchors_out=[4.0,6.5]))
    with pytest.raises(PlanError, match="40"): broll.place(*_place_ctx(anchors_out=[2.0,7.0,12.0],out_duration=14.5))


def test_broll_length_clamped_to_sentence_end(monkeypatch):
    monkeypatch.setattr(broll.ffmpeg, "probe", lambda path: {"streams": [{"codec_type":"video", "width":1920, "height":1080}]})
    (overlay,_),=broll.place(*_place_ctx(anchor_out=3.0,sentence_end_out=4.1))
    assert overlay.out_end == pytest.approx(4.6,abs=1/30)


def test_crop_follows_subject():
    rect=broll.crop_for_scene(1920,1080,.8)
    assert rect.x <= 1536 <= rect.x+rect.w and abs(rect.w/rect.h-9/16)<.01 and rect.x+rect.w<=1920


def test_label_moves_off_caption(dna):
    from kvai.models import TextStyle
    text_style=TextStyle(y_center=Band(p25=.64,median=.66,p75=.68),height=Band(p25=.04,median=.04,p75=.04),color="#fff",box=False,box_color=None)
    from kvai.models import BrollOverlay
    placed=[(BrollOverlay(out_start=3,out_end=5,file="x",src_start=0,crop=Rect(x=0,y=0,w=540,h=960)),"Nh?n t?nh n?ng")]
    caption=[CaptionEvent(start=3,end=5,lines=[],y_center=round(.66*1920))]
    (event,)=broll.label_events(placed,text_style,caption,__import__('pathlib').Path('assets/fonts/BeVietnamPro-Bold.ttf'),dna.caption)
    assert event.y_center == 120 + 1320//3
