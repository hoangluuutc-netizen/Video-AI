import hashlib
import json
import os
import threading
from pathlib import Path

import pytest

from kvai.config import Config
from kvai import tu_dong


def make_cfg(root):
    root.mkdir(parents=True, exist_ok=True)
    return Config(root=root, asr={}, denoise={}, faces={}, render={}, params={}, nhip_noi={},
                  tu_dong={"thu_muc": "dau-vao/tu-dong", "phong_cach": "thuong-mai", "chu_ky_s": .01,
                           "on_dinh_s": 0, "duoi": [".mp4", ".mov"]})


def test_scan_filters_temp_and_one_child(tmp_path):
    folder = tmp_path / "inputs"; (folder / "prod").mkdir(parents=True)
    for name in ("ok.MP4", ".hidden.mp4", "~$temp.mp4", "bad.part", "x.avi"):
        (folder / name).touch()
    (folder / "prod" / "child.mov").touch()
    assert {p.name for p in tu_dong._scan(folder, [".mp4", ".mov"])} == {"ok.MP4", "child.mov"}


def test_once_processes_without_touching_source_or_overwriting_plan(tmp_path, monkeypatch):
    project = tmp_path / "project"; cfg = make_cfg(project)
    inbox = tmp_path / "inbox"; (inbox / "prod").mkdir(parents=True)
    raw = inbox / "prod" / "hello.mp4"; raw.write_bytes(b"original")
    before = hashlib.sha256(raw.read_bytes()).hexdigest()
    (project / "kho-canh" / "prod").mkdir(parents=True)
    (project / "kho-canh" / "prod" / "danh-muc.json").write_text("{}", encoding="utf-8")
    work = tmp_path / "isolated"
    slug = "hello"
    plan = work / "thanh-pham" / slug / "work" / "edit_plan.json"
    plan.parent.mkdir(parents=True); plan.write_text("KEEP", encoding="utf-8")
    calls = []
    def fake_run(path, style, config, cont=False, **kwargs):
        calls.append(cont)
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: work / "thanh-pham" / slug / "goi-dang")
    rows = tu_dong.process_once(cfg, inbox, work, stable_s=0)
    assert calls == [False, True]
    assert rows[0]["trang_thai"] == "xong"
    assert rows[0]["san_pham"] == "prod"
    assert plan.read_text(encoding="utf-8") == "KEEP"
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == before
    assert raw.exists()


def test_lock_live_pid_exits_and_stale_pid_is_replaced(tmp_path, monkeypatch):
    lock = tmp_path / "lock"; lock.write_text("123", encoding="ascii")
    monkeypatch.setattr(tu_dong, "_alive", lambda pid: True)
    try:
        tu_dong._acquire(lock)
        assert False
    except RuntimeError as exc:
        assert "123" in str(exc)
    monkeypatch.setattr(tu_dong, "_alive", lambda pid: False)
    tu_dong._acquire(lock)
    assert lock.read_text(encoding="ascii") == str(os.getpid())


@pytest.mark.skipif(os.name != "nt", reason="Kiểm thử OpenProcess riêng cho Windows")
def test_windows_alive_uses_process_query_without_sending_ctrl_c(monkeypatch):
    monkeypatch.setattr(tu_dong.sys, "platform", "win32")
    assert tu_dong._alive(os.getpid()) is True
    assert tu_dong._alive(2**22 + 7) is False


