import pytest
import json
import subprocess
import sys
import shutil
from types import SimpleNamespace
from pathlib import Path

from kvai.models import Anchor, CaptionFix, EditPlan, Removal, Sentence, Word
from kvai.sua_chu import _annotation_description, _number_markers, _scene_error_matches, luu, xem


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


def test_unchanged_edit_preserves_existing_caption_fix_and_new_edit_is_local(tmp_path):
    _, work = _project(tmp_path, ("chào", "bạn", "đẹp"))
    view = xem("clip", work); group = view["cum"][0]
    first = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                "doi": [{"tu": group["tu"], "chu": "xin bạn đẹp"}], "so_dung": []})
    same = luu("clip", work, {"version": 1, "phien_ban": first["phien_ban"],
                              "doi": [{"tu": group["tu"], "chu": "xin bạn đẹp"}], "so_dung": []})
    assert EditPlan.model_validate_json((work / "edit_plan.json").read_text()).sua_chu[0].thanh == "xin"
    luu("clip", work, {"version": 1, "phien_ban": same["phien_ban"],
                       "doi": [{"tu": group["tu"], "chu": "xin ban đẹp"}], "so_dung": []})
    fixes = EditPlan.model_validate_json((work / "edit_plan.json").read_text()).sua_chu
    assert len(fixes) == 2 and {fix.thanh for fix in fixes} == {"xin", "ban"}


def test_number_markers_keep_whole_alphanumeric_and_percent_tokens():
    assert _number_markers("giảm 50% và giá 299k") == ["50%", "299k"]
    assert _number_markers("phần trăm") == ["phần trăm"]
    assert _number_markers("phần") == []


def test_previously_approved_number_stays_approved_when_value_is_unchanged(tmp_path):
    _, work = _project(tmp_path, ("giá", "350k"))
    view = xem("clip", work); group = view["cum"][0]
    first = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                "doi": [{"tu": group["tu"], "chu": "giá 530k"}], "so_dung": [group["tu"]]})
    second = luu("clip", work, {"version": 1, "phien_ban": first["phien_ban"],
                                 "doi": [{"tu": group["tu"], "chu": "giá 530K"}], "so_dung": []})
    assert second["ok"]
    assert all(fix.doi_so for fix in EditPlan.model_validate_json((work / "edit_plan.json").read_text()).sua_chu)


def test_uncertainty_indices_follow_display_text_after_collapsed_fix(tmp_path):
    _, work = _project(tmp_path, ("chào", "bạn", "đẹp"))
    words = json.loads((work / "transcript.json").read_text(encoding="utf-8")); words[2]["prob"] = .5
    (work / "transcript.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    plan.sua_chu = [CaptionFix(cau=1, tu="chào bạn", lan=1, thanh="xin")]
    (work / "edit_plan.json").write_text(plan.model_dump_json(), encoding="utf-8")
    view = xem("clip", work)
    assert view["cum"][0]["chu"] == "xin đẹp"
    assert view["cum"][0]["nghi"] == [1]


def test_view_uses_archived_resolved_plan_during_interrupted_rerender(tmp_path):
    _, work = _project(tmp_path, ("chào", "bạn", "đẹp"))
    plan = EditPlan(style="s", bo=[Removal(cau=1, tu="chào", lan=1, ly_do="khac")])
    (work / "edit_plan.json").write_text(plan.model_dump_json(), encoding="utf-8")
    archive_data = work.parent / ".ban-truoc" / "du-lieu"
    archived_work = archive_data / "work"; archived_work.mkdir(parents=True)
    (archive_data / "clip__s.mp4").write_bytes(b"old render")
    (work.parent / ".ban-truoc" / "so.json").write_text('{"version":1}', encoding="utf-8")
    (archived_work / "resolved_plan.json").write_text(
        '{"removed":[],"fixes":[],"keywords":[],"emphasis":[],"title":null,"music":null,"number_warnings":[],"broll":[]}',
        encoding="utf-8")
    view = xem("clip", work)
    assert view["da_dung"] is True and view["cho_dung"] == 1


def test_unanchorable_edit_region_expands_until_anchor_succeeds(tmp_path, monkeypatch):
    _, work = _project(tmp_path, ("xin", "moi", "ban"))
    view = xem("clip", work); group = view["cum"][0]
    import kvai.sua_chu as module
    actual_anchor = module.from_word_ids
    calls = []
    def anchor_after_expansion(cau, ids, sentences, words):
        calls.append(list(ids))
        return None if len(calls) == 1 else actual_anchor(cau, ids, sentences, words)
    monkeypatch.setattr(module, "from_word_ids", anchor_after_expansion)
    saved = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                 "doi": [{"tu": group["tu"], "chu": "xin moiZ ban"}], "so_dung": []})
    assert saved["cum"][0]["chu"] == "xin moiZ ban"
    assert len(calls) > 1 and len(calls[-1]) > len(calls[0])


