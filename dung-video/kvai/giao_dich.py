"""Crash recoverable, rename-based preservation of a previous render."""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path


WORK_FILES = ("timeline.json", "resolved_plan.json", "metrics.json", "score.json",
              "qc_report.md", "qc_sheet.png", "captions.ass", "audio_final.wav")


class GiaoDich:
    def __init__(self, output: Path, slug: str, style: str):
        self.output = Path(output).resolve()
        self.slug = slug
        self.style = style
        self.archive = self.output / ".ban-truoc"
        self.marker = self.archive / "so.json"
        self.active = False

    def _atomic(self, payload):
        self.archive.mkdir(parents=True, exist_ok=True)
        temp = self.marker.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temp, self.marker)

    def _targets(self):
        return [self.output / f"{self.slug}__{self.style}.mp4",
                *(self.output / "work" / name for name in WORK_FILES)]

    def begin(self):
        self.recover()
        targets = self._targets()
        if not any(path.exists() for path in targets):
            return
        self.archive.mkdir(parents=True, exist_ok=True)
        records = [{"path": path.relative_to(self.output).as_posix(), "co": path.exists()}
                   for path in targets]
        self._atomic({"version": 1, "tep": records})
        self.active = True
        for row in records:
            if row["co"]:
                self._move_to_archive(row["path"])

    def _move_to_archive(self, rel):
        source = self.output / Path(rel)
        target = self.archive / "du-lieu" / Path(rel)
        if not source.exists():
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        self._replace_retry(source, target)

    @staticmethod
    def _replace_retry(source, target):
        deadline = time.monotonic() + 10
        delay = .05
        while True:
            try:
                os.replace(source, target)
                return
            except PermissionError as exc:
                if time.monotonic() >= deadline:
                    raise PermissionError("Video đang mở ở chương trình khác. Đóng lại rồi bấm Thử lại.") from exc
                time.sleep(min(delay, max(0, deadline - time.monotonic())))
                delay = min(.5, delay * 1.7)

    def stash_package(self):
        package = self.output / "goi-dang"
        entries = sorted((item for item in package.iterdir() if item.is_file()), key=lambda x: x.name.lower()) if package.is_dir() else []
        if not entries and not self.active:
            return
        if not self.marker.exists():
            self.archive.mkdir(parents=True, exist_ok=True)
            self._atomic({"version": 1, "tep": []})
            self.active = True
        data = json.loads(self.marker.read_text(encoding="utf-8"))
        data.setdefault("package_before", [p.name for p in entries])
        self._atomic(data)
        rows = data.setdefault("tep", [])
        known = {row["path"] for row in rows}
        for entry in entries:
            rel = entry.relative_to(self.output).as_posix()
            if rel not in known:
                rows.append({"path": rel, "co": True})
        self._atomic(data)
        for entry in entries:
            self._move_to_archive(entry.relative_to(self.output).as_posix())

    def restore(self):
        if not self.marker.is_file():
            return False
        data = json.loads(self.marker.read_text(encoding="utf-8"))
        for row in reversed(data.get("tep", [])):
            rel = Path(row["path"])
            source = self.archive / "du-lieu" / rel
            target = self.output / rel
            if rel.is_absolute() or not source.resolve().is_relative_to((self.archive / "du-lieu").resolve()) or not target.resolve().is_relative_to(self.output):
                raise ValueError("Sổ bản lưu có đường dẫn không an toàn.")
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.is_dir(): shutil.rmtree(target)
                self._replace_retry(source, target)
            elif not row.get("co") and target.exists():
                if target.is_dir(): shutil.rmtree(target)
                else: target.unlink()
        package = self.output / "goi-dang"
        previous = set(data.get("package_before", []))
        if "package_before" in data and package.is_dir():
            for item in package.iterdir():
                if item.name not in previous:
                    if item.is_dir(): shutil.rmtree(item)
                    else: item.unlink()
        self.active = False
        self.marker.unlink(missing_ok=True)
        self._cleanup()
        return True

    def recover(self):
        if self.marker.is_file():
            self.restore()
            return True
        if self.archive.exists():
            self._cleanup()
        return False

    def has_previous(self):
        video = self.output / f"{self.slug}__{self.style}.mp4"
        archived_video = self.archive / "du-lieu" / video.name
        package_video = self.output / "goi-dang" / "video-9x16.mp4"
        if not self.marker.is_file(): return video.exists() or package_video.exists()
        try:
            rows = json.loads(self.marker.read_text(encoding="utf-8")).get("tep", [])
            return any(row.get("co") and (row.get("path") == video.name or row.get("path") == "goi-dang/video-9x16.mp4")
                       for row in rows) or archived_video.exists()
        except (OSError, ValueError, TypeError):
            return False

    def commit(self):
        if self.marker.exists():
            self.marker.unlink()
        self.active = False
        self._cleanup()

    def _cleanup(self):
        try:
            shutil.rmtree(self.archive)
        except OSError:
            pass
