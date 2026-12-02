# Hiện trạng — Kho Video AI

- **Giai đoạn:** đã chốt mốc **M3** (03/12/2026) — skill `auto-style-video-editor` dùng được từ đầu đến cuối.
- **Đã chốt:** thiết kế gốc `docs/superpowers/specs/2026-12-01-auto-style-video-editor-design.md` + hướng 3 `docs/superpowers/specs/2026-12-02-huong-3-ket-hop-design.md`; kế hoạch Task 1–21 + 22–29 đã thi công xong.
- **Phong cách đã duyệt (v1):** `toi-gian` (A), `dien-anh` (B), `thuong-mai` (C) — `dna/<phong-cach>/current.txt`.
- **Kho cảnh:** `kho-canh/vi-nu-den` (ví da nữ đen, 11 cảnh).
- **Video thật:** `thanh-pham/video-mau/video-mau__thuong-mai.mp4` — 8/8 kiểm bắt buộc đạt, điểm khớp phong cách 92,9%; mẫu chuẩn hồi quy `dna/thuong-mai/v1/golden/` (kèm bản chép lời; `golden check` đạt 2/2 lần).
- **Sổ tay:** Claude đọc `.claude/skills/auto-style-video-editor/SKILL.md`; chủ dự án đọc `docs/HUONG_DAN.md`.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` (181 passed) · sau khi sửa mã: `python -m kvai golden check --style thuong-mai`.
- **Lỗi tồn đọng:** không có lỗi chặn. Hạn chế: chỉ số `cut_framing_change_ratio` 0,35 (dải DNA 0,47–0,73, chỉ tham khảo); nhãn cảnh phụ nhỏ (~52 px); PhoWhisper ít dấu câu → câu dài; nhận dạng không y hệt giữa các lần chạy (lời không mất nhờ lấp lỗ, nhưng cách chia câu có thể khác); chuẩn bị ~3 phút cho 1 phút video.
- **Đề xuất tiếp:** dựng thêm video thật ở phong cách `toi-gian`/`dien-anh` và lưu mẫu chuẩn cho từng phong cách; tinh chỉnh nhịp đổi khung nếu chủ dự án thấy video còn ít biến hóa.
