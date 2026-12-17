from pathlib import Path
import os
import pytest
import kvai.giao_dich as giao_dich

from kvai.giao_dich import GiaoDich


def test_archive_moves_files_and_restores_exact_bytes(tmp_path):
    root = tmp_path / "thanh-pham" / "clip"
    work = root / "work"
    work.mkdir(parents=True)
    original = root / "clip__thuong-mai.mp4"
    original.write_bytes(b"video\x00bytes")
    item = work / "timeline.json"
    item.write_bytes(b'{"old":true}\r\n')
    pack = root / "goi-dang"
    pack.mkdir()
    try:
        os.link(original, pack / "video-9x16.mp4")
    except OSError:
        (pack / "video-9x16.mp4").write_bytes(original.read_bytes())
    tx = GiaoDich(root, "clip", "thuong-mai")
    tx.begin()
    tx.stash_package()
    assert not original.exists() and not item.exists()
    tx.restore()
    assert original.read_bytes() == b"video\x00bytes"
    assert item.read_bytes() == b'{"old":true}\r\n'
    assert (pack / "video-9x16.mp4").read_bytes() == b"video\x00bytes"
    if os.stat(original).st_ino != os.stat(pack / "video-9x16.mp4").st_ino:
        # Platforms without hardlink support still exercise exact-byte restoration above.
        assert (pack / "video-9x16.mp4").read_bytes() == original.read_bytes()


def test_archive_recovery_is_idempotent_and_commit_clears_marker(tmp_path):
    root = tmp_path / "clip"
    root.mkdir()
    video = root / "clip__s.mp4"
    video.write_bytes(b"old")
    tx = GiaoDich(root, "clip", "s")
    tx.begin()
    assert GiaoDich(root, "clip", "s").recover()
    assert not GiaoDich(root, "clip", "s").recover()
    assert video.read_bytes() == b"old"
    tx = GiaoDich(root, "clip", "s")
    tx.begin()
    tx.commit()
    assert not (root / ".ban-truoc" / "so.json").exists()


def test_first_build_needs_no_archive(tmp_path):
    root = tmp_path / "clip"
    root.mkdir()
    tx = GiaoDich(root, "clip", "s")
    tx.begin()
    assert not tx.active
    assert not tx.has_previous()
    tx.commit()


def test_restore_removes_files_created_in_package_after_old_package_was_stashed(tmp_path):
    root = tmp_path / "clip"; pack = root / "goi-dang"; pack.mkdir(parents=True)
    (root / "clip__s.mp4").write_bytes(b"old-video")
    (pack / "old.txt").write_bytes(b"old-package")
    tx = GiaoDich(root, "clip", "s"); tx.begin(); tx.stash_package()
    (pack / "new.txt").write_bytes(b"partial-new-package")
    tx.restore()
    assert (pack / "old.txt").read_bytes() == b"old-package"
    assert not (pack / "new.txt").exists()


def test_interrupted_move_restores_from_pre_written_journal(tmp_path, monkeypatch):
    root = tmp_path / "clip"; root.mkdir()
    video = root / "clip__s.mp4"; video.write_bytes(b"old-output")
    timeline = root / "work" / "timeline.json"; timeline.parent.mkdir(); timeline.write_bytes(b"old-timeline")
    move = GiaoDich._replace_retry; count = 0
    def interrupt(source, target):
        nonlocal count
        count += 1
        if count == 2: raise OSError("simulated interruption")
        return move(source, target)
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(interrupt))
    try: GiaoDich(root, "clip", "s").begin()
    except OSError: pass
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(move))
    assert GiaoDich(root, "clip", "s").recover()
    assert video.read_bytes() == b"old-output" and timeline.read_bytes() == b"old-timeline"


@pytest.mark.parametrize("interrupt_at", range(9))
def test_recovery_restores_when_interrupted_at_each_render_file_move(tmp_path, monkeypatch, interrupt_at):
    root = tmp_path / "clip"; (root / "work").mkdir(parents=True)
    expected = {}
    video = root / "clip__s.mp4"; video.write_bytes(b"render"); expected[video] = b"render"
    for i, name in enumerate(giao_dich.WORK_FILES):
        path = root / "work" / name; path.write_bytes(f"old-{i}".encode()); expected[path] = f"old-{i}".encode()
    replace = GiaoDich._replace_retry; count = 0
    def interrupt(source, target):
        nonlocal count
        if count == interrupt_at:
            count += 1
            raise OSError("simulated stop during move")
        count += 1
        return replace(source, target)
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(interrupt))
    with pytest.raises(OSError): GiaoDich(root, "clip", "s").begin()
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(replace))
    assert GiaoDich(root, "clip", "s").recover()
    assert {path: path.read_bytes() for path in expected} == expected


@pytest.mark.parametrize("interrupt_at", range(3))
def test_recovery_restores_package_when_interrupted_at_each_file_move(tmp_path, monkeypatch, interrupt_at):
    root = tmp_path / "clip"; pack = root / "goi-dang"; pack.mkdir(parents=True)
    old_video = root / "clip__s.mp4"; old_video.write_bytes(b"video")
    expected = {old_video: b"video"}
    for i in range(3):
        path = pack / f"old-{i}.dat"; path.write_bytes(f"pack-{i}".encode()); expected[path] = f"pack-{i}".encode()
    tx = GiaoDich(root, "clip", "s"); tx.begin()
    replace = GiaoDich._replace_retry; count = 0
    def interrupt(source, target):
        nonlocal count
        if count == interrupt_at:
            count += 1
            raise OSError("simulated stop during package move")
        count += 1
        return replace(source, target)
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(interrupt))
    with pytest.raises(OSError): tx.stash_package()
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(replace))
    assert GiaoDich(root, "clip", "s").recover()
    assert {path: path.read_bytes() for path in expected} == expected


def test_restore_can_resume_after_interruption_midway(tmp_path, monkeypatch):
    root = tmp_path / "clip"; (root / "work").mkdir(parents=True)
    (root / "clip__s.mp4").write_bytes(b"video")
    (root / "work" / "timeline.json").write_bytes(b"timeline")
    GiaoDich(root, "clip", "s").begin()
    replace = GiaoDich._replace_retry; count = 0
    def interrupt(source, target):
        nonlocal count
        count += 1
        if count == 2: raise OSError("interrupted restore")
        return replace(source, target)
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(interrupt))
    with pytest.raises(OSError): GiaoDich(root, "clip", "s").restore()
    monkeypatch.setattr(GiaoDich, "_replace_retry", staticmethod(replace))
    assert GiaoDich(root, "clip", "s").recover()
    assert (root / "clip__s.mp4").read_bytes() == b"video"
    assert (root / "work" / "timeline.json").read_bytes() == b"timeline"


def test_locked_file_retries_then_returns_actionable_vietnamese_message(tmp_path, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(giao_dich.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(giao_dich.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    monkeypatch.setattr(giao_dich.os, "replace", lambda *_: (_ for _ in ()).throw(PermissionError("locked")))
    with pytest.raises(PermissionError, match="Video đang mở ở chương trình khác"):
        GiaoDich._replace_retry(tmp_path / "old", tmp_path / "new")
    assert now[0] >= 10