def test_watch_holds_one_lock_for_its_lifetime(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    root = tmp_path / "work"
    entered, release = threading.Event(), threading.Event()

    def process(*args, **kwargs):
        assert kwargs["_lock_owned"] is True
        entered.set()
        assert release.wait(3)

    def stop(_seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(tu_dong, "process_once", process)
    monkeypatch.setattr(tu_dong.time, "sleep", stop)
    result = []
    thread = threading.Thread(target=lambda: result.append(tu_dong.watch(cfg, work_root=root)))
    thread.start()
    assert entered.wait(3)
    lock = root / "thanh-pham" / "_tu-dong" / ".khoa"
    assert lock.is_file()
    with pytest.raises(RuntimeError, match="đang chạy"):
        tu_dong._acquire(lock)
    release.set()
    thread.join(3)
    assert not thread.is_alive()
    assert result == [0]
    assert not lock.exists()


def test_watch_once_reports_busy_lock_and_returns_one(tmp_path, capsys):
    cfg = make_cfg(tmp_path / "project")
    root = tmp_path / "work"
    lock = root / "thanh-pham" / "_tu-dong" / ".khoa"
    tu_dong._acquire(lock)
    try:
        assert tu_dong.watch(cfg, once=True, work_root=root) == 1
        assert "đang chạy" in capsys.readouterr().out
    finally:
        lock.unlink(missing_ok=True)


def test_resolved_jobs_are_removed_before_stability_wait(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "clip.mp4"; raw.write_bytes(b"already done")
    stat = raw.stat()
    identity = f"clip.mp4|{stat.st_size}|{stat.st_mtime_ns}"
    job_id = hashlib.sha1(identity.encode("utf-8")).hexdigest()[:12]
    store = tmp_path / "work" / "thanh-pham" / "_tu-dong" / "so-viec.json"
    store.parent.mkdir(parents=True)
    store.write_text(json.dumps({"version": 1, "viec": [{"id": job_id, "trang_thai": "xong"}]}), encoding="utf-8")
    monkeypatch.setattr(tu_dong.time, "sleep", lambda *_: pytest.fail("đã xử lý thì không cần chờ ổn định"))
    rows = tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=10)
    assert rows[0]["trang_thai"] == "xong"


def test_repeat_is_skipped_and_changed_input_gets_new_job(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "clip.mp4"; raw.write_bytes(b"first")
    calls = []
    def fake_run(*args, **kwargs):
        cont = kwargs.get("cont")
        calls.append(cont)
        if not cont:
            plan_dir = kwargs["work_root"] / "thanh-pham" / "clip" / "work"
            plan_dir.mkdir(parents=True, exist_ok=True)
            (plan_dir / "edit_plan.draft.json").write_text("{}", encoding="utf-8")
        return 2 if cont else 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    work = tmp_path / "work"
    rows = tu_dong.process_once(cfg, inbox, work, stable_s=0)
    assert rows[0]["trang_thai"] == "loi"
    first_id = rows[0]["id"]
    tu_dong.process_once(cfg, inbox, work, stable_s=0)
    assert calls == [False, True]
    raw.write_bytes(b"changed content")
    rows = tu_dong.process_once(cfg, inbox, work, stable_s=0)
    assert len(rows) == 2 and rows[-1]["id"] != first_id
    assert calls == [False, True, False, True]


def test_pipeline_exception_is_recorded_and_does_not_escape(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); inbox = tmp_path / "inbox"; inbox.mkdir()
    (inbox / "clip.mp4").write_bytes(b"video")
    monkeypatch.setattr(tu_dong.pipeline, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("root failure\nsecond line")))
    rows = tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=0)
    assert rows[0]["trang_thai"] == "loi"
    assert rows[0]["thong_diep"] == "root failure"


def test_same_slug_from_different_source_is_rejected(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); inbox = tmp_path / "inbox"
    (inbox / "one").mkdir(parents=True); (inbox / "two").mkdir()
    (inbox / "one" / "clip.mp4").write_bytes(b"one")
    work = tmp_path / "work"
    meta = work / "thanh-pham" / "clip" / "work" / "pipeline.json"
    meta.parent.mkdir(parents=True)
    meta.write_text(json.dumps({"raw_path": str(inbox / "another.mp4")}), encoding="utf-8")
    rows = tu_dong.process_once(cfg, inbox, work, stable_s=0)
    assert rows[0]["trang_thai"] == "loi"
    assert "Trùng tên" in rows[0]["thong_diep"]


def test_single_pass_waits_for_full_stability_window(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "clip.mp4"; raw.write_bytes(b"first")
    now = [0.0]; sleeps = []
    def sleep(seconds):
        sleeps.append(seconds); now[0] += seconds
    monkeypatch.setattr(tu_dong.pipeline, "run", lambda *a, **k: 0)
    tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=2, clock=lambda: now[0], sleep=sleep)
    assert sum(sleeps) >= 2
