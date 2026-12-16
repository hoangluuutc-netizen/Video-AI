---
name: auto-style-video-editor
description: "Dựng/làm sạch video người nói trước máy theo phong cách đã học (cắt khoảng lặng, câu vấp, câu lặp; zoom che vết cắt; phụ đề tiếng Việt; màu; âm thanh; chèn cảnh quay sản phẩm). Dùng khi người dùng đưa video gốc cần dựng, muốn học phong cách từ video mẫu, hoặc thêm cảnh quay sản phẩm vào kho."
---

# Dựng video theo DNA phong cách

Mọi lệnh chạy tại `D:\AI\tạo video AI\dung-video` (mô-đun trong dự án tạo video AI): `.venv\Scripts\python -m kvai <lệnh>`. Máy chỉ chạy CPU (không CUDA).
**Phạm vi: chỉ làm sạch.** Giữ nguyên nội dung và thứ tự lời nói; không rút gọn ý, không sắp lại, không thêm lời.
Claude chỉ làm khâu **quyết định** (viết `edit_plan.json`); đo, cắt, dựng, kiểm do mã làm.

## Luồng 1 — Dựng video (việc thường ngày)
1. `run "<video gốc>" --style <toi-gian|dien-anh|thuong-mai> [--san-pham <mã kho cảnh>]`
   → thư mục `thanh-pham/<slug>/work/` (lần đầu ~3 phút cho 1 phút video; lần sau dùng bộ nhớ đệm).
2. Chỉ đọc 4 tệp (tiết kiệm token): `work/transcript_for_claude.md`, `dna/<style>/<vN trong current.txt>/rules.md`,
   `work/canh_phu.md` (khi có `--san-pham`), `work/edit_plan.draft.json`.
3. Viết `work/edit_plan.json` theo quy tắc ở mục dưới (giữ `version: 1`, `style`).
4. `run "<video gốc>" --style <style> [--san-pham <mã>] --continue` — mã thoát:
   - `0` đạt mọi kiểm bắt buộc → video `thanh-pham/<slug>/<slug>__<style>.mp4`.
   - `2` kế hoạch sai: lệnh in từng dòng lỗi (`C<n> không tìm thấy "..."`, `đổi số; cần đặt doi_so=true`,
     `khoảng cách cảnh phụ dưới 3 s`…) → sửa đúng dòng đó trong `edit_plan.json`, chạy lại.
   - `3` trượt kiểm bắt buộc → đọc `work/qc_report.md`, sửa kế hoạch nếu do quyết định; nếu do mã/thông số thì báo chủ dự án.
5. Duyệt: đọc `work/qc_report.md` (kiểm bắt buộc, cảnh báo số, điểm khớp phong cách) và xem `work/qc_sheet.png`.
   **Không mở video**. Báo chủ dự án: đường dẫn video, thời lượng trước/sau, cảnh báo số cần họ nghe lại.
6. Bản xem trên điện thoại (< 30 MB) khi chủ dự án cần — nén từ video đã dựng:
   `ffmpeg -i <video>.mp4 -vf scale=540:-2 -c:v libx264 -crf 28 -preset veryfast -c:a aac -b:a 96k <video>-xem.mp4`
   (hoặc `run ... --continue --preview` để dựng thẳng bản 540×960).

## Quy tắc viết `edit_plan.json`
**Neo** mọi mục bằng `{"cau": n, "tu": "cụm từ", "lan": 1}`: `cau` là số câu `C<n>` trong bản chép lời; `tu` chép
**nguyên văn bản chép lời** (chữ thường, không dấu câu — KHÔNG dùng chữ đã sửa); `lan` = lần xuất hiện thứ mấy trong câu.
- `bo` (`ly_do`: `lap` | `vap` | `dem` | `khac`): bỏ câu vấp, câu nói lại (**giữ lần nói trọn vẹn cuối cùng**), từ đệm thừa
  (`⚠đệm`). Bỏ `tu` = bỏ cả câu. Các dấu `⚠gần-trùng`, `⚠lặp-trong-câu` chỉ là gợi ý — đọc kỹ rồi mới bỏ.
  Không bỏ thông tin (giá, tính năng, lời kêu gọi), không bỏ hết video. Khoảng lặng do mã tự cắt, không ghi vào `bo`.
