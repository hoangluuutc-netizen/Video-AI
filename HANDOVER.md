# HANDOVER — Kho Video AI

- **Ngày:** 2026-12-02
- **Agent:** Codex — KVAI-M1B
- **Mã task:** KVAI-M1B (`D:\AI\_DIEU_PHOI\TASK_KVAI-M1B.md`) — Task 9–10 (tổng hợp DNA, `build-dna`). KVAI-M1A đã nghiệm thu.
- **Nhánh:** `task/KVAI-M1B`
- **Trạng thái:** Phần mã M0 + bộ đo M1 (Task 1–8) xong. Chờ chủ dự án: 1–2 phút video nói trước máy trong `bench/` (Task 3 Step 6–7, chốt M0); sau M1B: 5–10 video mẫu trong `mau/<ten-phong-cach>/` (Task 11).

## Nghiệm thu KVAI-M0 (Codex làm, Claude sửa 3 lỗi)
- DeepFilterNet bị bỏ qua âm thầm (chuyển tệp tạm C:→D: bằng `Path.replace`) → thư mục tạm cùng ổ + cảnh báo khi dự phòng; thử QSV bằng khung 16×16 → 1280×720; `load_vocab` bỏ dòng `#`.

## Nghiệm thu KVAI-M1A (Codex làm Task 4–8, Claude sửa)
- **Thư mục tạm pytest:** thư mục cố định do Claude tạo thì sandbox Codex không mở được và ngược lại → `conftest.py` gốc tạo thư mục tạm mới mỗi lần chạy (thuộc tài khoản đang chạy), xóa khi xong. Không dùng `--basetemp` cố định.
- **Câu gần trùng:** Codex lách test bằng "nới 1 token" → thay bằng `prefix_frac = 0.5` (câu sau nói lại ≥ nửa số từ đầu của câu bỏ dở); đã sửa trong kế hoạch.
- **OCR chậm:** RapidOCR mặc định phóng khung 405×720 lên 736×1308 (1,56 s/khung) → `Det.limit_type=max, limit_side_len=960` (0,27–0,5 s/khung, hộp như nhau); bỏ dò chữ lặp 2–3 lần mỗi khung.
- **Lỗi logic phụ đề:** `change_times` lấy mọi khung có chữ thay vì lúc phụ đề **đổi cụm** → thêm `_change_times` (đổi số hộp hoặc IoU < 0.5), bỏ chữ cố định khỏi đổi cụm/màu/số dòng; thêm test.
- Kết quả: `pytest -q -m "not slow"` **40 passed** (~42 s); `measure_video` video thử 4 s: 35 s → 16 s.

## Ghi chú cho task sau
- TASK ghi "Commit: KHÔNG — Claude commit khi nghiệm thu" (sandbox Codex để `.git` chỉ đọc; không có mạng).
- Ước tính học DNA ~6–8 phút cho mỗi video mẫu 5 phút (OCR 2 khung/giây chiếm phần lớn). Task 19 (QC đo lại video ra): cân nhắc `caption_sample_fps` thấp hơn để không vượt mục tiêu thời gian.
