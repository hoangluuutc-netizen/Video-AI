# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Codex
- **Mã task:** TOIUU-V2-REMOTION — Vòng 2 / P5: Remotion 9:16 dùng vùng an toàn TikTok/Reels (`D:\AI\_DIEU_PHOI\TASK_TOIUU-V2-REMOTION.md`)
- **Nhánh:** `task/TOIUU-V2-REMOTION`
- **Trạng thái:** Claude đã nghiệm thu P5 (đạt): chữ Remotion 9:16 nằm trong vùng an toàn; đã gộp `main`.

## Chu trình tối ưu — đọc ở đâu

- Đề xuất & kết quả: `docs/toi-uu/VONG_1.md`, `docs/toi-uu/VONG_2.md` · chỉ số: `docs/toi-uu/CHI_SO.md` (đo: `node scripts/do-chi-so.mjs`) · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md`.
- TASK: `D:\AI\_DIEU_PHOI\TASK_TOIUU-*.md` · kết quả thợ: `D:\AI\_DIEU_PHOI\ket-qua-codex\`.

## Vòng 2 (01/12) — đã gộp + đẩy

- P2 làm lại: 4 bố cục 9:16 vùng an toàn, Claude thiết kế tọa độ cố định (`b67cdd8`, chủ dự án duyệt hình).
- P4: giá trên video định dạng VND lúc hiển thị, không sửa `product.json`; CTA bỏ "hôm nay" (`9679da2`).

## Bước tiếp theo

1. Chốt chỉ số Vòng 2, rà soát Vòng 3 (ứng viên trong `docs/toi-uu/VONG_2.md`).

## P5 Remotion (01/12) — Codex làm, Claude nghiệm thu đạt

- `studio/src/safeZone.ts` giữ padding dọc cố định 120/150/480/60; `ProductAdVideo.tsx` dùng hằng số này riêng cho khung dọc, khung ngang/vuông giữ nguyên.
- Thêm `scripts/tests/remotion-safe-zone.test.mjs` để đối chiếu bốn cạnh với `scripts/lib/safe-zone.mjs`.
- Đã chạy: `cd studio && npm.cmd run typecheck` đạt; `npm.cmd test` đạt 186/186. `npm test` bị PowerShell chặn `npm.ps1`, nên chạy cùng script qua `npm.cmd`.
- Claude render 4 khung (68/248/405/525): chữ trong vùng an toàn. Cảnh 3/4: ảnh nền keyframe có sẵn tràn sát mép (ảnh, không phải chữ) — có từ trước, đưa vào Vòng 3.

## Lệnh kiểm tra

`npm test` (unit, chặn mạng ngoài) · `npm run test:e2e` (bản sao dữ liệu) · `node scripts/validate-assets.mjs` · `node scripts/smoke-test.mjs` · `cd studio && npm.cmd run typecheck`

## Lưu ý

- Không chạy Playwright hay AI tính phí trên dữ liệu thật; e2e luôn dùng `.e2e-tmp/data`.
- Codex chạy trong sandbox không ghi được `.git` → Claude commit khi nghiệm thu.
