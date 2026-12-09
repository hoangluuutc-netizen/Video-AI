# AGENTS.md — Kho Video AI (thợ Codex/Antigravity đọc trước khi làm)

## Đọc gì
1. Tệp này, `HANDOVER.md`, TASK được giao (`D:\AI\_DIEU_PHOI\TASK_<mã>.md`).
2. Trong kế hoạch `docs/superpowers/plans/2026-12-01-auto-style-video-editor.md`: các mục chung đầu tệp (**Global Constraints, Review Focus, Cấu trúc tệp, Kiểu dữ liệu dùng chung, Tham số mặc định, Test & fixture dùng chung**) + **đúng các Task mà TASK chỉ định**.
3. Thiết kế `docs/superpowers/specs/…-design.md` chỉ đọc khi cần làm rõ một điểm.

## Môi trường
- Thư mục làm việc: `D:\AI\tạo video AI\dung-video` (mô-đun trong repo `tạo video AI`). Chỉ sửa trong thư mục này; không đụng phần Node/Remotion của dự án mẹ.
- Python: `.venv\Scripts\python` (đã cài sẵn mọi gói). FFmpeg trên PATH.
- **Sandbox không có mạng:** không `pip install`, không tải mô hình/font/công cụ. Thiếu gói hoặc tệp → dừng, ghi rõ vào `HANDOVER.md`.

## Cách làm
- TDD đúng thứ tự Step của kế hoạch: viết test → chạy thấy FAIL → cài đặt → chạy thấy PASS.
- **Giữ nguyên** tên hàm, tham số, kiểu trả về, tên trường trong kế hoạch — các task sau dựa vào. Kế hoạch sai/thiếu: làm theo cách hợp lý nhất, ghi vào `HANDOVER.md` mục "Đề xuất sửa kế hoạch". Không sửa tệp trong `docs/superpowers/`.
- Mã: tên hàm/biến tiếng Anh như kế hoạch; thông báo cho người dùng tiếng Việt có dấu; đường dẫn bằng `pathlib`; gọi FFmpeg bằng danh sách tham số (không qua shell).
- **Mọi tệp ghi bằng UTF-8** (công cụ sửa tệp, hoặc Python `write_text(..., encoding="utf-8")`). **Không** dùng `Set-Content`/`Out-File`/`>` của PowerShell 5.1 để ghi tệp có tiếng Việt — chúng ghi sai bảng mã, mất dấu (đã xảy ra với `HANDOVER.md` ở KVAI-M1B).
- **Không lách test:** không nới ngưỡng/điều kiện chỉ để test qua. Test mâu thuẫn với kế hoạch → dừng chỗ đó, ghi rõ trong `HANDOVER.md`.
- **Không commit** (sandbox để `.git` chỉ đọc) — Claude commit khi nghiệm thu.
- Không đọc/không đụng: `mau/`, `dau-vao/`, `thanh-pham/`, `assets/models/`, `tools/`, `.venv/`, `.env`.

## Kiểm tra & bàn giao
- Trước khi commit: `.venv\Scripts\python -m pytest -q -m "not slow"` đạt 100%. Không chạy test `slow` trừ khi TASK ghi rõ.
- Làm trên nhánh `task/<mã>` đã checkout sẵn. Không commit, không push, không merge, không đổi nhánh.
- Xong hoặc phải dừng: cập nhật `HANDOVER.md` — đã làm, còn dở, tệp đã sửa, lệnh đã chạy + kết quả, rủi ro, đề xuất sửa kế hoạch.
