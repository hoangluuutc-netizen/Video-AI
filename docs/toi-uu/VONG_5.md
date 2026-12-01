# Vòng 5 — footage quay thật rõ nét (01/12/2026, Claude)

Chủ dự án duyệt mục "Footage quay thật" của Vòng 4 ("Duyệt, làm Vòng 5").

## P10 — Gắn clip tự quay với sản phẩm → rõ nét toàn khung — LOGIC + UI · Codex

- **Bằng chứng:** mọi clip trong `assets/footage/catalog.json` có `productId: ""` và không nơi nào ghi được giá trị này. Remotion đã có quy tắc "clip của đúng SP thì rõ nét" (P6, D3-2) nhưng không dùng được. FFmpeg thì luôn biến clip kho thành nền `boxblur` khi SP có ảnh, kể cả clip chủ dự án tự quay.
- **Thiết kế (Claude):**
  - Dashboard thêm dòng trạng thái ở cảnh quay thật. Chưa gắn: "🌫️ Đang coi là video mẫu — sẽ làm mờ" + nút **📌 Đây là clip tôi tự quay** (có hộp xác nhận). Đã gắn: "🔒 Clip quay thật của SP này — rõ nét" + nút **Bỏ gắn**.
  - API `POST /api/footage/tag` kiểm mã clip và mã SP rồi chỉ đổi `productId` của clip đó.
  - FFmpeg: cảnh `real-footage` có clip tin cậy (đúng quy tắc `isFootageTrusted` của Remotion) dựng **toàn khung**, ưu tiên hơn clip AI. Không LUT, không thẻ SP chồng lên, phụ đề giữ khung vùng an toàn. Clip chưa gắn giữ nguyên nhánh làm mờ.
- **Chỉ số:** đường dựng dùng được clip tự quay rõ nét 0 → 2 (FFmpeg + Remotion); cách gắn clip với SP 0 → 1; video mẫu (SP lạ) lên rõ nét vẫn 0.

## Kết quả

- P10 → `4399d9c` (đạt; Claude sửa 2 chỗ nhỏ trên Dashboard). Xem `SO_QUYET_DINH.md` D5-1, D5-2.
- Chu trình tối ưu đóng sau 5 vòng (D5-3). Ứng viên còn lại ghi ở D5-3, chưa làm.
