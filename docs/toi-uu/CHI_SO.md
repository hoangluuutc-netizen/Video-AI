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
