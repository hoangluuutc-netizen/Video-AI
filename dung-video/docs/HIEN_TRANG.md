# Hiện trạng — Kho Video AI

## GD2 — Biến thể quảng cáo Facebook (15/12/2026)
- Đã viết pipeline `kvai bien-the`: đọc `work/bien_the.toml`, dùng chung chốt chữ GD1A2, khớp câu mở/cắt theo `_word_times`, tạo video 9:16/4:5, CSV BOM và phiếu kiểm; Dashboard chỉ đọc báo cáo/CSV, không tự tạo quảng cáo.
- Đã thêm Luồng 5 cho skill và test đơn vị + test dựng FFmpeg. Trạng thái nghiệm thu cập nhật trong `HANDOVER.md` sau khi chạy đủ lệnh TASK.

## GĐ 1b — Đa tỉ lệ Facebook (15/12/2026)
- Đã viết trên `task/GD1B-DA-TI-LE`: gói đăng 4:5, 1:1, web, ảnh bìa/poster; chọn Y theo trung vị mặt có trọng số thời lượng, phụ đề theo canvas, Dashboard hiển thị tỷ lệ có thật.
- Kiểm đạt: pytest not slow 263 passed; FFmpeg thật 4:5 1 passed; `npm.cmd test` 207/207; e2e tự động 1/1; validate-assets, smoke-test, diff-check đạt.
- Chờ Claude nghiệm thu hình trên fixture theo TASK; chưa đo thời gian trên video mẫu. Không commit/push/merge.

> **Vị trí mới (09/12/2026):** `D:\AI\tạo video AI\dung-video` — mô-đun của dự án tạo video AI (repo chung, có remote GitHub; không push khi chưa duyệt). `D:\Kho Video AI` chỉ còn bản cũ, không dùng.

- **Giai đoạn:** sau mốc M3 — M4 (dựng thật cả 3 phong cách): M4A–M4C xong (09/12/2026); kế tiếp KVAI-M4E (trình bày chữ trong cảnh phụ, mặt `dien-anh` sáng hơn).
- **Đã chốt:** thiết kế gốc `docs/superpowers/specs/2026-12-01-auto-style-video-editor-design.md` + hướng 3 `docs/superpowers/specs/2026-12-02-huong-3-ket-hop-design.md`; kế hoạch Task 1–21 + 22–29 đã thi công xong.
- **Phong cách đã duyệt (v1):** `toi-gian` (A), `dien-anh` (B), `thuong-mai` (C) — `dna/<phong-cach>/current.txt`.
- **Kho cảnh:** `kho-canh/vi-nu-den` (ví da nữ đen, 11 cảnh).
- **Video thật:** `thanh-pham/video-mau/` (`thuong-mai`, điểm khớp 100%), `thanh-pham/video-mau-toi-gian/` (92,9%), `thanh-pham/video-mau-dien-anh/` (92,9%) — đều 8/8 kiểm bắt buộc; mẫu chuẩn hồi quy `dna/<phong-cach>/v1/golden/` cho cả 3 phong cách.
- **Sổ tay:** Claude đọc `.claude/skills/auto-style-video-editor/SKILL.md`; chủ dự án đọc `docs/HUONG_DAN.md`.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` (186 passed) · sau khi sửa mã: `python -m kvai golden check --style <phong-cach>` (3 phong cách).
- **Lỗi tồn đọng:** không có lỗi chặn. Cần sửa (KVAI-M4E): phụ đề/nhãn đè sản phẩm trong cảnh phụ, nhãn nhỏ; mặt `dien-anh` hơi tối. Hạn chế: `pause` `toi-gian` = 0 khi giọng nguồn nói liền; PhoWhisper ít dấu câu → câu dài; nhận dạng không y hệt giữa các lần chạy (golden dùng bản chép lời đã lưu); chuẩn bị ~3 phút cho 1 phút video; tệp Codex tạo trong `golden/work` Claude không xóa được (dời sang `.pytest_tmp/khoa-codex/`).
- **Đề xuất tiếp:** giao KVAI-M4E; chủ dự án nghe lại các chỗ sửa chữ "100%" và "bảo là".
