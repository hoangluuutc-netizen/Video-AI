# Thiết kế GĐ 5 — Xưởng quay thật

Ngày 16/12/2026 · Trạng thái: **ĐÃ DUYỆT (16/12/2026); đợt 1 đã gộp 17/12; đợt 2 (mục 5, 7, 8) đã nghiệm thu 18/12/2026** · Chi phí: $0, không thêm thư viện, chạy trên máy.

## 1. Mục tiêu

Một trang duy nhất để một người làm trọn việc: thả video quay thật → chọn phong cách → xem → sửa chữ → duyệt → đăng. Không chạy tệp `.bat`, không sửa tệp cấu hình, không cần chat chỉ để sửa một chữ phụ đề.

**Xong nghĩa là:** từ một video thô, chủ dự án tự đi đến gói đăng đã duyệt mà chỉ dùng trang này.

## 2. Hiện trạng (đã kiểm trong mã, 16/12/2026)

- Dashboard xoay quanh 6 bước làm video AI. Video quay thật chỉ có hai thẻ xem kết quả.
- Thư mục tự động dùng một phong cách cho mọi video (`kvai.toml`, mặc định `thuong-mai`).
- Việc đang dựng mà máy tắt thì bị kẹt ở trạng thái "đang dựng", không tự chạy lại.
- Máy nghe chia câu rất dài: video mẫu 73 giây chỉ có 3 câu, có câu 30 giây. Màn sửa chữ phải chia theo **cụm phụ đề** (khoảng 4 từ).
- Máy dựng ghi đè thẳng lên video cũ, và `goi-dang/video-9x16.mp4` là liên kết cứng tới chính tệp đó: dựng lại hỏng giữa chừng là mất cả hai. Đợt 2 phải xử lý trước.
- Thử bỏ lần lượt từng cụm trong 48 cụm của video mẫu: giữ nguyên phần khác thì kế hoạch hỏng 24 lần; gỡ các mục vướng thì còn hỏng 1 lần (hai cảnh phụ cách nhau dưới 3 giây).
- Dựng lại video 73 giây mất khoảng 7 phút, thêm hơn 1 phút cho các tỉ lệ khác. Lần đầu cộng thêm khoảng 3 phút nghe cho mỗi phút video.

## 3. Các hướng đã cân nhắc

| Hướng | Được | Mất | Kết quả |
|---|---|---|---|
| **Xưởng quay thật** | Đi trọn một mạch trên một trang | Nhiều việc, chia hai đợt | **Chủ dự án chọn 16/12/2026** |
| Chỉ gom danh sách | Nhanh, ít rủi ro | Vẫn phải chép tệp, chạy `.bat`, nhờ chat sửa chữ | Không chọn |
| Trình dựng có thanh thời gian | Chỉnh tay chi tiết | Rất tốn công, trùng với CapCut (đã xuất bản nháp được) | Loại |

## 4. Đợt 1 — Thả, chọn, theo dõi

1. **Trang mới "Xưởng quay thật"** (`dashboard/xuong.html`). `start-dashboard.bat` mở trang này trước. Quy trình 6 bước giữ nguyên, vào bằng nút "Video AI".
2. **Thả video:** kéo thả hoặc bấm chọn, một hay nhiều tệp `.mp4 .mov .m4v`, có thanh tiến độ. Tệp được ghi thẳng ra ổ đĩa nên video lớn không làm đầy bộ nhớ. Trùng tên thì tự thêm số, không ghi đè.
3. **Chọn phong cách** cho từng lượt thả, có nút xem video mẫu của từng phong cách. Không có video mẫu thì hiện mô tả bằng chữ.
4. **Chọn sản phẩm** (không bắt buộc), dùng cho chữ đăng bài. Phát hiện sau khi duyệt: chế độ tự động **chưa** tự chèn cảnh sản phẩm, việc đó do Claude làm qua chat; trang phải ghi rõ.
5. **Tự chạy:** thả xong là máy dựng lần lượt từng video, đóng trang vẫn chạy tiếp.
6. **Danh sách việc** chia bốn nhóm: Đang làm, Cần xem, Xong, Lỗi. Mỗi việc hiện bước hiện tại và thời gian đã chạy, không hiện phần trăm đoán mò.
7. **Nút theo tình huống:** Xem video · Mở thư mục · Dừng · Chạy lại (việc bị ngắt, máy dựng lại từ đầu) · Thử lại (việc lỗi) · Duyệt và đặt lịch.
8. **Lịch đăng** nằm ngay trên trang này, dùng lại nguyên phần đã làm ở GĐ 4.

