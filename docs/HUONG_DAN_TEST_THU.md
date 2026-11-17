# Hướng dẫn Test Thử Hệ thống

> Cập nhật 17-11-2026 (sau commit `cd7dd30`). Mọi thời gian và kết quả dưới đây đã đo thật trên máy này (Core Ultra 7, không GPU rời).
> Bản nhanh khoảng 10 phút: làm các bước **0 → 1 → 5 → 6**. Bản đầy đủ khoảng 30–40 phút.

## Chi phí khi test

Cấu hình mặc định là **$0**: kịch bản dùng mẫu cục bộ, dựng video bằng FFmpeg, giọng đọc Google miễn phí. Tất cả các nút **không** nằm trong bảng dưới đây đều không tốn tiền.

| Nút tốn phí | Dịch vụ | Mức phí | Chốt chặn có sẵn |
|---|---|---|---|
| 🧠 Giải Phẫu Sâu Gemini (X-Ray AI) — Mục 02 | Gemini | nhỏ, theo giá Gemini | cần `GEMINI_API_KEY` |
| 🎭 Tạo Bộ Ảnh Nhân Vật 4 Góc — **chỉ khi** đã chọn model ảnh `gemini-*` | Gemini Image | ~$0,04–0,15 / ảnh | mặc định dùng FFmpeg $0 |
| 🚀 3. Chạy Cloud Veo 3.1 / Omni 1.2 — Mục 05 | Veo / Omni | $0,25–0,40 / giây video | chặn khi vượt ngân sách |
| ✨ Tạo Clip Lip-Sync AI — KOL Studio | Veo / Fal | Veo 8s ≈ $3,20 · Kling ≈ $0,70 | chạy thử → **hộp xác nhận số tiền** → chạy thật |

Ngân sách mỗi video đặt ở **⚙️ Bộ não & chi phí** (mặc định $0,50).

---

## Bước 0: Kiểm tra tự động (2 phút)

Mở PowerShell tại `D:\AI\tạo video AI`, chạy lần lượt:

```powershell
node --test scripts/tests/*.test.mjs
```
**Đạt:** dòng cuối có `pass 161` và `fail 0`.

```powershell
node scripts/validate-assets.mjs
```
**Đạt:** `OK: … Tất cả hợp lệ!`

```powershell
node scripts/smoke-test.mjs
```
**Đạt:** `SMOKE TEST ĐẠT 100%`

---

## Bước 1: Mở Dashboard

Nhấp đúp **`start-dashboard.bat`** ở thư mục gốc (hoặc chạy `node scripts/dashboard-server.mjs`), rồi mở **http://localhost:4173**.

**Đạt:**
- Góc trên hiện **🟢 Đã kết nối**.
- Mục 01 có sản phẩm **Bình Giữ Nhiệt Inox 304 Cao Cấp 750ml** và nhân vật **Minh Anh (Đại sứ thương hiệu)**.
- Nhấn **F12 → Console**: không có dòng đỏ.

> Dashboard chỉ mở được trên chính máy này, máy khác trong mạng LAN không vào được (cố ý, để bảo mật).

---

## Bước 2: Mục 02 — Video mẫu & nhân vật

| Bấm | Đạt khi |
|---|---|
| **🔍 1. Phân Tích Video Mẫu & Lấy Ý Tưởng** | ~7 giây; thẻ kết quả ghi **11 cảnh**, **120 BPM**, có sóng âm và vạch đỏ cắt cảnh |
| **🎭 Tạo Bộ Ảnh Nhân Vật 4 Góc** | dưới 1 giây, ảnh 4 ô từ ảnh gốc ($0) |
| **✨ Áp Công Thức Sang Hook & 6 Khối** | Mục 03–04 được điền hook và kịch bản |
| **🗣️ Bóc băng lời thoại** | với cấu hình mặc định sẽ báo *"Chọn công cụ … trước"* — đúng thiết kế |
| **⚡ 2. Áp Dụng Ý Tưởng & Thay Thế SP + Nhân Vật** | sinh lại 15 hook và kịch bản mới |

**Kiểm quan trọng:** sau **mỗi** lần bấm, ô **Nhân vật** vẫn là **Minh Anh**, ô **Sản phẩm** không tự đổi. Trước đây ô này tự nhảy sang người khác.

---

## Bước 3: Mục 03–04 — Hook & kịch bản

**Đạt:**
- Phễu hiện **15 → 6 → 3 → 1**. Hook thắng: *"Đừng mua Bình Giữ Nhiệt Inox nếu chưa xem 3 điều này!"*
- Dòng tổng ghi **"≈ 26 giây video (đọc trọn câu; mục tiêu ≤ 30s)"**.
- Mỗi khối có nhãn xanh dạng **"12/12 âm tiết ✓ Chuẩn • 4.5s"**.
- Lời thoại chỉ nói thông tin có thật trong `product.json`: tên, các điểm nổi bật, giá. Không có số liệu kiểu "90% người mua…".

