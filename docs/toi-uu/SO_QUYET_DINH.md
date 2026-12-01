# Sổ quyết định — chu trình tối ưu 5 vòng

Mục đích: vòng sau **không lật lại** vòng trước khi chưa có bằng chứng mới. Mỗi đề xuất (được làm hay bị loại) ghi một dòng. Mới nhất ở cuối.

## Nguyên tắc cố định (chủ dự án duyệt 01/12/2026)

1. **Dữ liệu thật bất khả xâm phạm:** `product.json`, ảnh sản phẩm/nhân vật gốc, `assets/private/`, `.env`, chiến dịch đang làm. Mọi thử nghiệm chạy trên bản sao (e2e đã làm sẵn).
2. **Không gọi API tính phí** khi test hay khi tối ưu. Giọng/hình người thật cần văn bản đồng ý → luôn hỏi.
3. **Tối giản ngang hàng với thêm mới:** xóa mã thừa, gộp nút, bớt bước bấm cũng là đột phá. Mỗi đề xuất phải nêu "xóa được gì".
4. **Không ép đột phá:** vòng nào không có đề xuất đạt ngưỡng thì ghi "không có" và dừng là kết quả tốt. 2 vòng liên tiếp không có → dừng chu trình.
5. **Cổng không hồi quy:** `npm test` + `npm run test:e2e` + validate + smoke + typecheck đạt; không chỉ số nào xấu đi mà không có lý do; diff nằm trong phạm vi TASK.
6. **Vẫn hỏi chủ dự án:** chi phí, người thật, thêm thư viện, đổi kiến trúc/stack, xóa dữ liệu.
7. Phạm vi được tự sửa trong chu trình: `scripts/`, `dashboard/`, `studio/src`, `tests/`, `docs/`. Đạt cổng → tự gộp `main` và đẩy (ROUTING.md mục 7).

## Nhật ký quyết định

