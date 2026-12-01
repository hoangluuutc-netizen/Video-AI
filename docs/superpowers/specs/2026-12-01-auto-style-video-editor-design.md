# Thiết kế: Skill tự làm sạch & dựng video nói trước máy theo "DNA phong cách"

- **Ngày:** 01/12/2026
- **Thư mục dự án:** `D:\Kho Video AI` (lúc viết còn trống, chưa là kho git)
- **Tên skill:** `auto-style-video-editor`
- **Trạng thái:** Bản thiết kế chờ chủ dự án duyệt

---

## 1. Ý định & lý do

Chủ dự án tự quay các video **người nói trước máy** (review, tư vấn sản phẩm). Dựng tay từng video tốn thời gian; còn nhờ AI phân tích lại video mẫu mỗi lần thì tốn token.

Ý tưởng: đưa **5–10 video mẫu** đã được đánh giá cao vào **một lần**, hệ thống đo đạc và đúc kết thành **"DNA phong cách"** đóng gói sẵn. Từ đó, mỗi lần chỉ cần đưa đường dẫn video gốc, skill tự **làm sạch** (cắt khoảng lặng, câu vấp, câu nói lặp) rồi **phủ phong cách** (che vết cắt bằng zoom, phụ đề, màu, âm thanh) và xuất video hoàn chỉnh, **không bao giờ mở lại video mẫu**.

**Thành công là:** đưa 1 video gốc vào → vài phút sau có MP4 dọc 9:16 trông "cùng một tay dựng" với video mẫu, lời nói gọn, phụ đề tiếng Việt đúng chính tả, không cần sửa tay; Claude chỉ tốn token đọc **bản chữ + 1 ảnh soát** cho mỗi video.

## 2. Mục tiêu

1. **Học phong cách một lần** (`build-dna`) từ 5–10 video mẫu là tệp trên máy → bộ DNA có phiên bản (`v1`, `v2`…), có thể có nhiều phong cách song song.
2. **Dựng tự động** (`run`) mỗi video gốc: làm sạch → lập kế hoạch dựng → dựng → tự kiểm.
3. **Tự chấm "độ khớp phong cách"** của video vừa dựng bằng chính bộ đo đã dùng để học.
4. **Ít token:** đo đạc do script làm (0 token); Claude chỉ ra quyết định trên chữ và soát 1 ảnh.
5. **Kết quả lặp lại được:** cùng đầu vào + cùng DNA + cùng kế hoạch dựng → cùng video.

## 3. Ngoài phạm vi (phiên bản đầu)

- Rút gọn nội dung, chọn ý hay, sắp xếp lại thứ tự, tách 1 lần quay thành nhiều video. (**Chỉ làm sạch.**)
- Chèn cảnh phụ (B-roll, cận cảnh sản phẩm) xen vào lúc nói.
- Đồ họa động ngoài khả năng FFmpeg + phụ đề `.ass`.
- Xuất timeline sang DaVinci Resolve / CapCut (thiết kế chừa đường, chưa làm).
- Tự đăng lên mạng; giao diện dashboard; giọng AI; dịch.
- Tải video mẫu từ đường link (chủ dự án tự tải về thành tệp).

## 4. Điều tuyệt đối tránh (làm được mà vẫn là thất bại)

- **Đổi ý người nói.** Chỉ được bỏ phần vấp/lặp/khoảng lặng/từ đệm; không thêm câu, không ghép từ của hai câu khác nhau thành câu mới.
- **Phụ đề sai giá, sai tên sản phẩm, sai số.** Sai giá trên phụ đề tệ hơn không có phụ đề.
- **Cắt giữa một từ**, tiếng "bụp" ở mối nối, hụt hơi đầu/cuối câu.
- **Nhìn ra là máy dựng:** zoom đều đặn theo nhịp giây, mọi câu cắt sát giống hệt nhau.
- **Phụ đề che mặt/miệng** hoặc nằm dưới các nút của TikTok/Reels.
- **Màu đục, lệch tông da.**
- **Nhạc không rõ bản quyền thương mại.**
- **Báo "xong" khi video còn lỗi.** Kiểm bắt buộc không đạt thì phải sửa hoặc báo rõ, không giao.
- **Cần video mẫu lúc dựng.**

