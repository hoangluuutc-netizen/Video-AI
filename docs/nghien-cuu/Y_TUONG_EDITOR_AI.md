# Nghiên cứu ý tưởng "phần mềm edit video chạy trên máy, có AI" (10/12/2026, Claude)

> Trạng thái: chủ dự án đã chốt định vị/nền tảng (mục 5); lộ trình bản 2 (mục 6) **chờ duyệt GĐ 1a**; khuyến nghị máy ở mục 7. Chưa sửa mã.

## 1. Ý tưởng (tóm tắt)

Phần mềm edit video chạy trên máy (macOS, Windows), giao diện tối kiểu editor chuyên nghiệp, đa ngách (khoá học, BĐS, review, tin tức, bán hàng, podcast): 28 gói style, 90 template có video xem trước, ~200 khối hoạt ảnh HyperFrames, AI dựng bằng Claude, b-roll + âm thanh tự động, làm hàng loạt từ Excel, clone style từ video bất kỳ. Chế độ tự lái: thả video thô → ~2 phút ra video hoàn chỉnh (phụ đề, graphic, b-roll, nhạc, SFX, ảnh bìa, caption); thư mục tự động/AirDrop; cắt video dài thành clip ngắn; gõ chủ đề ra video không cần quay; lịch đăng + tự đăng YouTube.

## 2. Đối chiếu với hệ thống hiện có

| Tính năng ý tưởng | Hiện có | Mức | Hợp định hướng "quay thật, không sai lệch"? |
|---|---|---|---|
| Chạy trên máy | Dashboard Node (cổng 4173) + mô-đun Python `dung-video/` (CPU) trên Windows | Có (chưa đóng gói app; macOS chưa thử) | Có |
| Giao diện tối kiểu editor | Dashboard sáng, 6 bước; `dung-video` chỉ có dòng lệnh/skill | Chưa | Trung tính |
| Gói style | 3 "DNA phong cách" đã duyệt (`toi-gian`, `dien-anh`, `thuong-mai`) + kiểu màu FFmpeg | Một phần (3/28) | Có |
| Template có video xem trước | 3 template, chưa có thư viện xem trước | Một phần | Có |
| Khối hoạt ảnh HyperFrames | Không có; đồ họa chữ/giá vẽ bằng FFmpeg + Remotion | Chưa | Có (chỉ là lớp chữ/hình đồ họa) |
| AI dựng bằng Claude | Claude Code chạy skill `auto-style-video-editor`; Dashboard dùng "Bộ não" (Gemini…) | Một phần | Có — gọi Claude API trong app **tính tiền** → điểm dừng |
| B-roll tự động | `dung-video` chèn cảnh phụ từ **kho cảnh quay thật** (`kho-canh/`) | Một phần | Có nếu b-roll là cảnh thật của mình; **không** dùng b-roll AI/stock thay cảnh sản phẩm |
| Âm thanh tự động | Khử ồn, nén tiếng, room tone, nhạc nền từ `assets/music/` | Một phần (chưa SFX, chưa kho nhạc có giấy phép) | Có — nhạc/SFX phải rõ giấy phép thương mại |
| Hàng loạt từ Excel | `batch-from-csv.mjs` (CSV) | Có (chưa đọc `.xlsx`) | Có |
| Clone style từ video | Phân tích video mẫu (nhịp cắt, bố cục) + học DNA từ 5–10 video | Có | Có |
| Tự lái: thả video thô → hoàn chỉnh | `kvai run`: làm sạch lời, phụ đề, màu, cảnh phụ; ~3 phút chuẩn bị cho 1 phút video (CPU) | Một phần (thiếu ảnh bìa + caption trong cùng luồng) | Có |
| Thư mục tự động / AirDrop | Không | Chưa | Có (Windows: thư mục đồng bộ từ điện thoại thay AirDrop) |
| Cắt video dài thành clip ngắn | Không (đã có chép lời PhoWhisper để dựa vào) | Chưa | **Rất hợp**: livestream bán hàng → clip ngắn |
| Gõ chủ đề ra video không cần quay | Chế độ Hybrid/AI Motion (Veo, tính tiền) | Một phần | **Không** cho video sản phẩm (trái định hướng; phải gắn nhãn AI) |
| Ảnh bìa + caption đăng | 3 ảnh bìa xem trên Dashboard; hook | Một phần (chưa xuất tệp ảnh bìa, chưa caption + hashtag) | Có — caption theo Luật Quảng cáo |
| Lịch đăng + tự đăng | Sổ Reel (`campaigns/reel-sheet.json`) | Một phần (chưa đăng tự động) | Có, nhưng mỗi lần đăng là **gửi ra ngoài** → cần duyệt |