- `sua_chu` (`thanh`: chữ hiện trên phụ đề): sửa lỗi nhận dạng, chính tả, viết hoa tên riêng theo `assets/tu-dien.txt`.
  **Không đổi nghĩa.** Phụ đề phải khớp lời nói.
  - **Chốt chặn số:** đổi chữ số (vd `199` → `190`) bị chặn trừ khi đặt `"doi_so": true` — chỉ đặt khi chắc chắn người nói
    đọc đúng số mới (nghe nhầm rõ ràng). Đổi chữ → số (`một trăm phần trăm` → `100%`) sinh `number_warnings`;
    liệt kê các cảnh báo này cho chủ dự án kiểm lại.
  - Từ ngờ là nhận sai nhưng không chắc → để nguyên, ghi vào báo cáo cho chủ dự án; từ hay sai → đề xuất thêm vào `assets/tu-dien.txt`.
- `tu_khoa` (tô màu nhấn trên phụ đề) và `nhan` (zoom nhấn): mật độ và ưu tiên theo `rules.md` của phong cách.
  Không tô/nhấn vào phần đã bỏ.
- `tieu_de`: chỉ khi DNA có tiêu đề (rules.md nói rõ); nếu không thì `null`. `nhac`: tên tệp trong `assets/music/` hoặc `null`.
- `canh_phu` (`canh`: mã cảnh trong `canh_phu.md`, `nhan`: nhãn chữ hoặc `null`) — cảnh phụ thay hình, giữ nguyên tiếng:
  - Chỉ dùng cảnh **đúng sản phẩm đang nói**; neo vào cụm từ nhắc đúng tính năng mà cảnh minh họa (khóa kéo ↔ `#khoa-keo`…).
  - Không chèn ở câu mở đầu (hook, máy chặn < 2 s) và lời kêu gọi cuối (CTA) — khán giả cần thấy mặt người nói.
  - Xếp theo thứ tự thời gian; giữ các điểm neo cách nhau **≥ 3,5 s theo giờ của bản chép lời** (máy kiểm ≥ 3 s sau khi cắt);
    tổng ≤ 40% thời lượng; mỗi cảnh dùng một lần; không dùng cảnh chất lượng `mo`.
  - Nhãn **≤ 5 từ, mọi từ phải có trong câu neo** (theo bản chép lời: số viết bằng chữ như lời nói). Giá chỉ khi người nói đọc giá.

## Luồng 2 — Học phong cách mới (một lần cho mỗi phong cách)
1. Chủ dự án chép 5–10 video mẫu vào `mau/<style>/`. Chạy `build-dna mau/<style> --style <style>`.
   Mã `4` = có video ngoại lai hoặc hai nhóm phong cách → đọc `draft/consistency.md`, hỏi chủ dự án bỏ/tách nhóm, chạy lại.
2. Trong `dna/<style>/v<N>/draft/`: xem `consistency.md`, `sheets/*.png`, `fonts.png`, `dna_measured.json`; viết
   `claude_overrides.json` (bắt buộc `font_file` — chỉ font có giấy phép thương mại trong `assets/fonts/`; tùy chọn
   `highlight_color`, `uppercase`…) và `rules.md` (≤ 60 dòng: tô màu, zoom nhấn, cảnh phụ, nhãn, tiêu đề).
3. `build-dna --style <style> --finalize` → đưa `dna/<style>/v<N>/report.md` cho chủ dự án.
4. **Chỉ khi chủ dự án duyệt:** `build-dna --style <style> --approve --version <N>` (khối DNA cuối tệp này tự cập nhật).
Phong cách mẫu là TVC (không người nói): nhịp nói lấy từ `kvai.toml [nhip_noi]`, chỉ "chất hình" lấy từ mẫu.

## Luồng 3 — Viết chữ đăng bài
1. Khi chủ dự án nhờ viết caption/chữ bìa cho video `<slug>`, chỉ đọc `thanh-pham/<slug>/work/transcript_for_claude.md`,
   `thanh-pham/<slug>/goi-dang/kiem-tra.md` và `mau-dang/san-pham.toml` nếu cần tên sản phẩm. Không mở video.
