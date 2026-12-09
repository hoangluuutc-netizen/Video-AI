# Bổ sung thiết kế: Hướng 3 — làm sạch video nói + "chất hình" TVC + cảnh phụ sản phẩm

- **Ngày:** 02/12/2026
- **Bổ sung cho:** `docs/superpowers/specs/2026-12-01-auto-style-video-editor-design.md` (bản gốc vẫn hiệu lực, trừ chỗ tệp này sửa)
- **Trạng thái:** Chủ dự án ĐÃ DUYỆT (02/12/2026, "Duyệt")

## 1. Vì sao đổi

Video mẫu chủ dự án chọn (11 tệp trong `mau/`) là **TVC thương hiệu**: cảnh quay sản phẩm + nhạc + chữ đồ họa, **không có người nói trước máy** (Chanel, Dior, LV, Enchanteur, Coca-Cola, Sunhouse/Vietstarmax, video hướng dẫn quay unboxing). Chủ dự án chọn **hướng 3 (kết hợp)**:

1. Giữ việc **làm sạch video nói** như bản gốc (cắt lặng, câu vấp, câu lặp; zoom che vết cắt; phụ đề).
2. **Học "chất hình" từ TVC**: màu, nhịp cảnh, kiểu chữ đồ họa, có nhạc.
3. **Chèn cảnh quay sản phẩm của chủ dự án** (cảnh phụ / B-roll) khi người nói nhắc tới tính năng.

Vì TVC không có người nói, **"nhịp nói" dùng thông số mặc định** (chủ dự án chọn phương án (b)), duyệt một lần, chỉnh dần.

## 2. Phạm vi thay đổi

- **Thêm vào phạm vi:** chèn cảnh phụ từ kho cảnh của chủ dự án; nhãn tính năng (chữ đồ họa) trên cảnh phụ theo kiểu TVC.
- **Vẫn ngoài phạm vi:** rút gọn/sắp xếp lại nội dung; dùng hình hoặc nhạc của TVC mẫu; chuyển cảnh hiệu ứng, chữ chuyển động phức tạp; tạo cảnh bằng AI.
- **Thêm điều tuyệt đối tránh:**
  - Cảnh phụ **sai sản phẩm** (cảnh của mẫu vali khác với mẫu đang nói).
  - Nhãn tính năng ghi điều **người nói không nói** (nhãn chỉ lấy từ lời nói).
  - Cảnh phụ che mặt người nói ở **câu mở đầu** (2 giây đầu luôn là mặt người nói).
  - Màu tối kiểu TVC sang trọng làm **mặt người nói tối, xỉn** (giới hạn mức chỉnh màu của bản gốc vẫn áp dụng).

## 3. DNA mới: "chất hình" (học từ TVC) + "nhịp nói" (mặc định)

Lược đồ `StyleDNA` **giữ nguyên các trường cũ** để khâu dựng (M2) không phải đổi; chỉ đổi **nguồn** của từng nhóm trường và thêm 2 trường.

### 3.1 Chất hình — học từ một nhóm TVC cùng phong cách

| Trường | Đo từ TVC |
|---|---|
| `color` (sáng, điểm đen/trắng, bão hòa, ấm/lạnh) | như bản gốc, **bỏ viền đen letterbox** trước khi đo (TVC điện ảnh hay có viền đen) |
| **mới** `broll_shot_len` {p25, median, p75} | độ dài mọi cú máy của TVC → độ dài mỗi lần chèn cảnh phụ |
| **mới** `text_style` (có thể rỗng) | từ **chữ đồ họa** (hộp chữ đứng yên ≥ 1 s): độ cao tâm, cỡ dòng, màu chữ, có khối nền không + màu nền; font do Claude chọn từ bảng mẫu |
| `audio.has_music` | TVC có nhạc hay không |

### 3.2 Nhịp nói — mặc định trong `kvai.toml [nhip_noi]` (chủ dự án duyệt bảng này)

