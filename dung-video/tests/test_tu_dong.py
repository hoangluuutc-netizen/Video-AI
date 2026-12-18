import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from kvai.config import Config
from kvai import tu_dong
from kvai.tu_dong import WARNING_UNEDITED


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


def test_processes_candidates_by_modified_time_before_filename(tmp_path, monkeypatch):
    project = tmp_path / "project"; cfg = make_cfg(project)
    inbox = tmp_path / "inbox"; inbox.mkdir()
    paths = [inbox / name for name in ("mot.mp4", "hai.mp4", "ba.mp4")]
    for path in paths:
        path.write_bytes(path.stem.encode())
    # Alphabetical order is ba, hai, mot; queue order should be mot, hai, ba.
    for path, stamp in zip(paths, (100, 200, 300)):
        os.utime(path, ns=(stamp * 1_000_000_000, stamp * 1_000_000_000))
    work = tmp_path / "work"
    seen = []

    def fake_run(raw, _style, _config, cont=False, **kwargs):
        if not cont:
            seen.append(raw.name)
            folder = kwargs["work_root"] / "thanh-pham" / raw.stem / "work"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "edit_plan.draft.json").write_text("{}", encoding="utf-8")
        return 0

    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda slug, *_a, **_k: work / "thanh-pham" / slug / "goi-dang")
    tu_dong.process_once(cfg, inbox, work, stable_s=0)
    assert seen == ["mot.mp4", "hai.mp4", "ba.mp4"]


def test_lock_uses_operating_system_owner_not_pid_text(tmp_path):
    lock = tmp_path / "lock"; lock.write_text("123", encoding="ascii")
    tu_dong._acquire(lock)
    assert lock.read_text(encoding="ascii") == str(os.getpid())
    with pytest.raises(RuntimeError, match="đang chạy"):
        tu_dong._acquire(lock)
    tu_dong._release(lock)


def test_real_processes_contend_for_os_lock_and_release_after_kill(tmp_path):
    """Exercise the lock across independent Python interpreters, not mocks."""
    lock = tmp_path / "store" / ".khoa"
    code = """import sys,time
from pathlib import Path
from kvai.tu_dong import _acquire
p=Path(sys.argv[1]); p.parent.mkdir(parents=True,exist_ok=True); ready=p.parent / ('ready-' + sys.argv[2])
ready.touch()
deadline=time.monotonic()+30
while len(list(p.parent.glob('ready-*'))) < 8 and time.monotonic() < deadline: time.sleep(.01)
try:
 _acquire(p); print('WIN', flush=True); time.sleep(.75)
except RuntimeError:
 print('BUSY', flush=True)
"""
    wins = 0
    for _ in range(10):
        for ready in lock.parent.glob("ready-*"): ready.unlink(missing_ok=True)
        children = [subprocess.Popen([sys.executable, "-c", code, str(lock), str(i)], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, cwd=Path(__file__).parents[1]) for i in range(8)]
        results = []
        for child in children:
            try:
                results.append(child.communicate(timeout=30)[0].strip())
            except subprocess.TimeoutExpired:
                child.kill(); results.append(child.communicate(timeout=3)[0].strip() + "|" + child.stderr.read())
        wins += results.count("WIN")
        for child in children:
            if child.poll() is None:
                child.kill(); child.wait(timeout=5)
        assert results.count("WIN") == 1, results
        lock.unlink(missing_ok=True)
        lock.with_name(lock.name + ".giu").unlink(missing_ok=True)
    assert wins == 10

    single_code = "import os,sys,time; from pathlib import Path; from kvai.tu_dong import _acquire; _acquire(Path(sys.argv[1])); print('WIN', os.getpid(), flush=True); time.sleep(30)"
    holder = subprocess.Popen([sys.executable, "-c", single_code, str(lock)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, cwd=Path(__file__).parents[1])
    line = holder.stdout.readline().strip()
    assert line.startswith("WIN "), line
    holder_pid = int(line.split()[1])
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(holder_pid), "/T", "/F"], capture_output=True, timeout=10, check=False)
    holder.kill()
    holder.wait(timeout=10)
    contender = subprocess.run([sys.executable, "-c", single_code.replace("time.sleep(30)", "time.sleep(.05)"), str(lock)],
                               capture_output=True, text=True, timeout=60, cwd=Path(__file__).parents[1])
    assert contender.stdout.strip().startswith("WIN ")
    lock.write_text(str(os.getpid()), encoding="ascii")
    tu_dong._acquire(lock)  # Old PID text is informational; the OS lock decides.
    tu_dong._release(lock)