**Thử sửa khối:**
1. Gõ thêm một câu dài vào khối **4 – BẰNG CHỨNG**. Nhãn chuyển đỏ **"⚠️ Quá dài"**.
2. Bấm ra ngoài ô. Thời lượng khối tăng lên, và **cảnh 3 ở Mục 05 đổi theo** cả chữ lẫn số giây.
3. Xóa câu vừa thêm để trả lại như cũ.

---

## Bước 4: Mục 05 — Prompt & ảnh khung

| Bấm | Đạt khi |
|---|---|
| **✨ 1. Xuất Bộ Prompt Veo 3.1 & Cắt Clip Mẫu 3s** | ~15 giây; nhật ký báo tạo **8 ảnh Keyframe**; hiện cặp ảnh *KHUNG ĐẦU → KHUNG CUỐI* |
| **🖼️ 2. Ghép Keyframe Chuẩn Từ Ảnh Người Thật + SP Thật** | ~2 giây; báo ghép xong 4 cảnh |
| **📥 Tải `.md`** | tải được file `sieu-lenh-prompts.md` |

⛔ **Không bấm** *🚀 3. Chạy Cloud Veo 3.1 / Omni 1.2* nếu không định trả phí.

---

## Bước 5: Mục 06 — Giọng đọc & dựng video

Bấm lần lượt:
1. **💾 1. Lưu `campaign.json`**
2. **🎙️ 2. Sinh Giọng Đọc & Lồng Tiếng**: ~5 giây. Nhật ký có 4 dòng `OK [Giọng Việt Tự Nhiên] Cảnh …` và **không** có dòng `[Kéo dài cảnh]`. Trình phát âm thanh đọc trọn từng câu.
3. **🎬 3. Dựng Video Có Tiếng (`ffmpeg`)**: ~35–40 giây. Khung điện thoại phát video có tiếng.
   - File `campaigns/sample-campaign/out/ffmpeg-9x16.mp4` dài **26 giây**.
4. **📥 Tải phụ đề `.srt`** và **📥 Tải `.ass`**: cả hai tải được.

**Thử "không bao giờ cắt lời":**
1. Viết một khối thật dài (khoảng 40 chữ), rồi bấm lại bước 2.
2. Nhật ký phải có `[Kéo dài cảnh] "…" 4.5s → …s để đọc trọn câu … rút lời thoại còn ≤ N từ`.
3. Video dài hơn nhưng **nghe trọn câu, không bị cụt**.
4. Trả kịch bản về như cũ.

**Các nút nặng hơn (tùy chọn):**
- **📐 Xuất 3 Tỷ Lệ**: khoảng 1–2 phút. Tạo ra `ffmpeg-9x16.mp4`, `ffmpeg-1x1.mp4`, `ffmpeg-16x9.mp4`.
  - Trong lúc chờ, thử bấm sang mục khác: **Dashboard vẫn dùng được, không bị đứng**.
- **🎬 Render Remotion MP4**: lần đầu khoảng 3–4 phút. Tạo ra `campaigns/sample-campaign/out/remotion-9x16.mp4` (1080×1920, 30fps, có tiếng).

---

## Bước 6: Mục 07 — Kiểm duyệt & sổ vận hành

| Bấm | Đạt khi |
|---|---|
| **🔬 Kiểm tra Âm thanh & SSIM** | `OK: … Nhân vật thật ("Minh Anh …") … Hình/Tiếng khớp (26.02s)` |
| **✔️ Chạy `validate-assets.mjs`** | `Tất cả hợp lệ!` |
| **📒 Ghi Reel Đạt Vào Sổ Vận Hành** | nhật ký: `Đã ghi Reel "sample-campaign" vào Sổ vận hành: PASS (100% Gốc + Có Tiếng)`; bảng không có dòng trùng, không có chữ `undefined` |
| **⬇️ Xuất CSV Sổ Vận Hành** | mở file thấy đủ 7 cột; cột `id`, `qcStatus`, `outputPath` không trống |

> Nếu chiến dịch dùng **KOL người thật** chưa được duyệt kịch bản, trạng thái sẽ là **CHỜ KOL DUYỆT** thay vì PASS. Đây là đúng thiết kế.

---

## Bước 7: Auto-Pilot (tùy chọn)

Bấm **⚡ Chạy Auto-Pilot** trên thanh trên cùng. Lệnh này chạy liền toàn bộ các bước 2 → 6.

**Đạt:** khoảng 40 giây.
- Nhật ký chạy đủ **BƯỚC 1/6 → 6/6** và kết thúc bằng `✅ HOÀN TẤT DÂY CHUYỀN TỐI ƯU TỰ ĐỘNG`.
- Có dòng `Thời lượng: 26.02s | Âm thanh: CÓ TIẾNG`, và dòng QC ghi đúng **Minh Anh** cùng **Bình Giữ Nhiệt Inox 304 Cao Cấp 750ml**.
- Sổ vận hành tự thêm hoặc cập nhật dòng `sample-campaign`.

---

## Bước 8: Nhập hàng loạt từ CSV

