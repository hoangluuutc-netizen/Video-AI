# HANDOVER — Kho Video AI

- **Ngày:** 2026-12-02
- **Agent:** Codex — KVAI-M1A
- **Mã task:** KVAI-M1A (`D:\AI\_DIEU_PHOI\TASK_KVAI-M1A.md`) — Task 4–8 của kế hoạch (bộ đo dùng chung)
- **Nhánh:** `task/KVAI-M1A`
- **Trạng thái:** Đang giao Codex. Song song: chờ chủ dự án đặt 1–2 phút video nói trước máy vào `bench/` → Task 3 Step 6–7 (thử 3 mô hình ASR, chọn mô hình, chốt mốc M0).

## Nghiệm thu của Claude (02/12/2026)
- Codex không commit được: sandbox `workspace-write` để `.git` chỉ đọc → **TASK sau ghi "Commit: Claude commit khi nghiệm thu"**.
- Sửa khi nghiệm thu: (1) `denoise.py` — DeepFilterNet ghi ra thư mục tạm ổ C: rồi `Path.replace` sang ổ D: → lỗi bị nuốt, luôn rơi về arnndn; nay thư mục tạm cùng ổ với tệp ra + ghi cảnh báo khi phải dự phòng; thêm test `test_denoise_uses_deepfilter_across_drives`. (2) `ffmpeg._encoder_available` thử QSV bằng khung 16×16 (quá nhỏ) → luôn rơi về libx264; nay 1280×720. (3) `asr.load_vocab` bỏ dòng `#`; thêm test. (4) pytest dùng `--basetemp=.pytest_tmp -p no:cacheprovider` (thư mục tạm chung do sandbox tạo thì tài khoản thường không mở được).
- Kết quả: `pytest -q -m "not slow"` **15 passed**; `kvai doctor` mã 0, chọn `h264_qsv`.

## Đã làm

- Task 1 Step 2–5: thêm gói `kvai`, cấu hình TOML, toàn bộ mô hình dùng chung, FFmpeg helpers, cache, CLI `doctor` và fixture kiểm thử tổng hợp.
- Task 2 Step 4–5: thêm dò glyph tiếng Việt, tên họ font, lọc danh sách font hỗ trợ; font trong `assets/fonts/` đều được `doctor` kiểm tra.
- Task 3 Step 1–5: thêm tách âm WAV, DeepFilterNet với dự phòng arnndn, ASR từ vựng tiếng Việt với VAD/timestamps, WER/RTF và lệnh `asr-bench`.
- Tạo `tests/fixtures/vali.json` và `dna_min.json`, gồm 5 câu theo nội dung kế hoạch, C2 ở khoảng 00:03.9–00:06.0, ID liên tục và thời gian tăng.

## Kiểm tra đã chạy

- `.venv\Scripts\python -m pytest -q tests/test_config.py tests/test_models.py tests/test_ffmpeg.py tests/test_cache.py` → ban đầu FAIL khi chưa có gói `kvai`; sau cài đặt nhóm Task 1: **7 passed**.
- `.venv\Scripts\python -m pytest -q tests/test_fonts.py` → **3 passed**.
- `.venv\Scripts\python -m pytest -q tests/test_asr.py tests/test_denoise.py` → **3 passed**.
- `.venv\Scripts\python -m pytest -q -m "not slow"` → **13 passed**.
- `.venv\Scripts\python -m kvai doctor` → mã **0**; thông báo cảnh báo chưa chọn mô hình ASR như dự kiến.
- `.venv\Scripts\python -m kvai asr-bench --help` → mã **0**.
- `git diff --check` → không phát hiện whitespace lỗi.

## Tệp đã sửa/tạo

- `pyproject.toml`, `kvai.toml`, `kvai/__init__.py`, `kvai/__main__.py`, `kvai/cli.py`, `kvai/config.py`, `kvai/models.py`, `kvai/ffmpeg.py`, `kvai/cache.py`, `kvai/fonts.py`, `kvai/media.py`, `kvai/denoise.py`, `kvai/asr.py`, `kvai/bench.py`
- `tests/conftest.py`, `tests/test_config.py`, `tests/test_models.py`, `tests/test_ffmpeg.py`, `tests/test_cache.py`, `tests/test_fonts.py`, `tests/test_asr.py`, `tests/test_denoise.py`, `tests/fixtures/vali.json`, `tests/fixtures/dna_min.json`
- `HANDOVER.md`

## Còn dở / rủi ro

- Task 3 Step 6–7 nằm ngoài phạm vi Codex của task này: cần chủ dự án đưa video nói 1–2 phút, chuẩn hóa bản chữ, chạy benchmark ba mô hình, chọn mô hình rồi chốt mốc M0.
- Không có kiểm thử ASR bằng mô hình thật trong task; ASR được kiểm qua fake model như kế hoạch. Không cài gói, tải mô hình/font/công cụ hoặc truy cập mạng.
- Lệnh `git add` bị Git từ chối với `fatal: Unable to create 'D:/Kho Video AI/.git/index.lock': Permission denied`; do đó chưa thể stage/commit trong phiên sandbox này.

## Đề xuất sửa kế hoạch

- Không có.
