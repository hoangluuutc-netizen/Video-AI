# Hướng dẫn nhanh

## Cài đặt và kiểm tra

Mở terminal tại thư mục dự án, kích hoạt môi trường `.venv` hoặc gọi trực tiếp lệnh dưới đây:

```powershell
.\.venv\Scripts\python -m kvai doctor
```

Nếu thiếu mô hình, font hoặc filter, cài đúng tài nguyên đã được chủ dự án duyệt rồi chạy `doctor` lại.

## Thêm phong cách

1. Đặt video mẫu đã duyệt vào `mau/<ten-phong-cach>/`.
2. Đo mẫu: `python -m kvai build-dna "mau/<ten-phong-cach>" --style <ten-phong-cach>`. Xem báo cáo, ảnh khung và tệp DNA trong `dna/<ten-phong-cach>/vN/draft/`; hoàn thiện `rules.md` và `claude_overrides.json`.
3. Hoàn tất rồi duyệt: `python -m kvai build-dna --style <ten-phong-cach> --finalize --version N`, sau đó `python -m kvai build-dna --style <ten-phong-cach> --approve --version N`.

## Thêm kho cảnh phụ

Đặt clip và ảnh vào `kho-canh/<ma-san-pham>/`, quét rồi duyệt danh mục:

```powershell
python -m kvai kho-canh quet <ma-san-pham>
python -m kvai kho-canh duyet <ma-san-pham>
```

## Dựng video

Chạy prep để tạo bản chép lời và kế hoạch nháp. Claude đọc transcript, `rules.md` và nháp, sửa `edit_plan.json`, rồi tiếp tục dựng và QC:

```powershell
python -m kvai run "D:\duong-dan\video.mp4" --style <ten-phong-cach> --san-pham <ma-san-pham>
python -m kvai run "D:\duong-dan\video.mp4" --style <ten-phong-cach> --san-pham <ma-san-pham> --continue
```

Mã thoát: `0` hoàn tất và QC đạt; `2` kế hoạch không hợp lệ; `3` có kiểm bắt buộc QC chưa đạt. Không giao video khi QC chưa đạt.

## Từ điển, nhạc và hồi quy

- Thêm tên sản phẩm, thương hiệu và cách viết chuẩn vào `assets/tu-dien.txt` (mỗi từ/cụm một dòng).
- Thêm nhạc có quyền sử dụng vào `assets/music/`. Chỉ dùng khi DNA phong cách bật nhạc.
- Sau mỗi lần sửa mã dựng/QC, chạy `python -m kvai golden check --style <ten-phong-cach>`. Mã thoát `0` là đạt; `5` là QC hoặc chỉ số hồi quy chưa đạt.
- Lưu hoặc cập nhật mẫu đã duyệt bằng `python -m kvai golden save <slug> --style <ten-phong-cach>`; golden lưu cả bản chép lời để `check` không nhận dạng lại. Mẫu cũ thiếu `transcript.json` cần được lưu lại.
