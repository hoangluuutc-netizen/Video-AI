# HANDOVER — Kho Video AI

- **Ngày:** 2026-12-02
- **Agent:** Codex — KVAI-M2A
- **Mã task:** KVAI-M2A (`D:\AI\_DIEU_PHOI\TASK_KVAI-M2A.md`) — Task 12–13 (prep, kế hoạch dựng). Phần mã M0 + M1 (Task 1–10) đã nghiệm thu.
- **Nhánh:** `task/KVAI-M2A`
- **Trạng thái:** Chờ chủ dự án: (1) 1–2 phút video nói trước máy trong `bench/` → Task 3 Step 6–7 (chọn mô hình ASR, chốt M0); (2) 5–10 video mẫu trong `mau/<ten-phong-cach>/` → Task 11 (học DNA thật, chốt M1). `build-dna` cần (1) xong trước.

## Nghiệm thu KVAI-M0 (Codex làm, Claude sửa 3 lỗi)
- DeepFilterNet bị bỏ qua âm thầm (tệp tạm C:→D:) → thư mục tạm cùng ổ + cảnh báo; thử QSV khung 16×16 → 1280×720; `load_vocab` bỏ dòng `#`.

## Nghiệm thu KVAI-M1A (Codex làm Task 4–8, Claude sửa)
- `conftest.py` gốc: thư mục tạm pytest mới mỗi lần chạy theo tài khoản (Claude/sandbox Codex không mở được thư mục của nhau).
- Câu gần trùng: Codex lách test → `prefix_frac = 0.5`. OCR: giới hạn cạnh 960 (nhanh ~6 lần), bỏ dò lặp. `change_times` sửa thành lúc phụ đề đổi cụm thật sự.

## Nghiệm thu KVAI-M1B (Codex làm Task 9–10, Claude sửa)
- Codex ghi `HANDOVER.md` bằng bảng mã sai (mất dấu tiếng Việt) → Claude viết lại tệp này. Mã nguồn và `SKILL.md` vẫn UTF-8 đúng.
- `push_in_ratio` chỉ tính trên cú máy có mặt (trước chia cho cả cảnh phụ).
- Số dòng phụ đề: đếm **dòng** (`captions._line_count`, gộp hộp cùng hàng) thay vì số hộp; DNA lấy p75 thay vì max.
- `finalize`: chép `rules.md` ra `v<N>/rules.md` (khâu dựng đọc ở đó); tạo kiểu `Title` (cỡ ×1,3) khi DNA có tiêu đề.
- Kết quả: `pytest -q -m "not slow"` **57 passed**; `kvai build-dna --help` chạy.

## Ghi chú cho task sau
- TASK ghi "Commit: KHÔNG — Claude commit khi nghiệm thu"; nhắc thợ **ghi tệp bằng UTF-8** (không dùng `Set-Content`/`Out-File` mặc định của PowerShell 5.1).
- Học DNA ~6–8 phút/video mẫu 5 phút. Task 19 (QC đo lại video ra): cân nhắc `caption_sample_fps` thấp hơn.
