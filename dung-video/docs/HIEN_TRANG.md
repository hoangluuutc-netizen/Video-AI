# Hiện trạng — Kho Video AI

## GD3 — Cắt video dài thành clip ngắn
- Đã nghiệm thu và gộp `main` 16/12/2026 (video ghép 701 s: quét 438 s, 2 clip đạt 7/7, pytest 349/349, golden `thuong-mai` đạt); chưa thử trên livestream thật.
- Lệnh: `kvai cat-dai quet <video>`, `kvai cat-dai dung <slug>`, `kvai cat-dai tu-dong <video>`; work ở `thanh-pham/_video-dai/<slug>/`.
- Từ khóa ở `mau-dang/cat-dai.toml`; cảnh báo quảng cáo đọc `mau-dang/tu-quang-cao.toml`; không gọi mạng/API hoặc sửa video nguồn.
- Giới hạn: video chỉ có một bài nói lặp thì chỉ ra một đoạn; đoạn trọn ý có thể dài hơn 60 s (có cảnh báo); lời thô nghe nhanh có thể sai chữ, khâu dựng chép kỹ lại.

## GD5 — Xưởng quay thật, đợt 2 (sửa chữ, bỏ câu, dựng lại)
- Đã nghiệm thu 18/12/2026 trên nhánh `task/GD5-XUONG-DOT2`, chờ duyệt gộp. Lệnh: `python -m kvai.sua_chu xem|luu <slug> --work-root .`; dựng lại qua lệnh `dung-lai` của `kvai tu-dong`, bản cũ giữ trong `thanh-pham/<slug>/.ban-truoc/` tới khi xong.

## Nền tảng
- Vị trí: `D:\AI\tạo video AI\dung-video`; Python 3.12 (`kvai`) + FFmpeg, chạy CPU.
- Kiểm tra: `.venv\Scripts\python -m pytest -q -m "not slow"`; hồi quy phong cách: `python -m kvai golden check --style <phong-cach>`.
- DNA đã duyệt: `toi-gian`, `dien-anh`, `thuong-mai`; video và dữ liệu sản phẩm gốc không thuộc phạm vi chỉnh sửa.
- Kho cảnh: `kho-canh/vi-nu-den` (ví da nữ đen, 11 cảnh).
- Video mẫu thật: `thanh-pham/video-mau/` (`thuong-mai`, 100%), `thanh-pham/video-mau-toi-gian/` (92,9%), `thanh-pham/video-mau-dien-anh/` (92,9%); đều 8/8 kiểm bắt buộc, có golden v1.
- Lỗi tồn đọng: phụ đề/nhãn có thể đè sản phẩm trong cảnh phụ, nhãn nhỏ, mặt `dien-anh` hơi tối; `pause` `toi-gian` bằng 0 khi nguồn nói liền; PhoWhisper ít dấu câu, chuẩn bị CPU chậm và ASR không cho kết quả giống hệt giữa các lần.
- GĐ 1b: gói đăng đa tỉ lệ Facebook 4:5, 1:1, web, poster/ảnh bìa; pytest 263 passed, FFmpeg 1 passed, Node 207/207, e2e 1/1; đã nghiệm thu, gộp `main`.
- GD2: biến thể quảng cáo 9:16/4:5, CSV BOM, phiếu kiểm và Dashboard đọc báo cáo; vòng sửa 1 đã cập nhật phụ đề/cắt chữ, co lặng WAV, CSV, cảnh báo và CTA; đã nghiệm thu, gộp `main`.
- Tài liệu thao tác: `.claude/skills/auto-style-video-editor/SKILL.md`; hướng dẫn chung: `CLAUDE.md`, `AGENTS.md`.