**Nhận xét chính:** ~2/3 ý tưởng đã có nền móng, nhưng nằm ở **hai dây chuyền tách rời** — Node (video sản phẩm từ ảnh/clip, Dashboard) và Python `dung-video` (video người nói quay thật, chỉ dòng lệnh). Đột phá lớn nhất không phải thêm tính năng mà là **nối hai dây chuyền thành một luồng tự lái có một giao diện**.

## 3. Kết quả tra cứu

- **HyperFrames (HeyGen):** mã nguồn mở Apache 2.0; mô tả video bằng HTML/CSS/JS (GSAP, Lottie…), dựng ra MP4 bằng Chrome không giao diện + FFmpeg; cần Node 22.19+. Kho khối dựng sẵn ~450 (chuyển cảnh, chữ động, phụ đề, biểu đồ…), có skill cho Claude Code (gồm `/reverse-any-video`, `/style-sampling`), ~98k sao GitHub. Bản Studio (web/desktop) có gói miễn phí và Pro $25/tháng — tách biệt với khung mã nguồn mở. Chưa xác minh: dựng nền trong suốt (để chồng lên footage thật) và CLI trên Windows.
- **Remotion (đang dùng):** miễn phí cho tổ chức **≤3 người** (tính cả nhà sáng lập, cộng tác viên); từ 4 người cần giấy phép công ty (từ $25/ghế/tháng hoặc $0,01/lần dựng, tối thiểu $100/tháng). → Nếu shop ≥4 người, HyperFrames tránh được khoản này.
- **Tự đăng YouTube:** Google đổi luật ngày 02/11/2026 — video tải lên qua API từ dự án **chưa kiểm định không còn bị khóa riêng tư**; hạn mức mặc định 100 lượt tải/ngày. → Tự đăng YouTube nay khả thi với chi phí $0.
- **Tự đăng TikTok:** ứng dụng chưa qua kiểm định chỉ đăng được **chế độ riêng tư**, tối đa 5 tài khoản/24 giờ; muốn công khai phải qua kiểm định của TikTok.
- **Luật Việt Nam:** Luật Trí tuệ nhân tạo 134/2025/QH15 (hiệu lực 01/03/2026) + Nghị định 142/2026/NĐ-CP (Điều 18, hiệu lực 01/05/2026): nội dung do AI tạo/chỉnh sửa mô phỏng người thật hoặc tái hiện sự kiện thật phải gắn nhãn; **miễn** khi chỉ chỉnh sửa kỹ thuật cải thiện âm thanh/hình ảnh mà không đổi bản chất (khử nhiễu, chỉnh màu, cắt lặng…). → Hướng "quay thật + AI biên tập" của dự án nằm trong vùng an toàn; "gõ chủ đề ra video" và người/giọng AI thì phải gắn nhãn. (Nguồn là bài phân tích pháp lý; cần đối chiếu toàn văn trước khi áp dụng.)

## 4. Khuyến nghị

1. **Giữ định vị TMĐT, không làm editor đa ngách.** Đa ngách (BĐS, tin tức, podcast) cạnh tranh trực diện với CapCut/HeyGen và kéo dự án xa nguyên tắc "không sai lệch sản phẩm".
2. **Lấy phần tự lái của ý tưởng, đặt trên lõi quay thật:** một luồng thả video → thành phẩm đủ gói đăng bài (video + ảnh bìa + caption + phụ đề).
3. **Không làm:** gõ chủ đề ra video sản phẩm không quay; b-roll AI/stock thay cảnh sản phẩm; chép template/thương hiệu của phần mềm thương mại khác.
4. **Giữ Remotion** (doanh nghiệp 1 người → miễn phí). HyperFrames chỉ là tùy chọn cho khối chữ/giá/CTA động.