| Thông số | Mặc định | Ý nghĩa |
|---|---|---|
| Khoảng nghỉ giữa câu sau khi cắt | **0,25 s** (giữ tối đa 0,40 s) | Nhịp nhanh kiểu TikTok, vẫn có chỗ thở |
| Độ dài một cú máy người nói | nhắm **3 s**, tối đa 4,5 s, tối thiểu 1 s; **mở đầu** nhắm 1,8 s | Đoạn nói dài hơn thì đổi khung (không bỏ chữ nào) |
| Hai mức khung | mặt cao **22%** khung (thường) ↔ **26%** (sát, ≈ zoom 1,18×) | Che vết cắt |
| Tỉ lệ vết cắt đổi khung | **60%** | Phần còn lại che bằng cảnh phụ hoặc giữ nguyên |
| Zoom trượt chậm | **20%** số cú máy dài ≥ 1,5 s | Tạo chuyển động nhẹ |
| Vị trí mắt | **33%** chiều cao tính từ trên | Bố cục chuẩn |
| Phụ đề | **4 từ/cụm** (3–5), tối đa **2 dòng**, hiện **cả cụm**, tâm ở **66%** chiều cao, cỡ dòng **4%** (~72 px) | Trên vùng nút TikTok |
| Phụ đề — font, màu nhấn | lấy theo **chữ đồ họa của phong cách TVC**; TVC không có chữ → Be Vietnam Pro ExtraBold, chữ trắng viền đen, nhấn vàng `#FFD400` | Đồng bộ với chất hình |
| Độ to | **−14 LUFS**, đỉnh ≤ −1 dBTP | Chuẩn nền tảng (không lấy từ TVC) |
| Nhạc nền (nếu có bài) | thấp hơn giọng **20 dB**, tự nhỏ khi nói | |
| Cảnh phụ | tối đa **40%** thời lượng, cách nhau ≥ **3 s**, không chèn trong **2 s đầu** | Giữ người nói là trục chính |

## 4. Kho cảnh phụ

- **Thư mục:** `kho-canh/<ma-san-pham>/` (ví dụ `kho-canh/vali-nhom-20/`), mỗi sản phẩm một thư mục, chứa clip chủ dự án tự quay (dọc hoặc ngang). Kho không đưa vào git.
- **Lập danh mục một lần mỗi clip mới:** `python -m kvai kho-canh quet <ma-san-pham>` → chuẩn hóa (CFR/SDR), tách cảnh trong clip, mỗi cảnh một ảnh lưới nhỏ → **Claude xem ảnh lưới một lần**, ghi `kho-canh/<ma-san-pham>/danh-muc.json`. Mỗi cảnh: `id`, tệp, `bat_dau`, `ket_thuc`, `mo_ta` (≤ 12 từ, ví dụ "cận cảnh bánh xe xoay 360 độ trên sàn gỗ"), `the` (tính năng: `banh-xe`, `khoa`, `tay-keo`, `chat-lieu`, `ben-trong`, `tong-the`…), `chu_the_x` (vị trí ngang của sản phẩm 0..1, để cắt khung dọc), `chat_luong` (`tot` / `rung` / `mo`). Clip đã có trong danh mục (theo dấu vân tay tệp) **không xem lại**.
- **Lúc dựng:** lệnh có thêm `--san-pham <ma>`; Claude chỉ đọc danh mục gọn (một dòng mỗi cảnh) của đúng sản phẩm đó. Không có thư mục kho cảnh → dựng như bản gốc, không chèn cảnh phụ.

## 5. Chèn cảnh phụ (khâu ② quyết định → ③ timeline → ④ dựng)

- **`edit_plan.json` thêm** `canh_phu: [{cau, tu, lan, canh: "<id cảnh>", nhan: "<≤ 5 từ>" | null}]`. Neo (`cau`, `tu`) là cụm từ người nói nhắc tới tính năng; `nhan` lấy nguyên từ lời nói (có thể rút gọn, không thêm ý).
- **Kiểm khi giải kế hoạch:** cảnh phải thuộc danh mục của đúng sản phẩm và `chat_luong` ≠ `mo`; không bắt đầu trước giây thứ 2 của video ra; cách lần chèn trước ≥ 3 s; tổng ≤ 40%; một đoạn cảnh không dùng lại trong cùng video; neo không nằm trong phần bị bỏ; `nhan` chỉ gồm từ có trong câu neo (sau `norm`, cho phép bỏ bớt từ).
- **Timeline:** mỗi lần chèn **thay hình, giữ tiếng** — giọng người nói chạy liền (kiểu J-cut/L-cut). Bắt đầu tại từ đầu của neo, dài = `broll_shot_len.median` của DNA (kẹp [p25, p75]), không quá hết câu chứa neo + 0,5 s. Vết cắt nằm dưới cảnh phụ thì không cần đổi khung. Âm thanh gốc của clip cảnh phụ bị bỏ.
- **Hình cảnh phụ:** cắt khung 9:16 theo `chu_the_x`, kéo màu về DNA như người nói (cùng giới hạn), zoom trượt nhẹ 5%.
- **Nhãn tính năng:** kiểu `text_style` của DNA, hiện suốt lần chèn, trong vùng an toàn, **không chồng phụ đề** (chồng thì dời lên 1/3 trên vùng an toàn). DNA không có `text_style` → không hiện nhãn.
- **Phụ đề lời nói** vẫn chạy trên cảnh phụ ở vị trí cũ.

