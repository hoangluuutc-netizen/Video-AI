import pytest

from kvai.models import Anchor, BrollPick, CaptionFix, EditPlan, Removal
from kvai.plan.resolve import PlanError, resolve


def test_text_anchor_resolves_occurrence(ctx):
    r = resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=1, tu="vali", lan=2)]), *ctx)
    assert r.keywords == {ctx.word_id("vali", 2)}


def test_multi_token_anchor_resolves_normalized_number(ctx):
    from kvai.models import Sentence, Word
    sentence = Sentence(id=20, word_ids=[100, 101], start=0, end=1, text="299.000 đồng")
    words = [Word(id=100, start=0, end=.4, text="299.000", prob=.9),
             Word(id=101, start=.5, end=1, text="đồng", prob=.9)]
    assert resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=20, tu="299.000 đồng")]),
                   [sentence], words, ctx.dna, ctx.music_dir).keywords == {100, 101}
    assert resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=20, tu="299.000")]),
                   [sentence], words, ctx.dna, ctx.music_dir).keywords == {100}


def test_single_token_anchor_occurrences_keep_existing_lan_order(ctx):
    first = resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=1, tu="vali", lan=1)]), *ctx)
    second = resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=1, tu="vali", lan=2)]), *ctx)
    assert first.keywords == {ctx.word_id("vali", 1)}
    assert second.keywords == {ctx.word_id("vali", 2)}


def test_phrase_anchor_resolves_third_repeated_occurrence(ctx):
    from kvai.models import Sentence, Word
    words = [Word(id=i, start=i * .2, end=i * .2 + .1, text=word, prob=.9)
             for i, word in enumerate(("cái", "ví", "đẹp", "cái", "ví", "đẹp", "cái", "ví"))]
    sentence = Sentence(id=21, word_ids=list(range(8)), start=0, end=1.5,
                        text=" ".join(word.text for word in words))
    result = resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=21, tu="cái ví", lan=3)]),
                     [sentence], words, ctx.dna, ctx.music_dir)
    assert result.keywords == {6, 7}


def test_missing_anchor_reports_sentence(ctx):
    with pytest.raises(PlanError, match='C1.*không tìm thấy "xe đạp"'):
        resolve(EditPlan(style="s", bo=[Removal(cau=1, tu="xe đạp", ly_do="khac")]), *ctx)


def test_digit_change_needs_flag(ctx):
    with pytest.raises(PlanError, match="đổi số"):
        resolve(EditPlan(style="s", sua_chu=[CaptionFix(cau=4, tu="350k", thanh="530k")]), *ctx)


def test_spoken_number_to_digits_warns(ctx):
    r = resolve(EditPlan(style="s", sua_chu=[CaptionFix(cau=5, tu="ba trăm sáu mươi độ", thanh="360°")]), *ctx)
    assert r.number_warnings and "ba trăm sáu mươi độ" in r.number_warnings[0]


def test_title_forbidden_without_dna(ctx):
    with pytest.raises(PlanError, match="tiêu đề"):
        resolve(EditPlan(style="s", tieu_de="Vali siêu bền"), *ctx)


def test_overlapping_removals_rejected(ctx):
    with pytest.raises(PlanError, match="chồng"):
        resolve(EditPlan(style="s", bo=[Removal(cau=1, ly_do="lap"), Removal(cau=1, tu="vali", ly_do="vap")]), *ctx)


def test_broll_pick_resolves(ctx, cat):
    plan = EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01",
                                                      nhan="bốn bánh xe xoay")])
    result = resolve(plan, *ctx, catalog=cat)
    assert result.broll[0].scene.id == "banh-xe-01" and result.broll[0].label == "bốn bánh xe xoay"
    assert result.broll[0].word_ids == [26, 27, 28]


def test_label_with_new_words_rejected(ctx, cat):
    plan = EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01",
                                                      nhan="bánh xe siêu bền")])
    with pytest.raises(PlanError, match="nhãn"):
        resolve(plan, *ctx, catalog=cat)


def test_unknown_scene_and_no_catalog(ctx, cat):
    unknown = EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="khong-co-01")])
    with pytest.raises(PlanError, match="khong-co-01"):
        resolve(unknown, *ctx, catalog=cat)
    known = EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01")])
    with pytest.raises(PlanError, match="không có kho cảnh"):
        resolve(known, *ctx, catalog=None)


def test_blurry_scene_duplicate_and_removed_anchor_rejected(ctx, cat):
    blurry = EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="mo-01")])
    with pytest.raises(PlanError, match="mờ"):
        resolve(blurry, *ctx, catalog=cat)
    duplicate = EditPlan(style="s", canh_phu=[
        BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01"),
        BrollPick(cau=3, tu="bánh xe xoay", canh="banh-xe-01"),
    ])
    with pytest.raises(PlanError, match="hai lần"):
        resolve(duplicate, *ctx, catalog=cat)
    removed = EditPlan(style="s", bo=[Removal(cau=3, tu="bốn bánh xe", ly_do="khac")],
                       canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01")])
    with pytest.raises(PlanError, match="bị bỏ"):
        resolve(removed, *ctx, catalog=cat)