## 5. Ràng buộc

- **Máy:** Windows 11, Intel Core Ultra 7 165H (16 nhân), RAM 32 GB, đồ họa Intel Arc, **không có NVIDIA/CUDA**. Mọi mô hình AI chạy CPU.
- **FFmpeg 9.0.2 bản full** đã kiểm có đủ: `ass`, `subtitles`, `lut3d`, `eq`, `colortemperature`, `colorbalance`, `crop`, `zoompan`, `ebur128`, `loudnorm`, `sidechaincompress`, `acrossfade`, `afftdn`, `arnndn`, `silencedetect`, `blackdetect`, `freezedetect`, `signalstats`, `tile`, `scdet`. Bộ mã hóa **`h264_qsv` chạy được** (đã thử 1080×1920); dự phòng `libx264`.
- **Python 3.12**, dùng môi trường ảo `.venv` trong dự án.
- **Tiếng Việt có dấu** ở mọi khâu: nhận dạng giọng, phụ đề, font.
- **Video quay điện thoại** thường có **khung hình/giây thay đổi (VFR)** và có thể là **HDR** (iPhone HLG/Dolby Vision 10-bit). Khâu `prep` phải chuẩn hóa về khung hình/giây cố định và **SDR BT.709** (FFmpeg có `zscale` + `tonemap`) trước mọi phép cắt, nếu không sẽ lệch tiếng–hình và màu bạc.
- **Quy mô:** thiết kế cho video gốc tới khoảng **10 phút**, một người nói trên hình (nhiều mặt thì bám mặt lớn nhất). Mục tiêu mềm: tổng thời gian xử lý không quá ~2× thời lượng gốc; đo thực tế ở M0.
- **Giấy phép:** mô hình nhận dạng giọng, bộ lọc ồn, font, nhạc phải dùng được cho mục đích **thương mại** (shop bán hàng). Kiểm giấy phép trước khi chọn.
- **Tải về lần đầu** (gói Python, mô hình nhận dạng giọng ~1,5–3 GB, font) phải liệt kê để chủ dự án xác nhận.
- **Không chép bí mật** (`.env`, khóa API) từ dự án cũ.
- **Luật làm việc của chủ dự án** (`~/.claude/CLAUDE.md`): xong trọn một mốc + test đạt 100% mới ghi nhật ký `docs/NHAT_KY.md` và commit; không commit lặt vặt; không tự `git push`.

## 6. Các cách đã cân nhắc

| Cách | Mô tả | Được | Mất |
|---|---|---|---|
| **A. Skill riêng, Python + FFmpeg** ✅ | Dự án mới trong `D:\Kho Video AI`, chép lại phần hay của dự án cũ | Nhẹ, nhanh, lặp lại được, không cần NVIDIA, tách biệt hệ thống quảng cáo đang chạy | Hiệu ứng chỉ ở mức FFmpeg/`.ass` (zoom, phụ đề từng từ, chữ nảy nhẹ) |
| B. Gắn vào `D:\AI\tạo video AI` | Thêm chế độ "làm sạch video nói" vào dashboard, phụ đề Remotion | Dùng lại dashboard, phụ đề Remotion đẹp hơn | Dự án kia lo việc khác (quảng cáo từ ảnh + clip AI), Remotion trên CPU chậm, quy trình kiểm nặng, vẫn cần Python |
| C. Bán tự động → DaVinci/CapCut | Phân tích xong xuất timeline để chỉnh tay | Chỉnh từng chi tiết | Ngược mục tiêu "không làm tay"; định dạng nháp CapCut hay đổi |

