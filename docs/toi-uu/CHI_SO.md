# Chỉ số hệ thống qua các vòng tối ưu

Đo bằng `node scripts/do-chi-so.mjs` (tĩnh, chỉ đọc) và lệnh kiểm tra (động). Mỗi vòng thêm 1 cột. Một chỉ số xấu đi phải có lý do ghi trong `SO_QUYET_DINH.md`.

## Vòng 0 — mốc gốc (01/12/2026, commit `b0d1ccf`)

### Động (đã chạy)

| Chỉ số | Vòng 0 |
|---|---|
| Unit test (`npm test`, đã chặn mạng ngoài) | 176/176 |
| e2e (`npm run test:e2e`, bản sao dữ liệu) | 17/17 · 81 giây |
| `validate-assets.mjs` · `smoke-test.mjs` · typecheck studio | đạt · đạt · 0 lỗi |
| Video mẫu hiện tại (QC `verify-integrity`) | 30,02 giây, có tiếng, 1080×1920 |
| Gọi API tính phí khi chạy test | 0 (trước Vòng 0: unit test gọi Gemini Vision mỗi lần chạy) |

### Tĩnh (`node scripts/do-chi-so.mjs`)

| Chỉ số | Giá trị |
|---|---|
| Mã — dashboard/app.js (dòng) | 4292 |
| Mã — dashboard/index.html (dòng) | 975 |
| Mã — dashboard/styles.css (dòng) | 1792 |
| Mã — scripts/dashboard-server.mjs (dòng) | 1571 |
| Mã — scripts/ + scripts/lib (tệp) | 52 |
| Mã — scripts/ + scripts/lib (dòng) | 10159 |
| Giao diện — nút <button> (Dashboard) | 104 |
| Giao diện — nút <button> (KOL Studio) | 17 |
| Giao diện — onclick/onchange/oninput (Dashboard) | 141 |
| Giao diện — data-testid (Dashboard) | 59 |
| API — số endpoint | 37 |
| Phụ thuộc — dependencies + devDependencies | 1 |
| Test — tệp unit / số test() | 31 / 173 |
| Test — tệp e2e / số kịch bản | 3 / 17 |
| Video mẫu — số cảnh / tổng giây theo kế hoạch | 6 / 30 |
| Chi phí ước tính / video (cấu hình hiện tại, USD) | 0 |

> "Số `test()`" là số đếm tĩnh trong mã; số test thực chạy cao hơn vì có test sinh ra từ vòng lặp.

## Vòng 1 — sau P1 + P3 (01/12/2026, commit `4d65acc`)

### Động (Claude chạy khi nghiệm thu)

| Chỉ số | Vòng 0 | Vòng 1 |
|---|---|---|
| Unit test (`npm test`) | 176/176 | 178/178 |
| e2e (`npm run test:e2e`) | 17/17 · 81 giây | 17/17 · 59 giây |
| Đường làm cảnh AI thành `approved` mà chưa chấm thật | 3 ("đạt" giả 90/88 điểm) | **0** |
| Đường chạy toàn bộ pipeline trên giao diện | 4 | 2 (Auto-Pilot + 4 nút chạy từng chặng) |
| Gọi API tính phí khi chạy test | 0 | 0 |

### Tĩnh (`node scripts/do-chi-so.mjs`)

| Chỉ số | Giá trị |
|---|---|
| Mã — dashboard/app.js (dòng) | 4197 |
| Mã — dashboard/index.html (dòng) | 973 |
| Mã — dashboard/styles.css (dòng) | 1792 |
| Mã — scripts/dashboard-server.mjs (dòng) | 1575 |
| Mã — scripts/ + scripts/lib (tệp) | 52 |
| Mã — scripts/ + scripts/lib (dòng) | 10181 |
| Giao diện — nút <button> (Dashboard) | 102 |
| Giao diện — nút <button> (KOL Studio) | 17 |
| Giao diện — onclick/onchange/oninput (Dashboard) | 139 |
| Giao diện — data-testid (Dashboard) | 59 |
| API — số endpoint | 37 |
| Phụ thuộc — dependencies + devDependencies | 1 |
| Test — tệp unit / số test() | 31 / 175 |
| Test — tệp e2e / số kịch bản | 3 / 17 |
| Video mẫu — số cảnh / tổng giây theo kế hoạch | 6 / 30 |
| Chi phí ước tính / video (cấu hình hiện tại, USD) | 0 |

