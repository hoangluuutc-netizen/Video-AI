# Vòng 1 — rà soát & đề xuất (01/12/2026, Claude)

Nguồn: đọc mã có trọng tâm, quét hàm không ai gọi, chạy thử giao diện trên **bản sao dữ liệu** (máy chủ e2e cổng 4179), tìm trên mạng về vùng an toàn TikTok/Reels.
Ngưỡng chọn: (tác động × độ chắc chắn) / rủi ro; phải nêu **xóa được gì**.

## Đề xuất được chọn (3)

### P1 — Vision QC trung thực: không có key thì "CHƯA CHẤM", không bao giờ "ĐẠT" giả — LOGIC · Codex
- **Bằng chứng:**
  - `scripts/lib/vision-qc.mjs:114` — không có key thì trả `passed: true` và 4 điểm 90 cố định, ghi chú "Kiểm định … $0 đạt".
  - `scripts/generate-media.mjs:290` và `scripts/dashboard-server.mjs:1288` — `passed && autoApprove` → `qcStatus = 'approved'`.
  - `processSceneVideo` chỉ cần `approved` là **gọi API video tính phí** trên ảnh khung AI chưa từng được chấm (ví dụ cấu hình Fal Kontext + Kling không có Gemini key).
- **Rủi ro:** ảnh khung méo sản phẩm hoặc khuôn mặt vẫn đi tiếp, đồng thời tốn tiền, trái nguyên tắc tối cao "không sai lệch sản phẩm và nhân vật".
- **Chỉ số:** số đường làm cảnh AI thành `approved` mà không qua chấm thật: **2 → 0**.
- **Xóa được:** 4 điểm 90 dựng sẵn và câu "đạt" giả.

### P2 — Vùng an toàn TikTok/Reels cho chữ trên video — LOGIC · Codex
- **Bằng chứng (đo trên mã, khung 1080×1920):**
  - `scripts/export-cutlist.mjs:264` — khung phụ đề `y=1500–1745`, rộng tới `x=1024`.
  - `scripts/export-cutlist.mjs:65` — giá/CTA ở `y≈h-150`.
  - `scripts/lib/ass-subtitles.mjs:45` — kiểu `TikTokHighlight` có `MarginV=145`, `MarginR=56`.
- **Nguồn mạng:** không có con số chính thức thống nhất (TikTok phát tệp mẫu trong trang hướng dẫn In-Feed Ads). Các công cụ bên thứ ba khuyên chừa đáy **320–660 px**, phải **120–140 px**, trên **~108 px**. Mỗi dòng caption quảng cáo thêm cộng khoảng 67 px ở đáy.
  - Nguồn: [Adkit](https://adkit.so/tools/safe-zones/tiktok), [Socialync](https://www.socialync.io/tools/safe-zones/tiktok), [House of Marketers](https://www.houseofmarketers.com/guide-to-safe-zones-tiktok-facebook-instagram-stories), [Emplifi](https://emplifi.io/resources/blog/tiktok-ad-specs).
- **Hệ quả:** phụ đề, giá và phụ đề highlight đều nằm trong vùng bị caption, tên tài khoản và nút của TikTok che. Mép phải đè lên cột nút thả tim/bình luận.
- **Chỉ số:** số khối chữ quan trọng nằm ngoài vùng an toàn: **≥3 → 0** (đo bằng test).
- **Xóa được:** các tọa độ viết cứng rải rác, thay bằng 1 hồ sơ vùng an toàn dùng chung.

### P3 — Một đường chạy, ít nút trùng, mở vào việc chính — UI · Antigravity
- **Bằng chứng (chạy thử trên bản sao):**
  - Có **4 đường** chạy cùng một pipeline: "⚡ Auto-Pilot" ở đầu trang, "⚡ Chạy Toàn Bộ Pipeline" và 4 nút "▶ Chạy bước 1–4" ở Bước 3, cùng "🎬 Dựng lại bản nháp" lặp **2 lần** ở Bước 4.
  - Số nút đang hiện theo bước: 15 / 46 / 11 / 50 / 8 / 20.
  - Mở ứng dụng lần nào cũng vào **Bước 1 = cài đặt API key** (việc chỉ làm 1 lần).
  - Có 6 hàm không nơi nào gọi tới (~117 dòng), trong đó có `applyRemakeToHooksAndScript` và `runFullVoiceoverStep`.
- **Chỉ số:** nút đang hiện ở Bước 4: 50 → giảm; `app.js`: 4.292 dòng → giảm; số đường chạy pipeline: 4 → 1 hàm dùng chung.
- **Xóa được:** nút trùng, 6 hàm không ai gọi.

## Đề xuất bị loại ở vòng này

- **Tách `app.js` (4.292 dòng) thành nhiều module:** diff rất lớn, rủi ro cao ngay vòng đầu; hoãn cho tới khi P3 giảm bớt mã. Ghi lại để cân nhắc ở vòng sau.

## Thứ tự

P1 (Codex) → P2 (Codex) → P3 (Antigravity). Mỗi việc một nhánh, mỗi lúc một thợ ghi, nghiệm thu bằng cổng không hồi quy (`SO_QUYET_DINH.md` nguyên tắc 5).

## Kết quả Vòng 1

| Đề xuất | Thợ | Kết quả |
|---|---|---|
| P1 Vision QC trung thực | Codex | ✅ gộp + đẩy `6c2b904`. Codex tìm thêm đường "đạt" giả thứ 3 (lỗi gọi API → 88 điểm). |
| P2 Vùng an toàn TikTok | Codex | ⛔ dừng sau 3 lần nghiệm thu không đạt (che SP → mất Ken Burns → SP che mặt). Gốc rễ: bố cục là thiết kế hình ảnh nhưng giao như logic. → Vòng 2: Claude thiết kế 4 bố cục cố định (`TASK_TOIUU-V2-BOCUC.md`). |
| P3 Tối giản giao diện | Codex (Antigravity hết hạn mức) | ✅ gộp + đẩy `4d65acc`. Hiệu quả **nhỏ** (app.js −95 dòng, −2 nút). Bài học: số nút nhiều chủ yếu do mỗi bước có nhiều tùy chọn thật, không phải trùng lặp. |
