# HANDOVER — Kho Video AI

- **Trạng thái hiện tại:** KVAI-M2A hoàn tất Task 12–13; không commit/push. Các trạng thái chờ của M0/M1 bên dưới là ghi chú lịch sử.

## Bàn giao KVAI-M2A (Task 12–13)

- **Đã làm:** Tạo pipeline prep có cache cho chuẩn hóa, lọc ồn, ASR và dò mặt; xuất audio mono 48 kHz đã lọc, audio 16 kHz, transcript, câu có cờ, mặt, màu gốc, transcript Markdown và kế hoạch nháp. Thêm xử lý thiếu mô hình ASR. Tạo bộ giải EditPlan → ResolvedPlan với kiểm neo, khoảng bỏ chồng nhau, trường sửa chữ, chữ số, tiêu đề, nhạc và bỏ hết từ.
- **Tệp đã sửa/tạo:** kvai/asr.py, kvai/cli.py, kvai/prep/__init__.py, kvai/prep/run.py, kvai/prep/transcript_md.py, kvai/plan/__init__.py, kvai/plan/draft.py, kvai/plan/resolve.py, assets/tu-dien.txt, tests/conftest.py, tests/test_prep.py, tests/test_draft.py, tests/test_resolve.py, HANDOVER.md.
- **Kiểm tra đã chạy:**
  - .venv\Scripts\python -m pytest -q tests/test_prep.py tests/test_draft.py — ban đầu FAIL vì module Task 12 chưa tồn tại; sau cài đặt PASS (5 passed).
  - .venv\Scripts\python -m pytest -q tests/test_prep.py tests/test_draft.py tests/test_resolve.py — PASS (12 passed).
  - .venv\Scripts\python -m pytest -q -m "not slow" — PASS, **69 passed in 73.54s**.
  - .venv\Scripts\python -m kvai prep --help — PASS, hiển thị video và --style.
  - git diff --check — PASS.
- **Rủi ro/giới hạn:** Chưa chạy prep trên video thật; test pipeline mock các bước nặng và xác nhận cache ASR bằng lần chạy thứ hai. Chạy thực tế cần mô hình và tệp đầu vào được cấu hình.
- **Đề xuất sửa kế hoạch:** Task 12 nên làm rõ mốc kết thúc hiển thị của câu gần trùng: assertion cho C2 kỳ vọng 00:06.0, tương ứng thời điểm bắt đầu C3, trong khi thời điểm cuối của C2 trong vali.json là 00:05.25. Hiện bản chép lời dùng thời điểm bắt đầu câu đích gần trùng cho mốc kết thúc C2 để đáp ứng assertion. Ngoài ra, draft.make(sentences, words, params) không nhận style dù EditPlan.style là bắt buộc; prep.run hiện gán style đã chọn khi ghi edit_plan.draft.json.

- **Ngày:** 2026-12-02
- **Agent:** Claude (không có thợ đang ghi)
- **Mã task:** KVAI-M2A (`D:\AI\_DIEU_PHOI\TASK_KVAI-M2A.md`) — Task 12–13 (prep, kế hoạch dựng). Phần mã M0 + M1 (Task 1–10) đã nghiệm thu.
- **Nhánh:** `main`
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

## Nghiệm thu KVAI-M2A (Codex làm Task 12–13)
- Đạt, không phải sửa: phạm vi đúng, tệp UTF-8 đúng, chốt chặn số/giá đúng (đổi chữ số cần `doi_so`, xóa số cũng chặn, số đọc thành chữ số → cảnh báo). `pytest -q -m "not slow"` **69 passed**.
- **Chờ:** chủ dự án duyệt bản bổ sung thiết kế hướng 3 (`docs/superpowers/specs/2026-12-02-huong-3-ket-hop-design.md`) trước khi giao việc tiếp.

## Ghi chú cho task sau
- TASK ghi "Commit: KHÔNG — Claude commit khi nghiệm thu"; nhắc thợ **ghi tệp bằng UTF-8** (không dùng `Set-Content`/`Out-File` mặc định của PowerShell 5.1).
- Học DNA ~6–8 phút/video mẫu 5 phút. Task 19 (QC đo lại video ra): cân nhắc `caption_sample_fps` thấp hơn.
