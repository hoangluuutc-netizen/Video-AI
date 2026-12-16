import hashlib
import json
import os
import threading
import time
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


def test_reused_pid_that_started_after_lock_is_not_considered_owner():
    assert tu_dong._process_started_before_lock(100.0, 101.0) is True
    assert tu_dong._process_started_before_lock(104.0, 101.0) is False
    assert tu_dong._process_started_before_lock(None, 101.0) is True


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


def test_sidecar_selects_style_per_video_and_keeps_original_name(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    for style in ("dien-anh", "toi-gian"):
        dna = cfg.root / "dna" / style
        dna.mkdir(parents=True); (dna / "current.txt").write_text("v1", encoding="utf-8")
    first = inbox / "one.mp4"; first.write_bytes(b"one")
    second = inbox / "hai.mp4"; second.write_bytes(b"two")
    (first.with_name(first.name + ".kvai.json")).write_text(
        json.dumps({"version": 1, "phong_cach": "dien-anh", "ten_goc": "Tên gốc.MP4", "unknown": 1}), encoding="utf-8")
    (second.with_name(second.name + ".kvai.json")).write_text(
        json.dumps({"version": 1, "phong_cach": "toi-gian"}), encoding="utf-8")
    calls = []
    def fake_run(path, style, config, cont=False, **kwargs):
        calls.append((path.name, style, cont))
        if not cont:
            work_dir = kwargs["work_root"] / "thanh-pham" / tu_dong._slug(path.stem) / "work"
            work_dir.mkdir(parents=True, exist_ok=True)
            (work_dir / "edit_plan.draft.json").write_text("{}", encoding="utf-8")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: tmp_path / "pack")
    rows = tu_dong.process_once(cfg, inbox, tmp_path / "work", style="thuong-mai", stable_s=0)
    assert [(name, style) for name, style, cont in calls if not cont] == [
        ("hai.mp4", "toi-gian"), ("one.mp4", "dien-anh")]
    assert next(row for row in rows if row["nguon"] == "one.mp4")["ten_goc"] == "Tên gốc.MP4"
    assert all(row["buoc"] is None for row in rows)


@pytest.mark.parametrize("sidecar", ["{", '{"version":1,"phong_cach":"khong-co"}'])
def test_bad_or_unknown_sidecar_fails_only_that_job(tmp_path, monkeypatch, sidecar):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    bad = inbox / "bad.mp4"; bad.write_bytes(b"bad")
    (inbox / "good.mp4").write_bytes(b"good")
    bad.with_name(bad.name + ".kvai.json").write_text(sidecar, encoding="utf-8")
    (cfg.root / "dna" / "thuong-mai").mkdir(parents=True)
    (cfg.root / "dna" / "thuong-mai" / "current.txt").write_text("v1", encoding="utf-8")
    calls = []
    def fake_run(path, style, config, cont=False, **kwargs):
        calls.append(path.name)
        if not cont:
            work_dir = kwargs["work_root"] / "thanh-pham" / tu_dong._slug(path.stem) / "work"
            work_dir.mkdir(parents=True, exist_ok=True)
            (work_dir / "edit_plan.draft.json").write_text("{}", encoding="utf-8")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: tmp_path / "pack")
    rows = tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=0)
    assert rows[0]["trang_thai"] == "loi"
    assert "phong cách" in rows[0]["thong_diep"].lower() or "tệp" in rows[0]["thong_diep"].lower()
    assert "good.mp4" in calls


def test_legacy_job_without_sidecar_uses_config_style(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir(); (inbox / "clip.mp4").write_bytes(b"v")
    seen = []
    def fake_run(path, style, *a, cont=False, **kwargs):
        seen.append(style)
        if not cont:
            work_dir = kwargs["work_root"] / "thanh-pham" / tu_dong._slug(path.stem) / "work"
            work_dir.mkdir(parents=True, exist_ok=True)
            (work_dir / "edit_plan.draft.json").write_text("{}", encoding="utf-8")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: tmp_path / "pack")
    tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=0)
    assert seen == ["thuong-mai", "thuong-mai"]


def test_restart_commands_reset_allowed_jobs_and_ignore_completed(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); root = tmp_path / "work"
    inbox = tmp_path / "inbox"; inbox.mkdir()
    data_dir = root / "thanh-pham" / "_tu-dong"
    data_dir.mkdir(parents=True)
    store = data_dir / "so-viec.json"
    jobs = [{"id": "a" * 12, "trang_thai": "bi-ngat", "thong_diep": "x", "canh_bao": ["x"], "ket_thuc": "x"},
            {"id": "b" * 12, "trang_thai": "xong", "thong_diep": "ok"}]
    store.write_text(json.dumps({"version": 1, "viec": jobs}), encoding="utf-8")
    commands = data_dir / "lenh"; commands.mkdir()
    (commands / "01.json").write_text(json.dumps({"version": 1, "loai": "chay-lai", "id": "a" * 12}), encoding="utf-8")
    (commands / "02.json").write_text("broken", encoding="utf-8")
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert rows[0]["trang_thai"] == "loi"
    assert rows[0]["thong_diep"] == "Không còn video gốc trong thư mục đầu vào."
    assert rows[1]["trang_thai"] == "xong"
    assert list(commands.iterdir()) == []


