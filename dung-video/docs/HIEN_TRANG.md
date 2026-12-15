# Hiện trạng — Kho Video AI

## GD3 — Cắt video dài thành clip ngắn
- Đang làm trên `task/GD3-CAT-VIDEO-DAI`: quét nhanh theo khối, chấm ứng viên theo luật, cắt video nguồn và nối vào `tu_dong.process_once`.
- Lệnh: `kvai cat-dai quet <video>`, `kvai cat-dai dung <slug>`, `kvai cat-dai tu-dong <video>`.
- Thư mục làm việc: `thanh-pham/_video-dai/<slug>/`; cấu hình từ khóa: `mau-dang/cat-dai.toml`.
- Không gọi mạng/API, không tải mô hình và không sửa video gốc. Kết quả kiểm thử và rủi ro được ghi trong `HANDOVER.md` sau khi hoàn tất.

## Nền tảng
- Python 3.12 (`kvai`) + FFmpeg; chạy CPU. Dùng `.venv\Scripts\python -m pytest -q -m "not slow"` để kiểm tra.
- DNA phong cách đã duyệt: `toi-gian`, `dien-anh`, `thuong-mai`; thay đổi mã không thay đổi các dữ liệu sản phẩm hay video nguồn.
- Tài liệu thao tác: `.claude/skills/auto-style-video-editor/SKILL.md`; hướng dẫn chung: `CLAUDE.md` và `AGENTS.md`.
