# CLAUDE.md — dung-video (Kho Video AI)

> Mô-đun của dự án **tạo video AI** (`D:\AI\tạo video AI`). Gộp 09/12/2026 từ `D:\Kho Video AI`, giữ nguyên lịch sử git (subtree). **Mọi lệnh chạy trong thư mục `dung-video\`.** Luật dự án mẹ (`../AGENTS.md`) áp dụng chung; trong thư mục này luật riêng dưới đây thắng.

## Thẻ dự án
- Mục tiêu: skill `auto-style-video-editor` — học "DNA phong cách" từ 5–10 video mẫu một lần, rồi tự làm sạch & dựng video người nói trước máy (9:16) theo DNA đó, không cần xem lại video mẫu.
- Stack: Python 3.12 (`.venv`), gói `kvai`, FFmpeg 9.0.2 (libass, `h264_qsv`); chạy CPU, không CUDA.
- Lệnh: kiểm tra `.venv\Scripts\python -m pytest -q -m "not slow"` · kiểm đủ `.venv\Scripts\python -m pytest -q` · môi trường `.venv\Scripts\python -m kvai doctor`.
- Đầu phiên đọc: `docs/HIEN_TRANG.md`, `HANDOVER.md`. Thiết kế: `docs/superpowers/specs/2026-12-01-auto-style-video-editor-design.md`. Kế hoạch: `docs/superpowers/plans/2026-12-01-auto-style-video-editor.md` (chỉ đọc task đang làm + các mục chung đầu tệp).
- Không đọc/không đụng: `mau/`, `dau-vao/`, `thanh-pham/` (video lớn), `assets/models/`, `tools/`, `.venv/`. `docs/NHAT_KY.md` chỉ đọc phần cuối.
- Điểm dừng riêng: tải gói/mô hình/font/công cụ mới (xin duyệt, ghi `docs/GIAY_PHEP.md`); dùng nhạc/font/mô hình không rõ giấy phép thương mại; xóa video của chủ dự án.
- MCP/công cụ: không.

## Quy trình điều phối chung
- Quy trình chung (phân cấp S/M/L, điểm dừng, nhãn trạng thái, báo cáo): `D:\AI\CLAUDE.md`; chọn thợ: `D:\AI\_DIEU_PHOI\ROUTING.md`. Khi mâu thuẫn, luật riêng của dự án này thắng.
- Thợ (Codex/Antigravity) đọc `AGENTS.md`, `HANDOVER.md` và TASK được giao trước khi làm.
- Chỉ một agent ghi vào repo tại một thời điểm; mỗi việc một nhánh `task/<mã>`; chỉ Claude tạo nhánh và gộp.
- Commit theo mốc (M0–M3) sau khi test đạt 100%, kèm ghi `docs/NHAT_KY.md`. Repo chung có remote GitHub (`origin`): **không push khi chủ dự án chưa duyệt**.
