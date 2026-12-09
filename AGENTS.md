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


## Mô-đun `dung-video/` — dựng video người nói theo DNA phong cách (gộp 09/12/2026)
- Skill `auto-style-video-editor`: làm sạch video người nói trước máy (cắt lặng, câu vấp/lặp, zoom che vết cắt), phụ đề tiếng Việt, màu/âm thanh, chèn cảnh quay sản phẩm — theo "DNA phong cách" học một lần từ video mẫu (`toi-gian`, `dien-anh`, `thuong-mai`). Đúng định hướng "quay thật, AI làm biên tập/hậu kỳ".
- Stack riêng: Python 3.12 (`dung-video/.venv`, gói `kvai`) + FFmpeg; chạy CPU. Không dùng Node/Remotion.
- Làm việc trong `dung-video/` thì đọc `dung-video/CLAUDE.md` + `dung-video/HANDOVER.md`; luật riêng ở đó thắng trong thư mục ấy. Kiểm tra: `cd dung-video` → `.venv\Scripts\python -m pytest -q -m "not slow"`.
- Video/mô hình lớn (`mau/`, `bench/`, `dau-vao/`, `thanh-pham/`, `assets/models/`, `tools/`, `.venv/`) không vào git (`dung-video/.gitignore`).


- Quy trình chung cho mọi dự án (phân cấp S/M/L, điểm dừng, nhãn trạng thái, báo cáo): đọc thêm `D:\AI\CLAUDE.md`. Khi mâu thuẫn, luật riêng của dự án này thắng.
- Đọc tệp này, HANDOVER.md và task được giao trước khi làm.
- Chỉ một agent được phép ghi vào repo tại một thời điểm; dùng nhánh task hiện hành.
- Trước khi sửa, nêu kế hoạch và danh sách tệp rồi chờ chủ dự án duyệt.
- Không đọc hoặc sửa vùng cấm, bí mật, dữ liệu khách hoặc dữ liệu gia đình; dừng nếu task cần đến chúng.
- Không chạy lệnh ghi/xóa, không commit, push, merge, deploy hoặc gửi dữ liệu ra ngoài nếu task chưa cấp quyền rõ.
- Khi xong hoặc dừng, cập nhật HANDOVER.md.

