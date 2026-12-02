import difflib
import math
import re
import unicodedata

from kvai.models import Sentence, Word


_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    return " ".join(_PUNCT.sub(" ", s).split())


def split_sentences(words: list[Word], gap_s: float) -> list[Sentence]:
    result: list[Sentence] = []
    group: list[Word] = []
    def emit():
        if group:
            result.append(Sentence(id=len(result) + 1, word_ids=[w.id for w in group], start=group[0].start,
                                   end=group[-1].end, text=" ".join(w.text for w in group)))
            group.clear()
    for i, word in enumerate(words):
        group.append(word)
        if word.text.rstrip().endswith((".", "?", "!")):
            emit()
        elif i + 1 < len(words) and words[i + 1].start - word.end >= gap_s:
            emit()
    emit()
    return result


def flag_sentences(sentences: list[Sentence], words: list[Word], params: dict) -> list[Sentence]:
    out = [s.model_copy(deep=True) for s in sentences]
    window = int(params.get("near_dup_window", 3))
    min_tokens = int(params.get("prefix_min_tokens", 2))
    prefix_frac = float(params.get("prefix_frac", 0.5))
    ratio = float(params.get("near_dup_ratio", 0.6))
    for i, sentence in enumerate(out):
        left = norm(sentence.text).split()
        for j in range(i + 1, min(len(out), i + window + 1)):
            right = norm(out[j].text).split()
            prefix_n = max(min_tokens, math.ceil(prefix_frac * len(left)))
            prefix = len(left) >= prefix_n and right[:prefix_n] == left[:prefix_n]
            # Lần vấp điển hình: câu sau nói lại ít nhất nửa số từ đầu của câu bị bỏ dở (prefix_frac = 0.5).
            similarity = difflib.SequenceMatcher(None, left, right).ratio()
            similar = len(left) <= len(right) + 2 and similarity >= ratio
            if prefix or similar:
                out[i].flags.append(f"gan-trung:C{out[j].id}")
        own = [words[k] for k in range(len(words)) if words[k].id in sentence.word_ids]
        tokens = [norm(w.text) for w in own]
        for start, end in find_inline_repeats(tokens):
            phrase = " ".join(tokens[start:end + 1])
            out[i].flags.append(f"lap-trong-cau:{phrase}")
        for w in own:
            if float(w.prob) < float(params.get("low_prob", 0.45)):
                out[i].flags.append(f"tin-cay-thap:{w.text}")
            idx = next((n for n, candidate in enumerate(own) if candidate.id == w.id), -1)
            if idx >= 0 and is_isolated_filler(own, idx, params):
                out[i].flags.append(f"dem:{w.text}")
    return out


def find_inline_repeats(tokens: list[str]) -> list[tuple[int, int]]:
    result = []
    n = len(tokens)
    for start in range(n):
        found = None
        for size in range(5, 1, -1):
            second = start + size
            if second + size <= n and tokens[start:start + size] == tokens[second:second + size]:
                found = (start, start + size - 1)
                break
        if found:
            result.append(found)
    return result


def is_isolated_filler(words: list[Word], i: int, params: dict) -> bool:
    fillers = {norm(x) for x in params.get("filler_words", [])}
    if not 0 <= i < len(words) or norm(words[i].text) not in fillers:
        return False
    gap = float(params.get("filler_isolation_s", 0.15))
    before = i == 0 or words[i].start - words[i - 1].end >= gap
    after = i == len(words) - 1 or words[i + 1].start - words[i].end >= gap
    return before or after


def syllables(text: str) -> int:
    return len(norm(text).split())
