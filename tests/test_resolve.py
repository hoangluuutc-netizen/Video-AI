import pytest

from kvai.models import Anchor, CaptionFix, EditPlan, Removal
from kvai.plan.resolve import PlanError, resolve


def test_text_anchor_resolves_occurrence(ctx):
    r = resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=1, tu="vali", lan=2)]), *ctx)
    assert r.keywords == {ctx.word_id("vali", 2)}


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
