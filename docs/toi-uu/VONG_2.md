# Vòng 2 — rà soát & đề xuất (01/12/2026, Claude)

Áp dụng bài học D1-4: việc bố cục/thẩm mỹ do Claude thiết kế cố định; nghiệm thu luôn đo độc lập bằng dữ liệu thật và xem khung hình.

## Đã xong trong vòng

- **P2 (làm lại) — 4 bố cục 9:16 vùng an toàn:** Claude thiết kế tọa độ cố định, Codex cài đặt, đạt ngay lượt đầu (đo độc lập 16/16 tổ hợp ảnh thật). Chủ dự án duyệt hình → gộp + đẩy `b67cdd8`.

## Đề xuất mới (2)

### P4 — Giá trên video luôn đúng định dạng VND — LOGIC · Codex
- **Bằng chứng:**
  - `formatVND` chỉ có ở giao diện (`dashboard/script-template.js:85`).
  - Phần dựng video đưa **giá thô** từ `product.json`: `scripts/export-cutlist.mjs:250` (thanh hook "FLASH SALE CHỈ …") và `:257` (CTA); `scripts/sync-studio.mjs:96` (props Remotion).
  - `scripts/lib/product-store.mjs:32` lưu giá đúng như người dùng gõ. Sản phẩm "Vòi sen phòng tắm" có `price: "1899000"`, `salePrice: "849000"` → video hiện **"849000"**, không có dấu chấm và chữ "đ".
- **Hướng sửa:** một hàm định dạng dùng chung phía máy chủ (`scripts/lib/vnd.mjs`), chỉ định dạng **lúc hiển thị**; **không sửa `product.json`**. `script-template.js` dùng cùng quy tắc.
- **Chỉ số:** số chỗ đưa giá thô lên video: 3 → 0.

### P5 — Remotion 9:16 dùng cùng vùng an toàn — VISUAL/LOGIC · Codex
- **Bằng chứng:** `studio/src/ProductAdVideo.tsx:65` — khung dọc chỉ chừa `72px` trên/dưới và `48px` hai bên. Phụ đề đặt cuối cột flex (`justifyContent: 'space-between'`), nên nằm trong vùng bị caption/nút TikTok che, đúng lỗi bản FFmpeg đã sửa ở P2.
- **Hướng sửa (thiết kế cố định):**
  - Khung dọc chừa `120px` trên, `150px` phải, `480px` dưới, `60px` trái (cùng hồ sơ `TIKTOK_REELS_9x16`), lấy số từ một nguồn duy nhất.
  - Bố cục flex sẵn có nên các khối không chồng nhau. Phải kiểm bằng khung hình dựng thật.
- **Chỉ số:** số đầu ra 9:16 có chữ ngoài vùng an toàn: 1 (Remotion) → 0.

## Ứng viên cho vòng sau

- **Cảnh báo ảnh sản phẩm chưa tách nền** (không cần thư viện mới): ảnh vòi sen chụp trên nền carton, bước `colorkey` trắng không tách được nên video hiện khung chữ nhật. Có thể kiểm viền ảnh trong `validate-assets` và báo trên Dashboard.
- **Tự động tách nền ảnh** (cần thư viện mới, ví dụ mô hình tách nền chạy cục bộ $0): chạm điểm dừng "thêm thư viện" → **phải hỏi chủ dự án**.
- **Tách `app.js` (4.197 dòng)** thành module: vẫn hoãn.

## Thứ tự

P4 (Codex) → P5 (Codex; Antigravity hết hạn mức tới ~03/12). Chạy **lần lượt**, không song song: cả hai đều tốn CPU (e2e, render Remotion), chạy cùng lúc có thể làm test chập chờn (luật 1c: chưa chắc an toàn thì không chạy song song).

## Kết quả (đóng vòng)

- P2 → `b67cdd8` · P4 → `9679da2` · P5 → `dae474f` (đều gộp + đẩy `main`).
- Phát hiện khi xem khung hình Remotion, chuyển Vòng 3: (a) cảnh 2 nền là video mẫu có **sản phẩm khác** hiện rõ (bản FFmpeg làm mờ, Remotion không); (b) cảnh 3/4 nền keyframe ghép sẵn nhân vật + sản phẩm, rồi lại chồng thẻ sản phẩm lên → sản phẩm hiện 2 lần; (c) CTA chiến dịch cũ vẫn "Chỉ 849000 hôm nay" (chữ lưu trong dữ liệu chiến dịch trước P4).
