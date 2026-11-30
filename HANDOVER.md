# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Claude
- **Mã task:** TOIUU-V0 — Vòng 0 của chu trình tối ưu 5 vòng (dọn nền + lưới an toàn)
- **Trạng thái:** Đang làm — đã chốt mốc nền, chuẩn bị giao Codex làm e2e trên bản sao dữ liệu

## Đã làm

- **Gói 8 (Antigravity, 27-11), nay đã commit:** World Lock / Dynamic REF MAP (`scripts/lib/prompt-builder.mjs`, `scripts/vision-profiler.mjs`), Triad Sync + Pre-flight (`scripts/lib/triad-sync.mjs`), Auto-QC Vision Gate (`scripts/lib/vision-qc.mjs`, `POST /api/flow/vision-qc`), Live LUT chỉ áp phông nền + `xfade` (`scripts/export-cutlist.mjs`), Canvas Node / Live LUT / thu âm Mic trên Dashboard, 2 kịch bản Playwright (`tests/e2e/`).
- **Sửa (Claude, 01-12):** `evaluateKeyframeWithVision` truyền `apiKey: ''` nay chạy $0 thật; trước đây vẫn tự lấy `GEMINI_API_KEY` trong `.env`, nên **mỗi lần chạy unit test là một lần gọi Gemini Vision có tính phí**, và test trượt trên máy có key. Con số "175/175" trong bàn giao 27-11 chỉ đúng trên máy không có key.
- **Lưới an toàn:** `scripts/tests/setup-chan-mang-ngoai.mjs` chặn mọi `fetch` ra ngoài máy trong unit test (cho phép 127.0.0.1). Chạy bằng `npm test`.
- **Kiểm định:** `npm test` **176/176** (đã chặn mạng ngoài), `validate-assets.mjs` 100%, `smoke-test.mjs` 100%, `studio` `tsc --noEmit` 0 lỗi.

## Đang dở

- **e2e chưa chạy được an toàn:** `tests/e2e/*.spec.ts` bấm nút ghi đè `assets/brand-kit/ai-config.json` và `campaigns/` ngay trên dữ liệu thật (máy chủ test dùng chung thư mục dự án). Không chạy `npm run test:e2e` cho tới khi có TASK e2e trên bản sao dữ liệu.

## Bước tiếp theo

1. Codex: e2e chạy trên bản sao dữ liệu tạm + chặn mạng ngoài trong máy chủ test + mở rộng theo `docs/HUONG_DAN_TEST_THU.md`.
2. Claude: đo chỉ số gốc (`docs/toi-uu/CHI_SO.md`) và lập sổ quyết định (`docs/toi-uu/SO_QUYET_DINH.md`).
3. Bắt đầu Vòng 1 của chu trình tối ưu.

## Lệnh kiểm tra

`npm test` · `node scripts/validate-assets.mjs` · `node scripts/smoke-test.mjs` · `cd studio && npm.cmd run typecheck`
