# CLAUDE.md

## Thẻ dự án
- Mục tiêu: dây chuyền làm video quảng cáo TMĐT (TikTok, Shopee, Facebook, web) không làm sai lệch sản phẩm và nhân vật.
- Định hướng của chủ dự án: video sản phẩm ưu tiên quay thật (sản phẩm thật, người thật); AI dùng cho kịch bản, điều phối cảnh quay, biên tập, hậu kỳ, hiệu ứng; không làm thay đổi chi tiết sản phẩm và người, không để video lộ chất AI.
- Stack: Node thuần (`scripts/`), dashboard HTML (`dashboard/`, cổng 4173), Remotion + React + TS (`studio/`).
- Lệnh: kiểm tra `node scripts/validate-assets.mjs` + `node --test scripts/tests/*.test.mjs` + `node scripts/smoke-test.mjs` · dashboard `start-dashboard.bat` · studio `cd studio && npm.cmd run dev`.
- Đầu phiên đọc: `GEMINI.md`, `ARCHITECTURE.md`. Không đọc cả tệp: `docs/NHAT_KY.md` (~66 KB), `docs/KE_HOACH_GOI_7_GIONG_KOL_LOCAL.md` (~65 KB) — tìm theo từ khóa.
- Không đọc/không đụng: `.env`, `assets/private/`, `assets/voice-cache/`, ảnh sản phẩm gốc.
- Điểm dừng riêng: mọi lệnh gọi AI tạo ảnh/video/giọng có tính tiền (báo ước chi phí trước); dùng giọng hoặc hình người thật (cần mẫu đồng ý `docs/MAU_DONG_Y_SU_DUNG_GIONG_KOL.md`).

Xem hướng dẫn chuẩn tại [GEMINI.md](GEMINI.md) và kiến trúc hệ thống tại [ARCHITECTURE.md](ARCHITECTURE.md).
Mọi thay đổi đều phải giữ nguyên dữ liệu sản phẩm gốc, vượt qua kiểm tra `node scripts/validate-assets.mjs` và cập nhật `docs/NHAT_KY.md`.


## Quy trình điều phối chung

- Quy trình chung cho mọi dự án (phân cấp S/M/L, điểm dừng, nhãn trạng thái, báo cáo): đọc thêm `D:\AI\CLAUDE.md`. Khi mâu thuẫn, luật riêng của dự án này thắng.
- Đọc tệp này, HANDOVER.md và task được giao trước khi làm.
- Chỉ một agent được phép ghi vào repo tại một thời điểm; dùng nhánh task hiện hành.
- Trước khi sửa, nêu kế hoạch và danh sách tệp rồi chờ chủ dự án duyệt.
- Không đọc hoặc sửa vùng cấm, bí mật, dữ liệu khách hoặc dữ liệu gia đình; dừng nếu task cần đến chúng.
- Không chạy lệnh ghi/xóa, không commit, push, merge, deploy hoặc gửi dữ liệu ra ngoài nếu task chưa cấp quyền rõ.
- Khi xong hoặc dừng, cập nhật HANDOVER.md.

