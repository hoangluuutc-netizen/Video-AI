import json

from kvai import pipeline


def test_run_stops_for_claude_then_continue_bad_plan_exit2(tmp_project):
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg) == 0
    (tmp_project.work / "edit_plan.json").write_text(
        '{"version":1,"style":"s","bo":[{"cau":999,"ly_do":"khac"}]}', encoding="utf-8")
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg, cont=True) == 2


def test_run_without_catalog_still_works(tmp_project):
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg, san_pham="khong-co") == 0
    assert not (tmp_project.work / "canh_phu.md").exists()


def test_run_continue_renders_video_and_qc_report(tmp_project):
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg) == 0
    (tmp_project.work / "edit_plan.json").write_text(
        json.dumps({"version": 1, "style": "s"}, ensure_ascii=False), encoding="utf-8")
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg, cont=True) == 0
    assert tmp_project.output.is_file()
    assert (tmp_project.work / "qc_report.md").is_file()

