"""Create anchors from exact word ids and verify them through resolve's lookup."""

from kvai.models import Anchor, Sentence, Word
from kvai.plan.resolve import _find_anchor


def from_word_ids(cau: int, word_ids: list[int], sentences: dict[int, Sentence],
                  words_by_id: dict[int, Word]) -> Anchor | None:
    sentence = sentences.get(cau)
    if sentence is None:
        return None
    available = [word_id for word_id in sentence.word_ids if word_id in words_by_id]
    wanted = list(word_ids)
    if not wanted:
        return None
    if wanted == available:
        anchor = Anchor(cau=cau, tu=None)
    else:
        positions = [available.index(word_id) for word_id in wanted if word_id in available]
        if len(positions) != len(wanted) or positions != list(range(positions[0], positions[0] + len(positions))):
            return None
        phrase = " ".join(words_by_id[word_id].text for word_id in wanted)
        matches = []
        for occurrence in range(1, len(available) + 1):
            ids = _find_anchor(cau, phrase, occurrence, sentences, words_by_id)
            if ids is None:
                break
            matches.append(ids)
        if wanted not in matches:
            return None
        anchor = Anchor(cau=cau, tu=phrase, lan=matches.index(wanted) + 1)
    if _find_anchor(anchor.cau, anchor.tu, anchor.lan, sentences, words_by_id) != wanted:
        return None
    return anchor
