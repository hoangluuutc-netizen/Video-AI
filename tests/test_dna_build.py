import pytest
import shutil

from kvai.dna import build


def test_finalize_requires_rules_and_font(tmp_path, measured_draft):
    with pytest.raises(ValueError, match="rules.md"):
        build.finalize("s", build_test_cfg(tmp_path))


def test_current_requires_approval(tmp_path):
    with pytest.raises(FileNotFoundError, match="chưa duyệt"):
        build.current("s", tmp_path)


def build_test_cfg(root):
    from kvai.config import load_config
    cfg = load_config()
    cfg.root = root
    return cfg


def test_finalize_copies_rules_and_builds_title_style(tmp_path, measured_draft):
    import json
    from pathlib import Path
    font = (Path.cwd() / "assets" / "fonts" / "BeVietnamPro-Bold.ttf").as_posix()
    (measured_draft / "claude_overrides.json").write_text(json.dumps({"font_file": font, "has_title": True}), encoding="utf-8")
    (measured_draft / "rules.md").write_text("- Tô màu giá và số.\n", encoding="utf-8")
    result = build.finalize("s", build_test_cfg(tmp_path))
    vdir = measured_draft.parent
    assert (vdir / "rules.md").read_text(encoding="utf-8") == "- Tô màu giá và số.\n"
    assert result.has_title and "Style: Title," in (vdir / "captions_base.ass").read_text(encoding="utf-8")


def test_draft_runs_without_asr_model(tmp_path, make_video, monkeypatch, cfg_with_root):
    from kvai import asr
    from kvai.measure import faces
    refs = tmp_path / "mau"
    refs.mkdir()
    shutil.copy(make_video(seconds=2.0), refs / "a.mp4")
    cfg = cfg_with_root(tmp_path)
    cfg.asr["model"] = ""
    monkeypatch.setattr(faces, "track", lambda *a, **k: [])
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được gọi ASR")))
    vdir = build.draft(refs, "s", cfg)
    assert (vdir / "draft" / "dna_measured.json").exists() and not (vdir / "draft" / "transcripts").exists()


def test_skillblock_lists_all_approved_styles(tmp_path, dna):
    # Có 3 phong cách; khối DNA trong SKILL.md trước chỉ ghi phong cách hoàn tất sau cùng.
    from kvai.dna import skillblock
    for style in ("toi-gian", "thuong-mai"):
        v = tmp_path / "dna" / style / "v1"; v.mkdir(parents=True)
        (v / "style_dna.json").write_text(dna.model_copy(update={"style": style}).model_dump_json(), encoding="utf-8")
        (tmp_path / "dna" / style / "current.txt").write_text("v1", encoding="utf-8")
    (tmp_path / "dna" / "nhap" / "v1").mkdir(parents=True)            # chưa duyệt → không liệt kê
    p = tmp_path / "SKILL.md"; p.write_text("a\n<!-- DNA:BAT-DAU -->\ncu\n<!-- DNA:KET-THUC -->\nb\n", encoding="utf-8")
    skillblock.update_all(p, tmp_path); first = p.read_text(encoding="utf-8"); skillblock.update_all(p, tmp_path)
    assert p.read_text(encoding="utf-8") == first
    assert "`toi-gian` v1" in first and "`thuong-mai` v1" in first and "nhap" not in first and "cu\n" not in first