## 6. Sửa bộ đo để đo được TVC

- `measure_video` chạy được khi **không có người nói / không có phụ đề / không có mặt**: các trường tương ứng `None`. `build-dna` **không còn dừng vì thiếu phụ đề**.
- **Đo chữ đồ họa** (mục 3.1) từ hộp chữ đứng yên ≥ 1 s (ngưỡng riêng cho chữ đồ họa; phụ đề vẫn 3 s như cũ).
- **Bỏ viền đen** (FFmpeg `cropdetect`) trước khi đo màu và dò chữ.
- **Kiểm độ đồng nhất** dùng đặc trưng phù hợp TVC: trung vị độ dài cú máy, `yavg`, `satavg`, `uavg`, `vavg`, `lufs`, có chữ đồ họa hay không, độ cao chữ đồ họa. Báo nhóm → chủ dự án chia `mau/<phong-cach>/` → build từng phong cách.

## 7. Cách đã cân nhắc cho "nhịp nói"

| Cách | Được | Mất |
|---|---|---|
| (a) Thêm 3–5 video người nói làm mẫu thứ hai | Học từ mẫu thật | Chủ dự án phải tìm thêm mẫu |
| **(b) Thông số mặc định (chủ dự án chọn)** | Nhanh, rõ ràng, chỉnh dần | Không "học" nhịp nói từ mẫu |

## 8. Ảnh hưởng tới kế hoạch thi công

- **Giữ nguyên:** Task 1–8 (M0, M1A), M2A (prep, kế hoạch dựng — đang làm).
- **Sửa (M1C mới):** bộ đo chạy được trên TVC (mục 6), đo chữ đồ họa, bỏ viền đen; `synthesize` tách chất hình (từ TVC) / nhịp nói (từ `[nhip_noi]`), thêm `broll_shot_len`, `text_style`; đặc trưng kiểm đồng nhất mới.
- **Thêm:** kho cảnh phụ (quét, ảnh lưới, danh mục, lọc theo sản phẩm); `canh_phu` trong kế hoạch dựng + luật kiểm; timeline chèn cảnh phụ + nhãn; dựng ghép cảnh phụ; QC thêm kiểm cảnh phụ (đúng sản phẩm, không trong 2 s đầu, tổng ≤ 40%, tiếng liền mạch qua chỗ chèn).
- **Thứ tự mới:** M1C → Task 11 (học DNA từ TVC, chủ dự án chia nhóm) → M2 còn lại (có cảnh phụ) → lập danh mục kho cảnh thật → Task 20 (video thật) → M3.

## 9. Quyết định của Claude (chủ dự án soát)

1. Nhịp nói lấy từ `kvai.toml [nhip_noi]` nhưng điền vào **cùng lược đồ StyleDNA** → mã khâu dựng không đổi.
2. Phụ đề lời nói mượn font + màu nhấn của chữ đồ họa TVC; không có thì trắng viền đen + vàng.
3. Kho cảnh phụ chia theo thư mục sản phẩm; Claude xem mỗi cảnh **một lần** → danh mục chữ; lúc dựng chỉ đọc chữ.
4. Không chèn cảnh phụ trong 2 s đầu; cách nhau ≥ 3 s; tổng ≤ 40%.
5. Nhãn tính năng chỉ lấy từ lời người nói, ≤ 5 từ.
6. Độ to giữ −14 LUFS, không lấy theo TVC.
7. Đo màu/chữ bỏ viền đen letterbox.
8. Không dùng hình hay nhạc của TVC mẫu trong video ra.
9. Không có kho cảnh cho sản phẩm → vẫn dựng, chỉ không chèn cảnh phụ.

## 10. Để người xây quyết

Ngưỡng nhận "khối nền" sau chữ, tham số `cropdetect`, cách ghép cảnh phụ trong FFmpeg (thay đoạn hình hay `overlay` theo thời gian — miễn tiếng liền mạch và đúng khung hình), định dạng chi tiết `danh-muc.json`, bố cục ảnh lưới cảnh phụ.