> P2 (vùng an toàn) **chưa gộp** nên chữ trên video 9:16 vẫn ở vị trí cũ (bị giao diện TikTok che). Chuyển sang Vòng 2 với bố cục do Claude thiết kế cố định.

## Vòng 2 (01/12/2026, commit `dae474f`)

| Chỉ số | Vòng 1 | Vòng 2 |
|---|---|---|
| Unit test (`npm test`) | 178/178 | 186/186 |
| e2e (`npm run test:e2e`) | 17/17 · 59 giây | 17/17 · ~102 giây (xem D2-4) |
| Đầu ra 9:16 có chữ ngoài vùng an toàn TikTok/Reels | 2 (FFmpeg, Remotion) | **0** |
| Chỗ đưa giá thô (chưa định dạng VND) lên video | 3 | **0** |
| Gọi API tính phí khi chạy test | 0 | 0 |
| Tĩnh: tệp / dòng `scripts/` | 52 / 10181 | 54 / 10337 (+`safe-zone.mjs`, `vnd.mjs`) |
| Tĩnh: tệp unit / số test() | 31 / 175 | 34 / 183 |

## Vòng 3 (01/12/2026, commit `e1b477d`)

| Chỉ số | Vòng 2 | Vòng 3 |
|---|---|---|
| Unit test (`npm test`) | 186/186 | 193/193 |
| e2e (`npm run test:e2e`) | 17/17 · ~102 giây | 17/17 · 93–100 giây (D2-4 đóng) |
| Đường dựng đưa ảnh/clip AI chưa duyệt hoặc video mẫu (SP lạ) lên nền **rõ nét** | 1 (Remotion) | **0** |
| Chỗ giá thô lên video từ chữ chiến dịch cũ (CTA, phụ đề, từng từ) — chiến dịch mẫu | 3 | **0** |
| Gọi API tính phí khi chạy test | 0 | 0 |
| Tĩnh: tệp / dòng `scripts/` | 54 / 10337 | 54 / 10371 |
| Tĩnh: tệp unit / số test() | 34 / 183 | 35 / 190 |

## Vòng 4 (01/12/2026, commit `e94c221`)

| Chỉ số | Vòng 3 | Vòng 4 |
|---|---|---|
| Unit test (`npm test`) | 193/193 | 201/201 |
| e2e (`npm run test:e2e`) | 17/17 | **18/18** (+J tải PNG trong suốt) · ~96 giây |
| Quy tắc chọn ảnh SP ở phía dựng (FFmpeg / Remotion) | 2 | **1** |
| Cách thêm ảnh tách nền từ Dashboard | 0 | **1** (tự nhận PNG trong suốt) |
| SP chưa có ảnh tách nền được báo | không | có (`validate-assets` + thông báo khi tải ảnh) |
| Ô ảnh tải lên không kiểm (`slot` tự do từ trình duyệt) | 1 | **0** |
| Gọi API tính phí khi chạy test | 0 | 0 |

## Vòng 5 (01/12/2026, commit `4399d9c`)

| Chỉ số | Vòng 4 | Vòng 5 |
|---|---|---|
| Unit test (`npm test`) | 201/201 | 203/203 |
| e2e (`npm run test:e2e`) | 18/18 · ~96 giây | **19/19** (+K gắn clip) · ~2,3 phút lần đo này (K chỉ gọi API; máy vừa dựng Remotion — đo lại ở lần sau) |
| Đường dựng dùng được clip tự quay **rõ nét** (FFmpeg / Remotion) | 0 (Remotion có quy tắc nhưng không có cách gắn) | **2** |
| Cách gắn clip với sản phẩm | 0 | **1** (Dashboard, có xác nhận) |
| Video mẫu (SP lạ) lên nền rõ nét | 0 | 0 |
| Gọi API tính phí khi chạy test | 0 | 0 |
