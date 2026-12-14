from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import shutil
import time
from datetime import datetime
from pathlib import Path

from kvai import pipeline
from kvai.config import Config

WARNING_UNEDITED = "Bản tự động: chưa qua biên tập (chưa bỏ câu vấp, chưa sửa chữ nhận sai)"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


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
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            code = wintypes.DWORD()
            return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259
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
            if _alive(pid):
                raise RuntimeError(f"Thư mục tự động đang chạy ở tiến trình {pid}.")
            lock.unlink(missing_ok=True)
    raise RuntimeError("Không lấy được khóa thư mục tự động.")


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
    if not _lock_owned:
        _acquire(lock)
    seen: dict[str, tuple[int, int, float]] = {}
    try:
        try:
            data = json.loads(store.read_text(encoding="utf-8")) if store.is_file() else {"version": 1, "viec": []}
            if not isinstance(data.get("viec"), list):
                data = {"version": 1, "viec": []}
        except (OSError, ValueError):
            data = {"version": 1, "viec": []}
        records = data["viec"]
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
            item = old or {"id": item_id, "nguon": rel, "kich_thuoc": st.st_size, "mtime_ns": st.st_mtime_ns,
                           "san_pham": product, "phong_cach": style, "slug": slug, "trang_thai": "cho",
                           "canh_bao": warnings, "thong_diep": "", "tao_luc": _now(), "bat_dau": None,
                           "ket_thuc": None, "giay": 0, "goi_dang": None}
            records = [x for x in records if x.get("id") != item_id]
            records.append(item)
            index[item_id] = item
            _atomic(store, {"version": 1, "viec": records})
            started = time.monotonic()
            item.update(trang_thai="dang-chuan-bi", bat_dau=_now())
            _atomic(store, {"version": 1, "viec": records})
            _log(log_path, f"{item_id} bắt đầu chuẩn bị {rel}")
            try:
                video_meta = root / "thanh-pham" / slug / "work" / "pipeline.json"
                if video_meta.is_file():
                    try:
                        previous = json.loads(video_meta.read_text(encoding="utf-8")).get("raw_path")
                    except (OSError, ValueError):
                        previous = None
                    if previous != str(raw.resolve()):
                        item.update(trang_thai="loi", thong_diep=f'Trùng tên với video đã dựng "{slug}" — đổi tên tệp rồi thả lại.')
                        continue
                pipeline.run(raw, style, cfg, cont=False, san_pham=product, work_root=root)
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
                _atomic(store, {"version": 1, "viec": records})
                _log(log_path, f"{item_id} bắt đầu dựng và kiểm tra")
                code = pipeline.run(raw, style, cfg, cont=True, san_pham=product, work_root=root)
                item["trang_thai"] = {0: "xong", 3: "can-xem"}.get(code, "loi")
                if code == 3:
                    item["thong_diep"] = "Trượt kiểm bắt buộc — xem work/qc_report.md"
                elif code != 0:
                    item["thong_diep"] = f"Quy trình dựng trả mã {code}."
                if item["trang_thai"] in {"xong", "can-xem"}:
                    try:
                        from kvai.goi_dang import create
                        pack = create(slug, style, product, root, cfg, item["canh_bao"], item["trang_thai"])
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
                _atomic(store, {"version": 1, "viec": records})
                _log(log_path, f"{item_id} {item['trang_thai']} {item['giay']}s")
        return records
    finally:
        if not _lock_owned:
            lock.unlink(missing_ok=True)


def watch(cfg: Config, once: bool = False, thu_muc: Path | None = None,
          work_root: Path | None = None, style: str | None = None) -> int:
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
        while True:
            try:
                process_once(cfg, thu_muc, work_root, style, _lock_owned=True)
                time.sleep(max(1, float(cfg.tu_dong.get("chu_ky_s", 5))))
            except KeyboardInterrupt:
                print("Đã dừng thư mục tự động.")
                return 0
            except RuntimeError as exc:
                print(str(exc))
                return 1
    finally:
        lock.unlink(missing_ok=True)
