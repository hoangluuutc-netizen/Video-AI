# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Codex
- **Mã task:** TOIUU-V2-BOCUC — Vòng 2 / P2: cài đặt 4 bố cục 9:16 do Claude thiết kế (`D:/AI/_DIEU_PHOI/TASK_TOIUU-V2-BOCUC.md`)
- **Trạng thái:** Đã giao Codex trên nhánh `task/TOIUU-V2-BOCUC` (từ `main` + mã P2 Vòng 1 lấy từ `task/TOIUU-V1-SAFEZONE`).

## Chu trình tối ưu — đọc ở đâu

- Kết quả từng vòng: `docs/toi-uu/VONG_1.md` · chỉ số: `docs/toi-uu/CHI_SO.md` (đo: `node scripts/do-chi-so.mjs`) · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md`.
- TASK: `D:\AI\_DIEU_PHOI\TASK_TOIUU-*.md`; kết quả thợ: `D:\AI\_DIEU_PHOI\ket-qua-codex\` và `ket-qua-agy\`.

## Vòng 1 (01/12)

- ✅ P1 Vision QC trung thực — không chấm được thì "CHƯA CHẤM", không tự duyệt (`6c2b904`).
- ✅ P3 Tối giản giao diện — 1 đường chạy pipeline, bỏ nút trùng, xóa 6 hàm không ai gọi (`4d65acc`).
- ⛔ P2 Vùng an toàn TikTok — dừng sau 3 lần nghiệm thu không đạt; nhánh `task/TOIUU-V1-SAFEZONE` (`e761f4e`) giữ làm nền cho Vòng 2.

## Bước tiếp theo

1. Vòng 2 / P2: giao Codex `TASK_TOIUU-V2-BOCUC.md` (4 bố cục 9:16 Claude thiết kế cố định; sơ đồ `D:\AI\_DIEU_PHOI\thiet-ke-bo-cuc-TOIUU-V2.png`) trên nhánh `task/TOIUU-V2-BOCUC` tách từ `task/TOIUU-V1-SAFEZONE`.
2. Nghiệm thu: cả bộ kiểm tra + đo độc lập bằng ảnh thật + dựng khung hình gửi chủ dự án xem.

## Lệnh kiểm tra

`npm test` (unit, chặn mạng ngoài) · `npm run test:e2e` (bản sao dữ liệu) · `node scripts/validate-assets.mjs` · `node scripts/smoke-test.mjs` · `cd studio && npm.cmd run typecheck`

## Lưu ý

- Không chạy Playwright/AI tính phí trên dữ liệu thật; e2e luôn dùng `.e2e-tmp/data`.
- Codex chạy trong sandbox không ghi được `.git` → Claude commit khi nghiệm thu.