**Chủ dự án chọn A.** Để giữ cửa cho B và C về sau, khâu dựng đọc một tệp **`timeline.json` không phụ thuộc công cụ dựng** — sau này có thể cắm thêm bộ dựng Remotion hoặc bộ xuất FCPXML mà không đụng phần phân tích.

## 7. Thiết kế

### 7.1 Nguyên tắc xuyên suốt

1. **Tách "quyết định" khỏi "thi hành".** Script đo và dựng; Claude chỉ quyết những gì cần hiểu ngôn ngữ (bỏ câu nào, từ khóa nào, sửa chính tả gì). Mọi quyết định của Claude nằm trong **`edit_plan.json`** — một tệp người đọc và sửa tay được.
2. **Một bộ đo dùng chung.** Cùng một mô-đun đo chạy trên video mẫu (để học) và trên video vừa dựng (để chấm). Nhờ vậy điểm khớp là so "táo với táo".
3. **DNA lưu khoảng giá trị, không lưu trung bình.** Mỗi chỉ số lưu `p25 / trung vị / p75`; dựng nhắm **trung vị**, chấm đạt khi nằm trong **[p25, p75]** (nới thêm một dung sai do người xây chọn).
4. **Nhịp theo vị trí.** Chỉ số nhịp tách 3 đoạn: **mở đầu** (0–3 s), **thân**, **kết** (15% cuối).
5. **Mỗi khâu ghi kết quả ra tệp** trong thư mục làm việc của video; chạy lại thì bỏ qua khâu đã xong nếu đầu vào không đổi.

### 7.2 Cấu trúc thư mục

```
D:\Kho Video AI\
├── .claude\skills\auto-style-video-editor\
│   └── SKILL.md                 # chỉ thị vận hành + khối tóm tắt DNA (tự sinh)
├── kvai\                        # gói Python: toàn bộ mã
│   ├── cli.py                   # python -m kvai <lệnh>
│   ├── measure\                 # bộ đo dùng chung (học + chấm)
│   ├── dna\                     # tổng hợp DNA, kiểm độ đồng nhất mẫu
│   ├── prep\                    # bóc băng, lọc ồn, dò mặt, gợi ý cắt
│   ├── plan\                    # lược đồ + kiểm tra edit_plan.json, bản nháp tự động
│   ├── timeline\                # dựng timeline.json từ kế hoạch + DNA
│   ├── render\                  # FFmpeg
│   └── qc\                      # kiểm bắt buộc, điểm khớp, ảnh soát
├── dna\<ten-phong-cach>\v<N>\    # bộ DNA (xem 7.3)
├── mau\<ten-phong-cach>\         # video mẫu (chỉ cần lúc build)
├── dau-vao\                      # video gốc (hoặc đường dẫn bất kỳ)
├── thanh-pham\<ten-video>\       # kết quả + thư mục work\ của từng video
├── assets\fonts\  assets\music\  assets\sfx\
├── assets\tu-dien.txt            # tên sản phẩm, thương hiệu, từ hay nhận sai
├── tests\
└── docs\  (NHAT_KY.md, specs\, plans\)
```

Skill đặt **ở cấp dự án**: muốn dùng thì mở Claude trong `D:\Kho Video AI`. Video gốc có thể nằm ở bất kỳ đâu (truyền đường dẫn).

### 7.3 Bộ DNA (`dna\<ten>\v<N>\`)

