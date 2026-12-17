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
_NUMBER_WORDS = set("một mốt hai ba bốn tư năm lăm nhăm sáu bảy bẩy tám chín mười mươi trăm nghìn ngàn triệu tỷ tỉ rưỡi lẻ linh phần trăm".split())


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


def _digest(work: Path):
    h = hashlib.sha256()
    for name in ("edit_plan.json", "transcript.json"):
        path = work / name
        h.update(name.encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def _number_markers(text: str) -> list[str]:
    tokens = re.findall(r"\d+(?:[.,]\d+)*|%|[\wÀ-ỹ]+", text.lower(), flags=re.UNICODE)
    result = [token for token in tokens if re.search(r"\d", token) or token in _NUMBER_WORDS]
    result.extend("không" for i, token in enumerate(tokens) if token == "không" and
                  ((i and tokens[i-1] in _NUMBER_WORDS) or (i+1 < len(tokens) and tokens[i+1] in _NUMBER_WORDS)))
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
    old_removed = set(old.get("removed", [])) if old else set()
    old_fixes = {row[0][0]: (row[0], row[1]) for row in old.get("fixes", [])} if old else {}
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
            low = [i for i, word in enumerate(source) if word.prob < .7 and word.id not in fixed_ids]
            groups.append({"tu": cluster_ids, "chu": text, "goc": originals,
                           "bat_dau": min(w.start for w in source), "ket_thuc": max(w.end for w in source),
                           "bo": False, "nghi": low, "gan": []})
        # Removed words are shown in consecutive source runs, with the same word ceiling.
        remove_ids = [w.id for w in ordered if w.id in current.removed]
        for run in _runs(remove_ids, ordered):
            for offset in range(0, len(run), max_chunk):
                part = run[offset:offset + max_chunk]; source = [by_id[i] for i in part]
                groups.append({"tu": part, "chu": " ".join(w.text for w in source), "goc": " ".join(w.text for w in source),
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
                    else:
                        description = "Từ được nhấn" if section == "nhan" else label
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
        touched_ids.update(ids)
        if change.get("bo") is True: wanted_remove.update(ids); continue
        if change.get("bo") not in (None, False): raise EditError("khong-hop-le", "Trạng thái đoạn chữ không hợp lệ.")
        if "chu" not in change: continue
        text = " ".join(str(change["chu"]).split())
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Cc")
        if not text: raise EditError("khong-hop-le", "Không để trống phụ đề. Muốn bỏ đoạn này thì bấm Bỏ.")
        if len(text) > 200 or any(ch in text for ch in "{}\\`"): raise EditError("khong-hop-le", "Chữ sửa không hợp lệ hoặc quá dài.")
        if text != shown["chu"]:
            if _number_markers(shown["goc"]) != _number_markers(text) and tuple(ids) not in approved_numbers:
                changed_numbers.append({"tu": ids, "cu": shown["goc"], "moi": text})
            sentence_id = next(s.id for s in sentences if set(ids) <= set(s.word_ids))
            existing_ids = {wid for fix in plan.sua_chu for wid in (_find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or [])}
            old_tokens, new_tokens = shown["chu"].split(), text.split()
            if text == shown["goc"]:
                replacements = []
            elif len(old_tokens) == len(ids) and not (set(ids) & existing_ids):
                replacements = []
                for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=old_tokens, b=new_tokens, autojunk=False).get_opcodes():
                    if op == "equal": continue
                    if op == "insert":
                        neighbor = max(0, i1 - 1) if i1 else 0
                        merged = ([old_tokens[neighbor], *new_tokens[j1:j2]] if i1 else [*new_tokens[j1:j2], old_tokens[neighbor]])
                        replacements.append(([ids[neighbor]], " ".join(merged)))
                    elif op == "delete":
                        neighbor = i1 - 1 if i1 else i2
                        selected = ids[min(neighbor, i1):max(neighbor, i2 - 1) + 1]
                        replacements.append((selected, old_tokens[neighbor]))
                    else:
                        replacements.append((ids[i1:i2], " ".join(new_tokens[j1:j2])))
            else:
                replacements = [(ids, text)]
            for selection, replacement in replacements:
                selected_ids = [selection] if isinstance(selection, int) else selection
                anchor = from_word_ids(sentence_id, selected_ids, smap, by_id)
                if anchor is None: raise EditError("khong-hop-le", "Không thể neo chữ sửa vào câu gốc.")
                if anchor.tu is None:
                    anchor = Anchor(cau=sentence_id, tu=" ".join(by_id[i].text for i in selected_ids), lan=1)
                fixes.append(CaptionFix(cau=anchor.cau, tu=anchor.tu, lan=anchor.lan, thanh=replacement,
                                        doi_so=tuple(ids) in approved_numbers or _number_markers(shown["goc"]) != _number_markers(text)))
    if changed_numbers:
        raise EditError("can-xac-nhan", "Cần xác nhận thay đổi con số.", so=changed_numbers, go=[])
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
    next_plan.sua_chu = [fix for fix in plan.sua_chu if not set(_find_anchor(fix.cau, fix.tu, fix.lan, smap, by_id) or []) & touched_ids] + fixes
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
    removed_annotations = []
    for section, label in (("canh_phu", "Cảnh sản phẩm"), ("nhan", "Nhãn"), ("tu_khoa", "Từ khóa")):
        for annotation in getattr(plan, section):
            if set(_find_anchor(annotation.cau, annotation.tu, annotation.lan, smap, by_id) or []) & final_removed:
                name = f"{label} “{getattr(annotation, 'canh', getattr(annotation, 'nhan', annotation.tu))}”"
                removed_annotations.append(name)
    if removed_annotations and not payload.get("dong_y_go"):
        raise EditError("can-xac-nhan", "Cần xác nhận gỡ mục đang gắn với đoạn bị bỏ.", so=[], go=removed_annotations)
    from kvai.config import load_config
    from kvai.dna import build as dna_build
    root = work.parents[2]; cfg = load_config(root); dna = dna_build.load_dna(next_plan.style, root)
    product = _json(work / "pipeline.json", {}).get("san_pham")
    catalog = None
    if product:
        from kvai.broll import catalog as broll_catalog
        catalog = broll_catalog.load(product, cfg)
    resolve(next_plan, sentences, words, dna, root / "assets" / "music", catalog)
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
                resolved = resolve(next_plan, sentences, words, dna, root / "assets" / "music", catalog)
                timeline_build.build_timeline(prep, resolved, dna, trial_cfg, catalog=catalog)
                break
            except PlanError as exc:
                failed = next((pick for pick in next_plan.canh_phu if any(pick.canh in message for message in exc.errors)), None)
                if failed is None: raise
                removed_scenes.append(f"Cảnh sản phẩm “{failed.canh}”")
                next_plan.canh_phu.remove(failed)
                resolve(next_plan, sentences, words, dna, root / "assets" / "music", catalog)
    backup = work / "ban-luu"; backup.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base_stamp = stamp; suffix = 1
    while (backup / f"edit_plan.{stamp}.json").exists():
        stamp = f"{base_stamp}-{suffix:02d}"; suffix += 1
    (backup / f"edit_plan.{stamp}.json").write_bytes((work / "edit_plan.json").read_bytes())
    versions = sorted(backup.glob("edit_plan.*.json"), key=lambda p: p.name, reverse=True)
    for old in versions[20:]: old.unlink(missing_ok=True)
    tmp = work / "edit_plan.json.tmp"; tmp.write_text(next_plan.model_dump_json(indent=2) + "\n", encoding="utf-8"); tmp.replace(work / "edit_plan.json")
    result = xem(slug, work, style_override)
    _atomic(work / "sua-chu.json", {"version": 1, "cho_dung": result["cho_dung"], "luc": datetime.now().astimezone().isoformat(timespec="seconds")})
    result["da_go"] = [*removed_annotations, *removed_scenes]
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
        _emit({"ok": False, "loai": "khong-hop-le", "loi": [{"thong_diep": error} for error in exc.errors]}); return 0
    except (ValueError, TypeError, KeyError) as exc:
        _emit({"ok": False, "loai": "khong-hop-le", "loi": [{"thong_diep": "Dữ liệu sửa chữ không đúng định dạng."}]}); return 0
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
