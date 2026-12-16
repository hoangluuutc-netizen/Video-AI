from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

from kvai import pipeline
from kvai.config import Config

WARNING_UNEDITED = "Bản tự động: chưa qua biên tập (chưa bỏ câu vấp, chưa sửa chữ nhận sai)"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _process_started_before_lock(process_started: float | None, lock_created: float | None) -> bool:
    if process_started is None or lock_created is None:
        return True
    return process_started <= lock_created + 2


def _slug(name: str) -> str:
    from kvai.prep.run import slug
    return slug(name)


def _atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        class FILETIME(ctypes.Structure):
            _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]
        kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME)]
        kernel32.GetProcessTimes.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            code = wintypes.DWORD()
            if not (bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259):
                return False
            # Windows ctime is process creation time here; a reused PID must not own an old lock.
            try:
                lock_created = None
                # The lock timestamp is supplied by _acquire through this short-lived module value.
                lock_created = _LOCK_CREATED_AT
                if lock_created is not None:
                    created, exited, kernel, user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
                    if kernel32.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)):
                        ticks = (created.high << 32) | created.low
                        process_created = ticks / 10_000_000 - 11644473600
                        if not _process_started_before_lock(process_created, lock_created):
                            return False
            except (NameError, OSError, ValueError):
                pass
            return True
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _acquire(lock: Path) -> None:
    global _LOCK_CREATED_AT
    lock.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="ascii") as stream:
                stream.write(str(os.getpid()))
            return
        except FileExistsError:
            try:
                pid = int(lock.read_text(encoding="ascii").strip())
            except (OSError, ValueError):
                pid = -1
            try:
                _LOCK_CREATED_AT = lock.stat().st_ctime
            except OSError:
                _LOCK_CREATED_AT = None
            if _alive(pid):
                raise RuntimeError(f"Thư mục tự động đang chạy ở tiến trình {pid}.")
            lock.unlink(missing_ok=True)
    raise RuntimeError("Không lấy được khóa thư mục tự động.")


_LOCK_CREATED_AT: float | None = None


class _Heartbeat:
    def __init__(self, path: Path):
        self.path = path
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self.stop_event.is_set():
            try:
                _atomic(self.path, {"pid": os.getpid(), "luc": _now(), "ma": os.environ.get("KVAI_XUONG", "")})
            except OSError:
                pass
            self.stop_event.wait(5)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop_event.set()
        self.thread.join(timeout=1)
        self.path.unlink(missing_ok=True)


def _read_store(store: Path) -> tuple[list[dict], bool]:
    try:
        data = json.loads(store.read_text(encoding="utf-8")) if store.is_file() else {"viec": []}
        if not isinstance(data.get("viec"), list) or any(not isinstance(item, dict) for item in data["viec"]):
            raise ValueError("invalid")
        return data["viec"], True
    except (OSError, ValueError, AttributeError):
        return [], False


def _write_store(store: Path, records: list[dict]) -> None:
    _atomic(store, {"version": 1, "viec": records})


def _recover_interrupted(store: Path, log_path: Path) -> None:
    records, ok = _read_store(store)
    if not ok:
        return
    changed = False
    for item in records:
        if str(item.get("trang_thai", "")).startswith("dang-"):
            item.update(trang_thai="bi-ngat", buoc=None)
            changed = True
            _log(log_path, f"{item.get('id', '?')} bị ngắt khi tiến trình trước dừng")
    if changed:
        _write_store(store, records)


