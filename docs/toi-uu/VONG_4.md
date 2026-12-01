# Vòng 4 — rà soát & đề xuất (01/12/2026, Claude)

## Đề xuất tự làm (không chạm điểm dừng)

### P8 — Một nguồn chọn "ảnh sản phẩm hiển thị" + cảnh báo ảnh chưa tách nền — LOGIC · Codex
- **Bằng chứng:** ba nơi chọn ảnh SP theo ba thứ tự khóa khác nhau:
  - FFmpeg `scripts/export-cutlist.mjs:569`: `transparent → cutout → bất kỳ`.
  - Remotion `scripts/sync-studio.mjs:39`: `cutoutPng → front` — khóa `cutoutPng` **không nơi nào ghi**. Lỗi **tiềm ẩn**: hễ sản phẩm có ảnh `cutout`/`transparent` thật thì FFmpeg dùng ảnh tách nền còn Remotion dùng `front` → hai video cùng chiến dịch hiện hai ảnh SP khác nhau. (Nghiệm thu: `sample-product` khai báo `cutout.png` nhưng tệp không tồn tại, nên hiện tại cả hai đều dùng `front`.)
  - Dashboard `dashboard/app.js:3085`: `transparent → front`.
  - Tải ảnh lên luôn ghi khóa `front` (`dashboard/app.js:2888`) → chủ dự án không có cách thêm ảnh tách nền, và không được báo vì sao video hiện SP dạng thẻ chữ nhật (ảnh vòi sen là JPG nền carton).
- **Hướng sửa:** `scripts/lib/product-image.mjs` chọn ảnh theo **một** thứ tự (`transparent → cutout → cutoutPng → front → còn lại`) dùng chung cho FFmpeg + Remotion; `validate-assets` **cảnh báo** (không chặn) sản phẩm chưa có ảnh tách nền.
- **Chỉ số:** số quy tắc chọn ảnh SP khác nhau ở phía dựng: 2 → 1; SP thiếu ảnh tách nền được báo: 0 → có.

### P9 (sau P8) — Tải ảnh PNG trong suốt tự nhận là ảnh tách nền — LOGIC/UI · Codex
- Máy chủ đọc đầu tệp PNG (IHDR color type 4/6 hoặc khối `tRNS`, không cần thư viện) → ghi khóa `transparent` thay vì `front`; Dashboard hiện cảnh báo của P8 ở thẻ sản phẩm.

## Cần chủ dự án quyết (điểm dừng: đổi cách dựng video)

- **Footage quay thật của bạn lên video rõ nét.** Hiện mọi clip trong `assets/footage/` bị coi là **video mẫu** và bị làm mờ ở cả FFmpeg lẫn Remotion. Chưa có cách đánh dấu "clip này là quay thật sản phẩm X". Đề xuất: Dashboard cho gắn clip với sản phẩm; clip đã gắn dùng **rõ nét toàn khung** (chữ vẫn trong vùng an toàn). Hợp định hướng "ưu tiên quay thật" nhưng đổi bố cục video → cần bạn duyệt.

## Kết quả

- P8 → gộp (xem `SO_QUYET_DINH.md` D4-1). Dữ liệu hiện có: cả 2 SP chọn ảnh **không đổi**; `validate-assets` cảnh báo cả 2 SP chưa có ảnh tách nền.
- P9 → `e94c221` (đạt; Claude sửa 1 thông báo). Vòng 4 đóng. Vòng 5 chờ chủ dự án quyết mục "Footage quay thật".
