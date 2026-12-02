from kvai.config import load_config
from kvai.models import Anchor, Removal
from kvai.plan import draft


def test_draft_removes_earlier_duplicate_and_filler(sentences_fixture, words_fixture):
    plan = draft.make(sentences_fixture, words_fixture, load_config().params)
    assert Removal(cau=2, ly_do="lap") in plan.bo
    assert any(r.ly_do == "dem" and r.tu == "ờ" for r in plan.bo)
    assert Anchor(cau=4, tu="350k") in plan.tu_khoa
