# Nhật ký — Kho Video AI

## 2026-12-01
- Chốt ý tưởng: video gốc là người nói trước máy; phạm vi "chỉ làm sạch"; cách A (skill riêng, Python + FFmpeg).
- Duyệt thiết kế và kế hoạch thi công (21 task, mốc M0–M3); chọn giao thợ Codex.
- Khởi tạo kho git, khung điều phối (`CLAUDE.md`, `AGENTS.md`, `HANDOVER.md`).
- Môi trường (chủ dự án duyệt tải về): `.venv` + gói; 3 mô hình ASR (`assets/models/asr/`, đã chạy được khi ngắt mạng); DeepFilterNet, RNNoise, MediaPipe; 19 font tĩnh đủ dấu. Sửa: chỉ giữ `opencv-contrib-python`; ghim `av==16.1.0` (bản 19 hỏng với faster-whisper 1.2.1); bổ sung `tokenizer.json` cho PhoWhisper (từ vinai) và EraX. Đã thử phụ đề `.ass` tiếng Việt qua đường dẫn có dấu: đạt.
