# Hiện trạng — Kho Video AI

## GD3 — Cắt video dài thành clip ngắn
- `task/GD3-CAT-VIDEO-DAI`: vòng sửa 1 đã cập nhật quét theo từ, chọn đoạn và biên cắt, cảnh báo, gói dựng và QC thời lượng; chưa chạy nghiệm thu video dài thật.
- Lệnh: `kvai cat-dai quet <video>`, `kvai cat-dai dung <slug>`, `kvai cat-dai tu-dong <video>`; work ở `thanh-pham/_video-dai/<slug>/`.
- Từ khóa ở `mau-dang/cat-dai.toml`; cảnh báo quảng cáo đọc `mau-dang/tu-quang-cao.toml`; không gọi mạng/API hoặc sửa video nguồn.
- Kết quả test vòng sửa 1 và hạn chế cuối ghi trong `HANDOVER.md`.

## Nền tảng
- Vị trí: `D:\AI\tạo video AI\dung-video`; Python 3.12 (`kvai`) + FFmpeg, chạy CPU.
- Kiểm tra: `.venv\Scripts\python -m pytest -q -m "not slow"`; hồi quy phong cách: `python -m kvai golden check --style <phong-cach>`.
- DNA đã duyệt: `toi-gian`, `dien-anh`, `thuong-mai`; video và dữ liệu sản phẩm gốc không thuộc phạm vi chỉnh sửa.
- Kho cảnh: `kho-canh/vi-nu-den` (ví da nữ đen, 11 cảnh).
- Video mẫu thật: `thanh-pham/video-mau/` (`thuong-mai`, 100%), `thanh-pham/video-mau-toi-gian/` (92,9%), `thanh-pham/video-mau-dien-anh/` (92,9%); đều 8/8 kiểm bắt buộc, có golden v1.
- Lỗi tồn đọng: phụ đề/nhãn có thể đè sản phẩm trong cảnh phụ, nhãn nhỏ, mặt `dien-anh` hơi tối; `pause` `toi-gian` bằng 0 khi nguồn nói liền; PhoWhisper ít dấu câu, chuẩn bị CPU chậm và ASR không cho kết quả giống hệt giữa các lần.
- GĐ 1b: gói đăng đa tỉ lệ Facebook 4:5, 1:1, web, poster/ảnh bìa; pytest 263 passed, FFmpeg 1 passed, Node 207/207, e2e 1/1; chờ nghiệm thu hình theo TASK.
- GD2: biến thể quảng cáo 9:16/4:5, CSV BOM, phiếu kiểm và Dashboard đọc báo cáo; vòng sửa 1 đã cập nhật phụ đề/cắt chữ, co lặng WAV, CSV, cảnh báo và CTA; trạng thái chi tiết trong `HANDOVER.md`.
- Tài liệu thao tác: `.claude/skills/auto-style-video-editor/SKILL.md`; hướng dẫn chung: `CLAUDE.md`, `AGENTS.md`.
