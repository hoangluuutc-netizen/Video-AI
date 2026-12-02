from pathlib import Path

from kvai import golden
from kvai.qc.score import ScoreItem, ScoreReport


def test_golden_detects_regression(golden_fixture):
    saved = golden_fixture.saved_metrics
    updated = {**saved, "pause": 0.40}
    result = golden.compare(saved, updated)
    assert not result.ok
    assert any("pause" in diff for diff in result.diffs)


def test_golden_tolerates_tiny_drift(golden_fixture):
    saved = golden_fixture.saved_metrics
    result = golden.compare(saved, {key: value * 1.02 for key, value in saved.items()})
    assert result.ok


def test_golden_missing_metric_is_regression(golden_fixture):
    saved = golden_fixture.saved_metrics
    result = golden.compare(saved, {key: value for key, value in saved.items() if key != "lufs"})
    assert not result.ok and any("lufs" in diff for diff in result.diffs)


def test_golden_flat_metrics(golden_fixture):
    report = ScoreReport(score=1.0, items=[
        ScoreItem(name="pause", value=0.25, band=None, ok=True),
        ScoreItem(name="shot_len_mo_dau", value=1.5, band=None, ok=True),
    ])
    assert golden.flat_metrics(report) == {"pause": 0.25, "shot_len_mo_dau": 1.5}


def test_golden_save_and_check_uses_isolated_workspace(tmp_path, cfg_with_root, monkeypatch):
    import json
    import shutil

    from kvai import pipeline

    cfg = cfg_with_root(tmp_path)
    version = tmp_path / "dna" / "s" / "v1"
    version.mkdir(parents=True)
    (version.parent / "current.txt").write_text("v1\n", encoding="utf-8")
    source = tmp_path / "speaker.mp4"
    source.write_bytes(b"raw-video")
    work = tmp_path / "thanh-pham" / "speaker" / "work"
    work.mkdir(parents=True)
    (work / "edit_plan.json").write_text('{"version":1,"style":"s"}', encoding="utf-8")
    transcript = [{"id": 0, "start": 0.1, "end": 0.4, "text": "chào", "prob": 0.9}]
    (work / "transcript.json").write_text(json.dumps(transcript), encoding="utf-8")
    (work / "pipeline.json").write_text(json.dumps({
        "raw_path": str(source), "raw_name": source.name, "san_pham": "vali",
    }), encoding="utf-8")
    metrics = {"pause": 0.25, "lufs": -14.0}
    (work / "score.json").write_text(json.dumps({
        "score": 1.0,
        "items": [{"name": key, "value": value, "band": {"p25": value, "median": value,
                                                              "p75": value}, "ok": True}
                   for key, value in metrics.items()],
    }), encoding="utf-8")

    golden_dir = golden.save("speaker", "s", cfg)
    assert (golden_dir / "source.mp4").read_bytes() == b"raw-video"
    assert json.loads((golden_dir / "metrics.json").read_text(encoding="utf-8")) == metrics
    assert json.loads((golden_dir / "transcript.json").read_text(encoding="utf-8")) == transcript
    assert json.loads((golden_dir / "meta.json").read_text(encoding="utf-8"))["san_pham"] == "vali"

    def fake_run(raw, style, passed_cfg, cont=False, preview=False, san_pham=None, work_root=None,
                 transcript=None):
        assert cont and Path(raw).name == "source.mp4" and style == "s"
        assert san_pham == "vali" and Path(work_root) == golden_dir / "work"
        assert Path(transcript) == golden_dir / "transcript.json"
        output_work = Path(work_root) / "thanh-pham" / "source" / "work"
        assert (output_work / "edit_plan.json").is_file()
        (output_work / "score.json").write_text(json.dumps({
            "items": [{"name": key, "value": value} for key, value in metrics.items()],
        }), encoding="utf-8")
        return 0

    monkeypatch.setattr(pipeline, "run", fake_run)
    result = golden.check("s", cfg)
    assert result.ok and result.diffs == []


def test_golden_check_on_tmp_project(tmp_project, monkeypatch):
    import json

    from kvai import pipeline

    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg) == 0
    (tmp_project.work / "edit_plan.json").write_text(
        json.dumps({"version": 1, "style": "s"}), encoding="utf-8")
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg, cont=True) == 0
    saved_dir = golden.save("synthetic", "s", tmp_project.cfg)
    from kvai import asr
    import pytest
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: pytest.fail("golden check gọi ASR"))
    result = golden.check("s", tmp_project.cfg)
    assert result.ok, result.diffs
    assert (saved_dir / "work" / "thanh-pham" / "source" / "work" / "score.json").is_file()


def test_golden_check_rejects_missing_transcript(tmp_path, cfg_with_root):
    import json
    import pytest

    cfg = cfg_with_root(tmp_path)
    version = tmp_path / "dna" / "s" / "v1"
    version.mkdir(parents=True)
    (version.parent / "current.txt").write_text("v1\n", encoding="utf-8")
    (version / "style_dna.json").write_text("{}", encoding="utf-8")
    golden_dir = version / "golden"
    golden_dir.mkdir()
    (golden_dir / "source.mp4").write_bytes(b"raw")
    (golden_dir / "edit_plan.json").write_text('{"version":1,"style":"s"}', encoding="utf-8")
    (golden_dir / "metrics.json").write_text(json.dumps({"pause": 0.2}), encoding="utf-8")
    (golden_dir / "meta.json").write_text(json.dumps({}), encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="lưu lại mẫu chuẩn"):
        golden.check("s", cfg)
