"""Cấu hình pytest dùng chung cho toàn dự án.

Thư mục tạm: mỗi lần chạy tạo một thư mục mới thuộc **tài khoản đang chạy** (Claude hoặc sandbox Codex)
rồi xóa khi xong. Thư mục cố định (`.pytest_tmp`, `pytest-of-<user>`) do bên này tạo thì bên kia
không mở được vì khác quyền truy cập.
"""

import shutil
import tempfile

import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    if not config.option.basetemp:
        config.option.basetemp = tempfile.mkdtemp(prefix="kvai-pytest-")
        config._kvai_basetemp = config.option.basetemp


def pytest_unconfigure(config):
    path = getattr(config, "_kvai_basetemp", None)
    if path:
        shutil.rmtree(path, ignore_errors=True)