def test_corrupt_stashed_caption_file_is_treated_as_empty(tmp_path):
    _, work = _project(tmp_path)
    (work / "chu-cat.json").write_text("broken", encoding="utf-8")
    view = xem("clip", work)
    assert view["ok"] is True
    saved = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                 "doi": [{"tu": view["cum"][0]["tu"], "chu": "xin bạn 350k"}], "so_dung": []})
    assert saved["ok"] is True


def test_scene_codes_match_as_whole_ids_and_descriptions_hide_internal_codes():
    assert _scene_error_matches("canh-1", "lỗi canh-1")
    assert not _scene_error_matches("canh-1", "lỗi canh-10")
    catalog = SimpleNamespace(scenes=[SimpleNamespace(id="canh-1", mo_ta="da thật")])
    assert _annotation_description("canh_phu", SimpleNamespace(canh="canh-1"), {}, {}, catalog) == "Cảnh sản phẩm “da thật”"


def test_number_and_removed_annotation_are_requested_in_one_confirmation(tmp_path):
    _, work = _project(tmp_path, ("giảm", "50%", "chào", "bạn"), split_at=2)
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    plan.nhan = [Anchor(cau=2, tu="chào", lan=1)]
    (work / "edit_plan.json").write_text(plan.model_dump_json(), encoding="utf-8")
    view = xem("clip", work); first, second = view["cum"]
    before = (work / "edit_plan.json").read_bytes()
    try:
        luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"], "doi": [
            {"tu": first["tu"], "chu": "giảm 51%"}, {"tu": second["tu"], "bo": True}
        ], "so_dung": [], "dong_y_go": False})
    except Exception as exc:
        assert getattr(exc, "kind", None) == "can-xac-nhan"
        assert exc.extra["so"] and exc.extra["go"]
    else:
        raise AssertionError("number and removed overlay must share confirmation")
    assert (work / "edit_plan.json").read_bytes() == before


def test_number_change_and_scene_spacing_conflict_share_one_confirmation(tmp_path, monkeypatch):
    from kvai import ffmpeg
    from kvai.broll import catalog as broll_catalog
    from kvai.models import BrollCatalog, BrollPick, BrollScene
    from kvai.plan.resolve import PlanError
    from kvai.timeline import build as timeline_build

    _, work = _project(tmp_path, ("giảm", "50%", "chào", "bạn", "da", "thật"), split_at=2)
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    plan.canh_phu = [BrollPick(cau=2, tu="chào", lan=1, canh="canh-1"), BrollPick(cau=2, tu="thật", lan=1, canh="canh-10")]
    (work / "edit_plan.json").write_text(plan.model_dump_json(), encoding="utf-8")
    (work / "pipeline.json").write_text(json.dumps({"san_pham": "vi"}), encoding="utf-8")
    (work / "faces.json").write_text("[]", encoding="utf-8")
    (work / "raw_color.json").write_text(json.dumps(dict.fromkeys(("yavg", "ylow", "yhigh", "satavg", "uavg", "vavg"), 1)), encoding="utf-8")
    scenes = [BrollScene(id=i, file="a.mp4", bat_dau=0, ket_thuc=1, fingerprint="x", mo_ta=m)
              for i, m in (("canh-1", "mặt trước"), ("canh-10", "khóa kéo"))]
    monkeypatch.setattr(broll_catalog, "load", lambda *a, **k: BrollCatalog(san_pham="vi", scenes=scenes))
    monkeypatch.setattr(ffmpeg, "probe", lambda *a, **k: {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "30/1"}], "format": {"duration": "3"}})

    def too_close(prep, resolved, *args, **kwargs):
        if len(resolved.broll) > 1:
            raise PlanError(["canh_phu C2 canh-10: khoảng cách cảnh phụ dưới 3 s"])

    monkeypatch.setattr(timeline_build, "build_timeline", too_close)
    view = xem("clip", work); first = view["cum"][0]; before = (work / "edit_plan.json").read_bytes()
    with pytest.raises(Exception) as caught:
        luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"], "so_dung": [], "dong_y_go": False,
                           "doi": [{"tu": first["tu"], "chu": first["chu"].replace("50%", "60%")}]})
    assert getattr(caught.value, "kind", None) == "can-xac-nhan"
    assert len(caught.value.extra["so"]) == 1 and caught.value.extra["go"] == ["Cảnh sản phẩm “khóa kéo”"]
    assert (work / "edit_plan.json").read_bytes() == before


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



