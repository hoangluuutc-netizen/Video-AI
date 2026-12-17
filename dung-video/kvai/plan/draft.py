import re

from kvai.models import Anchor, EditPlan, Removal, Sentence, Word
from kvai.plan.neo import from_word_ids
from kvai.text import find_inline_repeats, is_isolated_filler, norm


_DIGITS = re.compile(r"\d")


def make(sentences: list[Sentence], words: list[Word], params: dict) -> EditPlan:
    removals: list[Removal] = []
    keywords: list[Anchor] = []
    by_id = {word.id: word for word in words}
    sentence_map = {sentence.id: sentence for sentence in sentences}
    removed: dict[int, set[int]] = {sentence.id: set() for sentence in sentences}
    whole: set[int] = set()
    for sentence in sentences:
        for flag in sentence.flags:
            if flag.startswith("gan-trung:"):
                whole.add(sentence.id)
    for sentence in sentences:
        own = [by_id[item] for item in sentence.word_ids if item in by_id]
        if sentence.id in whole:
            removed[sentence.id].update(word.id for word in own)
            continue
        normalized = [norm(word.text) for word in own]
        for start, end in find_inline_repeats(normalized):
            removed[sentence.id].update(word.id for word in own[start:end + 1])
        for index, word in enumerate(own):
            if is_isolated_filler(own, index, params):
                removed[sentence.id].add(word.id)
    all_ids = {word.id for word in words}
    if all_ids and set().union(*removed.values()) >= all_ids:
        last = next((word.id for sentence in reversed(sentences) for word_id in reversed(sentence.word_ids)
                     if (word := by_id.get(word_id)) is not None), None)
        if last is not None:
            owner = next(sentence.id for sentence in sentences if last in sentence.word_ids)
            removed[owner].discard(last)
    for sentence in sentences:
        own_ids = [item for item in sentence.word_ids if item in by_id]
        if sentence.id in whole and set(own_ids) <= removed[sentence.id]:
            removals.append(Removal(cau=sentence.id, ly_do="lap"))
            continue
        positions = [index for index, item in enumerate(own_ids) if item in removed[sentence.id]]
        runs = []
        for pos in positions:
            if not runs or pos != runs[-1][-1] + 1:
                runs.append([pos])
            else:
                runs[-1].append(pos)
        for run in runs:
            anchor = from_word_ids(sentence.id, own_ids[run[0]:run[-1] + 1], sentence_map, by_id)
            if anchor is not None:
                repeated = any(run[0] <= start and end < run[-1] + 1
                               for start, end in find_inline_repeats([norm(by_id[i].text) for i in own_ids]))
                removals.append(Removal(cau=anchor.cau, tu=anchor.tu, lan=anchor.lan,
                                        ly_do="vap" if repeated else "dem",
                                        ghi_chu="Cụm lặp như cũ" if repeated else "Tự động"))
    for sentence in sentences:
        own_ids = [item for item in sentence.word_ids if item in by_id]
        for word_id in own_ids:
            word = by_id.get(word_id)
            if _DIGITS.search(word.text) and word_id not in removed[sentence.id]:
                anchor = from_word_ids(sentence.id, [word_id], sentence_map, by_id)
                if anchor is not None:
                    keywords.append(anchor)
    return EditPlan(style="", bo=removals, tu_khoa=keywords)