def test_real_lock_owner_is_reported_as_busy_not_a_system_error(tmp_path, capsys):
    cfg = make_cfg(tmp_path / "project")
    root = tmp_path / "work"
    lock = root / "thanh-pham" / "_tu-dong" / ".khoa"
    code = "import sys,time; from pathlib import Path; from kvai.tu_dong import _acquire; _acquire(Path(sys.argv[1])); print('HELD', flush=True); time.sleep(30)"
    holder = subprocess.Popen([sys.executable, "-c", code, str(lock)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, cwd=Path(__file__).parents[1])
    try:
        assert holder.stdout.readline().strip() == "HELD"
        with pytest.raises(RuntimeError, match=r"^Thư mục tự động đang chạy\.$"):
            tu_dong._acquire(lock)
        assert tu_dong.watch(cfg, work_root=root, den_het=True) == 1
        assert capsys.readouterr().out.strip() == "Thư mục tự động đang chạy."
    finally:
        holder.kill()
        holder.wait(timeout=10)


def test_real_processes_repeatedly_acquire_and_release_without_leaking(tmp_path):
    lock = tmp_path / "shared" / ".khoa"
    code = r'''import json,sys,time
from pathlib import Path
from kvai.tu_dong import _acquire,_release,_HELD_LOCKS
original_resolve=Path.resolve; resolve_calls=0
def unstable_resolve(self,*args,**kwargs):
 global resolve_calls
 resolved=original_resolve(self,*args,**kwargs)
 if self.name=='.khoa':
  resolve_calls+=1
  if resolve_calls%2==0: return type(resolved)('\\\\?\\'+str(resolved))
 return resolved
Path.resolve=unstable_resolve
p=Path(sys.argv[1]); deadline=time.monotonic()+5; count=0
while time.monotonic()<deadline:
 try:
  _acquire(p)
 except RuntimeError:
  time.sleep(.001); continue
 try:
  count+=1
 finally:
  _release(p)
  if _HELD_LOCKS: raise AssertionError(f"leaked locks: {_HELD_LOCKS!r}")
print(json.dumps({'count':count}))'''
    children = [subprocess.Popen([sys.executable, "-c", code, str(lock)], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, cwd=Path(__file__).parents[1]) for _ in range(3)]
    results = []
    for child in children:
        out, err = child.communicate(timeout=15)
        assert child.returncode == 0, err
        results.append(json.loads(out)['count'])
    assert all(count >= 50 for count in results), results


def test_display_lock_file_errors_do_not_break_os_lock(tmp_path, monkeypatch):
    lock = tmp_path / ".khoa"
    original_write = Path.write_text
    original_unlink = Path.unlink

    def fail_display_write(self, *args, **kwargs):
        if self == lock:
            raise PermissionError("display metadata unavailable")
        return original_write(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_display_write)
    tu_dong._acquire(lock)
    with pytest.raises(RuntimeError, match="đang chạy"):
        tu_dong._acquire(lock)

    def fail_display_unlink(self, *args, **kwargs):
        if self == lock:
            raise PermissionError("display metadata unavailable")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_display_unlink)
    tu_dong._release(lock)
    monkeypatch.setattr(Path, "write_text", original_write)
    monkeypatch.setattr(Path, "unlink", original_unlink)
    tu_dong._acquire(lock)
    tu_dong._release(lock)