@pytest.mark.parametrize("new_text", [
    "hot nh\u1ea5t m\u00f9a", "ph\u1ea9m hot nh\u1ea5t", "ph\u1ea9m hot m\u00f9a", "nh\u1ea5t m\u00f9a",
])
def test_delete_words_from_caption_cluster(tmp_path, new_text):
    _, work = _project(tmp_path, ("ph\u1ea9m", "hot", "nh\u1ea5t", "m\u00f9a"))
    view = xem("clip", work); cluster = view["cum"][0]
    result = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                  "doi": [{"tu": cluster["tu"], "chu": new_text}], "so_dung": []})
    assert result["ok"] and result["cum"][0]["chu"] == new_text


def test_overlapping_edit_keeps_prior_multiword_fix_and_checks_repeated_words_by_id(tmp_path):
    _, work = _project(tmp_path, ("\u0111\u00f3", "l\u00e0", "th\u1eddi", "trang"))
    view = xem("clip", work); group = view["cum"][0]
    first = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                 "doi": [{"tu": group["tu"], "chu": "\u0111\u00f3 l\u00e0 th\u1eddi trang n\u00e0y"}], "so_dung": []})
    second = luu("clip", work, {"version": 1, "phien_ban": first["phien_ban"],
                                  "doi": [{"tu": group["tu"], "chu": "\u0111\u00f3 l\u00e0 th\u1eddi trang n\u00e0yZ"}], "so_dung": []})
    assert second["cum"][0]["chu"] == "\u0111\u00f3 l\u00e0 th\u1eddi trang n\u00e0yZ"


@pytest.mark.parametrize("new_text", ["M\u1edbi ph\u1ea7n tr\u0103m c\u00e1c", "tr\u0103m ph\u1ea7n m\u1edbi c\u00e1c", "n\u00e0y tr\u0103m ph\u1ea7n tr\u0103m c\u00e1c"])
def test_repeated_tokens_are_applied_by_word_ids_not_replace(tmp_path, new_text):
    _, work = _project(tmp_path, ("tr\u0103m", "ph\u1ea7n", "tr\u0103m", "c\u00e1c"))
    view = xem("clip", work); group = view["cum"][0]
    result = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                  "doi": [{"tu": group["tu"], "chu": new_text}], "so_dung": [group["tu"]]})
    assert result["cum"][0]["chu"] == new_text


def test_number_confirmation_and_annotation_removal_are_combined_even_with_delete_confirmation(tmp_path):
    _, work = _project(tmp_path, ("gi\u1ea3m", "50%", "ch\u00e0o", "b\u1ea1n"), split_at=2)
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    plan.nhan = [Anchor(cau=2, tu="ch\u00e0o", lan=1)]
    (work / "edit_plan.json").write_text(plan.model_dump_json(), encoding="utf-8")
    view = xem("clip", work); number_group, annotated_group = view["cum"]
    with pytest.raises(Exception) as caught:
        luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"], "doi": [
            {"tu": number_group["tu"], "chu": "gi\u1ea3m 51%"}, {"tu": annotated_group["tu"], "bo": True}
        ], "so_dung": [], "dong_y_go": True})
    assert getattr(caught.value, "kind", None) == "can-xac-nhan"
    assert caught.value.extra["so"] and caught.value.extra["go"]