- **`style_dna.json`** — chỉ số máy đọc, mỗi chỉ số dạng `{p25, median, p75}`:
  - *Nhịp:* độ dài cú máy theo 3 đoạn; khoảng nghỉ giữa câu được giữ lại (sau dựng); tốc độ nói (âm tiết/giây).
  - *Khung & zoom:* các mức khung hình (tỉ lệ chiều cao mặt / chiều cao khung, thường thành 2 mức: thường và sát); tỉ lệ vết cắt được che bằng đổi mức khung; zoom nhấn trong cú máy (có/không, mức, kiểu nhảy tức thì hay trượt); vị trí mắt theo chiều dọc.
  - *Phụ đề:* độ cao tâm chữ (% khung), cỡ chữ (% chiều cao khung), số từ mỗi cụm, số dòng, viết hoa hay không, màu chữ chính, màu nhấn, viền/bóng, kiểu hiện (cả cụm / từng từ), font đã chọn.
  - *Màu:* độ sáng trung bình, điểm đen/trắng, độ tương phản, độ bão hòa, lệch ấm/lạnh.
  - *Âm thanh:* độ to tích hợp (LUFS), đỉnh thật, có nhạc nền không, nhạc thấp hơn giọng bao nhiêu dB.
  - *Cảnh phụ:* tỉ lệ thời lượng các cú máy **không có mặt người** (B-roll trong mẫu). Chỉ ghi nhận để báo cáo; phiên bản đầu không chèn cảnh phụ, và các cú máy này **bị loại khỏi** phép đo khung/zoom.
  - *Mở đầu:* câu đầu dài bao nhiêu, phụ đề có từ giây 0 không, có chữ tiêu đề lớn ở đầu video không.
  - *Tham số dựng suy ra* (từ các chỉ số trên) và `meta` (số mẫu, ngày build, phiên bản bộ đo).