2. Viết `thanh-pham/<slug>/work/chu_dang.toml`:
   ```toml
   version = 1
   chu_bia = "Ví da bò may tay cho mùa lễ"
   hook = "Món quà Noel và Valentine bằng da bò thật, may tay tỉ mỉ"
   tom_tat = "Da bò 100%, đường may thủ công. Gọn, nhiều ngăn thẻ."
   ten_san_pham = "Ví da bò nữ"
   hashtag = ["vidabo", "quatangnoel"]
   ```
   Chỉ nói điều người nói đã nói; không thêm tính năng, chất liệu hay khuyến mãi. Chỉ dùng số/giá đã được đọc và giữ đúng giá trị.
   Không dùng cụm CHẶN trong `mau-dang/tu-quang-cao.toml`, kể cả khi người nói đã nói. Sửa lỗi nhận dạng theo ngữ cảnh
   (ví dụ “giá hàng” → “giỏ hàng”), chính tả và tên riêng. `chu_bia` ≤ 42 ký tự, gợi tò mò về lợi ích/đối tượng/dịp;
   `hook` ≤ 150 ký tự; `tom_tat` nêu 2–3 ý lợi ích, ≤ 300 ký tự; hashtag không dấu và liên quan sản phẩm.
3. Chạy `.venv\Scripts\python -m kvai goi-dang <slug>`. Mã 2: sửa đúng dòng lỗi rồi chạy lại.
   Có thể chọn đầu ra bằng `--ti-le 4x5,1x1,web`; `--ti-le khong` chỉ tạo gói 9:16.
   Gói mặc định thêm `video-4x5.mp4` (1080×1350), `video-1x1.mp4` (1080×1080),
   `video-web.mp4` (720×900), `anh-bia-4x5.png` và `poster-web.jpg`. Tỉ lệ web-only dùng bản 4:5 trung gian trong `work/`.
   Mở mục `Đa tỉ lệ` trong phiếu kiểm và xem cảnh báo mặt có thể bị cắt trước khi đăng.
4. Báo chủ dự án chữ bìa, hook, CẢNH BÁO và số cần nghe lại trong `kiem-tra.md`. Gói vẫn **chờ duyệt trước khi đăng**.

## Luồng 4 — Thêm cảnh quay sản phẩm vào kho
1. Chủ dự án chép video/ảnh sản phẩm vào `kho-canh/<mã>/` (mã dạng `vi-nu-den`). Chạy `kho-canh quet <mã>`.
2. Xem `kho-canh/<mã>/.work/sheets/*.jpg`; sửa `danh-muc.draft.json`: mỗi cảnh `mo_ta` 1–12 từ (mô tả đúng cái thấy),
   `the` dạng `[a-z0-9-]+` (tính năng: `khoa-keo`, `ngan-the`…), `chu_the_x` 0–1 (vị trí sản phẩm theo chiều ngang),
   `chat_luong` `tot|rung|mo`; xóa cảnh hỏng/không phải sản phẩm. Hỏi chủ dự án nếu không chắc là cùng sản phẩm.
3. `kho-canh duyet <mã>` (gộp theo mã cảnh), kiểm bằng `kho-canh xem <mã>`.

## Luồng 5 — Viết biến thể quảng cáo Facebook
Chỉ đọc `transcript_for_claude.md`, `goi-dang/kiem-tra.md` và `mau-dang/san-pham.toml`. Không mở video hay nguồn dữ liệu khác.
Chọn 2–5 góc hook khác nhau (dịp/quà tặng, chất liệu/tay nghề, đối tượng, tò mò), mỗi góc có một `ma` duy nhất.
`mo_dau` là nguyên văn một câu người nói đã nói và có nghĩa trọn khi đứng riêng. `cta` phải khớp nơi đến quảng cáo (nhắn tin, xem trang, mua trên sàn); không hứa ưu đãi chưa được nói. Dùng `cat_tu` nếu lời kết nhắc “giỏ hàng”.

Chép mẫu TOML này vào `thanh-pham/<slug>/work/bien_the.toml`, rồi điền 2–5 khối `[[bien_the]]`:
```toml
version = 1
[[bien_the]]
ma = "QUA-NOEL"
hook = "Quà Noel cho người mê đồ da"
mo_dau = "da thật da bò một trăm phần trăm"
cat_tu = "mời các bạn bấm vào"
cta = "Nhắn tin để xem mẫu ví"
tieu_de = "Ví da bò may thủ công"
van_ban = "…"
```
Mã theo mẫu `[A-Z0-9-]{1,12}`; hook/CTA tối đa 42 ký tự, tiêu đề 40, văn bản 500. Chạy `.venv\Scripts\python -m kvai bien-the <slug>`. Mã 2: sửa đúng dòng lỗi. Mở `bien-the/kiem-tra.md` và nghe lại câu mở đầu trước khi dùng quảng cáo.