## 5. Quyết định chủ dự án (10/12/2026)

1. **Định vị:** video bán hàng cho **sàn TMĐT** + **Facebook** (landing page, chạy quảng cáo, video trên trang cho người theo dõi). Không đa ngách.
2. **Doanh nghiệp cá nhân, 1 người** → Remotion **miễn phí** (≤3 người) → HyperFrames không còn lý do giấy phép, hạ xuống tùy chọn.
3. **Nền tảng:** TikTok + Facebook.
4. **Máy:** Windows; muốn biết Mac mini có giúp tối ưu hơn không (mục 7).

## 6. Lộ trình (bản 2, theo quyết định trên — mỗi GĐ = 1–2 việc cấp M, giao thợ; Claude thiết kế + nghiệm thu)

| GĐ | Nội dung | Thư viện mới | Chi phí | Thợ |
|---|---|---|---|---|
| 1a | **Thư mục tự động + gói đăng bài 9:16:** thả video vào `dung-video/dau-vao/` → tự chạy `kvai run` theo phong cách mặc định → thư mục thành phẩm gồm video 9:16 (TikTok, TikTok Shop, Shopee, Facebook Reels), ảnh bìa PNG, caption + hashtag riêng TikTok/Facebook (theo mẫu, kiểm Luật Quảng cáo), SRT. Dashboard có thẻ "Việc đang dựng". Kèm: chọn bộ mã hóa/phông chữ không phụ thuộc Windows (chuẩn bị nếu sau này dùng Mac) | Không | $0 | Codex |
| 1b | **Đa tỉ lệ cho Facebook:** cùng bản dựng xuất thêm **4:5** (bảng tin, quảng cáo bảng tin — tỉ lệ khuyên dùng), **1:1** (dự phòng, băng chuyền) và bản **nhẹ cho landing page** (kèm ảnh poster); phụ đề + chữ đặt lại theo vùng an toàn từng tỉ lệ | Không | $0 | Codex |
| 2 | **Biến thể quảng cáo Facebook:** 1 video → 3–5 bản khác **hook mở đầu / CTA**, giữ thân video; đặt mã tên để đọc kết quả trong Ads Manager. **Không tự chạy ads** (chi tiền → bạn tự bấm) | Không | $0 | Codex |
| 3 | **Cắt livestream / video dài → clip ngắn** 15–60 s: chép lời → chấm đoạn có tên SP/giá/lợi ích → dựng theo phong cách | Không | $0 | Codex |
| 4 | **Bàn duyệt và lịch đăng** (chốt 16/12/2026): Dashboard giữ lịch + phiếu duyệt, mở sẵn trang đăng chính thức, chép sẵn chữ, mở đúng tệp; **bạn bấm đăng**. Bỏ ý gửi nháp TikTok qua API (TikTok không duyệt công cụ đăng lên tài khoản của chính mình). Facebook tự đăng qua Graph API: để sau, làm được $0 | Không | $0 | Codex → Antigravity |
| 5 | **Xưởng quay thật** (chủ dự án chọn 16/12/2026, thiết kế: `THIET_KE_GD5_XUONG_QUAY_THAT.md`): đợt 1 thả/chọn/theo dõi, đợt 2 sửa chữ/dựng lại | Không | $0 | Antigravity |
| 6 | (Tùy chọn) **HyperFrames** cho khối chữ/giá/CTA động — chỉ khi Remotion thiếu hiệu ứng cần thiết | Có (cần duyệt) | $0 | Codex |

## 7. Máy Windows hay Mac mini?

**Máy hiện tại:** Lenovo, Intel Core Ultra 7 165H (16 nhân/22 luồng), RAM 32 GB, GPU Intel Arc tích hợp, SSD 512 GB (C: trống 76 GB, D: trống 230 GB). Đây là máy đủ mạnh; điểm nghẽn là **nhận dạng giọng (PhoWhisper) chạy CPU** (~3 phút chuẩn bị cho 1 phút video) và **ổ đĩa nhỏ** cho kho video.