def test_removed_caption_fix_is_stashed_and_restored_for_preview_and_save(tmp_path):
    _, work = _project(tmp_path, ("b\u1ea3o", "v\u00e0", "r\u1ea5t", "cao", "nh\u01b0ng"))
    plan = EditPlan.model_validate_json((work / "edit_plan.json").read_text(encoding="utf-8"))
    plan.sua_chu = [CaptionFix(cau=1, tu="b\u1ea3o v\u00e0", lan=1, thanh="b\u1ea3o l\u00e0")]
    plan.bo = [Removal(cau=1, tu="r\u1ea5t cao", lan=1, ly_do="khac")]
    (work / "edit_plan.json").write_text(plan.model_dump_json(), encoding="utf-8")
    view = xem("clip", work); group = view["cum"][0]
    dropped = luu("clip", work, {"version": 1, "phien_ban": view["phien_ban"],
                                   "doi": [{"tu": group["tu"], "bo": True}], "so_dung": []})
    assert json.loads((work / "chu-cat.json").read_text(encoding="utf-8"))["muc"]
    removed_group = next(row for row in dropped["cum"] if row["bo"] and set(row["tu"]) <= {0, 1, 2, 3})
    assert "b\u1ea3o l\u00e0" in removed_group["chu"]
    restored = luu("clip", work, {"version": 1, "phien_ban": dropped["phien_ban"],
                                    "doi": [{"tu": removed_group["tu"], "bo": False}], "so_dung": []})
    assert "b\u1ea3o l\u00e0" in restored["cum"][0]["chu"]
    assert json.loads((work / "chu-cat.json").read_text(encoding="utf-8"))["muc"] == []