## 5. Đợt 2 — Sửa chữ và dựng lại

1. Bấm **Sửa chữ** thì video nằm một bên, danh sách cụm phụ đề nằm một bên. Bấm vào cụm nào, video nhảy tới đó.
2. **Sửa chữ hiện trên phụ đề.** Lời nói không đổi. Từ máy nghe không chắc được đánh dấu để xem trước.
3. **Bỏ một cụm** (câu vấp, nói lặp): cắt cả hình lẫn tiếng. Bấm lại để lấy lại. Cảnh sản phẩm hay chữ nhấn gắn với cụm đó được gỡ theo, trang báo trước gỡ những gì.
4. **Khóa con số:** sửa chữ làm đổi con số thì phải tích "Người nói đọc đúng số này". Giữ nguyên chốt chặn đang có.
5. **Dựng lại** áp dụng mọi chỗ sửa trong một lần. Chưa dựng lại thì ghi rõ "Có 3 chỗ sửa chưa dựng".
6. Dựng lại bị lỗi thì **video cũ còn nguyên**. Dựng xong, bài đã duyệt tự về "chưa duyệt" (cơ chế GĐ 4).
7. Ô **"Cho tôi sửa chữ trước khi dựng"** ở chỗ thả video: máy nghe xong thì dừng chờ, đỡ một lần dựng thừa. Mặc định tắt.

## 6. Không làm trong GĐ 5

- Thanh thời gian kéo thả, chỉnh màu, chỉnh nhạc. Cần thì xuất sang CapCut.
- Tự thêm hay viết lại lời người nói.
- Cắt video dài và tạo biến thể quảng cáo ngay trên trang. Hai việc này vẫn làm như hiện nay.
- Nhận video từ điện thoại qua mạng. Dashboard chỉ mở trên máy này.
- Xóa video gốc.

## 7. An toàn

- Không sửa video gốc. Kế hoạch cắt được sao lưu trước mỗi lần lưu.
- Chỉ nhận đúng ba loại tệp video, chỉ ghi vào `dung-video/dau-vao/tu-dong/`, kiểm chỗ trống trên ổ đĩa trước khi nhận.
- Một lúc chỉ dựng một video. Nếu `chay-tu-dong.bat` đang chạy thì trang dùng luôn tiến trình đó, không chạy chồng.
- Nút Dừng chỉ dừng tiến trình do chính xưởng khởi động.
- Gói đăng không tạo lại được sau khi dựng lại thì không cho duyệt gói cũ.

## 8. Phần kỹ thuật (cho thợ)