def _consume_commands(store: Path, input_dir: Path, commands_dir: Path, log_path: Path) -> bool:
    records, store_ok = _read_store(store)
    if not store_ok:
        records = []
    index = {item.get("id"): item for item in records}
    pending = False
    for command in sorted(commands_dir.glob("*.json"), key=lambda p: p.name.lower()) if commands_dir.is_dir() else []:
        try:
            data = json.loads(command.read_text(encoding="utf-8"))
            item_id = data.get("id")
            if data.get("version") != 1 or data.get("loai") != "chay-lai" or not re.fullmatch(r"[0-9a-f]{12}", str(item_id)):
                raise ValueError("Lệnh không hợp lệ")
            item = index.get(item_id)
            if not item:
                raise ValueError("Không tìm thấy việc cần chạy lại")
            if item.get("trang_thai") in {"bi-ngat", "loi", "can-xem"}:
                raw = (input_dir / str(item.get("nguon", ""))).resolve()
                if not raw.is_file() or not raw.is_relative_to(input_dir.resolve()):
                    item.update(trang_thai="loi", buoc=None, thong_diep="Không còn video gốc trong thư mục đầu vào.")
                else:
                    item.update(trang_thai="cho", buoc=None, thong_diep="", canh_bao=[], ket_thuc=None)
                    pending = True
                _write_store(store, records)
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            _log(log_path, f"Bỏ lệnh chạy lại {command.name}: {str(exc)[:180]}")
        finally:
            command.unlink(missing_ok=True)
    return pending


