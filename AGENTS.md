# AGENTS.md — Kho Video AI (thợ Codex/Antigravity đọc trước khi làm)

## Đọc gì
1. Tệp này, `HANDOVER.md`, TASK được giao (`D:\AI\_DIEU_PHOI\TASK_<mã>.md`).
2. Trong kế hoạch `docs/superpowers/plans/2026-12-01-auto-style-video-editor.md`: các mục chung đầu tệp (**Global Constraints, Review Focus, Cấu trúc tệp, Kiểu dữ liệu dùng chung, Tham số mặc định, Test & fixture dùng chung**) + **đúng các Task mà TASK chỉ định**.
3. Thiết kế `docs/superpowers/specs/…-design.md` chỉ đọc khi cần làm rõ một điểm.

## Môi trường
- Python: `.venv\Scripts\python` (đã cài sẵn mọi gói). FFmpeg trên PATH.
- **Sandbox không có mạng:** không `pip install`, không tải mô hình/font/công cụ. Thiếu gói hoặc tệp → dừng, ghi rõ vào `HANDOVER.md`.

## Cách làm
- TDD đúng thứ tự Step của kế hoạch: viết test → chạy thấy FAIL → cài đặt → chạy thấy PASS.
- **Giữ nguyên** tên hàm, tham số, kiểu trả về, tên trường trong kế hoạch — các task sau dựa vào. Kế hoạch sai/thiếu: làm theo cách hợp lý nhất, ghi vào `HANDOVER.md` mục "Đề xuất sửa kế hoạch". Không sửa tệp trong `docs/superpowers/`.
- Mã: tên hàm/biến tiếng Anh như kế hoạch; thông báo cho người dùng tiếng Việt có dấu; mọi tệp UTF-8; đường dẫn bằng `pathlib`; gọi FFmpeg bằng danh sách tham số (không qua shell).
- Không đọc/không đụng: `mau/`, `dau-vao/`, `thanh-pham/`, `assets/models/`, `tools/`, `.venv/`, `.env`.

## Kiểm tra & bàn giao
- Trước khi commit: `.venv\Scripts\python -m pytest -q -m "not slow"` đạt 100%. Không chạy test `slow` trừ khi TASK ghi rõ.
- Commit trên nhánh `task/<mã>` khi TASK cho phép. Không push, không merge, không đổi nhánh.
- Xong hoặc phải dừng: cập nhật `HANDOVER.md` — đã làm, còn dở, tệp đã sửa, lệnh đã chạy + kết quả, rủi ro, đề xuất sửa kế hoạch.