def test_main_plan_errors_have_a_top_level_vietnamese_message(tmp_path, monkeypatch, capsys):
    import io
    import kvai.sua_chu as module
    from kvai.plan.resolve import PlanError
    monkeypatch.setattr(module, "luu", lambda *a, **k: (_ for _ in ()).throw(PlanError(["bad"])))
    monkeypatch.setattr(module, "_paths", lambda slug, root: (root, root))
    monkeypatch.setattr(module.sys, "stdin", io.StringIO('{"version":1,"doi":[]}'))
    assert module.main(["luu", "clip", "--work-root", str(tmp_path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False and result["thong_diep"] == "Kh\u00f4ng \u00e1p d\u1ee5ng \u0111\u01b0\u1ee3c thay \u0111\u1ed5i n\u00e0y. Ch\u1eef ch\u01b0a \u0111\u01b0\u1ee3c l\u01b0u."
    assert result["loi"]
    monkeypatch.setattr(module, "luu", lambda *a, **k: (_ for _ in ()).throw(ValueError("bad")))
    assert module.main(["luu", "clip", "--work-root", str(tmp_path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False and result["thong_diep"] == "Dữ liệu sửa chữ không đúng định dạng."


def test_edit_regions_handle_insert_delete_merge_and_duplicate_tokens():
    from kvai.sua_chu import _tao_muc_sua
    original = "tr\u0103m ph\u1ea7n tr\u0103m c\u00e1c".split()
    cases = ["M\u1edbi ph\u1ea7n tr\u0103m c\u00e1c", "tr\u0103m m\u1edbi tr\u0103m c\u00e1c",
             "tr\u0103m ph\u1ea7n tr\u0103m m\u1edbi", "m\u1edbi c\u00e2u ho\u00e0n to\u00e0n",
             "n\u00e0y tr\u0103m ph\u1ea7n tr\u0103m c\u00e1c", "tr\u0103m ph\u1ea7n m\u1edbi tr\u0103m c\u00e1c",
             "tr\u0103m ph\u1ea7n tr\u0103m c\u00e1c nh\u00e9", "ph\u1ea7n tr\u0103m c\u00e1c",
             "tr\u0103m tr\u0103m c\u00e1c", "tr\u0103m ph\u1ea7n tr\u0103m",
             "tr\u0103m c\u00e1c", "tr\u0103mph\u1ea7n tr\u0103m c\u00e1c",
             "tr\u0103m tr\u0103m ph\u1ea7n tr\u0103m c\u00e1c", "m\u1edbi ph\u1ea7n tr\u0103m m\u1edbi"]

    def apply(units, edits):
        by_first = {ids[0]: (ids, text.split()) for ids, text in edits}
        covered = {wid for ids, _ in edits for wid in ids}
        out = []
        for ids, words in units:
            if ids[0] in by_first:
                out.extend(by_first[ids[0]][1])
            elif ids[0] not in covered:
                out.extend(words)
        return out

    for target in cases:
        units = [([i], [word]) for i, word in enumerate(original)]
        first = _tao_muc_sua(units, target)
        assert apply(units, first) == target.split()
        edited_units = []
        by_first = {ids[0]: (ids, text.split()) for ids, text in first}
        covered = {wid for ids, _ in first for wid in ids}
        for ids, words in units:
            if ids[0] in by_first: edited_units.append((ids, by_first[ids[0]][1]))
            elif ids[0] not in covered: edited_units.append((ids, words))
        edited = apply(edited_units, [])
        overlay = edited[:-1] + [edited[-1] + "Z"]
        second = _tao_muc_sua(edited_units, " ".join(overlay))
        assert apply(edited_units, second) == overlay
        reverted = _tao_muc_sua(edited_units, " ".join(original))
        assert apply(edited_units, reverted) == original


def test_four_sentence_edit_matrix_covers_existing_fixes_punctuation_and_reversion():
    from kvai.sua_chu import _tao_muc_sua
    clusters = [
        [([0], ["\u0111\u00f3"]), ([1], ["l\u00e0"]), ([2], ["th\u1eddi"]), ([3], ["trang", "n\u00e0y"])],
        [([4], ["m\u1ed9t"]), ([5, 6, 7], ["100%"]), ([8], ["c\u00e1c,"])],
        [([9], ["tr\u0103m"]), ([10], ["ph\u1ea7n"]), ([11], ["tr\u0103m"]), ([12], ["c\u00e1c"])],
        [([13], ["xin,"]), ([14], ["g\u1eedi"]), ([15], ["\u0111\u1ebfn"]), ([16], ["b\u1ea1n"])],
    ]
    original = {0: "\u0111\u00f3", 1: "l\u00e0", 2: "th\u1eddi", 3: "trang", 4: "m\u1ed9t",
                5: "tr\u0103m", 6: "ph\u1ea7n", 7: "tr\u0103m", 8: "c\u00e1c,", 9: "tr\u0103m",
                10: "ph\u1ea7n", 11: "tr\u0103m", 12: "c\u00e1c", 13: "xin,", 14: "g\u1eedi",
                15: "\u0111\u1ebfn", 16: "b\u1ea1n"}

    def render(units, edits):
        starts = {ids[0]: (ids, text.split()) for ids, text in edits}
        covered = {wid for ids, _ in edits for wid in ids}
        tokens = []
        for ids, words in units:
            if ids[0] in starts: tokens.extend(starts[ids[0]][1])
            elif ids[0] not in covered: tokens.extend(words)
        return tokens

    def reify(units, edits):
        starts = {ids[0]: (ids, text.split()) for ids, text in edits}
        covered = {wid for ids, _ in edits for wid in ids}
        result = []
        for ids, words in units:
            if ids[0] in starts: result.append((ids, starts[ids[0]][1]))
            elif ids[0] not in covered: result.append((ids, words))
        return result

    assert len(clusters) >= 4
    baseline_video = [[token for _, words in units for token in words] for units in clusters]
    for cluster_index, base_units in enumerate(clusters):
        shown = [token for _, words in base_units for token in words]
        targets = [["M\u1edbi", *shown[1:]], [*shown[:1], "M\u1edbi", *shown[2:]],
                   [*shown[:-1], "M\u1edbi"], ["M\u1edbi", "c\u00e2u", "ho\u00e0n", "to\u00e0n"],
                   ["n\u00e0y", *shown], [*shown[:2], "M\u1edbi", *shown[2:]],
                   [*shown, "nh\u00e9"], shown[1:], [shown[0], *shown[2:]], shown[:-1],
                   [*shown[:1], *shown[3:]], [shown[0] + shown[1], *shown[2:]],
                   [shown[0], shown[0], *shown[1:]], ["M\u1edbi", *shown[1:-1], "kh\u00e1c"]]
        assert len(targets) == 14
        for target in targets:
            first = _tao_muc_sua(base_units, " ".join(target))
            current_video = list(baseline_video)
            current_video[cluster_index] = render(base_units, first)
            assert current_video[cluster_index] == target
            assert all(current_video[i] == baseline_video[i] for i in range(len(clusters)) if i != cluster_index)
            edited_units = reify(base_units, first)
            edited = render(edited_units, [])
            overlay = [*edited[:-1], edited[-1] + "Z"]
            second = _tao_muc_sua(edited_units, " ".join(overlay))
            assert render(edited_units, second) == overlay
            overlaid_units = reify(edited_units, second)
            reverted = _tao_muc_sua(overlaid_units, " ".join(original[wid] for ids, _ in base_units for wid in ids))
            source_words = [original[wid] for ids, _ in base_units for wid in ids]
            current_video[cluster_index] = render(overlaid_units, reverted)
            assert current_video[cluster_index] == source_words
            assert all(current_video[i] == baseline_video[i] for i in range(len(clusters)) if i != cluster_index)
