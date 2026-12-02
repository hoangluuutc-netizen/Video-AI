import re
from pathlib import Path

from kvai.models import EditPlan, ResolvedPlan, Sentence, StyleDNA, Word
from kvai.text import norm


class PlanError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _digits(value: str) -> list[str]:
    compact = re.sub(r"(?<=\d)[.,](?=\d)", "", value)
    return re.findall(r"\d+", compact)


def _find_anchor(cau: int, tu: str | None, lan: int, sentences: dict[int, Sentence],
                 words_by_id: dict[int, Word]) -> list[int] | None:
    sentence = sentences.get(cau)
    if sentence is None:
        return None
    ids = [word_id for word_id in sentence.word_ids if word_id in words_by_id]
    if tu is None:
        return ids
    target = norm(tu).split()
    if not target or lan < 1:
        return None
    tokens = [norm(words_by_id[word_id].text) for word_id in ids]
    matches = []
    for start in range(len(tokens) - len(target) + 1):
        joined = " ".join(tokens[start:start + len(target)]).split()
        if joined == target:
            matches.append(ids[start:start + len(target)])
    return matches[lan - 1] if lan <= len(matches) else None


def _anchor_error(section: str, cau: int, tu: str | None) -> str:
    if tu is None:
        return f"{section} C{cau} không tìm thấy câu"
    return f'{section} C{cau} không tìm thấy "{tu}"'


def resolve(plan: EditPlan, sentences: list[Sentence], words: list[Word], dna: StyleDNA,
            music_dir: Path) -> ResolvedPlan:
    sentence_map = {sentence.id: sentence for sentence in sentences}
    words_by_id = {word.id: word for word in words}
    errors: list[str] = []
    removals: list[tuple[object, list[int]]] = []
    fixes: list[tuple[list[int], str]] = []
    keywords: set[int] = set()
    emphasis: list[int] = []
    warnings: list[str] = []

    def selected(section, anchor):
        if anchor.cau not in sentence_map:
            errors.append(f"{section} C{anchor.cau} không tồn tại")
            return None
        ids = _find_anchor(anchor.cau, anchor.tu, anchor.lan, sentence_map, words_by_id)
        if ids is None:
            errors.append(_anchor_error(section, anchor.cau, anchor.tu))
        return ids

    for removal in plan.bo:
        ids = selected("bo", removal)
        if ids is not None:
            removals.append((removal, ids))

    removed: set[int] = set()
    for removal, ids in removals:
        overlap = removed.intersection(ids)
        if overlap:
            errors.append(f"bo C{removal.cau} chồng lên một khoảng đã bỏ")
        removed.update(ids)

    for fix in plan.sua_chu:
        if fix.tu is None:
            errors.append(f"sua_chu C{fix.cau} bắt buộc phải có tu")
            continue
        ids = selected("sua_chu", fix)
        if ids is None:
            continue
        if removed.intersection(ids):
            errors.append(f"sua_chu C{fix.cau} rơi vào phần bị bỏ")
            continue
        original = " ".join(words_by_id[word_id].text for word_id in ids)
        source_digits = _digits(original)
        replacement_digits = _digits(fix.thanh)
        if not source_digits and replacement_digits:
            warnings.append(f'C{fix.cau}: "{original}" được đổi thành "{fix.thanh}" có chữ số; kiểm tra lại câu gốc.')
        elif source_digits != replacement_digits and not fix.doi_so:
            errors.append(f"sua_chu C{fix.cau} đổi số; cần đặt doi_so=true")
        fixes.append((ids, fix.thanh))

    for anchor in plan.tu_khoa:
        ids = selected("tu_khoa", anchor)
        if ids is None:
            continue
        if removed.intersection(ids):
            errors.append(f"tu_khoa C{anchor.cau} rơi vào phần bị bỏ")
        else:
            keywords.update(ids)

    for anchor in plan.nhan:
        ids = selected("nhan", anchor)
        if ids is None:
            continue
        if removed.intersection(ids):
            errors.append(f"nhan C{anchor.cau} rơi vào phần bị bỏ")
        else:
            emphasis.extend(ids)

    if plan.tieu_de is not None and not dna.has_title:
        errors.append("tieu_de không được phép vì DNA không có tiêu đề")

    if plan.nhac is not None:
        root = Path(music_dir).resolve()
        music = (root / plan.nhac).resolve()
        try:
            music.relative_to(root)
            music_valid = music.is_file()
        except ValueError:
            music_valid = False
        if not music_valid:
            errors.append(f"nhac không phải tệp có trong thư mục nhạc: {plan.nhac}")
    else:
        music = None

    if words and removed.issuperset(words_by_id):
        errors.append("bo không được bỏ hết mọi từ")
    if errors:
        raise PlanError(errors)
    return ResolvedPlan(removed=removed, fixes=fixes, keywords=keywords, emphasis=emphasis,
                        title=plan.tieu_de, music=str(music) if music is not None else None,
                        number_warnings=warnings)