**Mac mini giúp được gì:** chip Apple chạy nhận dạng giọng (MLX), mã hóa video (VideoToolbox) và Chrome dựng Remotion nhanh, mát, êm, điện thấp → hợp làm **"máy dựng" bật 24/7** nhận video từ thư mục tự động, laptop rảnh tay; AirDrop thẳng từ iPhone (nếu bạn dùng iPhone).
**Đổi lại:** tốn tiền; mã đang có vài chỗ riêng Windows (bộ mã hóa `h264_qsv` ở 5 tệp, đường dẫn phông `C:/Windows/Fonts`, tệp `.bat`, kịch bản PowerShell điều phối thợ) → phải chuyển đổi và kiểm lại.

**Khuyến nghị: chưa mua ngay.** Đi theo 3 bước:
1. **($0, ngay trong GĐ 1a)** bỏ phụ thuộc Windows trong mã dựng (bộ mã hóa tự chọn `qsv`/`videotoolbox`/`libx264`, phông theo tên họ).
2. **($0)** thử tăng tốc nhận dạng giọng trên GPU Arc của máy hiện tại (whisper.cpp hoặc OpenVINO; báo cáo bên ngoài ghi nhận nhanh 3–4 lần so với CPU trên chip cùng dòng). Đo trên video thật.
3. **Mua khi** một trong các điều sau đúng: dựng >5–10 video/ngày; cần laptop rảnh trong lúc dựng; GĐ 3 (cắt livestream dài) chiếm hàng giờ; hoặc bước 2 không nhanh lên đáng kể.

**Cấu hình nếu mua (giá tham khảo, cần hỏi đại lý):**
- **Đề xuất:** Mac mini **M6, RAM 24 GB, SSD 512 GB** (Mỹ ~$1.299; bản 16 GB/256 GB từ $899, ở VN từ ~25 triệu đồng) + **SSD gắn ngoài 1–2 TB** cho kho video. Đủ cho nhận dạng giọng, FFmpeg, Remotion, chạy song song 2 việc.
- **Chỉ khi cần chạy mô hình AI cục bộ lớn** (ví dụ tự chấm đoạn livestream bằng AI trên máy, không tốn phí API): **M5 Pro 24–48 GB** (VN từ ~48 triệu đồng).
- Không chọn bản RAM 16 GB (dễ thiếu khi vừa dựng vừa nhận dạng giọng).

**Cách dùng khi có Mac mini:** Mac mini là máy dựng trong mạng nhà (cài Node, Python 3.12, FFmpeg qua Homebrew; Dashboard chạy nền); laptop Windows mở `http://<tên-mac>.local:4173` để điều khiển; Claude Code và thợ vẫn làm việc trên laptop như hiện nay.

## Nguồn

- HyperFrames: https://github.com/heygen-com/hyperframes · https://hyperframes.heygen.com/catalog
- Remotion: https://www.remotion.dev/docs/license/pricing · https://www.remotion.dev/docs/license/5-0-changes
- YouTube: https://developers.google.com/youtube/v3/docs/videos/insert · https://developers.google.com/youtube/v3/revision_history
- TikTok: https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
- TikTok tải bản nháp: https://developers.tiktok.com/doc/content-posting-api-get-started-upload-content
- Facebook: https://developers.facebook.com/docs/video-api/guides/publishing · https://developers.facebook.com/docs/video-api/guides/reels-publishing · tỉ lệ quảng cáo: https://www.shopify.com/blog/facebook-ad-sizes
- Mac mini: https://macrumors.com/2026/08/25/apples-mac-mini-mac-studio-available-pre-order · https://fptshop.com.vn/tin-tuc/tin-moi/mac-mini-m6-va-m5-pro-ra-mat-212230 · https://cellphones.com.vn/bo-loc/mac-mini-m5-pro
- Tăng tốc nhận dạng giọng trên GPU Intel: https://phoronix.com/news/whisper-cpp-1.8.3-12x-perf
- Luật AI VN: https://luatminhkhue.vn/yeu-cau-bat-buoc-doi-voi-noi-dung-tao-boi-ai-tu-1-3-2026.aspx · https://lsvn.vn/thong-bao-va-gan-nhan-nhan-biet-noi-dung-do-ai-tao-ra-the-nao-a172678.html · https://luatlongphan.vn/gan-nhan-noi-dung-ai
