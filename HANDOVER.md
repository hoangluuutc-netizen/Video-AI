# HANDOVER — Kho Video AI

- **Ngày:** 2026-12-02
- **Agent:** Codex — KVAI-M0
- **Mã task:** KVAI-M0 (`D:\AI\_DIEU_PHOI\TASK_KVAI-M0.md`)
- **Nhánh:** `task/KVAI-M0`
- **Trạng thái:** Đang giao Codex — phần mã mốc M0 (Task 1, Task 2 Step 4–5, Task 3 Step 1–5 của kế hoạch).

## Môi trường đã sẵn (Claude làm, không làm lại)
- `.venv` + gói (xem `docs/GIAY_PHEP.md`); `av==16.1.0`; chỉ `opencv-contrib-python`.
- Mô hình ASR: `assets/models/asr/{phowhisper-large-ct2, erax-wow-turbo-v1.1-ct2, large-v3-turbo}` (chạy được khi ngắt mạng).
- `tools/deep-filter.exe`, `assets/models/rnnoise/std.rnnn`, `assets/models/blaze_face_short_range.tflite`, 19 font tĩnh trong `assets/fonts/`.

## Bước tiếp theo
1. Codex làm TASK KVAI-M0, commit trên nhánh, cập nhật tệp này.
2. Claude nghiệm thu; chủ dự án gửi 1–2 phút video nói trước máy → thử 3 mô hình ASR (Task 3 Step 6) → chốt mốc M0.