def _log(path: Path, message: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(f"{_now()} {message}\n")


def _scan(folder: Path, extensions: list[str]):
    ext = {str(x).lower() for x in extensions}
    children = sorted((p for p in folder.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")), key=lambda p: p.name.lower()) if folder.is_dir() else []
    for parent in [folder, *children] if folder.is_dir() else []:
        for path in sorted(parent.iterdir(), key=lambda p: p.name.lower()):
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in ext:
                continue
            if path.name.startswith((".", "~$")) or path.name.lower().endswith((".part", ".crdownload", ".tmp")):
                continue
            yield path


def process_once(cfg: Config, thu_muc: Path | None = None, work_root: Path | None = None,
                 style: str | None = None, stable_s: float | None = None, clock=time.monotonic,
                 sleep=time.sleep, _lock_owned: bool = False) -> list[dict]:
    input_dir = Path(thu_muc or (cfg.root / cfg.tu_dong.get("thu_muc", "dau-vao/tu-dong"))).resolve()
    root = Path(work_root or cfg.root).resolve()
    style = style or cfg.tu_dong.get("phong_cach", "thuong-mai")
    stable_s = float(cfg.tu_dong.get("on_dinh_s", 10) if stable_s is None else stable_s)
    interval = max(0.01, float(cfg.tu_dong.get("chu_ky_s", 5)))
    store_dir = root / "thanh-pham" / "_tu-dong"
    store = store_dir / "so-viec.json"
    log_path = store_dir / "nhat-ky.txt"
    lock = store_dir / ".khoa"
    heartbeat = store_dir / "nhip.json"
    beat = None
    if not _lock_owned:
        _acquire(lock)
        _recover_interrupted(store, log_path)
        beat = _Heartbeat(heartbeat)
        beat.__enter__()
    seen: dict[str, tuple[int, int, float]] = {}
    try:
        commands_dir = store_dir / "lenh"
        _consume_commands(store, input_dir, commands_dir, log_path)
        records, ok = _read_store(store)
        if not ok and store.exists():
            raise RuntimeError("Sổ việc bị hỏng; giữ nguyên tệp để tránh mất lịch sử.")
        if not ok:
            records = []
        index = {item.get("id"): item for item in records}
        candidates = []
        for path in _scan(input_dir, cfg.tu_dong.get("duoi", [".mp4", ".mov", ".m4v"])):
            st = path.stat()
            identity = f"{path.relative_to(input_dir).as_posix()}|{st.st_size}|{st.st_mtime_ns}"
            item_id = hashlib.sha1(identity.encode("utf-8")).hexdigest()[:12]
            old = index.get(item_id)
            if not old or old.get("trang_thai") == "cho":
                candidates.append(path)
        if stable_s > 0 and candidates:
            first = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in candidates}
            stable_since = clock()
            deadline = stable_since + stable_s + interval
            unchanged = set(first)
            while unchanged and clock() - stable_since < stable_s and clock() < deadline:
                sleep(min(interval, max(0, deadline - clock())))
                unchanged = {key for key in unchanged if Path(key).exists() and
                             (Path(key).stat().st_size, Path(key).stat().st_mtime_ns) == first[key]}
            candidates = [p for p in candidates if str(p) in unchanged]
        for raw in candidates:
            st = raw.stat()
            rel = raw.relative_to(input_dir).as_posix()
            identity = f"{rel}|{st.st_size}|{st.st_mtime_ns}"
            item_id = hashlib.sha1(identity.encode("utf-8")).hexdigest()[:12]
            old = index.get(item_id)
            if old and old.get("trang_thai") != "cho":
                continue
            product = raw.parent.name if raw.parent != input_dir else None
            warnings = []
            if product and not (cfg.root / "kho-canh" / product / "danh-muc.json").is_file():
                warnings.append(f"Không có kho cảnh {product}, dựng không cảnh phụ")
                product = None
            slug = _slug(raw.stem)
            sidecar = raw.with_name(raw.name + ".kvai.json")
            chosen_style = style
            original_name = None
            sidecar_error = None
            if sidecar.is_file():
                try:
                    if sidecar.is_symlink():
                        raise ValueError("Tệp chọn phong cách không an toàn.")
                    metadata = json.loads(sidecar.read_text(encoding="utf-8"))
                    if not isinstance(metadata, dict) or metadata.get("version") != 1 or not isinstance(metadata.get("phong_cach"), str):
                        raise ValueError("Tệp chọn phong cách không đúng định dạng.")
                    chosen_style = metadata["phong_cach"]
                    original_name = metadata.get("ten_goc") if isinstance(metadata.get("ten_goc"), str) else None
                    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", chosen_style) or not (cfg.root / "dna" / chosen_style / "current.txt").is_file():
                        sidecar_error = f'Không có phong cách “{chosen_style}”.'
                except (OSError, ValueError, TypeError, json.JSONDecodeError):
                    sidecar_error = "Tệp chọn phong cách bị hỏng."
            item = old or {"id": item_id, "nguon": rel, "kich_thuoc": st.st_size, "mtime_ns": st.st_mtime_ns,
                           "san_pham": product, "phong_cach": chosen_style, "slug": slug, "trang_thai": "cho",
                           "canh_bao": warnings, "thong_diep": "", "tao_luc": _now(), "bat_dau": None,
                           "ket_thuc": None, "giay": 0, "goi_dang": None, "ten_goc": original_name, "buoc": None}
            if old:
                item.setdefault("ten_goc", original_name)
                item.setdefault("buoc", None)
                if sidecar.is_file():
                    item.update(phong_cach=chosen_style, ten_goc=original_name)
            records = [x for x in records if x.get("id") != item_id]
            records.append(item)
            index[item_id] = item
            _atomic(store, {"version": 1, "viec": records})
            started = time.monotonic()
            item.update(trang_thai="dang-chuan-bi", bat_dau=_now(), buoc="chuan-bi")
            _atomic(store, {"version": 1, "viec": records})
            _log(log_path, f"{item_id} bắt đầu chuẩn bị {rel}")
            try:
                if sidecar_error:
                    item.update(trang_thai="loi", thong_diep=sidecar_error, buoc=None)
                    continue
                video_meta = root / "thanh-pham" / slug / "work" / "pipeline.json"
                if video_meta.is_file():
                    try:
                        previous = json.loads(video_meta.read_text(encoding="utf-8")).get("raw_path")
                    except (OSError, ValueError):
                        previous = None
                    if previous != str(raw.resolve()):
                        item.update(trang_thai="loi", thong_diep=f'Trùng tên với video đã dựng "{slug}" — đổi tên tệp rồi thả lại.')
                        continue
                pipeline.run(raw, chosen_style, cfg, cont=False, san_pham=product, work_root=root)
                _log(log_path, f"{item_id} chuẩn bị xong")
                work = root / "thanh-pham" / slug / "work"
                plan = work / "edit_plan.json"
                if not plan.is_file():
                    draft = work / "edit_plan.draft.json"
                    if not draft.is_file():
                        raise FileNotFoundError(f"Không có kế hoạch nháp: {draft}")
                    shutil.copy2(draft, plan)
                    _log(log_path, f"{item_id} dùng kế hoạch nháp tự động")
                    if WARNING_UNEDITED not in item["canh_bao"]:
                        item["canh_bao"].append(WARNING_UNEDITED)
                item["trang_thai"] = "dang-dung"
                item["buoc"] = "dung"
                _atomic(store, {"version": 1, "viec": records})
                _log(log_path, f"{item_id} bắt đầu dựng và kiểm tra")
                code = pipeline.run(raw, chosen_style, cfg, cont=True, san_pham=product, work_root=root)
                item["trang_thai"] = {0: "xong", 3: "can-xem"}.get(code, "loi")
                if code == 3:
                    item["thong_diep"] = "Trượt kiểm bắt buộc — xem work/qc_report.md"
                elif code != 0:
                    item["thong_diep"] = f"Quy trình dựng trả mã {code}."
                if item["trang_thai"] in {"xong", "can-xem"}:
                    try:
                        item["buoc"] = "goi-dang"
                        _atomic(store, {"version": 1, "viec": records})
                        from kvai.goi_dang import create
                        pack = create(slug, chosen_style, product, root, cfg, item["canh_bao"], item["trang_thai"])
                        item["goi_dang"] = pack.relative_to(root).as_posix()
                        _log(log_path, f"{item_id} tạo gói đăng {item['goi_dang']}")
                    except Exception as exc:
                        item["canh_bao"].append(f"Tạo gói đăng lỗi: {str(exc).splitlines()[0][:250]}")
            except Exception as exc:
                item["trang_thai"] = "loi"
                item["thong_diep"] = str(exc).splitlines()[0][:300]
            finally:
                item["ket_thuc"] = _now()
                item["giay"] = round(time.monotonic() - started, 3)
                item["buoc"] = None
                _atomic(store, {"version": 1, "viec": records})
                _log(log_path, f"{item_id} {item['trang_thai']} {item['giay']}s")
        return records
    finally:
        if beat:
            beat.__exit__()
        if not _lock_owned:
            lock.unlink(missing_ok=True)


def watch(cfg: Config, once: bool = False, thu_muc: Path | None = None,
          work_root: Path | None = None, style: str | None = None, den_het: bool = False) -> int:
    if once:
        try:
            process_once(cfg, thu_muc, work_root, style)
            return 0
        except RuntimeError as exc:
            print(str(exc))
            return 1
    root = Path(work_root or cfg.root).resolve()
    lock = root / "thanh-pham" / "_tu-dong" / ".khoa"
    try:
        _acquire(lock)
    except RuntimeError as exc:
        print(str(exc))
        return 1
    try:
        store_dir = root / "thanh-pham" / "_tu-dong"
        _recover_interrupted(store_dir / "so-viec.json", store_dir / "nhat-ky.txt")
        with _Heartbeat(store_dir / "nhip.json"):
          while True:
            try:
                process_once(cfg, thu_muc, work_root, style, _lock_owned=True)
                if once:
                    return 0
                if den_het:
                    input_dir = Path(thu_muc or (cfg.root / cfg.tu_dong.get("thu_muc", "dau-vao/tu-dong"))).resolve()
                    records, ok = _read_store(store_dir / "so-viec.json")
                    index = {item.get("id"): item for item in records} if ok else {}
                    pending = any(store_dir.joinpath("lenh").glob("*.json"))
                    if not pending:
                        for path in _scan(input_dir, cfg.tu_dong.get("duoi", [".mp4", ".mov", ".m4v"])):
                            st = path.stat()
                            identity = f"{path.relative_to(input_dir).as_posix()}|{st.st_size}|{st.st_mtime_ns}"
                            job_id = hashlib.sha1(identity.encode("utf-8")).hexdigest()[:12]
                            if not index.get(job_id) or index[job_id].get("trang_thai") == "cho":
                                pending = True
                                break
                    if not pending:
                        return 0
                time.sleep(max(1, float(cfg.tu_dong.get("chu_ky_s", 5))))
            except KeyboardInterrupt:
                print("Đã dừng thư mục tự động.")
                return 0
            except RuntimeError as exc:
                print(str(exc))
                return 1
    finally:
        (root / "thanh-pham" / "_tu-dong" / "nhip.json").unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