1. Kéo xuống khu **08 / 08 • Sản Xuất Hàng Loạt**, bấm **📥 Nhập SKU từ CSV (Chỉ tạo product.json)**.
   - **Đạt:** ~10 giây; nhật ký có `Thành công (1): binh-giu-nhiet-750`.
   - Ô **Sản phẩm** ở Mục 01 có thêm SKU mới, nhưng **lựa chọn đang chọn không tự đổi**.
2. Bản dòng lệnh:
   ```powershell
   node scripts/batch-from-csv.mjs assets/products/batch-template.csv
   ```
   Thêm `--run` để dựng video cho cả lô (khoảng 1–2 phút mỗi SKU, $0 với cấu hình mặc định).
3. Batch **không bao giờ ghi đè** `product.json` đã có, chỉ tạo SKU mới.

---

## Bước 9: KOL Studio

Bấm **🌟 KOL Studio**, chọn **Linh Đan**, mở tab **3. Kịch bản, Giọng & Video 9:16**.

| Bấm | Đạt khi |
|---|---|
| **✍️ Sinh Kịch Bản & Caption** | `Đã sinh kịch bản KOL (local-kol-director ($0)) — 76 từ (~29.2s)` |
| **🎬 Dựng Video KOL AI (60fps $0)** | 45–85 giây; video 1080×1920, 60fps, có tiếng. Trong lúc chờ, tab Dashboard vẫn dùng được |
| **📐 Đồng bộ sang Remotion** | `Đã đồng bộ chiến dịch "kol-linh-dan" sang studio/src/activeCampaign.json` |
| **✨ Tạo Clip Lip-Sync AI** (cấu hình $0) | **bị chặn** với lý do rõ ràng (chưa chọn model Video AI / chưa chọn sản phẩm); không tạo file, không tốn phí |

- **✅ Duyệt kịch bản KOL:** người duyệt tự bấm và nhập tên mình. Claude và Antigravity không bao giờ bấm thay.
- **✨ Sinh Hồ Sơ KOL Bằng AI** điền một KOL **mới** vào form nhưng **chưa lưu**. Bấm **💾 Lưu Hồ Sơ KOL** nếu muốn giữ, hoặc tải lại trang để quay về KOL cũ.

**Test Lip-Sync thật (tốn phí, chỉ làm khi đã sẵn sàng trả tiền):**
1. Vào **⚙️ Bộ não & chi phí**: chọn model video (Kling / Wan / Veo), nhập `FAL_KEY` hoặc `GEMINI_API_KEY`, và nâng ngân sách đủ cho clip.
2. Trong KOL Studio, **chọn 1 sản phẩm**, rồi bấm **✨ Tạo Clip Lip-Sync AI**.
3. **Đạt:** hiện hộp xác nhận ghi rõ số giây, model, **số tiền ước tính**, và dòng *"Ảnh khung: ảnh chân dung gốc của KOL"*.
   - Bấm **Cancel**: báo *"Đã hủy … (chưa tốn phí)"*.
   - Bấm **OK**: chờ vài phút, clip tự phát trong khung xem trước. File nằm ở `campaigns/kol-linh-dan-lipsync/media/clips/scene-1.mp4`.

---

## Bước 10: Kiểm bảo mật nhanh (tùy chọn)

- Mở http://localhost:4173/assets/brand-kit/ai-config.json, phải hiện **404 "Không tìm thấy."** (không lộ API key).
- Mở http://localhost:4173/assets/private/README.md, cũng phải **404**: dữ liệu giọng và văn bản đồng ý của KOL không bị lộ.

---

## Bước 11: Dọn dữ liệu sau khi test

Việc test sẽ ghi đè dữ liệu mẫu trong `campaigns/` và tạo thêm SKU thử. Xem những gì đã đổi:

```powershell
git status -s
```

⚠️ Hai lệnh dưới đây **xóa vĩnh viễn** các thay đổi trong những thư mục được nêu tên. Chỉ chạy khi ở đó **không có dữ liệu thật** bạn muốn giữ.

Trả dữ liệu mẫu về như trong git:
```powershell
git checkout -- campaigns assets/footage/analysis studio/src/activeCampaign.json
```

Xóa SKU và chiến dịch tạo ra ở Bước 8–9:
```powershell
Remove-Item -Recurse -Force assets\products\binh-giu-nhiet-750, campaigns\batch-binh-giu-nhiet-750, campaigns\kol-linh-dan-lipsync -ErrorAction SilentlyContinue
```

Video đầu ra (`campaigns/*/out/`) và bộ nhớ đệm giọng (`assets/voice-cache/`) không được đưa vào git, nên có thể để nguyên.

---

## Khi gặp lỗi — gửi kèm những gì

1. Tên nút vừa bấm, và kết quả mong đợi theo hướng dẫn này.
2. Nội dung khung **nhật ký** ở cuối Dashboard (hoặc dòng trạng thái trong KOL Studio).
3. Các dòng đỏ trong **F12 → Console**.
4. Kết quả lệnh `git log -n 1 --oneline` để biết đang test ở phiên bản nào.