def test_den_het_keeps_one_lock_and_processes_a_video_added_mid_run(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    root = tmp_path / "work"
    calls = []
    def process(_cfg, input_dir, work_root, style, _lock_owned=False):
        assert _lock_owned is True
        calls.append(1)
        if len(calls) == 1:
            (input_dir / "arrived.mp4").write_bytes(b"video")
        else:
            raw = input_dir / "arrived.mp4"; st = raw.stat()
            rel = "arrived.mp4"
            job_id = hashlib.sha1(f"{rel}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]
            store = work_root / "thanh-pham" / "_tu-dong" / "so-viec.json"
            store.parent.mkdir(parents=True, exist_ok=True)
            store.write_text(json.dumps({"version": 1, "viec": [{"id": job_id, "trang_thai": "xong", "slug": "arrived", "tao_luc": "2026-01-01"}]}), encoding="utf-8")
    monkeypatch.setattr(tu_dong, "process_once", process)
    monkeypatch.setattr(tu_dong.time, "sleep", lambda *_: None)
    assert tu_dong.watch(cfg, thu_muc=inbox, work_root=root, den_het=True) == 0
    assert len(calls) == 2
    assert not (root / "thanh-pham" / "_tu-dong" / ".khoa").exists()
    assert not (root / "thanh-pham" / "_tu-dong" / "nhip.json").exists()


def test_heartbeat_contains_owner_code_and_is_removed(tmp_path, monkeypatch):
    heartbeat = tmp_path / "nhip.json"
    monkeypatch.setenv("KVAI_XUONG", "test-code")
    with tu_dong._Heartbeat(heartbeat):
        for _ in range(100):
            if heartbeat.exists():
                break
            time.sleep(.01)
        value = json.loads(heartbeat.read_text(encoding="utf-8"))
        assert value["pid"] == os.getpid() and value["ma"] == "test-code" and value["luc"]
    assert not heartbeat.exists()


def test_all_kvai_subprocess_calls_use_shared_hidden_window_flag():
    import ast
    from pathlib import Path
    base = Path(__file__).parents[1] / "kvai"
    calls = []
    for source in base.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess":
                calls.append(node)
                assert any(keyword.arg == "creationflags" for keyword in node.keywords), f"{source.name}:{node.lineno}"
    assert calls


def test_corrupt_job_store_is_preserved_instead_of_overwritten(tmp_path):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir(); (inbox / "clip.mp4").write_bytes(b"video")
    store = tmp_path / "work" / "thanh-pham" / "_tu-dong" / "so-viec.json"
    store.parent.mkdir(parents=True); store.write_text("broken", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Sổ việc bị hỏng"):
        tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=0)
    assert store.read_text(encoding="utf-8") == "broken"


def test_interrupted_jobs_are_recovered_only_when_this_call_acquires_lock(tmp_path):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    root = tmp_path / "work"
    store = root / "thanh-pham" / "_tu-dong" / "so-viec.json"
    store.parent.mkdir(parents=True)
    original = {"version": 1, "viec": [{"id": "a" * 12, "trang_thai": "dang-dung", "buoc": "dung"}]}
    store.write_text(json.dumps(original), encoding="utf-8")
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert rows[0]["trang_thai"] == "bi-ngat" and rows[0]["buoc"] is None
    store.write_text(json.dumps(original), encoding="utf-8")
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0, _lock_owned=True)
    assert rows[0]["trang_thai"] == "dang-dung" and rows[0]["buoc"] == "dung"


def test_default_root_does_not_copy_project_files_onto_themselves(tmp_path, monkeypatch):
    """Gốc đầu ra trùng gốc dự án (như chay-tu-dong.bat) phải dùng thẳng dự án, không chép tệp đè lên chính nó."""
    import shutil
    from types import SimpleNamespace
    from kvai import pipeline
    from kvai.config import load_config

    source = Path(__file__).resolve().parent.parent
    shutil.copytree(source / "dna" / "thuong-mai" / "v1", tmp_path / "dna" / "thuong-mai" / "v1",
                    ignore=shutil.ignore_patterns("draft", "golden"))
    (tmp_path / "dna" / "thuong-mai" / "current.txt").write_text("v1\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    used = []

    def fake_prep(raw, style, active, san_pham=None, transcript=None):
        used.append(active)
        work = tmp_path / "thanh-pham" / "a" / "work"
        work.mkdir(parents=True, exist_ok=True)
        return SimpleNamespace(work=work)

    monkeypatch.setattr(pipeline, "prep_run", fake_prep)
    assert pipeline.run(tmp_path / "a.mp4", "thuong-mai", cfg, work_root=tmp_path) == 0
    assert used == [cfg]