def test_atomic_retries_windows_sharing_violation(tmp_path, monkeypatch):
    target = tmp_path / "store.json"
    real_replace = tu_dong.os.replace
    attempts = 0
    def flaky(src, dst):
        nonlocal attempts
        attempts += 1
        if attempts < 4:
            raise PermissionError("file is open by reader")
        return real_replace(src, dst)
    monkeypatch.setattr(tu_dong.os, "replace", flaky)
    monkeypatch.setattr(tu_dong.time, "sleep", lambda _: None)
    tu_dong._atomic(target, {"ok": True})
    assert json.loads(target.read_text(encoding="utf-8")) == {"ok": True}
    assert attempts == 4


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
        tu_dong._release(lock)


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
    monkeypatch.setattr(tu_dong.pipeline, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("root failure [WinError 32] D:\\AI\\tạo video AI\\clip.mp4\nsecond line")))
    rows = tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=0)
    assert rows[0]["trang_thai"] == "loi"
    assert rows[0]["thong_diep"].startswith("Máy gặp lỗi khi dựng video này.")
    assert "root failure [WinError 32]" in (tmp_path / "work" / "thanh-pham" / "_tu-dong" / "nhat-ky.txt").read_text(encoding="utf-8")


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
    os.utime(second, ns=(1_000_000_000, 1_000_000_000))
    os.utime(first, ns=(2_000_000_000, 2_000_000_000))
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


def test_uploaded_sidecar_skips_ten_second_stability_wait(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project"); inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "upload.mp4"; raw.write_bytes(b"complete")
    raw.with_name(raw.name + ".kvai.json").write_text(json.dumps({"version": 1, "phong_cach": "thuong-mai", "ten_goc": "Upload.mp4"}), encoding="utf-8")
    dna = cfg.root / "dna" / "thuong-mai"; dna.mkdir(parents=True); (dna / "current.txt").write_text("v1", encoding="utf-8")
    calls = []
    def fake_run(_raw, _style, _cfg, cont=False, **kwargs):
        calls.append(cont)
        if not cont:
            work = kwargs["work_root"] / "thanh-pham" / "upload" / "work"
            work.mkdir(parents=True, exist_ok=True); (work / "edit_plan.draft.json").write_text("{}", encoding="utf-8")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: tmp_path / "work" / "thanh-pham" / "upload" / "goi-dang")
    monkeypatch.setattr(tu_dong.time, "sleep", lambda *_: pytest.fail("video đã có sidecar xưởng hoàn chỉnh"))
    rows = tu_dong.process_once(cfg, inbox, tmp_path / "work", stable_s=10)
    assert calls == [False, True]
    assert rows[0]["trang_thai"] == "xong"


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


def test_cho_sua_pauses_after_preparation_and_dung_lai_resumes(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    dna_dir = cfg.root / "dna" / "thuong-mai"; dna_dir.mkdir(parents=True)
    (dna_dir / "current.txt").write_text("v1", encoding="utf-8")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "clip.mp4"; raw.write_bytes(b"synthetic")
    raw.with_name(raw.name + ".kvai.json").write_text(
        json.dumps({"version": 1, "phong_cach": "thuong-mai", "cho_sua": True}), encoding="utf-8")
    root = tmp_path / "work"
    store = root / "thanh-pham" / "_tu-dong" / "so-viec.json"
    calls = []
    def fake_run(path, style, config, cont=False, **kwargs):
        calls.append((cont, kwargs.get("transcript")))
        work = root / "thanh-pham" / "clip" / "work"
        work.mkdir(parents=True, exist_ok=True)
        if not cont:
            (work / "edit_plan.draft.json").write_text('{"version":1,"style":"thuong-mai"}', encoding="utf-8")
            (work / "transcript.json").write_text("[]", encoding="utf-8")
            (work / "edit_plan.json").write_text("{}", encoding="utf-8")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: root / "thanh-pham" / "clip" / "goi-dang")
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert rows[0]["trang_thai"] == "cho-sua"
    assert calls == [(False, None)]
    commands = root / "thanh-pham" / "_tu-dong" / "lenh"
    commands.mkdir(parents=True)
    (commands / "resume.json").write_text(json.dumps({"version": 1, "loai": "dung-lai", "id": rows[0]["id"]}), encoding="utf-8")
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert rows[0]["trang_thai"] in {"xong", "can-xem"}
    assert calls[-1][0] is True and calls[-1][1] == root / "thanh-pham" / "clip" / "work" / "transcript.json"


