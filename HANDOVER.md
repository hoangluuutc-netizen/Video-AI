# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Claude
- **Mã task:** TOIUU-V0 — Vòng 0 chu trình tối ưu: **XONG**
- **Trạng thái:** TOIUU-V0-E2E (Codex) đã nghiệm thu và gộp `main` (`b0d1ccf`; Claude commit thay vì sandbox của Codex chặn ghi `.git`). Sẵn sàng Vòng 1. Chỉ số gốc: `docs/toi-uu/CHI_SO.md` · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md` · đo chỉ số: `node scripts/do-chi-so.mjs`.

## Đã làm

- Chuyển Playwright sang bản sao tạm `.e2e-tmp/data`; server chạy với `cwd` là bản sao, cổng `4179`, không tái sử dụng server khác. Bản sao loại trừ `.env`, `assets/private/`, `assets/voice-cache/`, `assets/ai-cache/`, cấu hình AI thật và ảnh/âm thanh gốc của sản phẩm/nhân vật; tạo placeholder tổng hợp trong bản sao khi cần.
- Thêm chặn mạng ngoài cho Node server và browser, xóa biến môi trường có thể chứa khóa/thông tin xác thực khỏi tiến trình E2E; teardown dừng server rồi xóa bản sao có marker. Sau lượt chạy, `.e2e-tmp/data` và tệp điều khiển đều đã được dọn.
- Thêm 9 kịch bản A–I độc lập; sửa hai kịch bản cũ để dùng fixture chặn mạng và ghi dữ liệu chiến dịch vào bản sao. Thêm `test:e2e:nhanh` để bỏ qua kịch bản `@cham`.
- Kịch bản D cố ý lưu cảnh đầu ở 1 giây cùng lời thoại dài; cache PCM tổng hợp 8 giây (7,5 giây tín hiệu + 0,5 giây im lặng) trong bản sao để kiểm tra pipeline tự kéo dài cảnh, `speechEnd < durationSec`, thời lượng MP4 và đầu ra FFmpeg mà không gọi dịch vụ TTS ngoài.

## Kiểm tra

- `npm.cmd run test:e2e` — **17/17 PASS**, khoảng **1 phút 12 giây**.
- `npm.cmd test` — **176/176 PASS**.
- `node scripts/validate-assets.mjs` — đạt; 2 sản phẩm, 2 nhân vật, 3 template, 2 chiến dịch hợp lệ.
- `node scripts/smoke-test.mjs` — **100% PASS**.
- `git status --short -- assets campaigns studio` — không có tệp thay đổi; bản sao tạm đã bị xóa.
- Không phát hiện lỗi ứng dụng trong các kịch bản E2E.

## Tệp đã sửa

`.gitignore`, `package.json`, `playwright.config.ts`, `tests/e2e/fixture.ts`, `tests/e2e/global-setup.mjs`, `tests/e2e/global-teardown.mjs`, `tests/e2e/serve-sandbox-server.mjs`, `tests/e2e/luong-chinh.spec.ts`, `tests/e2e/system-sync.spec.ts`, `tests/e2e/workflow-6steps.spec.ts`, `docs/NHAT_KY.md`, `HANDOVER.md`.

## Còn dở / bước tiếp theo

- Còn bước commit các tệp đã sửa bằng thông điệp `test: cô lập Playwright trên bản sao dữ liệu` sau khi workspace cho phép ghi vào `.git`. Lệnh `git add` vừa rồi bị từ chối, chưa stage tệp nào.
- Các việc đo chỉ số gốc và Vòng 1 chu trình tối ưu tiếp tục theo kế hoạch riêng của dự án.

## Lệnh kiểm tra

`npm.cmd run test:e2e` · `npm.cmd test` · `node scripts/validate-assets.mjs` · `node scripts/smoke-test.mjs`
