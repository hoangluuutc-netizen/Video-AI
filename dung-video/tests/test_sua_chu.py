import json
import subprocess
import sys
import shutil
from pathlib import Path

from kvai.models import EditPlan, Sentence, Word
from kvai.sua_chu import luu, xem


def _project(tmp_path, texts=("chào", "bạn", "350k"), split_at=None):
    root = tmp_path / "project"; dna = root / "dna" / "s" / "v1"; dna.mkdir(parents=True)
    shutil.copy(Path(__file__).parent / "fixtures" / "dna_min.json", dna / "style_dna.json")
    (root / "dna" / "s" / "current.txt").write_text("v1\n", encoding="utf-8")
    work = root / "thanh-pham" / "clip" / "work"; work.mkdir(parents=True)
    words = [Word(id=i, start=i * .4, end=i * .4 + .3, text=text, prob=.9) for i, text in enumerate(texts)]
    groups = [list(range(len(words)))] if split_at is None else [list(range(0, split_at)), list(range(split_at, len(words)))]
    sentences = [Sentence(id=i + 1, word_ids=ids, start=words[ids[0]].start, end=words[ids[-1]].end,
                          text=" ".join(words[j].text for j in ids)) for i, ids in enumerate(groups)]
    (work / "edit_plan.json").write_text(EditPlan(style="s").model_dump_json(), encoding="utf-8")
    (work / "transcript.json").write_text(__import__("json").dumps([w.model_dump() for w in words]), encoding="utf-8")
    (work / "sentences.json").write_text(__import__("json").dumps([sentence.model_dump() for sentence in sentences]), encoding="utf-8")
    (work / "source.mp4").write_bytes(b"fixture")
    return root, work


def test_cli_rejects_unsafe_slug_with_structured_json(tmp_path):
    proc = subprocess.run([sys.executable, "-m", "kvai.sua_chu", "xem", "../outside",
                           "--work-root", str(tmp_path)], capture_output=True, text=True,
                          encoding="utf-8", cwd=__import__("pathlib").Path(__file__).parents[1])
    assert proc.returncode == 0
    result = json.loads(proc.stdout)
    assert result["ok"] is False and result["loai"] == "khong-hop-le"
    assert "an toàn" in result["thong_diep"]


def test_view_contains_all_source_words_and_save_rejects_stale_revision(tmp_path):
    root, work = _project(tmp_path)
    view = xem("clip", work)
    assert [wid for row in view["cum"] for wid in row["tu"]] == [0, 1, 2]
    before = (work / "edit_plan.json").read_bytes()
    try:
        luu("clip", work, {"version": 1, "phien_ban": "stale", "doi": []})
    except Exception as exc:
        assert getattr(exc, "kind", None) == "da-doi"
    else:
        raise AssertionError("revision mismatch must not save")
    assert (work / "edit_plan.json").read_bytes() == before


def test_number_change_requires_explicit_confirmation_without_writing(tmp_path):
    _, work = _project(tmp_path)
    view = xem("clip", work)
    cluster = next(row for row in view["cum"] if 2 in row["tu"])
    before = (work / "edit_plan.json").read_bytes()
    try:
        luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                            "doi": [{"tu": cluster["tu"], "chu": "530k"}], "so_dung": []})
    except Exception as exc:
        assert getattr(exc, "kind", None) == "can-xac-nhan"
        assert exc.extra["so"]
    else:
        raise AssertionError("number change must ask for confirmation")
    assert (work / "edit_plan.json").read_bytes() == before


def test_valid_caption_edit_is_atomic_and_resolves(tmp_path):
    root, work = _project(tmp_path, ("chào", "bạn", "đẹp"))
    view = xem("clip", work)
    cluster = view["cum"][0]
    saved = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                "doi": [{"tu": cluster["tu"], "chu": "xin bạn đẹp"}], "so_dung": []})
    assert saved["ok"] is True
    assert (work / "ban-luu").is_dir()
    updated = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    assert [(fix.tu, fix.thanh) for fix in updated.sua_chu] == [("chào", "xin")]


def test_caption_edit_can_add_words_then_revert_to_original_without_fix(tmp_path):
    _, work = _project(tmp_path, ("chào", "bạn", "đẹp"))
    view = xem("clip", work); cluster = view["cum"][0]
    changed = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                 "doi": [{"tu": cluster["tu"], "chu": "xin bạn rất đẹp"}], "so_dung": []})
    current = next(row for row in changed["cum"] if row["tu"] == cluster["tu"])
    luu("clip", work, {"version": 1, "phien_ban": changed["phien_ban"],
                       "doi": [{"tu": cluster["tu"], "chu": "chào bạn đẹp"}], "so_dung": []})
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    assert plan.sua_chu == []


def test_approved_number_edit_saves_and_resolves(tmp_path):
    _, work = _project(tmp_path)
    view = xem("clip", work); cluster = next(row for row in view["cum"] if 2 in row["tu"])
    saved = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                "doi": [{"tu": cluster["tu"], "chu": "530k"}],
                                "so_dung": [cluster["tu"]]})
    assert saved["ok"] is True
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    assert plan.sua_chu[0].doi_so is True


def test_drop_sentence_then_restore_only_half_of_dropped_run(tmp_path):
    _, work = _project(tmp_path, ("mình", "đang", "giới", "thiệu", "chiếc", "ví", "rất", "đẹp"), split_at=6)
    view = xem("clip", work)
    first_sentence = [row for row in view["cum"] if set(row["tu"]) <= set(range(6))]
    assert len(first_sentence) >= 2
    changes = [{"tu": row["tu"], "bo": True} for row in first_sentence]
    saved = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"], "doi": changes,
                                "so_dung": [], "dong_y_go": False})
    removed_groups = [row for row in saved["cum"] if row["bo"] and set(row["tu"]) <= set(range(6))]
    assert len(removed_groups) >= 2
    restored = removed_groups[0]
    luu("clip", work, {"version": 1, "phien_ban": saved["phien_ban"],
                       "doi": [{"tu": restored["tu"], "bo": False}], "so_dung": [], "dong_y_go": False})
    final = xem("clip", work)
    assert any(set(row["tu"]) == set(restored["tu"]) and not row["bo"] for row in final["cum"])
    assert any(row["bo"] and set(row["tu"]) <= set(range(6)) for row in final["cum"])