def test_dung_lai_without_original_keeps_state_and_reports(tmp_path):
    cfg = make_cfg(tmp_path / "project")
    root = tmp_path / "work"
    store_dir = root / "thanh-pham" / "_tu-dong"
    store_dir.mkdir(parents=True)
    job = {"id": "a" * 12, "nguon": "gone.mp4", "slug": "clip", "trang_thai": "cho-sua"}
    (store_dir / "so-viec.json").write_text(json.dumps({"version": 1, "viec": [job]}), encoding="utf-8")
    command_dir = store_dir / "lenh"; command_dir.mkdir()
    (command_dir / "again.json").write_text(json.dumps({"version": 1, "loai": "dung-lai", "id": job["id"]}), encoding="utf-8")
    rows = tu_dong.process_once(cfg, tmp_path / "inbox", root, stable_s=0)
    assert rows[0]["trang_thai"] == "cho-sua"
    assert rows[0]["thong_diep"] == "Không còn video gốc nên không dựng lại được."


def test_failed_rerender_restores_old_render_and_package_byte_for_byte(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir(); (inbox / "clip.mp4").write_bytes(b"input")
    root = tmp_path / "work"; folder = root / "thanh-pham" / "clip"
    work = folder / "work"; work.mkdir(parents=True)
    for name, data in (("edit_plan.json", b"plan"), ("timeline.json", b"old timeline"),
                       ("resolved_plan.json", b"old resolved"), ("source.mp4", b"source")):
        (work / name).write_bytes(data)
    video = folder / "clip__thuong-mai.mp4"; video.write_bytes(b"old video\x00")
    pack = folder / "goi-dang"; pack.mkdir()
    (pack / "kiem-tra.md").write_bytes(b"approved pack")
    calls = []
    def fake_run(_raw, _style, _config, cont=False, **kwargs):
        calls.append(cont)
        if cont:
            (work / "timeline.json").write_bytes(b"new timeline")
            return 2
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: pytest.fail("không tạo gói sau khi dựng lỗi"))
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert calls == [False, True]
    assert rows[0]["trang_thai"] == "loi"
    assert rows[0]["thong_diep"].startswith("Dựng lại chưa được, video cũ vẫn còn nguyên.")
    assert video.read_bytes() == b"old video\x00"
    assert (work / "timeline.json").read_bytes() == b"old timeline"
    assert (work / "resolved_plan.json").read_bytes() == b"old resolved"
    assert (pack / "kiem-tra.md").read_bytes() == b"approved pack"
    assert not (folder / ".ban-truoc" / "so.json").exists()


