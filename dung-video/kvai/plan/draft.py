import re

from kvai.models import Anchor, EditPlan, Removal, Sentence, Word
from kvai.text import is_isolated_filler, norm


_DIGITS = re.compile(r"\d")


def make(sentences: list[Sentence], words: list[Word], params: dict) -> EditPlan:
    removals = []
    keywords = []
    by_id = {word.id: word for word in words}
    for sentence in sentences:
        for flag in sentence.flags:
            if flag.startswith("gan-trung:"):
                removals.append(Removal(cau=sentence.id, ly_do="lap"))
            elif flag.startswith("lap-trong-cau:"):
                phrase = flag.split(":", 1)[1]
                if phrase:
                    removals.append(Removal(cau=sentence.id, tu=phrase, ly_do="vap", ghi_chu=phrase))
    for sentence in sentences:
        for index, word_id in enumerate(sentence.word_ids):
            word = by_id.get(word_id)
            if word is None:
                continue
            if _DIGITS.search(word.text):
                keywords.append(Anchor(cau=sentence.id, tu=word.text))
            own = [by_id[item] for item in sentence.word_ids if item in by_id]
            own_index = next((i for i, item in enumerate(own) if item.id == word.id), index)
            if is_isolated_filler(own, own_index, params):
                removals.append(Removal(cau=sentence.id, tu=word.text, ly_do="dem"))
    return EditPlan(style="", bo=removals, tu_khoa=keywords)
