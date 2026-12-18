from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import shutil
import errno
import time
import threading
import traceback
from datetime import datetime
from pathlib import Path

from kvai import pipeline
from kvai.config import Config

WARNING_UNEDITED = "Bản tự động: chưa qua biên tập (chưa bỏ câu vấp, chưa sửa chữ nhận sai)"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


_HELD_LOCKS: dict[str, object] = {}


def _slug(name: str) -> str:
    from kvai.prep.run import slug
    return slug(name)


def _atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    deadline = time.monotonic() + 5
    delay = 0.01
    while True:
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(min(delay, max(0, deadline - time.monotonic())))
            delay = min(delay * 1.7, 0.2)


def _acquire(lock: Path) -> None:
    lock.parent.mkdir(parents=True, exist_ok=True)
    key = os.path.abspath(lock)
    if key in _HELD_LOCKS:
        raise RuntimeError("Thư mục tự động đang chạy ở tiến trình hiện tại.")
    guard = lock.with_name(lock.name + ".giu")
    stream = guard.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EDEADLK, errno.EAGAIN, 13, 36):
                    raise RuntimeError("Thư mục tự động đang chạy.") from exc
                raise
        else:
            import fcntl
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("Thư mục tự động đang chạy.") from exc
        try:
            lock.write_text(str(os.getpid()), encoding="ascii")
        except OSError:
            pass
        _HELD_LOCKS[key] = stream
    except BaseException:
        stream.close()
        raise


