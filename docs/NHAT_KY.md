# Nhật ký — Kho Video AI

## 2026-12-01
- Chốt ý tưởng: video gốc là người nói trước máy; phạm vi "chỉ làm sạch"; cách A (skill riêng, Python + FFmpeg).
- Duyệt thiết kế và kế hoạch thi công (21 task, mốc M0–M3); chọn giao thợ Codex.
- Khởi tạo kho git, khung điều phối (`CLAUDE.md`, `AGENTS.md`, `HANDOVER.md`).
- Môi trường (chủ dự án duyệt tải về): `.venv` + gói; 3 mô hình ASR (`assets/models/asr/`, đã chạy được khi ngắt mạng); DeepFilterNet, RNNoise, MediaPipe; 19 font tĩnh đủ dấu. Sửa: chỉ giữ `opencv-contrib-python`; ghim `av==16.1.0` (bản 19 hỏng với faster-whisper 1.2.1); bổ sung `tokenizer.json` cho PhoWhisper (từ vinai) và EraX. Đã thử phụ đề `.ass` tiếng Việt qua đường dẫn có dấu: đạt.

## 2026-12-02
- Phần mã M0 (Task 1–3), M1 (Task 4–10), M2A (Task 12–13) do Codex làm, Claude nghiệm thu; Claude sửa nhiều lỗi khi nghiệm thu (DeepFilterNet bị bỏ qua âm thầm, QSV, OCR chậm 6 lần, `change_times`, đếm dòng phụ đề, `rules.md` + kiểu Title…).
- Chủ dự án đưa 11 TVC thương hiệu (không phải video nói) → chọn **hướng 3**: làm sạch video nói + chất hình học từ TVC + chèn cảnh phụ; nhịp nói dùng mặc định `[nhip_noi]`. Thiết kế + kế hoạch bổ sung đã duyệt.
- M1C (bộ đo TVC) + M1D (sửa đo trên TVC thật: khối nền chữ, chữ cao bất thường, đồng nhất 2–3 nhóm, tốc độ) đã nghiệm thu.
- Task 11: học DNA 3 phong cách — `toi-gian` (A), `dien-anh` (B), `thuong-mai` (C); Claude chọn font/màu nhấn, viết `rules.md`; sửa màu nhấn vô hình, tên font ASS, viền nhãn. **Chủ dự án duyệt cả 3 (v1). Chốt mốc M1.** `pytest` 95 passed.
- Còn chờ chủ dự án: video giọng trong `bench/` (chốt M0 — chọn mô hình ASR); cảnh quay sản phẩm trong `kho-canh/<ma>/`.