| Mã | Vòng | Quyết định | Lý do / bằng chứng | Trạng thái |
|---|---|---|---|---|
| D0-1 | 0 | Unit test luôn chặn mạng ngoài (`scripts/tests/setup-chan-mang-ngoai.mjs`) | `vision-qc` từng tự lấy key thật → mỗi lần chạy test là một lần gọi Gemini có tính phí | Đã làm |
| D0-2 | 0 | e2e chạy trên bản sao `.e2e-tmp/data`, không key, chặn mạng cả máy chủ lẫn tiến trình con và trình duyệt | 2 kịch bản cũ ghi đè `ai-config.json` + `campaigns/` thật | Đã làm |
| D0-3 | 0 | Đo chỉ số bằng `scripts/do-chi-so.mjs`, ghi `CHI_SO.md` mỗi vòng | so sánh khách quan, tránh đột phá cảm tính | Đã làm |
| D0-4 | 0 | Kịch bản B và D phải giữ: chọn mục thứ 2 (không phải mục đầu) và cảnh 1 giây có lời 8 giây | khẳng định đúng chỗ 2 lỗi cũ (đổi ngầm nhân vật, cắt lời) | Đã làm |
| D1-1 | 1 | Vision QC: không chấm được → "CHƯA CHẤM", không điểm, không tự duyệt, không vẽ lại | 3 đường "đạt" giả (90/88 điểm dựng sẵn) làm cảnh AI chưa chấm thành approved rồi tạo video tính phí | Đã làm (`6c2b904`) |
| D1-2 | 1 | P2 (vùng an toàn) **DỪNG, chưa gộp** — nhánh `task/TOIUU-V1-SAFEZONE` giữ nguyên (`e761f4e`) | 3 lượt nghiệm thu: (1) chữ che 10–40% SP; (2) nhân vật mất Ken Burns, cận SP nhỏ 43%; (3) SP che 16–48% vùng mặt nhân vật ở cả 4 bố cục (cũ: 1). Gốc rễ: bố cục là việc THIẾT KẾ HÌNH ẢNH nhưng bị giao như LOGIC và để thợ tự suy tọa độ | Chờ chủ dự án quyết |
| D1-3 | 1 | P3: gộp "Chạy Toàn Bộ Pipeline" vào Auto-Pilot, 1 nút dựng nháp, có máy chủ thì mở vào Bước 2, xóa 6 hàm không ai gọi | Hiệu quả nhỏ (−95 dòng, −2 nút) nhưng an toàn; điều kiện "lần đầu vào Bước 1" bị bỏ vì máy chủ luôn trả cấu hình mặc định | Đã làm (`4d65acc`) |
| D1-4 | 1 | Bài học điều phối: việc **bố cục / thẩm mỹ** do Claude thiết kế cố định (tọa độ, sơ đồ) trước, thợ chỉ cài đặt; nghiệm thu luôn có **đo độc lập bằng dữ liệu thật** + **xem khung hình** | P2 trượt 3 lần dù test của thợ đều xanh; chỉ phép đo độc lập mới lộ lỗi | Áp dụng từ Vòng 2 |
| D2-1 | 2 | P2 làm lại: 4 bố cục 9:16 **Claude thiết kế tọa độ cố định**, Codex cài đặt — chữ trong vùng an toàn (trên 120/dưới 480/trái 60/phải 150), không che SP, SP không che mặt, nhân vật giữ Ken Burns | Đạt ngay lượt đầu (so với 3 lượt trượt ở Vòng 1) — xác nhận bài học D1-4; chủ dự án duyệt hình | Đã làm (`b67cdd8`) |
| D2-2 | 2 | P4: giá trên video định dạng VND lúc hiển thị (`scripts/lib/vnd.mjs`), không sửa `product.json`; CTA bỏ "hôm nay" | Video hiện "849000" thô; "Chỉ X hôm nay" là cam kết thời hạn chưa có căn cứ | Đã làm (`9679da2`) |
| D2-3 | 2 | P5: Remotion 9:16 dùng cùng padding vùng an toàn (120/150/480/60) từ một nguồn `studio/src/safeZone.ts`, có test đối chiếu với `scripts/lib/safe-zone.mjs` | Render 4 khung (68/248/405/525): chữ trong vùng an toàn. Ảnh nền keyframe cảnh 3/4 tràn sát mép là **ảnh nền có từ trước**, không phải chữ → không chặn P5, đưa vào Vòng 3 | Đã làm (`dae474f`) |
| D2-4 | 2 | e2e chậm hơn (59 → ~102 giây) được chấp nhận tạm | Vẫn 17/17, không chập chờn; chưa xác định nguyên nhân (kịch bản D đo khung hình thêm từ P2, hoặc tải máy) → đo lại ở Vòng 3 | Theo dõi |
| D3-1 | 3 | P6: nền Remotion rõ nét chỉ khi cảnh AI `approved` hoặc footage thuộc đúng sản phẩm (`footageTrusted`: `productId` khớp, hoặc chiến dịch đặt `replaceSampleWithOwnAssets: false`); còn lại blur 40px + tối 0.55 | Cảnh 1–4 chiến dịch mẫu là keyframe AI `pending` vẫn lên video rõ nét; cảnh "real-footage" dùng **video mẫu** (SP "Lưới ngăn bã trà" của shop khác). Cùng nguyên tắc với FFmpeg (làm mờ video mẫu) | Đã làm (`0e1c8d6`) |
| D3-2 | 3 | Bài học: thiết kế lượt 1 của P6 thiếu (tin mọi `real-footage`). Lỗi do **thiết kế của Claude**, lộ ra nhờ render khung hình thật → bổ sung lượt 2. Quy tắc tin cậy phải dựa vào **nguồn gốc** (gắn đúng sản phẩm), không dựa vào nhãn loại cảnh | Xác nhận lại D1-4: nghiệm thu bằng hình thật bắt được lỗi mà test xanh bỏ sót | Áp dụng |
| D3-3 | 3 | P7: số trùng giá của chính sản phẩm trong chữ hiển thị (hook, CTA, nhãn, phụ đề, từng từ, SRT) định dạng VND lúc dựng; lời đọc TTS và dữ liệu gốc giữ nguyên | Chiến dịch tạo trước P4 vẫn hiện "849000" ở CTA + phụ đề | Đã làm (`e1b477d`) |
| D2-4 | 3 | (cập nhật) e2e ổn định 93–102 giây qua 4 lần đo → nhận làm mốc mới; nguyên nhân khả dĩ: kịch bản D dựng FFmpeg + đo khung (P2) | — | Đóng |
| D4-1 | 4 | P8: một hàm `pickProductDisplayImage` (thứ tự `transparent → cutout → cutoutPng → front → còn lại`, chỉ nhận tệp tồn tại) cho FFmpeg + Remotion; `validate-assets` cảnh báo SP chưa có ảnh tách nền | Hai quy tắc chọn ảnh khác nhau (lỗi tiềm ẩn). Tiêu chí nghiệm thu ban đầu của Claude sai (tưởng `sample-product/cutout.png` có thật) — Codex báo đúng, Claude kiểm lại và sửa mô tả | Đã làm |
| D4-2 | 4 | P9: máy chủ tự nhận PNG trong suốt (đọc PNG bằng `node:zlib`, không thư viện mới) → khóa `transparent`, giữ `front`; ô ảnh chỉ nhận `front/transparent/detail`; thông báo theo ảnh video **thực dùng** | Không có đường nào thêm ảnh tách nền; `slot` từ trình duyệt ghi thẳng vào `product.json`. Claude sửa thông báo khi nghiệm thu (đã có ảnh tách nền vẫn báo "thẻ chữ nhật") | Đã làm (`e94c221`) |
| D4-3 | 4 | "Footage quay thật rõ nét" **chờ chủ dự án duyệt** trước khi làm (đổi cách dựng video) | Mọi clip trong kho bị coi là video mẫu và làm mờ ở cả hai đường dựng | Chủ dự án duyệt 01/12 → D5-1 |
| D5-1 | 5 | P10: tin cậy clip theo **gắn tay có xác nhận** (`catalog.json` `productId`, API `/api/footage/tag` kiểm clip + SP); FFmpeg dùng chung `isFootageTrusted` với Remotion → cảnh quay thật có clip tin cậy dựng toàn khung, ưu tiên hơn clip AI | Không tự đoán clip nào là "quay thật" (tên tệp, kích thước…): nguồn gốc phải do chủ dự án khẳng định (nối tiếp D3-2) | Đã làm (`4399d9c`) |
| D5-2 | 5 | Clip tin cậy trên FFmpeg **không LUT, không thẻ SP chồng lên**, chỉ phụ đề vùng an toàn (+ dấu nháp nếu có) | Sản phẩm thật nằm trong khung → giữ màu gốc (cùng tinh thần "Color-Safe Product Lock"); Remotion vốn không vẽ thẻ SP khi cảnh có clip | Đã làm |
| D5-3 | 5 | Đóng chu trình sau 5 vòng (10 việc gộp). Ứng viên chưa làm: cảnh báo `referenceImages` trỏ tệp không tồn tại (`sample-product` `cutout.png`/`detail.png`); huy hiệu "SP chưa tách nền" trên Dashboard; Remotion cảnh quay thật chưa tin cậy chỉ còn nền mờ + phụ đề (chưa có thẻ SP); tách `dashboard/app.js`; tách nền tự động (thư viện mới → hỏi) | Đủ 5 vòng theo yêu cầu; các mục còn lại nhỏ hoặc chạm điểm dừng | Đóng |
