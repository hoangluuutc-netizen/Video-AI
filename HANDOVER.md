# HANDOVER — Kho Video AI

- **Ngày:** 2026-12-02
- **Agent:** Codex — KVAI-M1C
- **Mã task:** KVAI-M1C (`D:\AI\_DIEU_PHOI\TASK_KVAI-M1C.md`) — Task 22–23 của kế hoạch bổ sung hướng 3 (bộ đo + DNA cho TVC)
- **Nhánh:** `task/KVAI-M1C`
- **Trạng thái:** Đổi sang **hướng 3** (làm sạch video nói + chất hình TVC + cảnh phụ). Thiết kế bổ sung `docs/superpowers/specs/2026-12-02-huong-3-ket-hop-design.md` và kế hoạch bổ sung `docs/superpowers/plans/2026-12-02-huong-3-ket-hop.md` đã commit. Task 1–10, 12–13 đã nghiệm thu.
- **Chờ chủ dự án:** video giọng 1–2 phút trong `bench/` (chọn mô hình ASR); cảnh quay sản phẩm trong `kho-canh/<ma-san-pham>/`. 11 TVC đã có trong `mau/` (dùng ở Task 11 sau M1C).

## Đã nghiệm thu (tóm tắt — chi tiết ở `D:\AI\_DIEU_PHOI\LICH_SU_DUYET.md`)
- **M0** (Task 1–3 phần mã): Claude sửa DeepFilterNet bị bỏ qua âm thầm (tệp tạm khác ổ), thử QSV khung quá nhỏ, `load_vocab` bỏ `#`.
- **M1A** (Task 4–8): thư mục tạm pytest theo tài khoản (`conftest.py` gốc); `prefix_frac = 0.5`; OCR nhanh ~6 lần; `change_times` đúng nghĩa đổi cụm.
- **M1B** (Task 9–10): `push_in_ratio` chỉ cú máy có mặt; đếm dòng phụ đề theo hàng; `finalize` chép `rules.md` + kiểu `Title`.
- **M2A** (Task 12–13): đạt, không sửa. `pytest -q -m "not slow"` **69 passed**.

## Ghi chú cho thợ
- Không commit (sandbox `.git` chỉ đọc); ghi tệp UTF-8; không lách test (xem `AGENTS.md`).
- Không chạy `build-dna` trên video thật trong `mau/`; test dùng video tổng hợp.
- Học DNA ~6–8 phút/video mẫu 5 phút (OCR chiếm phần lớn).

## Bàn giao của thợ (ghi bên dưới)
