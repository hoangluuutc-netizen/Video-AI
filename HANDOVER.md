# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Codex (chuyển từ Antigravity — agy hết hạn mức 429, hồi sau ~53h)
- **Mã task:** TOIUU-V1-UI — Vòng 1 / P3: tối giản giao diện Dashboard (`D:\AI\_DIEU_PHOI\TASK_TOIUU-V1-UI.md`)
- **Nhánh:** `task/TOIUU-V1-UI`
- **Trạng thái:** Đã giao Codex (Antigravity chưa sửa tệp nào trước khi hết hạn mức). Vòng 1: P1 (Vision QC) đã gộp + đẩy `6c2b904`; P2 (vùng an toàn) **dừng, chưa gộp**, nhánh `task/TOIUU-V1-SAFEZONE` giữ nguyên, chờ chủ dự án quyết (`docs/toi-uu/SO_QUYET_DINH.md` D1-2). Nội dung P1 bên dưới là bàn giao cũ.

## Đã làm

- Không có `GEMINI_API_KEY`, thiếu ảnh tham chiếu hoặc lỗi gọi Vision QC → `source: 'chua-cham'`, không điểm, `passed: false`; ảnh keyframe lỗi kỹ thuật vẫn giữ `issues`.
- Chỉ retry khi đã chấm thật dưới ngưỡng. CLI và Dashboard dùng chung quy tắc cập nhật QC; chưa chấm thì `qcStatus: 'pending'`, tự duyệt chỉ khi chấm thật và đạt.
- Test điểm cao dùng khóa giả và hàm chấm tiêm vào; không gọi API tính phí.

## Kiểm tra

- `npm.cmd test` — **178/178 PASS**.
- `npm.cmd run test:e2e` — **17/17 PASS**; E2E dùng bản sao tạm và đã dọn dữ liệu.
- `node scripts/validate-assets.mjs` — đạt: 2 sản phẩm, 2 nhân vật, 3 template, 2 chiến dịch.
- `node scripts/smoke-test.mjs` — **100% PASS**.
- `studio: npm.cmd run typecheck` — đạt; `git diff --check` — đạt.

## Tệp đã sửa

`scripts/lib/vision-qc.mjs`, `scripts/generate-media.mjs`, `scripts/dashboard-server.mjs`, `scripts/tests/flow-inheritance.test.mjs`, `docs/NHAT_KY.md`, `HANDOVER.md`.

## Lỗi phát hiện / bước tiếp theo

- Không còn lỗi sau kiểm tra; không phát sinh thay đổi trong vùng dữ liệu sản phẩm.
- Claude xem diff và commit sau nghiệm thu.