def _release(lock: Path) -> None:
    key = os.path.abspath(lock)
    stream = _HELD_LOCKS.pop(key, None)
    if stream is not None:
        try:
            try:
                lock.unlink(missing_ok=True)
            except OSError:
                pass
            if os.name == "nt":
                import msvcrt
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        finally:
            stream.close()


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
            command_type = data.get("loai")
            if data.get("version") != 1 or command_type not in {"chay-lai", "dung-lai"} or not re.fullmatch(r"[0-9a-f]{12}", str(item_id)):
                raise ValueError("Lệnh không hợp lệ")
            item = index.get(item_id)
            if not item:
                raise ValueError("Không tìm thấy việc cần chạy lại")
            allowed = {"bi-ngat", "loi", "can-xem", "xong", "cho-sua"} if command_type == "dung-lai" else {"bi-ngat", "loi", "can-xem"}
            if item.get("trang_thai") in allowed:
                raw = (input_dir / str(item.get("nguon", ""))).resolve()
                if not raw.is_file() or not raw.is_relative_to(input_dir.resolve()):
                    if command_type == "dung-lai":
                        item["thong_diep"] = "Không còn video gốc nên không dựng lại được."
                    else:
                        item.update(trang_thai="loi", buoc=None, thong_diep="Không còn video gốc trong thư mục đầu vào.")
                else:
                    item.update(trang_thai="cho-dung-lai" if command_type == "dung-lai" else "cho",
                                buoc=None, thong_diep="", canh_bao=item.get("canh_bao", []), ket_thuc=None,
                                dung_lai=(command_type == "dung-lai"))
                    if command_type == "dung-lai": item["da_duyet_chu"] = True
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
        recovery_rows, recovery_ok = _read_store(store)
        if recovery_ok:
            from kvai.giao_dich import GiaoDich
            for row in recovery_rows:
                if row.get("slug") and row.get("phong_cach"):
                    try:
                        GiaoDich(root / "thanh-pham" / str(row["slug"]), str(row["slug"]), str(row["phong_cach"])).recover()
                    except Exception as exc:
                        _log(log_path, f"Khôi phục {row.get('slug')}: {type(exc).__name__}: {str(exc)[:240]}")
                        row.update(trang_thai="loi", buoc=None,
                                   thong_diep="Không khôi phục được bản dựng cũ. Đóng video đang mở rồi bấm Thử lại.")
            if recovery_rows: _write_store(store, recovery_rows)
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
            if not old or old.get("trang_thai") in {"cho", "cho-dung-lai"}:
                candidates.append(path)
        candidates.sort(key=lambda path: (path.stat().st_mtime_ns, path.as_posix().lower()))
        if stable_s > 0 and candidates:
            first = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in candidates
                     if not p.with_name(p.name + ".kvai.json").is_file()}
            stable_since = clock()
            deadline = stable_since + stable_s + interval
            unchanged = set(first)
            while unchanged and clock() - stable_since < stable_s and clock() < deadline:
                sleep(min(interval, max(0, deadline - clock())))
                unchanged = {key for key in unchanged if Path(key).exists() and
                             (Path(key).stat().st_size, Path(key).stat().st_mtime_ns) == first[key]}
            candidates = [p for p in candidates if p.with_name(p.name + ".kvai.json").is_file() or str(p) in unchanged]
        for raw in candidates:
            st = raw.stat()
            rel = raw.relative_to(input_dir).as_posix()
            identity = f"{rel}|{st.st_size}|{st.st_mtime_ns}"
            item_id = hashlib.sha1(identity.encode("utf-8")).hexdigest()[:12]
            old = index.get(item_id)
            if old and old.get("trang_thai") not in {"cho", "cho-dung-lai"}:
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
            resume = bool(old and old.get("trang_thai") == "cho-dung-lai")
            if old:
                item.setdefault("ten_goc", original_name)
                item.setdefault("buoc", None)
                if sidecar.is_file():
                    item.update(phong_cach=chosen_style, ten_goc=original_name)
                item["canh_bao"] = warnings
            if sidecar.is_file():
                try:
                    item["cho_sua"] = json.loads(sidecar.read_text(encoding="utf-8")).get("cho_sua") is True
                except (OSError, ValueError):
                    item["cho_sua"] = False
            records = [x for x in records if x.get("id") != item_id]
            records.append(item)
            index[item_id] = item
            _atomic(store, {"version": 1, "viec": records})
            started = time.monotonic()
            transaction = None
            restore_failed = False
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
                work = root / "thanh-pham" / slug / "work"
                plan = work / "edit_plan.json"
                if not resume:
                    saved_transcript = work / "transcript.json" if plan.is_file() and (work / "transcript.json").is_file() else None
                    pipeline.run(raw, chosen_style, cfg, cont=False, san_pham=product, work_root=root, transcript=saved_transcript)
                    _log(log_path, f"{item_id} chuẩn bị xong")
                    if not plan.is_file():
                        draft = work / "edit_plan.draft.json"
                        if not draft.is_file():
                            raise FileNotFoundError(f"Không có kế hoạch nháp: {draft}")
                        shutil.copy2(draft, plan)
                        _log(log_path, f"{item_id} dùng kế hoạch nháp tự động")
                if not resume and item.get("cho_sua") and not item.get("da_duyet_chu"):
                    item.update(trang_thai="cho-sua", buoc=None, thong_diep="")
                    _atomic(store, {"version": 1, "viec": records})
                    continue
                draft = work / "edit_plan.draft.json"
                if (not item.get("da_duyet_chu") and draft.is_file() and plan.is_file()
                        and plan.read_bytes() == draft.read_bytes()
                        and WARNING_UNEDITED not in item["canh_bao"]):
                    item["canh_bao"].append(WARNING_UNEDITED)
                item["trang_thai"] = "dang-dung"
                item["buoc"] = "dung"
                item["dung_lai"] = bool(resume)
                _atomic(store, {"version": 1, "viec": records})
                _log(log_path, f"{item_id} bắt đầu dựng và kiểm tra")
                transcript = work / "transcript.json" if plan.is_file() and (work / "transcript.json").is_file() else None
                from kvai.giao_dich import GiaoDich
                transaction = GiaoDich(root / "thanh-pham" / slug, slug, chosen_style)
                item["dung_lai"] = transaction.has_previous()
                transaction.begin()
                code = pipeline.run(raw, chosen_style, cfg, cont=True, san_pham=product, work_root=root, transcript=transcript)
                final_status = {0: "xong", 3: "can-xem"}.get(code, "loi")
                if code == 3:
                    item["thong_diep"] = "Trượt kiểm bắt buộc — xem work/qc_report.md"
                elif code != 0:
                    item["thong_diep"] = ("Phần chữ hoặc câu đã bỏ chưa hợp lệ. Mở Sửa chữ, kiểm lại rồi dựng lại."
                                           if code == 2 else "Máy dựng chưa hoàn tất. Hãy thử lại hoặc nhờ Claude xem nhật ký.")
                    _log(log_path, f"{item_id} máy dựng trả mã {code}")
                    restore_failed = transaction.active and transaction.has_previous()
                    transaction.restore()
                    if restore_failed:
                        item["thong_diep"] = "Dựng lại chưa được, video cũ vẫn còn nguyên. " + item["thong_diep"]
                if final_status in {"xong", "can-xem"}:
                    try:
                        item["buoc"] = "goi-dang"
                        item["trang_thai"] = "dang-dung"
                        _atomic(store, {"version": 1, "viec": records})
                        transaction.stash_package()
                        from kvai.goi_dang import create
                        pack = create(slug, chosen_style, product, root, cfg, item["canh_bao"], final_status)
                        item["goi_dang"] = pack.relative_to(root).as_posix()
                        _log(log_path, f"{item_id} tạo gói đăng {item['goi_dang']}")
                        transaction.commit()
                        (work / "sua-chu.json").unlink(missing_ok=True)
                    except Exception as exc:
                        if isinstance(exc, PermissionError) and "Video đang mở ở chương trình khác" in str(exc):
                            transaction.restore()
                            item.update(trang_thai="loi", thong_diep=str(exc), buoc=None)
                            continue
                        pack_error = "Video đã dựng xong nhưng gói đăng chưa tạo được: " + str(exc).splitlines()[0][:200]
                        item["canh_bao"].append(pack_error)
                        partial_pack = root / "thanh-pham" / slug / "goi-dang"
                        if partial_pack.exists():
                            shutil.rmtree(partial_pack, ignore_errors=True)
                        transaction.commit()
                        (work / "sua-chu.json").unlink(missing_ok=True)
                        item["thong_diep"] = pack_error
                item["trang_thai"] = final_status
            except Exception as exc:
                if transaction is not None and transaction.active:
                    restore_failed = transaction.has_previous()
                    try:
                        transaction.restore()
                    except Exception:
                        pass
                item["trang_thai"] = "loi"
                detail = str(exc).splitlines()[0][:300]
                _log(log_path, f"{item_id} lỗi: {type(exc).__name__}: {detail}\n{traceback.format_exc()}")
                vietnamese = bool(re.match(r"^(?:Không|Video|Tệp|Trùng|Thiếu|Lỗi|Cần|Đã|Hãy|Sổ|Quy trình|Máy)\b", detail, re.IGNORECASE))
                safe_detail = detail if vietnamese else "Máy gặp lỗi khi dựng video này. Bấm Thử lại; nếu vẫn lỗi, nhờ Claude xem nhật ký."
                item["thong_diep"] = ("Dựng lại chưa được, video cũ vẫn còn nguyên. " + safe_detail) if restore_failed else safe_detail
            finally:
                item["ket_thuc"] = _now()
                item["giay"] = round(time.monotonic() - started, 3)
                item["buoc"] = None
                item.pop("dung_lai", None)
                _atomic(store, {"version": 1, "viec": records})
                _log(log_path, f"{item_id} {item['trang_thai']} {item['giay']}s")
        return records
    finally:
        if beat:
            beat.__exit__()
        if not _lock_owned:
            _release(lock)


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
        _release(lock)
