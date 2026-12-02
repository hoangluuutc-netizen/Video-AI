from kvai import text
from kvai.config import load_config
from kvai.models import Sentence, Word


def W(spec):
    return [Word(id=i, start=s, end=e, text=t, prob=0.9) for i, (t, s, e) in enumerate(spec)]


def test_split_on_gap_and_punct():
    ws = W([("chào", 0, .3), ("mọi", .35, .5), ("người.", .55, .8), ("hôm", .9, 1.0), ("nay", 1.7, 1.9)])
    assert [s.text for s in text.split_sentences(ws, 0.6)] == ["chào mọi người.", "hôm", "nay"]


def test_near_duplicate_prefix_flags_earlier():
    s = [Sentence(id=1, word_ids=[], start=0, end=1, text="cái vali này thì nó có"),
         Sentence(id=2, word_ids=[], start=1, end=3, text="cái vali này có bốn bánh xe xoay")]
    out = text.flag_sentences(s, [], load_config().params)
    assert "gan-trung:C2" in out[0].flags and out[1].flags == []


def test_inline_repeat():
    assert text.find_inline_repeats("cái vali này cái vali này có bốn bánh".split()) == [(0, 2)]


def test_filler_isolated_only():
    ws = W([("à", 0, .2), ("ờ", .6, .8), ("vali", 1.0, 1.3)])
    p = load_config().params
    assert text.is_isolated_filler(ws, 1, p) and not text.is_isolated_filler(ws, 0, p)


def test_norm_keeps_tone_marks():
    assert text.norm("Bốn  BÁNH, xe!") == "bốn bánh xe"


def test_syllables_counts_tokens():
    assert text.syllables("bánh xe rất êm") == 4