- **`rules.md`** — quy tắc **bằng lời** cho Claude đọc ở khâu quyết định: loại từ hay được tô màu (giá, số, tên sản phẩm, lợi ích…), chỗ nào nên zoom nhấn, cách ngắt cụm phụ đề, giọng điệu chữ tiêu đề (nếu phong cách có). Viết ngắn (mục tiêu < 1 trang).
- **`captions_base.ass`** — khuôn kiểu phụ đề (font, cỡ, màu, viền, bóng, vị trí) cho bộ dựng điền nội dung.
- **`report.md`** — báo cáo cho người đọc: bảng chỉ số, mẫu nào lệch nhóm, ảnh minh họa (ô ảnh cắt từ mẫu). Chủ dự án duyệt báo cáo này trước khi dùng DNA.
- **`golden\`** — trống lúc build; video gốc đầu tiên chủ dự án duyệt sẽ được lưu ở đây (gốc + kế hoạch dựng + chỉ số đầu ra) để kiểm hồi quy về sau.

**Màu — quyết định thay đổi so với bản ý tưởng:** không tạo LUT "trung bình" từ 10 video. Thay vào đó DNA lưu **mục tiêu tham số** (sáng, tương phản, bão hòa, ấm/lạnh, điểm đen); lúc dựng, đo video gốc rồi tính tham số `eq` / `colortemperature` / `colorbalance` để kéo về mục tiêu, có **giới hạn mức chỉnh** để giữ tông da. Lý do: mỗi video gốc có ánh sáng khác nhau, một LUT cố định sẽ làm video tối càng tối, video vàng càng vàng. Nếu chủ dự án có sẵn tệp `.cube` của người dựng cũ thì cho phép khai báo trong DNA để áp thêm.

### 7.4 Giai đoạn 1 — `python -m kvai build-dna mau\<ten> --style <ten>`

1. **Thăm dò** mỗi video: thời lượng, khung hình/giây, kích thước, có âm thanh.
2. **Đo** (script, 0 token) bằng mô-đun `measure`:
   - Nhận dạng giọng có mốc từng từ → tốc độ nói, khoảng nghỉ giữa câu.
   - Cắt cảnh: PySceneDetect (ngưỡng nhạy, vì vết cắt nhảy trong video nói khó thấy) **kết hợp** thay đổi đột ngột kích thước mặt.
   - Mặt: MediaPipe trên khung hình hạ mẫu (khoảng 5 khung/giây) → kích thước, vị trí mặt theo thời gian → mức khung, zoom.
   - Phụ đề: lấy khung mỗi 0,5 s, **chỉ dùng phần dò vùng chữ** của RapidOCR (không cần đọc chữ) → độ cao, cỡ chữ, tần suất đổi cụm; lấy mẫu điểm ảnh trong vùng chữ → màu chính/màu nhấn. **Tách phụ đề khỏi chữ cố định** (tiêu đề, logo, nhãn dán) theo tần suất đổi: phụ đề đổi liên tục theo lời nói, chữ cố định đứng yên nhiều giây.
   - Màu: `signalstats` theo từng cú máy.
   - Âm thanh: `ebur128` cho độ to/đỉnh; **độ to nhạc nền ước bằng độ to ở các quãng người nói im** so với độ to lúc có giọng.
3. **Kiểm độ đồng nhất** giữa các mẫu: chuẩn hóa vài chỉ số chính, gom 2 nhóm; nếu tách rõ thành 2 nhóm hoặc có mẫu lệch xa → **dừng và báo** chủ dự án (tách 2 phong cách hay bỏ mẫu lệch). Không tự gộp.
4. **Đọc ngữ nghĩa** (Claude, tốn token **một lần**): với mỗi mẫu, Claude xem **1 ảnh lưới khung hình có mốc thời gian** + bản chữ + bảng chỉ số → ghi nhận xét. Tổng hợp mọi mẫu → `rules.md`. Claude cũng so phụ đề mẫu với **bảng mẫu font** (các font miễn phí có đủ dấu tiếng Việt, kết xuất cùng một câu tiếng Việt) để chọn font gần nhất.
5. **Tổng hợp** → `style_dna.json`, `captions_base.ass`, `report.md`; cập nhật khối tóm tắt DNA trong `SKILL.md`.

Không cần Gemini. (Claude không nghe được âm thanh, nhưng phần âm thanh đã có script đo bằng số.)

### 7.5 Giai đoạn 2 — `python -m kvai run <video-goc> --style <ten>`

Khâu chạy lần lượt; mỗi khâu ghi tệp vào `thanh-pham\<ten-video>\work\`.

**① `prep` — bóc băng (script)**
- Chuẩn hóa video gốc: khung hình/giây cố định, HDR → SDR BT.709 (xem Ràng buộc).
- Tách âm thanh; **lọc ồn giọng** (DeepFilterNet; dự phòng `arnndn` của FFmpeg). Âm đã lọc dùng cho cả nhận dạng giọng lẫn bản dựng.
- Nhận dạng giọng có mốc từng từ (mô hình chọn ở mốc M0, xem 7.8), dùng `assets\tu-dien.txt` làm gợi ý từ vựng.
- Dò mặt theo thời gian, làm mượt.
- **Gợi ý cắt** bằng luật đơn giản: câu gần trùng với một trong 3 câu kế tiếp (một câu là phần đầu của câu sau, hoặc giống nhau trên ngưỡng) → đánh dấu "có thể là lần vấp, giữ lần trọn vẹn cuối"; từ đệm tiếng Việt ("ờ", "à", "ừm", "kiểu như"…); từ có độ tin cậy thấp.
- Sinh **`transcript_for_claude.md`** gọn, đánh số câu, ví dụ:
  ```
  C12 [00:41.2–00:44.8] cái vali này thì nó có bánh xe   ⚠ gần trùng C13
  C13 [00:45.6–00:49.9] cái vali này có bốn bánh xe xoay ba trăm sáu mươi độ
  ```
- Sinh **`edit_plan.draft.json`** từ luật trên (bỏ câu bị đánh dấu, bỏ từ đệm, tô màu các con số).

**② `decide` — Claude quyết định (chỉ đọc chữ)**
Claude đọc `transcript_for_claude.md` + `rules.md` + bản nháp, **sửa bản nháp** thành `edit_plan.json`:
- Giữ/bỏ câu, đoạn từ (kèm lý do ngắn).
- Sửa chính tả phụ đề do nhận dạng sai (tên sản phẩm, giá, số) — **chỉ sửa chữ hiển thị, không đổi ý**; mỗi sửa đổi gắn với mã từ.
- Từ khóa tô màu; điểm zoom nhấn (gắn với mã từ).
- Chữ tiêu đề đầu video **chỉ khi DNA có**, lấy từ chính lời người nói, không thêm khẳng định mới.
- Script kiểm `edit_plan.json` theo lược đồ trước khi đi tiếp; sai thì báo cụ thể để Claude sửa.

Claude **không** quyết mốc thời gian đến từng mili-giây — việc đó của khâu ③.

**③ `timeline` — ghép kế hoạch với DNA (script, tất định)**
- **Cắt:** giữ các đoạn từ được chọn; khoảng nghỉ dài hơn mức DNA thì rút về **trung vị khoảng nghỉ** của DNA (không rút về 0); điểm cắt bám vào chỗ năng lượng thấp, chừa đệm nhỏ trước/sau từ, nối âm bằng **crossfade rất ngắn**; **không bao giờ cắt trong một từ**.
- **Khung:** video gốc ngang → cắt dọc 9:16 bám mặt (đã làm mượt); video gốc dọc → đặt khung theo mức khung "thường" của DNA.
- **Zoom:** ở mỗi vết cắt, đổi mức khung xen kẽ (thường ↔ sát) theo tỉ lệ của DNA; zoom nhấn ở các từ Claude chọn; giới hạn mức phóng để không vỡ hình và không cắt mất mặt.
- **Phụ đề:** chia cụm theo DNA (số từ, số dòng, ngắt ở dấu câu/chỗ nghỉ); vị trí theo DNA nhưng **né hộp mặt** từng thời điểm và luôn nằm trong vùng an toàn TikTok/Reels (lấy số từ `safe-zone.mjs` của dự án cũ); tô màu từ khóa; kiểu hiện theo DNA.
- **Màu:** tính tham số kéo về mục tiêu DNA, có giới hạn.
- **Âm thanh:** giọng đã lọc ồn → chuẩn hóa độ to theo DNA (đo 2 lượt); nhạc nền **chỉ khi** DNA có nhạc **và** `assets\music\` có bài (do chủ dự án bỏ vào, có quyền thương mại) → tự nhỏ khi có giọng theo mức DNA; mờ vào/ra.
- Ghi **`timeline.json`** — mô tả đầy đủ, không phụ thuộc công cụ dựng.

**④ `render` — FFmpeg**
- Đọc `timeline.json` → 1080×1920, khung hình/giây theo gốc (tối đa 30 nếu DNA không nói khác), H.264 bằng `h264_qsv` (dự phòng `libx264`), AAC 48 kHz.
- Có chế độ **xem nhanh** (540×960) để soát trước khi xuất bản chính.
- Kết quả: `thanh-pham\<ten-video>\<ten-video>__<phong-cach>.mp4`.

**⑤ `qc` — tự kiểm**
- **Kiểm bắt buộc** (không đạt = chưa xong): thời lượng hợp lệ; không từ nào bị cắt dở; độ to trong ±1 LU so với mục tiêu, đỉnh thật ≤ −1 dBTP; phụ đề nằm trong vùng an toàn; phụ đề không chồng hộp mặt; chữ phụ đề khớp phần lời được giữ (sau khi sửa chính tả); không có khung đen/đứng hình ở mối nối (`blackdetect`, `freezedetect`).
- **Điểm khớp phong cách:** đo video vừa dựng bằng `measure`, so từng chỉ số với dải `[p25, p75]` của DNA → phần trăm chỉ số đạt + danh sách chỉ số lệch.
- **Ảnh soát:** 1 ảnh lưới (khoảng 12 khung ở các vết cắt, có mốc giờ) → Claude xem **một lần**: chữ dễ đọc, khung, màu.
- Ghi `qc_report.md`. Kiểm bắt buộc trượt → quay lại khâu liên quan sửa, hoặc báo chủ dự án; **không giao như đã xong**.

Lệnh `run` chạy ①→⑤ nhưng **dừng ở ②** để Claude quyết định (trong phiên Claude, skill tự làm tiếp). Có các lệnh lẻ `prep`, `timeline`, `render`, `qc` để chạy lại từng khâu.

### 7.6 SKILL.md

- **Mô tả kích hoạt:** dựng/làm sạch video nói trước máy theo phong cách đã học; học phong cách từ video mẫu.
- **Hai quy trình:** học phong cách (7.4) và dựng video (7.5), kèm đúng các lệnh.
- **Quy tắc khâu quyết định:** không đổi ý; giữ lần nói trọn vẹn cuối; sửa chính tả theo `tu-dien.txt`; giá và số phải khớp lời nói.
- **Ngân sách token:** chỉ đọc `transcript_for_claude.md`, `rules.md`, bản nháp kế hoạch, 1 ảnh soát. Không đọc tệp JSON lớn, không xem video mẫu.
- **Khối tóm tắt DNA** (tự sinh, nằm giữa hai dòng đánh dấu) để Claude biết ngay phong cách đang dùng.

### 7.7 Công cụ

| Việc | Công cụ |
|---|---|
| Nhận dạng giọng + mốc từng từ | `faster-whisper` (CTranslate2, CPU int8); mô hình chọn ở M0 giữa **PhoWhisper-large (bản CT2)**, **EraX-WoW-Turbo (bản CT2)**, **whisper large-v3-turbo** |
| Lọc ồn giọng | DeepFilterNet; dự phòng `arnndn` (FFmpeg) |
| Cắt cảnh | PySceneDetect + thay đổi kích thước mặt |
| Dò mặt | MediaPipe (Face Detection) |
| Vị trí/cỡ phụ đề mẫu | RapidOCR (chỉ phần dò vùng chữ) |
| Đo màu, độ to, khung đen/đứng hình | FFmpeg `signalstats`, `ebur128`, `blackdetect`, `freezedetect` |
| Xử lý số, ảnh | NumPy, OpenCV, Pillow |
| Kiểm lược đồ kế hoạch | pydantic (hoặc jsonschema) |
| Kiểm dấu tiếng Việt của font | fontTools |
| Phụ đề | `.ass` qua libass (filter `ass`) |
| Dựng & mã hóa | FFmpeg, `h264_qsv` / `libx264` |
| Test | pytest |
| Font ứng viên (Google Fonts, OFL) | ví dụ Be Vietnam Pro, Montserrat, Inter, Roboto, Nunito, Lexend, Oswald — giữ lại font nào fontTools xác nhận đủ dấu |

### 7.8 Các mốc

- **M0 — Chuẩn bị:** `git init`; `.venv` + gói; tải mô hình (xin xác nhận); kiểm giấy phép thương mại của mô hình/bộ lọc ồn/font; **thử nhận dạng giọng trên 1–2 phút giọng của chủ dự án**: chủ dự án (hoặc Claude, rồi chủ dự án duyệt) sửa tay bản chữ chuẩn → đo tỉ lệ lỗi từ và tốc độ của 3 mô hình → chọn mô hình. Tạo `docs/NHAT_KY.md`.
- **M1 — Bộ đo + học DNA:** `measure` + `build-dna` chạy trên video mẫu thật → `report.md`; **chủ dự án duyệt DNA**.
- **M2 — Dựng:** ①→⑤ trên 1 video gốc thật; chủ dự án xem và duyệt → lưu thành `golden\`.
- **M3 — Hoàn thiện skill:** `SKILL.md` hoàn chỉnh, kiểm hồi quy với `golden\`, hướng dẫn sử dụng ngắn.

Mỗi mốc: test đạt 100% → ghi nhật ký → commit (theo luật của chủ dự án).

### 7.9 Kiểm thử

- **Unit (pytest)** cho logic thuần: dựng danh sách cắt từ mốc từ (không cắt trong từ, rút khoảng nghỉ đúng mức), dò câu lặp, chia cụm phụ đề, né mặt + vùng an toàn, xen kẽ mức zoom, tổng hợp DNA từ chỉ số, chấm điểm khớp, kiểm lược đồ kế hoạch.
- **Tích hợp:** video tổng hợp bằng FFmpeg (hình thử + tiếng có quãng nghỉ) + **bản chữ giả lập** (không chạy mô hình) → chạy timeline → render → qc trọn vẹn, nhanh (mục tiêu < 60 s).
- **Nghiệm thu thật:** video mẫu + video gốc thật của chủ dự án (M1, M2), sau đó hồi quy bằng `golden\`.

## 8. Quyết định của chủ dự án

- Video gốc là **người nói trước máy** (review/tư vấn) → trục chính là bản chữ.
- Phạm vi: **chỉ làm sạch** — giữ nguyên nội dung và thứ tự.
- Cách xây: **A** — skill riêng trong `D:\Kho Video AI`, Python + FFmpeg.

## 9. Quyết định của Claude (chủ dự án soát)

1. Lưu DNA dạng **khoảng giá trị + nhịp theo 3 đoạn**, không dùng trung bình.
2. Zoom gắn với **vết cắt và từ nhấn**, không theo nhịp giây cố định.
3. Thêm khâu **Claude quyết định trên bản chữ** → `edit_plan.json`; script làm phần còn lại.
4. Màu dùng **mục tiêu tham số + giới hạn mức chỉnh**, không dùng LUT trung bình (cho khai báo `.cube` có sẵn nếu chủ dự án có).
5. Câu nói lặp: mặc định **giữ lần trọn vẹn cuối cùng**.
6. Không chèn cảnh phụ ở phiên bản đầu.
7. Không dùng Gemini; phần ngữ nghĩa do Claude đọc ảnh lưới + bản chữ, phần âm thanh đo bằng số.
8. Nhạc nền chỉ dùng bài chủ dự án bỏ vào `assets\music\`; không có bài thì không có nhạc. **Hiệu ứng âm thanh (SFX) tắt mặc định** ở phiên bản đầu (khó đo tin cậy trong mẫu khi lẫn với giọng); bật được bằng cấu hình nếu `assets\sfx\` có tệp, chèn tại các điểm zoom nhấn.
9. Chữ tiêu đề đầu video chỉ làm khi video mẫu có, lấy từ lời người nói.
10. Skill đặt ở cấp dự án; mã trong gói Python `kvai`.
11. Video mẫu nhận là tệp trên máy; tải từ link do chủ dự án tự làm.
12. Video gốc đầu tiên được duyệt trở thành mẫu kiểm hồi quy (`golden\`).
13. Xuất 1080×1920; khung hình/giây theo gốc, tối đa 30.
14. Video gốc được chuẩn hóa về khung hình/giây cố định và SDR trước khi cắt.
15. Thiết kế cho video gốc tới ~10 phút, một người nói trên hình.

## 10. Để người xây quyết

- Ngưỡng cụ thể: độ nhạy cắt cảnh, ngưỡng "gần trùng" của câu, đệm trước/sau từ, độ dài crossfade, giới hạn mức phóng, giới hạn chỉnh màu, dung sai chấm điểm.
- Công thức suy tham số dựng từ chỉ số DNA (giữ nguyên tắc "nhắm trung vị, đạt trong [p25, p75]").
- Cách dựng bằng FFmpeg: một đồ thị lọc lớn hay dựng từng đoạn rồi nối — chọn theo tốc độ và độ ổn định.
- Cách đóng gói DeepFilterNet (gói Python hay tệp chạy độc lập).
- Bố cục ảnh lưới, tên lệnh phụ, chi tiết lược đồ `edit_plan.json` / `timeline.json` (miễn đủ các trường mô tả ở 7.5).
- Phần nào chép từ dự án cũ `D:\AI\tạo video AI` (`safe-zone.mjs`, `ass-subtitles.mjs`, `ffmpeg-encoder.mjs`, `word-aligner.mjs`) và chuyển sang Python thế nào.
