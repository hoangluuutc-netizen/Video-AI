# HANDOVER — Tạo video AI

## Cập nhật 2026-12-01 — TOIUU-V2-GIA (P4)

- **Agent:** Codex · **Nhánh:** `task/TOIUU-V2-GIA` · **Trạng thái:** Đã làm, chờ nghiệm thu.
- Đã thêm `formatVnd` dùng chung cho giá FFmpeg/Remotion; đồng bộ quy tắc `formatVND` trong dashboard. Dữ liệu giá gốc không bị sửa.
- **Tệp sửa:** `scripts/lib/vnd.mjs`, `scripts/export-cutlist.mjs`, `scripts/sync-studio.mjs`, `dashboard/script-template.js`, `scripts/tests/vnd.test.mjs`, `HANDOVER.md`.
- **Kiểm tra:** `npm.cmd test` — đạt, 185/185; `node scripts/validate-assets.mjs` — đạt (2 sản phẩm, 2 nhân vật, 3 templates, 2 chiến dịch).
- Không sửa `product.json`, không gọi API tính phí, không commit.
- **Tiếp theo:** Claude/chủ dự án xem diff và nghiệm thu; Claude xử lý commit theo quy trình.

- **Ngày:** 2026-12-01
- **Agent:** Codex
- **Mã task:** TOIUU-V2-GIA — Vòng 2 / P4: giá VND trên video (`D:/AI/_DIEU_PHOI/TASK_TOIUU-V2-GIA.md`)
- **Trạng thái:** Đã giao Codex trên nhánh `task/TOIUU-V2-GIA`. P2 bố cục 9:16 đã nghiệm thu, chủ dự án duyệt hình, gộp + đẩy `b67cdd8` (phần "Đã làm" bên dưới là bàn giao P2).

## Đã làm

- Cài đúng tọa độ 4 ô nhân vật và 4 ô sản phẩm trong TASK; sản phẩm giữ tỷ lệ, căn giữa, không crop, chuyển động dọc ±14 px. Giữ chuỗi crop và zoompan Ken Burns hiện có cho nhân vật.
- Đặt hook `(60,120,870,86)`, phụ đề `(60,1250,870,190)`, vạch cam cao 6 px; CTA/giá bố cục 3 `(60,1170,870,60)`. ASS dùng `MarginV=500`, `MarginL=84`, `MarginR=174`.
- Phụ đề hộp giới hạn tối đa 3 dòng: trên 3 dòng giảm cỡ 34 xuống 30, rồi cắt gọn với `…` nếu vẫn dài.
- Viết đủ 5 nhóm test bắt buộc, gồm kiểm tra tọa độ/3 tỷ lệ ảnh và bốn bố cục, filter, phụ đề, cùng đo khung phụ đề trong e2e D.

## Tệp đã sửa

- `scripts/lib/safe-zone.mjs`
- `scripts/export-cutlist.mjs`
- `scripts/lib/ass-subtitles.mjs`
- `scripts/tests/safe-zone.test.mjs`
- `scripts/tests/ass-subtitles.test.mjs`
- `tests/e2e/luong-chinh.spec.ts` (kịch bản D)
- `docs/NHAT_KY.md`
- `HANDOVER.md`

## Kiểm tra đã chạy

- `npm test`: PowerShell chặn `npm.ps1` theo Execution Policy; chạy shim tương đương `npm.cmd test`: **đạt, 183/183**.
- `npx.cmd playwright test -g "D —" --reporter=line`: **đạt, 1/1**.
- Không gọi API tính phí; không commit.

## Thiết kế / bước tiếp theo

- Không phát hiện tọa độ nào cần đổi; giữ nguyên bảng trong TASK.
- Chờ Claude/chủ dự án nghiệm thu diff và thực hiện các bước nghiệm thu ngoài phạm vi Codex (cả bộ kiểm tra/dựng khung hình theo TASK). Sau nghiệm thu, Claude xử lý commit.

## Chu trình tối ưu — tài liệu tham chiếu

- Kết quả từng vòng: `docs/toi-uu/VONG_1.md` · chỉ số: `docs/toi-uu/CHI_SO.md` · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md`.
- TASK: `D:\AI\_DIEU_PHOI\TASK_TOIUU-*.md`; kết quả thợ: `D:\AI\_DIEU_PHOI\ket-qua-codex\` và `ket-qua-agy\`.