def test_pack_failure_keeps_new_video_and_discards_mismatched_old_pack(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir(); (inbox / "clip.mp4").write_bytes(b"input")
    root = tmp_path / "work"; folder = root / "thanh-pham" / "clip"
    work = folder / "work"; work.mkdir(parents=True)
    (work / "edit_plan.json").write_bytes(b"plan")
    video = folder / "clip__thuong-mai.mp4"; video.write_bytes(b"old video")
    pack = folder / "goi-dang"; pack.mkdir(); (pack / "kiem-tra.md").write_bytes(b"old pack")
    def fake_run(_raw, _style, _config, cont=False, **kwargs):
        if cont: video.write_bytes(b"new video")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    def fail_pack(*args, **kwargs):
        (pack / "partial.tmp").write_bytes(b"partial")
        raise RuntimeError("lỗi tạo gói")
    monkeypatch.setattr("kvai.goi_dang.create", fail_pack)
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert video.read_bytes() == b"new video"
    assert not (pack / "partial.tmp").exists() and not (pack / "kiem-tra.md").exists()
    assert any("Video đã dựng xong nhưng gói đăng chưa tạo được" in warning for warning in rows[0]["canh_bao"])
    assert not (folder / ".ban-truoc").exists()


def test_qc_code_three_creates_review_pack_and_commits_new_render(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir(); (inbox / "clip.mp4").write_bytes(b"input")
    root = tmp_path / "work"; folder = root / "thanh-pham" / "clip"
    work = folder / "work"; work.mkdir(parents=True); (work / "edit_plan.json").write_bytes(b"plan")
    video = folder / "clip__thuong-mai.mp4"; video.write_bytes(b"old render")
    pack = folder / "goi-dang"; pack.mkdir(); (pack / "kiem-tra.md").write_bytes(b"old approved pack")
    def fake_run(_raw, _style, _config, cont=False, **kwargs):
        if cont: video.write_bytes(b"new render")
        return 3 if cont else 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    def create_pack(*_args, **_kwargs):
        pack.mkdir(parents=True, exist_ok=True)
        (pack / "kiem-tra.md").write_bytes(b"new review pack")
        return pack
    monkeypatch.setattr("kvai.goi_dang.create", create_pack)
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert rows[0]["trang_thai"] == "can-xem"
    assert video.read_bytes() == b"new render"
    assert (pack / "kiem-tra.md").read_bytes() == b"new review pack"
    assert not (folder / ".ban-truoc").exists()



def test_warning_unedited_is_restored_on_retry_before_render(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "clip.mp4"; raw.write_bytes(b"fixture")
    root = tmp_path / "work"
    calls = []
    def fake_run(_raw, _style, _cfg, cont=False, **kwargs):
        calls.append(cont)
        work = root / "thanh-pham" / "clip" / "work"; work.mkdir(parents=True, exist_ok=True)
        if not cont:
            draft = work / "edit_plan.draft.json"; draft.write_text('{"version":1,"style":"thuong-mai"}', encoding="utf-8")
            (work / "edit_plan.json").write_bytes(draft.read_bytes())
            (work / "transcript.json").write_text("[]", encoding="utf-8")
            if len(calls) == 1:
                raise RuntimeError("interrupt after preparation")
        return 0
    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    monkeypatch.setattr("kvai.goi_dang.create", lambda *a, **k: root / "thanh-pham" / "clip" / "goi-dang")
    first = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert first[0]["trang_thai"] == "loi"
    store = root / "thanh-pham" / "_tu-dong" / "so-viec.json"
    rows = json.loads(store.read_text(encoding="utf-8"))["viec"]
    rows[0]["trang_thai"] = "bi-ngat"
    store.write_text(json.dumps({"version": 1, "viec": rows}), encoding="utf-8")
    commands = root / "thanh-pham" / "_tu-dong" / "lenh"; commands.mkdir(parents=True)
    (commands / "retry.json").write_text(json.dumps({"version": 1, "loai": "chay-lai", "id": rows[0]["id"]}), encoding="utf-8")
    retried = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert WARNING_UNEDITED in retried[0]["canh_bao"]

def test_card_waiting_for_caption_edit_has_no_unedited_warning(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path / "project")
    inbox = tmp_path / "inbox"; inbox.mkdir()
    raw = inbox / "clip.mp4"; raw.write_bytes(b"fixture")
    (inbox / "clip.mp4.kvai.json").write_text(json.dumps({"version": 1, "phong_cach": "thuong-mai", "cho_sua": True}), encoding="utf-8")
    (cfg.root / "dna" / "thuong-mai").mkdir(parents=True, exist_ok=True)
    (cfg.root / "dna" / "thuong-mai" / "current.txt").write_text("v1\n", encoding="utf-8")
    root = tmp_path / "work"

    def fake_run(_raw, _style, _cfg, cont=False, **kwargs):
        work = root / "thanh-pham" / "clip" / "work"; work.mkdir(parents=True, exist_ok=True)
        (work / "edit_plan.draft.json").write_text('{"version":1,"style":"thuong-mai"}', encoding="utf-8")
        (work / "transcript.json").write_text("[]", encoding="utf-8")
        return 0

    monkeypatch.setattr(tu_dong.pipeline, "run", fake_run)
    rows = tu_dong.process_once(cfg, inbox, root, stable_s=0)
    assert rows[0]["trang_thai"] == "cho-sua"
    assert WARNING_UNEDITED not in rows[0]["canh_bao"]
