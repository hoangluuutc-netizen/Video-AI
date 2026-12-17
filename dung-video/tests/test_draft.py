from kvai.config import load_config
from kvai.models import Anchor, Removal
from kvai.plan import draft
from kvai.plan.resolve import resolve
from kvai.models import Sentence, Word, StyleDNA
from pathlib import Path
import random


def test_draft_removes_earlier_duplicate_and_filler(sentences_fixture, words_fixture):
    plan = draft.make(sentences_fixture, words_fixture, load_config().params)
    assert Removal(cau=2, ly_do="lap") in plan.bo
    assert any(r.ly_do == "dem" and r.tu == "ờ" for r in plan.bo)
    assert Anchor(cau=4, tu="350k") in plan.tu_khoa


def _make_case(texts, flags=None):
    words = [Word(id=i, start=i * .4, end=i * .4 + .3, text=text, prob=.95)
             for i, text in enumerate(texts)]
    sentence = Sentence(id=1, word_ids=[w.id for w in words], start=0,
                        end=words[-1].end, text=" ".join(texts), flags=flags or [])
    return [sentence], words


def test_draft_resolves_repeated_fillers_and_repeated_phrases(dna, tmp_path):
    sentences, words = _make_case("hôm nay ờ mình giới thiệu ờ chiếc ví này".split())
    sentences[0].flags = ["dem:ờ"]
    plan = draft.make(sentences, words, {"filler_words": ["ờ"], "filler_isolation_s": 0})
    resolved = resolve(plan, sentences, words, dna, tmp_path)
    assert resolved.removed == {2, 6}

    sentences, words = _make_case("cái ví cái ví cái ví này đẹp".split(), ["lap-trong-cau:cái ví"])
    plan = draft.make(sentences, words, {"filler_words": []})
    assert resolve(plan, sentences, words, dna, tmp_path).removed


def test_draft_never_anchors_keywords_inside_removed_repeat(dna, tmp_path):
    sentences, words = _make_case("ví giá 299.000 đồng ví giá 299.000 đồng".split(),
                                  ["lap-trong-cau:ví giá 299 000 đồng"])
    plan = draft.make(sentences, words, {"filler_words": []})
    resolved = resolve(plan, sentences, words, dna, tmp_path)
    assert not (resolved.keywords & resolved.removed)


def test_seeded_drafts_always_resolve(dna, tmp_path):
    rng = random.Random(5182026)
    vocabulary = ["mình", "giới", "thiệu", "ờ", "ví", "đẹp", "299.000", "đồng"]
    for _ in range(300):
        tokens = [rng.choice(vocabulary) for _ in range(rng.randint(3, 18))]
        if rng.random() < .5:
            phrase = tokens[-2:]
            tokens += phrase
        sentences, words = _make_case(tokens)
        if "ờ" in tokens:
            sentences[0].flags = ["dem:ờ"]
        if len(tokens) > 4 and tokens[-2:] == tokens[-4:-2]:
            sentences[0].flags.append("lap-trong-cau:" + " ".join(tokens[-2:]))
        plan = draft.make(sentences, words, {"filler_words": ["ờ"], "filler_isolation_s": 0})
        resolve(plan, sentences, words, dna, tmp_path)


def test_filler_only_sentence_is_removed_when_video_has_other_words():
    words = [Word(id=0, start=0, end=.2, text="ờ", prob=.9),
             Word(id=1, start=.3, end=.5, text="ví", prob=.9)]
    sentences = [Sentence(id=1, word_ids=[0], start=0, end=.2, text="ờ"),
                 Sentence(id=2, word_ids=[1], start=.3, end=.5, text="ví")]
    plan = draft.make(sentences, words, {"filler_words": ["ờ"], "filler_isolation_s": 1})
    assert any(row.cau == 1 for row in plan.bo)
    assert not any(row.cau == 2 for row in plan.bo)


def test_repeat_removal_reason_is_vap():
    sentences, words = _make_case("mình hôm nay hôm nay giới thiệu ví".split())
    sentences[0].flags = ["lap-trong-cau:hôm nay"]
    plan = draft.make(sentences, words, {"filler_words": []})
    assert any(row.ly_do == "vap" and row.ghi_chu == "Cụm lặp như cũ" for row in plan.bo)
