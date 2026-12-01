# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Codex (đang ghi — Claude không ghi vào dự án tới khi có kết quả)
- **Mã task:** TOIUU-V5-FOOTAGE (Vòng 5, chủ dự án duyệt 01/12) — TASK: `D:/AI/_DIEU_PHOI/TASK_TOIUU-V5-FOOTAGE.md`
- **Nhánh:** `task/TOIUU-V5-FOOTAGE` (từ `main` `d1f3441`)
- **Trạng thái:** Vòng 1–4 đã gộp + đẩy. Vòng 5 (P10 footage quay thật rõ nét) đang giao Codex.

## Chu trình tối ưu — đọc ở đâu

- Đề xuất & kết quả: `docs/toi-uu/VONG_1.md`, `docs/toi-uu/VONG_2.md` · chỉ số: `docs/toi-uu/CHI_SO.md` (đo: `node scripts/do-chi-so.mjs`) · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md`.
- TASK: `D:\AI\_DIEU_PHOI\TASK_TOIUU-*.md` · kết quả thợ: `D:\AI\_DIEU_PHOI\ket-qua-codex\`.

## Vòng 2 (01/12) — đã gộp + đẩy

- P2 làm lại: 4 bố cục 9:16 vùng an toàn, Claude thiết kế tọa độ cố định (`b67cdd8`, chủ dự án duyệt hình).
- P4: giá trên video định dạng VND lúc hiển thị, không sửa `product.json`; CTA bỏ "hôm nay" (`9679da2`).

## Bước tiếp theo

1. P10: gắn clip tự quay với sản phẩm trên Dashboard → FFmpeg + Remotion dùng clip rõ nét toàn khung (Codex làm, Claude nghiệm thu).

## P5 Remotion (01/12) — Codex làm, Claude nghiệm thu đạt

- `studio/src/safeZone.ts` giữ padding dọc cố định 120/150/480/60; `ProductAdVideo.tsx` dùng hằng số này riêng cho khung dọc, khung ngang/vuông giữ nguyên.
- Thêm `scripts/tests/remotion-safe-zone.test.mjs` để đối chiếu bốn cạnh với `scripts/lib/safe-zone.mjs`.
- Đã chạy: `cd studio && npm.cmd run typecheck` đạt; `npm.cmd test` đạt 186/186. `npm test` bị PowerShell chặn `npm.ps1`, nên chạy cùng script qua `npm.cmd`.
- Claude render 4 khung (68/248/405/525): chữ trong vùng an toàn. Cảnh 3/4: ảnh nền keyframe có sẵn tràn sát mép (ảnh, không phải chữ) — có từ trước, đưa vào Vòng 3.

## P6 Remotion nền chưa duyệt (01/12) — Codex làm, Claude nghiệm thu đạt (`0e1c8d6`)

- Lượt 1: nền chưa duyệt bị làm mờ cho cả video và keyframe; gradient và lớp trước giữ nguyên.
- Lượt 2: chỉ footage đã tin cậy (productId khớp hoặc chiến dịch đặt `replaceSampleWithOwnAssets: false`) mới sắc nét; footage khác bị làm mờ kể cả QC approved. `sync-studio` chỉ thêm `footageTrusted` cho cảnh `real-footage`.
- Đã chạy: `cd studio && npm.cmd run typecheck` đạt; `npm.cmd test` đạt 192/192.
- Không render theo phạm vi Codex; Claude nghiệm thu hình ảnh.

## Lệnh kiểm tra

`npm test` (unit, chặn mạng ngoài) · `npm run test:e2e` (bản sao dữ liệu) · `node scripts/validate-assets.mjs` · `node scripts/smoke-test.mjs` · `cd studio && npm.cmd run typecheck`

## Lưu ý

- Không chạy Playwright hay AI tính phí trên dữ liệu thật; e2e luôn dùng `.e2e-tmp/data`.
- Codex chạy trong sandbox không ghi được `.git` → Claude commit khi nghiệm thu.

## P7 Giữ định dạng giá trong chữ chiến dịch cũ (01/12)

- Thêm `formatPriceMentions` cho hook/CTA/badge/phụ đề và chữ highlight; chỉ định dạng cụm số trùng giá sản phẩm. Bản đưa vào TTS và dữ liệu gốc giữ nguyên.
- Đã chạy `npm.cmd test` (193/193) và `npx.cmd playwright test -g "D —" --reporter=line` (1/1, bản sao dữ liệu). Chờ Claude nghiệm thu; không commit.

## P8 Một nguồn chọn ảnh sản phẩm (01/12)

- Thêm helper dùng chung để FFmpeg và Remotion chọn cùng ảnh theo thứ tự transparent/cutout/cutoutPng/front; validator cảnh báo sản phẩm thiếu ảnh tách nền.
- Đã chạy: unit 197/197; validator OK nhưng hiện cảnh báo cả `sample-product` và `voi-sen-phong-tam` (cần đối chiếu tiêu chí chỉ cảnh báo voi sen); Playwright 1/1 trên bản sao. Chờ Claude nghiệm thu; không commit.

## P9 PNG trong suốt tự nhận ảnh tách nền (01/12)

- Thêm nhận diện alpha PNG bằng `node:zlib`; upload sản phẩm chặn slot lạ, tự ghi PNG trong suốt vào `transparent`, cảnh báo rõ khi ảnh `front` có nền. UI hiển thị thông báo từ máy chủ.
- Đã chạy `npm.cmd test` (201/201) và `npx.cmd playwright test -g "J — PNG trong suốt vào ô tách nền và chặn slot không hợp lệ" --reporter=line` (1/1, bản sao dữ liệu); `git diff --check` đạt. Không commit; chờ Claude nghiệm thu.