- **Phong cách từng video:** tệp `<tên video>.kvai.json` cạnh video (`phong_cach`, `cho_sua`). `kvai/tu_dong.py` đọc tệp này, thiếu thì dùng mặc định. Sản phẩm vẫn theo thư mục con như cũ.
- **Lệnh từ trang:** tệp JSON trong `thanh-pham/_tu-dong/lenh/` (`dung-lai`, `chay-tiep`, `thu-lai`). Tiến trình tự động xử lý lệnh trước, video mới sau. Nhờ vậy mọi việc vẫn qua một khóa duy nhất.
- **Khởi động:** máy chủ gọi `python -m kvai tu-dong --mot-lan` tách rời khi có việc và khóa đang trống. Việc mới tới lúc đang chạy thì chạy thêm lượt nữa.
- **Việc bị ngắt:** trạng thái `dang-*` mà khóa không còn tiến trình sống thì API trả `bi-ngat`.
- **Nhận tệp:** `POST /api/xuong/tai-len` nhận luồng `application/octet-stream`, ghi `.part` rồi đổi tên. Lớp bảo vệ chỉ mở kiểu nội dung này cho đúng đường dẫn đó, vẫn chặn trang lạ.
- **Sửa chữ:** `python -m kvai sua-chu xem|luu <slug>` trao đổi JSON theo mã từ. Python đổi mã từ thành neo `cau/tu/lan` và chạy `resolve()` trước khi ghi. Chỉ ghi phần chữ thực sự khác, vì gộp cả cụm thành một lần sửa sẽ làm hỏng cách chia cụm phụ đề. Giữ nguyên `tu_khoa`, `nhan`, `canh_phu` đã có; mục nào rơi vào phần bị bỏ thì gỡ và báo lại. Sau đó chạy thử cả `build_timeline()`; nếu còn lỗi khoảng cách hoặc tỉ lệ cảnh phụ thì gỡ đúng cảnh bị nêu tên rồi thử lại, hết cách mới báo lỗi.
- **Giữ video cũ khi dựng lại:** đổi tên video cũ thành bản lưu trước khi dựng (không chép, để liên kết trong gói đăng vẫn trỏ tới nội dung cũ), thành công thì xóa bản lưu, lỗi hoặc bị dừng thì đổi tên trở lại. Làm trong `tu_dong.py`, không sửa `kvai/render/`. Lượt chạy kế tiếp tự khôi phục bản lưu còn sót do mất điện.
- **Tệp mới:** `dashboard/xuong.{html,js,css}`, `scripts/lib/xuong.mjs`, `dung-video/kvai/sua_chu.py`, cùng test tương ứng.
- **Tệp sửa:** `dung-video/kvai/{tu_dong,cli}.py`, `scripts/dashboard-server.mjs` (chỉ nối đường dẫn), `scripts/lib/dashboard-security.mjs`, `dashboard/index.html` (nút qua lại), `start-dashboard.bat`.
- **Không đụng:** `dashboard/app.js`, `kvai/render/`, `kvai/asr.py`, `product.json`, dữ liệu trong `thanh-pham/`.

## 9. Nghiệm thu

**Đợt 1**
- Thả hai video hai phong cách khác nhau: cả hai dựng đúng phong cách, lần lượt, ra gói đăng và hiện trong Lịch đăng.
- Tắt máy chủ giữa lúc dựng rồi mở lại: việc vẫn chạy hoặc hiện "Chạy lại", không kẹt.
- Tệp sai loại, tên có dấu, trùng tên, mất kết nối giữa chừng: báo rõ, không để lại tệp dở.

**Đợt 2**
- Sửa một chữ và bỏ một cụm trên video mẫu, dựng lại: phụ đề đúng, đoạn bỏ không còn tiếng, đạt đủ kiểm bắt buộc.
- Đổi con số khi chưa tích xác nhận: bị chặn. Dựng lại lỗi, bấm Dừng hoặc tắt máy giữa chừng: video cũ và gói đăng cũ còn nguyên.
- Bỏ lần lượt từng cụm trên video mẫu (chỉ lập kế hoạch, không dựng): 48/48 cụm không báo lỗi khó hiểu.

**Cả hai đợt:** bộ kiểm tra hiện có vẫn đạt, dùng được ở 390 px và 1366 px, thử trên bản sao dữ liệu.

## 10. Cách làm

Mỗi đợt một nhánh riêng: Codex làm lõi, Antigravity làm giao diện, Claude nghiệm thu. Xong đợt 1 chủ dự án dùng thử rồi mới làm đợt 2.
