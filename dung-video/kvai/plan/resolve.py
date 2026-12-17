import re
from pathlib import Path

from kvai.models import BrollCatalog, EditPlan, ResolvedBroll, ResolvedPlan, Sentence, StyleDNA, Word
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
    if len(target) == 1:
        # Preserve the historical occurrence numbering for ordinary anchors.
        for index, token in enumerate(tokens):
            if token and token.split() == target:
                matches.append([ids[index]])
    else:
        for start in range(len(tokens)):
            flattened = []
            for end in range(start, len(tokens)):
                parts = tokens[end].split()
                if not parts:
                    break
                flattened.extend(parts)
                if flattened == target:
                    matches.append(ids[start:end + 1])
                    break
                if len(flattened) >= len(target) or flattened != target[:len(flattened)]:
                    break
    return matches[lan - 1] if lan <= len(matches) else None


def _anchor_error(section: str, cau: int, tu: str | None) -> str:
    if tu is None:
        return f"{section} C{cau} không tìm thấy câu"
    return f'{section} C{cau} không tìm thấy "{tu}"'


def resolve(plan: EditPlan, sentences: list[Sentence], words: list[Word], dna: StyleDNA,
            music_dir: Path, catalog: BrollCatalog | None = None) -> ResolvedPlan:
    sentence_map = {sentence.id: sentence for sentence in sentences}
    words_by_id = {word.id: word for word in words}
    errors: list[str] = []
    removals: list[tuple[object, list[int]]] = []
    fixes: list[tuple[list[int], str]] = []
    keywords: set[int] = set()
    emphasis: list[int] = []
    warnings: list[str] = []
    resolved_broll: list[ResolvedBroll] = []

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

    used_scenes: set[str] = set()
    if plan.canh_phu and catalog is None:
        errors.append("canh_phu không có kho cảnh cho sản phẩm")
    elif catalog is not None:
        scene_by_id = {scene.id: scene for scene in catalog.scenes}
        for pick in plan.canh_phu:
            section = "canh_phu"
            if not pick.tu:
                errors.append(f"canh_phu C{pick.cau} bắt buộc phải có tu")
                continue
            ids = selected(section, pick)
            if ids is None:
                continue
            if removed.intersection(ids):
                errors.append(f"canh_phu C{pick.cau} rơi vào phần bị bỏ")
                continue
            scene = scene_by_id.get(pick.canh)
            if scene is None:
                errors.append(f"canh_phu C{pick.cau} không tìm thấy cảnh {pick.canh} trong danh mục")
                continue
            if scene.chat_luong == "mo":
                errors.append(f"canh_phu C{pick.cau} cảnh {pick.canh} có chất lượng mờ")
                continue
            if scene.id in used_scenes:
                errors.append(f"canh_phu C{pick.cau} cảnh {pick.canh} không được dùng hai lần")
                continue
            used_scenes.add(scene.id)
            label = pick.nhan
            if label:
                sentence_words = {token for token in norm(sentence_map[pick.cau].text).split()}
                label_words = norm(label).split()
                if len(label_words) > 5 or any(token not in sentence_words for token in label_words):
                    errors.append(f"canh_phu C{pick.cau} nhãn phải tối đa 5 từ có trong câu neo")
                    continue
            resolved_broll.append(ResolvedBroll(word_ids=ids, scene=scene, label=label))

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
                        number_warnings=warnings, broll=resolved_broll)
