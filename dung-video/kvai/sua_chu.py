"""Small standalone command line editor for review and saving caption changes."""
from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from fractions import Fraction
from types import SimpleNamespace

from kvai.models import Anchor, BrollPick, CaptionFix, EditPlan, Removal, Sentence, Word
from kvai.plan.resolve import PlanError, _find_anchor, resolve
from kvai.plan.neo import from_word_ids

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_NUMBER_WORDS = set("một mốt hai ba bốn tư năm lăm nhăm sáu bảy bẩy tám chín mười mươi trăm nghìn ngàn triệu tỷ tỉ rưỡi lẻ linh".split())


class EditError(ValueError):
    def __init__(self, kind, message, **extra):
        self.kind, self.message, self.extra = kind, message, extra
        super().__init__(message)


def _paths(slug: str, root: Path):
    if not _SLUG.fullmatch(slug):
        raise EditError("khong-hop-le", "Mã video không an toàn.")
    base = (root.resolve() / "thanh-pham" / slug).resolve()
    safe = (root.resolve() / "thanh-pham").resolve()
    if not base.is_relative_to(safe):
        raise EditError("khong-hop-le", "Đường dẫn video không an toàn.")
    return base, base / "work"


def _json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def _read_stashed_fixes(work: Path):
    try:
        data = json.loads((work / "chu-cat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("muc"), list):
        return []
    return [row for row in data["muc"] if isinstance(row, dict) and isinstance(row.get("tu"), list)
            and isinstance(row.get("thanh"), str)]


def _digest(work: Path):
    h = hashlib.sha256()
    for name in ("edit_plan.json", "transcript.json"):
        path = work / name
        h.update(name.encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def _number_markers(text: str) -> list[str]:
    tokens = [unicodedata.normalize("NFC", token.lower()).strip(".,!?;:()[]\"'“”")
              for token in text.split()]
    result = [token for i, token in enumerate(tokens) if "%" in token or re.search(r"\d", token) or
              (token in _NUMBER_WORDS and not (token == "trăm" and i and tokens[i - 1] == "phần"))]
    result.extend("phần trăm" for i in range(len(tokens) - 1) if tokens[i:i+2] == ["phần", "trăm"])
    result.extend("không" for i, token in enumerate(tokens) if token == "không" and
                  ((i and (tokens[i-1] in _NUMBER_WORDS or re.search(r"\d", tokens[i-1]))) or
                   (i+1 < len(tokens) and (tokens[i+1] in _NUMBER_WORDS or re.search(r"\d", tokens[i+1])))))
    return result


def _contiguous(ids, by_id, sentence_map):
    result = []
    for sentence in sentence_map.values():
        ordered = [wid for wid in sentence.word_ids if wid in by_id]
        positions = [i for i, wid in enumerate(ordered) if wid in ids]
        runs = []
        for i in positions:
            if not runs or i > runs[-1][-1] + 1: runs.append([i])
            else: runs[-1].append(i)
        for run in runs:
            anchor = from_word_ids(sentence.id, ordered[run[0]:run[-1] + 1], sentence_map, by_id)
            if anchor: result.append(anchor)
    return result


def xem(slug: str, work: Path, style_override: str | None = None):
    plan_path, transcript_path = work / "edit_plan.json", work / "transcript.json"
    plan = EditPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
    style_name = style_override or plan.style
    words = [Word.model_validate(row) for row in json.loads(transcript_path.read_text(encoding="utf-8"))]
    sentences = [Sentence.model_validate(row) for row in json.loads((work / "sentences.json").read_text(encoding="utf-8"))]
    smap, by_id = {s.id: s for s in sentences}, {w.id: w for w in words}
    root = work.parents[2]
    from kvai.config import load_config
    from kvai.dna import build as dna_build
    cfg = load_config(root)
    dna = dna_build.load_dna(style_name, root)
    catalog = None
    product = _json(work / "pipeline.json", {}).get("san_pham")
    if product:
        from kvai.broll import catalog as broll_catalog
        catalog = broll_catalog.load(product, cfg)
    current = resolve(plan, sentences, words, dna, root / "assets" / "music", catalog=catalog)
    current_fixes = {ids[0]: (ids, text) for ids, text in current.fixes}
    kept_plan = current
    old_plan_path = work / "resolved_plan.json"
    old = _json(old_plan_path, None)
    rendered = bool(old and ((work.parent / f"{slug}__{style_name}.mp4").is_file() or
                             (work.parent / "goi-dang" / "video-9x16.mp4").is_file()))
    archive_journal = _json(work.parent / ".ban-truoc" / "so.json", None)
    if archive_journal:
        archived = work.parent / ".ban-truoc" / "du-lieu" / "work" / "resolved_plan.json"
        archived_video = work.parent / ".ban-truoc" / "du-lieu" / f"{slug}__{style_name}.mp4"
        if archived.is_file():
            old = _json(archived, old)
            rendered = rendered or archived_video.is_file() or (
                work.parent / ".ban-truoc" / "du-lieu" / "goi-dang" / "video-9x16.mp4").is_file()
    old_removed = set(old.get("removed", [])) if old else set()
    old_fixes = {row[0][0]: (row[0], row[1]) for row in old.get("fixes", [])} if old else {}
    stashed_fixes = _read_stashed_fixes(work)
    max_chunk = max(1, round(dna.caption.words_per_chunk.median))
    groups = []
    for sentence in sentences:
        ordered = [by_id[i] for i in sentence.word_ids if i in by_id]
        # Keep caption groups bounded using the same chunker as the rendered subtitles.
        from kvai.timeline.captions import chunk
        items, ids_for_item = [], []
        for word in ordered:
            if word.id in current.removed: continue
            if word.id in current_fixes and current_fixes[word.id][0][0] == word.id:
                ids, text = current_fixes[word.id]
                merged = by_id[ids[0]].model_copy(update={"start": min(by_id[i].start for i in ids), "end": max(by_id[i].end for i in ids)})
                items.append((merged, text, False)); ids_for_item.append(ids)
            elif any(word.id in ids for ids, _ in current.fixes):
                continue
            else:
                items.append((word, word.text, False)); ids_for_item.append([word.id])
        # Keep source-word indices aligned while chunking; the font is part of the active DNA.
        font = Path(dna.caption.font_file)
        chunks = chunk([(w, text, hi) for w, text, hi in items], dna.caption, font) if items else []
        cursor = 0
        for chunk_lines in chunks:
            count = sum(map(len, chunk_lines)); first_item = cursor
            cluster_ids = [wid for ids in ids_for_item[cursor:cursor + count] for wid in ids]; cursor += count
            source = [by_id[i] for i in cluster_ids]
            text = " ".join(item[1] for item in items[first_item:cursor])
            originals = " ".join(w.text for w in source)
            fixed_ids = {wid for ids, _ in current.fixes for wid in ids}
            low = []
            shown_index = 0
            for item, ids in zip(items[first_item:cursor], ids_for_item[first_item:cursor]):
                token_count = len(item[1].split())
                if token_count == len(ids):
                    low.extend(shown_index + i for i, wid in enumerate(ids)
                               if by_id[wid].prob < .7 and wid not in fixed_ids)
                shown_index += token_count
            groups.append({"tu": cluster_ids, "chu": text, "goc": originals,
                           "bat_dau": min(w.start for w in source), "ket_thuc": max(w.end for w in source),
                           "bo": False, "nghi": low, "gan": []})
        # Removed words are shown in consecutive source runs, with the same word ceiling.
        remove_ids = [w.id for w in ordered if w.id in current.removed]
        for run in _runs(remove_ids, ordered):
            for offset in range(0, len(run), max_chunk):
                part = run[offset:offset + max_chunk]; source = [by_id[i] for i in part]
                restored_text = None
                for saved in stashed_fixes:
                    saved_ids = saved.get("tu", [])
                    if saved_ids and saved_ids[0] in part and set(saved_ids) <= set(part):
                        if restored_text is None: restored_text = {}
                        restored_text[saved_ids[0]] = (saved_ids, saved.get("thanh", ""))
                shown = _display_for_ids(part, by_id, [
                    (ids, text) for ids, text in restored_text.values()
                ]) if restored_text else " ".join(w.text for w in source)
                groups.append({"tu": part, "chu": shown, "goc": " ".join(w.text for w in source),
                               "bat_dau": source[0].start, "ket_thuc": source[-1].end, "bo": True, "nghi": [], "gan": []})
    groups.sort(key=lambda row: (row["bat_dau"], row["ket_thuc"]))
    used_ids = {i for row in groups for i in row["tu"]}
    for row in groups:
        row["ma"] = "-".join(map(str, row["tu"]))
        old_removed_here = bool(set(row["tu"]) <= old_removed)
        expected = []
        consumed_old = set()
        for wid in row["tu"]:
            if wid in old_removed: continue
            if wid in old_fixes:
                fix_ids, fix_text = old_fixes[wid]
                expected.append(fix_text); consumed_old.update(fix_ids)
            elif wid not in consumed_old:
                expected.append(by_id[wid].text)
        row["doi"] = bool(rendered and (old_removed_here != row["bo"] or (not row["bo"] and row["chu"] != " ".join(expected))))
        for section, label in (("tu_khoa", "Từ khóa"), ("nhan", "Nhãn"), ("canh_phu", "Cảnh phụ")):
            for annotation in getattr(plan, section):
                ids = _find_anchor(annotation.cau, annotation.tu, annotation.lan, smap, by_id) or []
                if set(ids) & set(row["tu"]):
                    if section == "canh_phu":
                        scene = next((s for s in (catalog.scenes if catalog else []) if s.id == annotation.canh), None)
                        description = f"Cảnh sản phẩm “{scene.mo_ta}”" if scene and scene.mo_ta else "Cảnh sản phẩm"
                    elif section == "tu_khoa":
                        description = f"Chữ tô màu “{annotation.tu}”"
                    else:
                        ids_text = _find_anchor(annotation.cau, annotation.tu, annotation.lan, smap, by_id) or []
                        phrase = " ".join(by_id[i].text for i in ids_text)
                        description = f"Chữ được nhấn “{phrase}”"
                    if description not in row["gan"]: row["gan"].append(description)
    changed = sum(row["doi"] for row in groups) if rendered else 0
    duration = max((w.end for w in words), default=0)
    return {"ok": True, "slug": slug, "phien_ban": _digest(work), "da_dung": rendered,
            "cho_dung": changed, "thoi_luong": duration, "cum": groups}


def _runs(ids, ordered):
    selected = set(ids); result=[]; run=[]
    for word in ordered:
        if word.id in selected:
            if run and word.id != run[-1] + 1: result.append(run); run=[]
            run.append(word.id)
        elif run: result.append(run); run=[]
    if run: result.append(run)
    return result


def _tao_muc_sua(don_vi, chu_moi):
    """Create localized fixes from (word ids, displayed words) editing units."""
    units = [(list(ids), list(words)) for ids, words in don_vi]
    old = [word for _, words in units for word in words]
    new = " ".join(chu_moi.split()).split()
    if not old or not new:
        return []
    offsets = []
    cursor = 0
    for ids, words in units:
        offsets.append((cursor, cursor + len(words), ids))
        cursor += len(words)
    opcodes = difflib.SequenceMatcher(a=old, b=new, autojunk=False).get_opcodes()
    regions = []
    for op, i1, i2, j1, j2 in opcodes:
        if op == "equal":
            continue
        touched = [index for index, (start, end, _) in enumerate(offsets)
                   if start < i2 and end > i1]
        if touched:
            first, last = min(touched), max(touched)
        else:
            boundary = i1
            neighbor = next((i for i, (start, end, _) in enumerate(offsets)
                             if start <= boundary < end), None)
            if neighbor is None:
                neighbor = len(offsets) - 1
            first = last = neighbor
        if op == "insert":
            prior = next((index for index, (start, end, _) in enumerate(offsets) if start < i1 <= end), None)
            if prior is None:
                prior = next((index for index, (start, _, _) in enumerate(offsets) if start == i1), None)
            first = last = prior if prior is not None else len(offsets) - 1
        elif op == "delete":
            if first > 0:
                first -= 1
            elif last + 1 < len(offsets):
                last += 1
        lo, hi = offsets[first][0], offsets[last][1]
        regions.append([lo, hi])
    if not regions:
        return []
    regions.sort()
    merged = []
    for lo, hi in regions:
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])

    def boundary_map(position, side):
        candidates = []
        for op, i1, i2, j1, j2 in opcodes:
            if op == "equal" and i1 <= position <= i2:
                candidates.append(j1 + position - i1)
            elif op != "equal":
                if i1 == i2 == position:
                    candidates.append(j1 if side == "start" else j2)
                elif position == i1:
                    candidates.append(j1)
                elif position == i2:
                    candidates.append(j2)
                elif i1 < position < i2:
                    candidates.append(j1 if side == "start" else j2)
        if not candidates:
            return len(new) if position >= len(old) else 0
        return min(candidates) if side == "start" else max(candidates)

    result = []
    for lo, hi in merged:
        while True:
            start, end = boundary_map(lo, "start"), boundary_map(hi, "end")
            if start < end:
                break
            unit_index = next((i for i, (a, b, _) in enumerate(offsets) if a <= lo < b), None)
            if unit_index is None or len(units) == 1:
                return []
            if unit_index > 0:
                lo = offsets[unit_index - 1][0]
            else:
                hi = offsets[unit_index + 1][1]
        selected = [wid for a, b, ids in offsets if a < hi and b > lo for wid in ids]
        replacement = " ".join(new[start:end])
        source = " ".join(word for ids, words in units if set(ids) & set(selected) for word in words)
        if replacement != source:
            result.append((selected, replacement))
    return result


def _display_for_ids(ids, original, fixes):
    ids = list(ids)
    by_first = {fix_ids[0]: (fix_ids, text) for fix_ids, text in fixes if fix_ids}
    result = []
    cursor = 0
    while cursor < len(ids):
        row = by_first.get(ids[cursor])
        if row and ids[cursor:cursor + len(row[0])] == row[0]:
            result.append(row[1])
            cursor += len(row[0])
        else:
            value = original[ids[cursor]]
            result.append(value.text if hasattr(value, "text") else value)
            cursor += 1
    return " ".join(result)


def _annotation_description(section, annotation, sentence_map, by_id, catalog=None):
    if section == "canh_phu":
        scene = next((s for s in (catalog.scenes if catalog else []) if s.id == annotation.canh), None)
        return f"Cảnh sản phẩm “{scene.mo_ta}”" if scene and scene.mo_ta else "Cảnh sản phẩm"
    ids = _find_anchor(annotation.cau, annotation.tu, annotation.lan, sentence_map, by_id) or []
    phrase = " ".join(by_id[i].text for i in ids)
    if section == "tu_khoa": return f"Chữ tô màu “{phrase}”"
    return f"Chữ được nhấn “{phrase}”"


def _scene_error_matches(scene_id: str, message: str) -> bool:
    return bool(re.search(rf"(?<![A-Za-z0-9_-]){re.escape(scene_id)}(?![A-Za-z0-9_-])", message))


def luu(slug: str, work: Path, payload: dict, style_override: str | None = None):
    view = xem(slug, work, style_override)
    if not isinstance(payload, dict) or type(payload.get("version")) is not int or payload.get("version") != 1:
        raise EditError("khong-hop-le", "Dữ liệu sửa chữ không đúng định dạng.")
    if payload.get("phien_ban") != view["phien_ban"]:
        raise EditError("da-doi", "Nội dung vừa được sửa ở nơi khác. Đóng rồi mở lại để xem bản mới.")
    requested = payload.get("doi")
    if not isinstance(requested, list): raise EditError("khong-hop-le", "Danh sách thay đổi không hợp lệ.")
    if "dong_y_go" in payload and not isinstance(payload["dong_y_go"], bool):
        raise EditError("khong-hop-le", "Lựa chọn xác nhận chưa đúng.")
    approved_rows = payload.get("so_dung", [])
    if not isinstance(approved_rows, list) or any(not isinstance(row, list) or not row or
            any(type(wid) is not int for wid in row) for row in approved_rows):
        raise EditError("khong-hop-le", "Danh sách xác nhận con số không hợp lệ.")
    groups = {tuple(row["tu"]): row for row in view["cum"]}
    seen_groups = set(); seen_words = set()
    for change in requested:
        if not isinstance(change, dict) or not isinstance(change.get("tu"), list) or not change["tu"] or \
                any(type(wid) is not int for wid in change["tu"]):
            raise EditError("khong-hop-le", "Đoạn chữ không đúng định dạng.")
        key = tuple(change["tu"])
        if key not in groups or key in seen_groups or seen_words.intersection(key):
            raise EditError("khong-hop-le", "Đoạn chữ không còn khớp bản đang xem.")
        seen_groups.add(key); seen_words.update(key)
        if "chu" in change and not isinstance(change["chu"], str):
            raise EditError("khong-hop-le", "Chữ sửa phải là văn bản.")
        if "bo" in change and not isinstance(change["bo"], bool):
            raise EditError("khong-hop-le", "Trạng thái bỏ đoạn chưa đúng.")
        if change.get("bo") is True and "chu" in change:
            raise EditError("khong-hop-le", "Đoạn đã bỏ không thể đồng thời có chữ sửa.")
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    words = [Word.model_validate(row) for row in json.loads((work / "transcript.json").read_text(encoding="utf-8"))]
    sentences = [Sentence.model_validate(row) for row in json.loads((work / "sentences.json").read_text(encoding="utf-8"))]
    smap, by_id = {s.id: s for s in sentences}, {w.id: w for w in words}
    wanted_remove = set(); fixes = []; changed_numbers = []; touched_ids = set()
    approved_numbers = {tuple(row) for row in approved_rows}
    for change in requested:
        ids = list(change["tu"]); shown = groups[tuple(ids)]
        if change.get("bo") is True: touched_ids.update(ids); wanted_remove.update(ids); continue
        if change.get("bo") not in (None, False): raise EditError("khong-hop-le", "Trạng thái đoạn chữ không hợp lệ.")
        if "chu" not in change: continue
        text = " ".join(str(change["chu"]).split())
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Cc")
        text = unicodedata.normalize("NFC", text)
        if not text: raise EditError("khong-hop-le", "Không để trống phụ đề. Muốn bỏ đoạn này thì bấm Bỏ.")
        if len(text) > 200 or any(ch in text for ch in "{}\\`"): raise EditError("khong-hop-le", "Chữ sửa không hợp lệ hoặc quá dài.")
        if text == shown["chu"]: continue
        if text != shown["chu"]:
            existing_rows = []
            for fix in plan.sua_chu:
                fix_ids = _find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or []
                if set(fix_ids) <= set(ids): existing_rows.append((fix_ids, fix))
            already_approved = any(fix.doi_so for _, fix in existing_rows) and \
                _number_markers(shown["chu"]) == _number_markers(text)
            if _number_markers(shown["chu"]) != _number_markers(text) and tuple(ids) not in approved_numbers and not already_approved:
                changed_numbers.append({"tu": ids, "cu": shown["goc"], "moi": text})
            sentence_id = next(s.id for s in sentences if set(ids) <= set(s.word_ids))
            if text == shown["goc"]:
                touched_ids.update(ids)
                replacements = []
            else:
                units = []
                cursor = 0
                while cursor < len(ids):
                    fix_row = next(((fix_ids, fix) for fix_ids, fix in existing_rows
                                    if fix_ids and fix_ids[0] == ids[cursor]), None)
                    if fix_row:
                        fix_ids, fix = fix_row
                        units.append((ids[cursor:cursor + len(fix_ids)], fix.thanh.split()))
                        cursor += len(fix_ids)
                    else:
                        units.append(([ids[cursor]], by_id[ids[cursor]].text.split()))
                        cursor += 1
                replacements = _tao_muc_sua(units, text)
            for selection, replacement in replacements:
                selected_ids = [selection] if isinstance(selection, int) else list(selection)
                touched_ids.update(selected_ids)
                anchor = from_word_ids(sentence_id, selected_ids, smap, by_id)
                unit_positions = [{wid: index for wid in unit_ids} for index, (unit_ids, _) in enumerate(units)]
                while anchor is None:
                    selected_positions = [position[wid] for position in unit_positions for wid in selected_ids if wid in position]
                    if not selected_positions:
                        break
                    first_unit, last_unit = min(selected_positions), max(selected_positions)
                    if first_unit > 0:
                        neighbor_ids, neighbor_words = units[first_unit - 1]
                        selected_ids = [*neighbor_ids, *selected_ids]
                        replacement = " ".join([*neighbor_words, replacement])
                    elif last_unit + 1 < len(units):
                        neighbor_ids, neighbor_words = units[last_unit + 1]
                        selected_ids = [*selected_ids, *neighbor_ids]
                        replacement = " ".join([replacement, *neighbor_words])
                    else:
                        break
                    touched_ids.update(selected_ids)
                    anchor = from_word_ids(sentence_id, selected_ids, smap, by_id)
                source_text = " ".join(by_id[i].text for i in selected_ids)
                if unicodedata.normalize("NFC", " ".join(replacement.split())) == unicodedata.normalize(
                        "NFC", " ".join(source_text.split())):
                    continue
                if anchor is None:
                    raise EditError("khong-hop-le", "Không áp dụng được thay đổi này. Chữ chưa được lưu.")
                if anchor.tu is None:
                    anchor = Anchor(cau=sentence_id, tu=" ".join(by_id[i].text for i in selected_ids), lan=1)
                fixes.append(CaptionFix(cau=anchor.cau, tu=anchor.tu, lan=anchor.lan, thanh=replacement,
                                        doi_so=tuple(ids) in approved_numbers or already_approved or
                                        _number_markers(shown["goc"]) != _number_markers(text)))
    existing_removed = set()
    for removal in plan.bo:
        ids = _find_anchor(removal.cau, removal.tu, removal.lan, smap, by_id) or []
        existing_removed.update(ids)
    final_removed = set(existing_removed)
    for change in requested:
        ids = set(change["tu"])
        if change.get("bo") is True: final_removed.update(ids)
        elif change.get("bo") is False: final_removed.difference_update(ids)
    if len(final_removed) >= len(words): raise EditError("khong-hop-le", "Không thể bỏ hết video.")
    next_plan = plan.model_copy(deep=True)
    old_fixes_for_stash = []
    for fix in plan.sua_chu:
        fix_ids = _find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or []
        if set(fix_ids) & final_removed:
            old_fixes_for_stash.append({"tu": fix_ids, "thanh": fix.thanh, "doi_so": fix.doi_so})
    next_plan.sua_chu = [fix for fix in plan.sua_chu if not set(_find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or []) & (touched_ids | final_removed)] + fixes
    stash_data = {"version": 1, "muc": _read_stashed_fixes(work)}
    if not isinstance(stash_data, dict) or stash_data.get("version") != 1 or not isinstance(stash_data.get("muc"), list):
        stash_data = {"version": 1, "muc": []}
    stash_by_ids = {tuple(row.get("tu", [])): row for row in stash_data["muc"] if isinstance(row, dict)}
    for row in old_fixes_for_stash:
        stash_by_ids[tuple(row["tu"])] = row
    restored_ids = set().union(*(set(change["tu"]) for change in requested if change.get("bo") is False)) if any(change.get("bo") is False for change in requested) else set()
    for key, row in list(stash_by_ids.items()):
        selected = list(key)
        if selected and set(selected) <= restored_ids and not any(
                set(_find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or []) & set(selected) for fix in next_plan.sua_chu):
            sentence_id = next(s.id for s in sentences if set(selected) <= set(s.word_ids))
            anchor = from_word_ids(sentence_id, selected, smap, by_id)
            if anchor:
                next_plan.sua_chu.append(CaptionFix(cau=anchor.cau, tu=anchor.tu, lan=anchor.lan,
                                                     thanh=row.get("thanh", ""), doi_so=bool(row.get("doi_so"))))
                stash_by_ids.pop(key)
    stash_data = {"version": 1, "muc": list(stash_by_ids.values())}
    preserved_removals = []
    covered = set()
    for rem in plan.bo:
        ids = set(_find_anchor(rem.cau, rem.tu, rem.lan, smap, by_id) or [])
        if not ids & touched_ids and ids <= final_removed:
            preserved_removals.append(rem); covered.update(ids)
    next_plan.bo = preserved_removals
    next_plan.bo.extend(Removal(cau=anchor.cau, tu=anchor.tu, lan=anchor.lan, ly_do="khac", ghi_chu="Xưởng")
                        for anchor in _contiguous(final_removed - covered, by_id, smap))
    next_plan.tu_khoa = [a for a in plan.tu_khoa if not set(_find_anchor(a.cau, a.tu, a.lan, smap, by_id) or []) & final_removed]
    next_plan.nhan = [a for a in plan.nhan if not set(_find_anchor(a.cau, a.tu, a.lan, smap, by_id) or []) & final_removed]
    next_plan.canh_phu = [a for a in plan.canh_phu if not set(_find_anchor(a.cau, a.tu, a.lan, smap, by_id) or []) & final_removed]
    resolve_plan = next_plan
    if changed_numbers:
        resolve_plan = next_plan.model_copy(deep=True)
        resolve_plan.canh_phu = next_plan.canh_phu  # cùng danh sách: gỡ cảnh vướng ở vòng thử bên dưới
        changed_ids = {wid for row in changed_numbers for wid in row["tu"]}
        resolve_plan.sua_chu = [fix.model_copy(update={"doi_so": True})
                                if set(_find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or []) & changed_ids
                                else fix for fix in resolve_plan.sua_chu]
    from kvai.config import load_config
    from kvai.dna import build as dna_build
    root = work.parents[2]; cfg = load_config(root)
    product = _json(work / "pipeline.json", {}).get("san_pham")
    catalog = None
    if product:
        from kvai.broll import catalog as broll_catalog
        catalog = broll_catalog.load(product, cfg)
    removed_annotations = []
    for section, label in (("canh_phu", "Cảnh sản phẩm"), ("nhan", "Nhãn"), ("tu_khoa", "Từ khóa")):
        for annotation in getattr(plan, section):
            if set(_find_anchor(annotation.cau, annotation.tu, annotation.lan, smap, by_id) or []) & final_removed:
                name = _annotation_description(section, annotation, smap, by_id, catalog)
                removed_annotations.append(name)
    dna = dna_build.load_dna(next_plan.style, root)
    try:
        resolved_next = resolve(resolve_plan, sentences, words, dna, root / "assets" / "music", catalog)
    except PlanError as exc:
        print("; ".join(exc.errors), file=sys.stderr)
        raise EditError("khong-hop-le", "Không áp dụng được thay đổi này. Chữ chưa được lưu.") from exc
    removed_now = set(resolved_next.removed)
    for change in requested:
        ids = tuple(change["tu"]); shown = groups[ids]
        if change.get("bo") is True and not set(ids) <= removed_now:
            raise EditError("khong-hop-le", f"Không áp dụng được thay đổi ở đoạn “{shown['chu']}”.")
        if change.get("bo") is False and set(ids) <= removed_now:
            raise EditError("khong-hop-le", f"Không áp dụng được thay đổi ở đoạn “{shown['chu']}”.")
        if "chu" in change and unicodedata.normalize("NFC", " ".join(change["chu"].split())) != shown["chu"]:
            actual = _display_for_ids(ids, by_id, resolved_next.fixes)
            if actual != unicodedata.normalize("NFC", " ".join(change["chu"].split())):
                raise EditError("khong-hop-le", f"Không áp dụng được thay đổi ở đoạn “{shown['chu']}”.")
    removed_scenes = []
    if next_plan.canh_phu:
        from kvai import ffmpeg, media
        from kvai.models import ColorStats, FaceSample
        from kvai.timeline import build as timeline_build
        info = ffmpeg.probe(work / "source.mp4")
        video = next(stream for stream in info["streams"] if stream.get("codec_type") == "video")
        raw_color = ColorStats.model_validate_json((work / "raw_color.json").read_text(encoding="utf-8"))
        faces = [FaceSample.model_validate(row) for row in json.loads((work / "faces.json").read_text(encoding="utf-8"))]
        prep = SimpleNamespace(work=work, source=work / "source.mp4", voice_wav=work / "voice.wav",
                               words=words, sentences=sentences, faces=faces, raw_color=raw_color,
                               fps=float(Fraction(video.get("avg_frame_rate", "30/1"))),
                               width=media.display_size(video)[0], height=media.display_size(video)[1],
                               duration=float(info.get("format", {}).get("duration", 0)), san_pham=product)
        trial_cfg = copy.deepcopy(cfg)
        trial_cfg.params["color_face_floor"] = None
        for _ in range(len(next_plan.canh_phu)):
            try:
                resolved = resolve(resolve_plan, sentences, words, dna, root / "assets" / "music", catalog)
                timeline_build.build_timeline(prep, resolved, dna, trial_cfg, catalog=catalog)
                break
            except PlanError as exc:
                failed = next((pick for pick in next_plan.canh_phu if any(
                    _scene_error_matches(pick.canh, message) for message in exc.errors)), None)
                if failed is None: raise
                removed_scenes.append(_annotation_description("canh_phu", failed, smap, by_id, catalog))
                next_plan.canh_phu.remove(failed)
                resolve(resolve_plan, sentences, words, dna, root / "assets" / "music", catalog)
    all_to_remove = list(dict.fromkeys([*removed_annotations, *removed_scenes]))
    if changed_numbers or (all_to_remove and not payload.get("dong_y_go")):
        raise EditError("can-xac-nhan", "Cần xác nhận thay đổi trước khi lưu.", so=changed_numbers, go=all_to_remove)
    if not restored_ids:
        _atomic(work / "chu-cat.json", stash_data)
    backup = work / "ban-luu"; backup.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base_stamp = stamp; suffix = 1
    while (backup / f"edit_plan.{stamp}.json").exists():
        stamp = f"{base_stamp}-{suffix:02d}"; suffix += 1
    (backup / f"edit_plan.{stamp}.json").write_bytes((work / "edit_plan.json").read_bytes())
    versions = sorted(backup.glob("edit_plan.*.json"), key=lambda p: p.name, reverse=True)
    for old in versions[20:]: old.unlink(missing_ok=True)
    tmp = work / "edit_plan.json.tmp"; tmp.write_text(next_plan.model_dump_json(indent=2) + "\n", encoding="utf-8"); tmp.replace(work / "edit_plan.json")
    if restored_ids:
        _atomic(work / "chu-cat.json", stash_data)
    result = xem(slug, work, style_override)
    _atomic(work / "sua-chu.json", {"version": 1, "cho_dung": result["cho_dung"], "luc": datetime.now().astimezone().isoformat(timespec="seconds")})
    result["da_go"] = all_to_remove
    return result


def _atomic(path: Path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("xem", "luu")); parser.add_argument("slug")
    parser.add_argument("--work-root", type=Path, default=Path.cwd()); parser.add_argument("--style")
    args = parser.parse_args(argv)
    try:
        _, work = _paths(args.slug, args.work_root)
        result = xem(args.slug, work, args.style) if args.action == "xem" else luu(args.slug, work, json.load(sys.stdin), args.style)
        _emit(result); return 0
    except EditError as exc:
        _emit({"ok": False, "loai": exc.kind, "thong_diep": exc.message, **exc.extra}); return 0
    except PlanError as exc:
        print("; ".join(exc.errors), file=sys.stderr)
        _emit({"ok": False, "loai": "khong-hop-le", "thong_diep": "Không áp dụng được thay đổi này. Chữ chưa được lưu.",
               "loi": [{"thong_diep": "Không áp dụng được thay đổi này. Chữ chưa được lưu."} for _ in exc.errors]}); return 0
    except (ValueError, TypeError, KeyError) as exc:
        _emit({"ok": False, "loai": "khong-hop-le", "thong_diep": "Dữ liệu sửa chữ không đúng định dạng.",
               "loi": [{"thong_diep": "Dữ liệu sửa chữ không đúng định dạng."}]}); return 0
    except (OSError, RuntimeError) as exc:
        _emit({"ok": False, "loai": "loi", "thong_diep": "Không đọc được dữ liệu cần để sửa chữ. Kiểm tra rồi thử lại."})
        print(type(exc).__name__, file=sys.stderr); return 1
    except Exception as exc:
        _emit({"ok": False, "loai": "loi", "thong_diep": "Không xử lý được phần chữ. Hãy thử lại hoặc nhờ hỗ trợ."})
        print(type(exc).__name__, file=sys.stderr); return 1


def _emit(value):
    sys.stdout.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