## Luồng 6 — Cắt video dài
1. Chạy `.venv\Scripts\python -m kvai cat-dai quet "<video>" [--san-pham <mã>]` để quét video 2 phút–4 giờ.
   Có thể chạy `cat-dai tu-dong` để quét, chọn các ứng viên đầu và dựng luôn; lệnh sẽ không ghi đè `clip.toml` đã có.
2. **Chỉ đọc** `thanh-pham/_video-dai/<slug>/ung-vien.md`. Không đọc toàn bộ `loi-nhanh.md`; nếu cần xác minh lời thì tìm theo từ khóa. Xem cảnh báo giá theo thời điểm, cụm CHẶN và tên khách; kiểm lời khi cần.
   Chọn 3–8 đoạn khác ý, bỏ đoạn có cụm CHẶN, giá có thể hết hạn hoặc tên khách cần xác minh.
3. Viết `clip.toml` với `version = 1` và từng `[[clip]]`: `ma` duy nhất, `ung_vien` (số thứ tự trong báo cáo) hoặc `tu`/`den` tự chọn. Ưu tiên `tu`/`den` để không phụ thuộc thứ tự ứng viên; nếu quét lại đổi `ung-vien.json`, kiểm tra lại mọi `ung_vien`.
   Giữ clip 10–120 giây. Chạy `cat-dai dung <slug> --style <style>` để cắt nguồn và đưa clip qua dây chuyền dựng.
4. Clip quan trọng thì sửa `thanh-pham/<slug-clip>/work/edit_plan.json` theo Luồng 1 rồi chạy lại quy trình dựng.

## Tinh chỉnh và bảo trì
- Nhịp nói, khung hình, phụ đề mặc định, âm lượng (−14 LUFS, đỉnh −2 dBTP), nhạc, luật cảnh phụ: `kvai.toml [nhip_noi]`.
  Thông số đo/dựng: `[params]`. Mô hình nhận dạng giọng: `[asr]` (PhoWhisper, CPU int8).
- Sau **mỗi lần sửa mã hoặc thông số**: `.venv\Scripts\python -m pytest -q -m "not slow"` rồi
  `golden check --style thuong-mai` (mã `0` đạt, `5` lệch so với mẫu chuẩn → xem các dòng lệch in ra).
  `golden check` (~10 phút) dùng bản chép lời đã lưu, KHÔNG kiểm nhận dạng giọng — nhận dạng không cho kết quả
  y hệt giữa các lần chạy; sửa `kvai/asr.py` thì đo lại bằng `asr-bench bench/… --ref bench/ban-chu-chuan.txt`.
- Môi trường: `doctor`. Tải gói/mô hình/font/nhạc mới phải được chủ dự án duyệt và ghi `docs/GIAY_PHEP.md`.
- Không đọc/sửa: `mau/`, video trong `thanh-pham/`, `assets/models/`, `tools/`, `.venv/`.

## Giới hạn đã biết
- PhoWhisper ít dấu câu → "câu" trong bản chép lời có thể rất dài (30 s); neo bằng cụm từ đủ dài để không trùng.
- Nhãn cảnh phụ học từ TVC có thể nhỏ (~52 px); cảnh phụ ngắn theo DNA (0,7–2 s, xem khối dưới).
- Cụm phụ đề chia theo số từ, có thể tách đôi cụm từ khóa nhiều chữ.
- Khâu chuẩn bị chậm (~3 phút/1 phút video trên CPU); lần chạy lại dùng bộ nhớ đệm.
- Điểm khớp phong cách chỉ để tham khảo; kiểm bắt buộc (âm lượng, đỉnh, khung, phụ đề né mặt…) mới quyết định đạt/trượt.

## Phong cách đã duyệt
<!-- DNA:BAT-DAU -->
- `dien-anh` v1 (2 video mẫu): phụ đề nối tiếp #FFFFFF/#D4AF37, 4 từ/cụm, y=0.660, font Inter-Bold.ttf cỡ 67; -14.0 LUFS, nhạc có; cảnh phụ ~2.0 s.
- `thuong-mai` v1 (4 video mẫu): phụ đề nối tiếp #FFFFFF/#FFD400, 4 từ/cụm, y=0.660, font BeVietnamPro-ExtraBold.ttf cỡ 65; -14.0 LUFS, nhạc có; cảnh phụ ~1.2 s.
- `toi-gian` v1 (4 video mẫu): phụ đề nối tiếp #FFFFFF/#E6C88F, 4 từ/cụm, y=0.660, font Montserrat-Bold.ttf cỡ 65; -14.0 LUFS, nhạc có; cảnh phụ ~0.7 s.
<!-- DNA:KET-THUC -->
