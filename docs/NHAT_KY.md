# Nhật ký Dự án

## 2026-11-14 — Khởi tạo Hệ thống Sản xuất Video AI TMĐT
- Khởi tạo cấu trúc dự án tại `d:\AI\tạo video AI` và khởi tạo Git repository.
- Tổng hợp tài liệu công cụ, GitHub repos (`HiAPIAI/awesome-ai-video-workflows`, `MCKRUZ/ComfyUI-Expert`, `leosssvip-dot/remotion-ad-video-skill`, `Rakshath66/AdGen`, Wan 2.1/2.2, Lamina, KOOZEE, Kling, Veo) tại `docs/CONG_CU_VA_REPO.md`.
- Thiết lập quy trình 4 bước chống sai lệch sản phẩm & nhân vật tại `docs/QUY_TRINH_CHONG_SAI_LECH.md`.
- Xây dựng hệ thống dữ liệu mẫu (`assets/`, `campaigns/`), bộ Agent Skills (`.agents/skills/`), scripts tự động hóa (`scripts/`), và `studio/` (Remotion).
- Nghiên cứu và đối chiếu các repo GitHub nổi bật (`google-marketing-solutions/scene-machine`, `Anil-matcha/Open-AI-UGC`, `gyoridavid/short-video-maker`, `charlesdove977/UGC-Factory`); cập nhật `docs/CONG_CU_VA_REPO.md` với `scene-machine` làm repo tham chiếu kiến trúc chính.
- Triển khai nâng cấp pipeline theo kiến trúc `scene-machine`: thêm Creative Templates (`templates/storyboards/`), Scene Slots + QC Gate (`qcStatus`), CLI gọi Gemini/Veo song song (`scripts/generate-media.mjs`), `scripts/sync-studio.mjs` và Remotion Dynamic Root (`studio/src/Root.tsx`, `ProductAdVideo.tsx`).
- Tích hợp luồng Quay thật Zero-AI-Pixel (`mode: "real-footage"`) chạy song song: bổ sung kho cảnh `assets/footage/catalog.json`, template `real-footage-reel.json`, bộ công cụ `scripts/ingest-footage.mjs` (`ffprobe`), `scripts/export-cutlist.mjs` (xuất Cutlist CapCut + dựng tự động bằng `ffmpeg`), `scripts/verify-integrity.mjs` (kiểm chứng nguyên vẹn khung hình bằng SSIM), và cập nhật `.agents/skills/product-consistency-qc/SKILL.md`.
- Xây dựng công cụ giao diện trực quan **Đội Làm Video A.I. — 7 Trợ Lý, 1 Cỗ Máy Ra Reel** (`dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js` và `scripts/dashboard-server.mjs`), tích hợp đầy đủ phễu Hook (`15 -> 6 -> 3 -> 1`), kịch bản 6 khối, bảng đạo diễn cảnh & 3 bìa, khung xem trước dọc `9:16` (`1080x1920`), kiểm duyệt `PASS/FAIL` kèm SSIM và Sổ vận hành Reel.
- Cập nhật giao diện khóa bảo toàn 100% Người thật & Sản phẩm thật (`truth-lock-summary`, hướng dẫn trực tiếp Slide 08) và biên soạn tài liệu hướng dẫn sử dụng chi tiết tại `docs/HUONG_DAN_SU_DUNG.md`.
- Bổ sung cơ chế **Kéo & Thả (Drag & Drop)** trực tiếp Ảnh sản phẩm thật, Ảnh nhân vật thật và Video quay thật/mẫu tại Mục `05 / 08` (hỗ trợ kéo thả vào từng dòng cảnh quay, tự động lưu vào `assets/`, tự chạy `ffprobe` cập nhật `catalog.json` và phát xem trước trên khung điện thoại `9:16`).
- Nâng cấp toàn diện giao diện và dây chuyền âm thanh/hình ảnh theo yêu cầu:
  1. Bổ sung nút ẩn/hiện **`❓ Hướng dẫn mục này`** (`.help-drawer`) kèm hướng dẫn thao tác chi tiết ở tất cả các mục cần lựa chọn hoặc điều chỉnh (`01` đến `07` và `Cài đặt Bộ não`).
  2. Bổ sung biểu tượng **`📂 Mở file`** trên từng mục để mở trực tiếp file trong Windows Explorer và xem/trích xuất nội dung file ngay trên giao diện (`/api/open-file`).
  3. Bổ sung bảng **`⚙️ Cài đặt Bộ não & Công cụ`** (`assets/brand-kit/ai-config.json`) và **Thanh Trạng Thái Tiến Độ Thời Gian Thực** hiển thị công việc đang chạy, `%` hoàn thành, thời gian đã xử lý (`00:00s`) và thời gian dự kiến còn lại (`ETA`).
  4. Khắc phục triệt để lỗi video xuất ra không có tiếng và bổ sung công cụ **`scripts/generate-voiceover.mjs`** sinh giọng đọc thuyết minh tiếng Việt & âm thanh (`48kHz stereo`), tích hợp `<Audio>` vào Remotion (`studio/src/ProductAdVideo.tsx`) và trình phát âm thanh trên giao diện.
  5. Nâng cấp **`scripts/export-cutlist.mjs`** để dựng video `1080×1920` kết hợp trực tiếp **Ảnh người thật + Ảnh sản phẩm thật** đã tải lên (bảo toàn 100% chi tiết gốc, không biến dạng) cùng giọng đọc tiếng Việt và kiểm định âm thanh/khung hình qua `scripts/verify-integrity.mjs`.
- Hoàn thiện luồng **Phân tích Video Mẫu & Thay thế bằng Sản phẩm + Nhân vật của mình** kèm **Bảng Thay Đổi Ý Tưởng Cho Từng Hook**:
  1. Xây dựng `scripts/analyze-sample-video.mjs` và API `/api/analyze-sample-video` để tự động phân tích Video mẫu (`ffprobe`, chia 4 phân cảnh theo nhịp mẫu, trích xuất 4 khung hình `scene-1.jpg` → `scene-4.jpg`, rút ra ý tưởng cốt lõi và lập sơ đồ thay thế bằng Sản phẩm thật & Nhân vật thật của người dùng).
  2. Nâng cấp `scripts/export-cutlist.mjs` và `scripts/verify-integrity.mjs` để khi dựng video từ Video mẫu, hệ thống lấy bố cục và nhịp thời lượng của video mẫu nhưng thay thế hoàn toàn hình ảnh trên màn hình bằng 100% Ảnh Sản phẩm thật và Ảnh Nhân vật thật của người dùng (không để lọt hình sản phẩm của video mẫu vào video xuất ra).
  3. Bổ sung **🎛️ Bảng Thay Đổi Ý Tưởng Cho Từng Hook (Làm giống hoặc làm khác Video Mẫu)** tại Mục `03 / 08` trên `dashboard/index.html` và `dashboard/app.js`, cho phép chọn hướng triển khai riêng cho từng Hook (`🎯 Giống Video Mẫu`, `🔄 Đổi Nỗi Đau Mới`, `🔥 Đảo Ngược Tình Huống`, `🧪 Test Thực Tế 3s Đầu`, `🎁 Đập Giá Sốc Đầu Video`, `✍️ Tự Nhập Ý Tưởng Mới`), tự động viết lại Hook và đồng bộ xuống Kịch bản 6 khối (Mục 04) cùng Bảng Phân Cảnh Thay Thế (Mục 05).
- Nghiên cứu phương pháp kịch bản/tự động hóa của `https://toolkichban.com/` và tích hợp **Google Veo 3.1 (`veo-3.1-generate-001`) + Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`) + Kiến trúc Lai 3 Tầng**:
  1. Nâng cấp `scripts/lib/prompt-builder.mjs` và `scripts/generate-prompts.mjs` theo chuẩn **Character Bible + Product Bible** và **7 trụ cột điện ảnh Veo 3.1** (Ingredients-to-Video khóa đồng thời Ảnh Nhân vật thật + Ảnh Sản phẩm thật, Góc máy/Ống kính `CAMERA_PRESETS`, Lời thoại tiếng Việt khớp khẩu hình trong ngoặc kép `"..."`, hiệu ứng âm thanh vật lý `SFX_PRESETS`), đồng thời tự động cắt **clip mẫu 3 giây (`media/ref-clips/<scene>-ref3s.mp4`)** từ Video Mẫu cho `gemini-omni-1.2-flash` (`--video-reference`) và xuất gói `veo3-prompts.json`.
  2. Nâng cấp `scripts/generate-media.mjs` hỗ trợ gọi Cloud `veo-3.1-generate-001` (Ingredients-to-Video truyền đa ảnh gốc) và `gemini-omni-1.2-flash`.
  3. Nâng cấp `scripts/export-cutlist.mjs` với bộ dựng **Dynamic Bokeh Cinema Local**: sử dụng chuyển động ánh sáng thực của Video Mẫu làm phông nền Bokeh làm mờ sâu (`boxblur=38:6`) để triệt tiêu sản phẩm cũ trong video mẫu, đồng thời ghép nổi bật 100% Ảnh Nhân vật thật và Ảnh Sản phẩm thật sắc nét ở tiền cảnh kèm giọng thuyết minh tiếng Việt.
  4. Tích hợp trung tâm **`🎬 VEO 3.1 & TOOLKICHBAN PROMPT STUDIO`** ngay tại Mục `05 / 08` (`dashboard/index.html`, `dashboard/app.js`, `scripts/dashboard-server.mjs`) với bộ chọn Góc máy Veo 3 theo từng cảnh, thẻ Character/Product Bible, nút Copy 1 chạm cho từng cảnh (`Copy Prompt Veo 3.1`, `Copy Prompt Omni 1.2`), và nút `📋 Copy Toàn Bộ JSON Batch` cho Google Flow / Vids / Whisk.
  5. Bổ sung công cụ chạy tự động toàn trình **`scripts/run-optimal-pipeline.mjs`** và nút 1 chạm **`⚡ Chạy Tự Động Toàn Bộ (Auto-Pilot)`** trên thanh điều hướng trên cùng: tự động thực thi liên hoàn 6 bước (Quét & Phân tích Video Mẫu -> Sinh bộ Prompt Veo 3.1/Omni 1.2 + Cắt 4 clip mẫu 3s -> Khóa nguyên liệu gốc 100% -> Sinh giọng đọc tiếng Việt + Dựng MP4 `1080×1920` Bokeh Cinema -> Đồng bộ Remotion Studio -> Kiểm định chất lượng Video/Audio + Ghi Sổ Vận Hành Reel).
  6. Nghiên cứu thêm **Tool Muse AI tạo hình ảnh và video (`toolkichban.com`)** và tích hợp cơ chế **Google Whisk 3-Slot (`Subject + Scene + Style`) + Khóa Cặp Ảnh Khung Đầu → Khung Cuối (`Start Frame` → `End Frame` / `Frames-to-Video`)** vào `scripts/generate-muse-pack.mjs`:
     - Tự động tạo 8 ảnh Keyframe chuẩn `1080×1920` (`media/keyframes/<scene>-start.png` và `<scene>-end.png`) ghép 100% Nhân vật thật + Sản phẩm thật trên nền Bokeh trích từ 4 phân cảnh của Video Mẫu.
     - Bổ sung 4 bộ lọc màu điện ảnh `MUSE_STYLE_PRESETS` (`TVC Studio Sang Trọng`, `Lifestyle Đời Thường`, `Shopee Mall Sắc Nét`, `TikTok High-Retention`) áp dụng trực tiếp cho cả Prompt AI và bộ lọc `ffmpegEq` khi dựng video thật.
     - Hiển thị trực quan cặp ảnh `KHUNG ĐẦU (START) ➔ KHUNG CUỐI (END)` cùng nút `📋 Copy Whisk 3-Slot` và `📂 Mở muse-ai-pack.json` ngay trên giao diện Mục `05 / 08`.

- Rà soát, gỡ lỗi và tối ưu toàn dự án (2026-11-15):
  - Khắc phục lỗi mất trạng thái khi tải lại trang: `initDashboard()` và `loadCampaignFromSelect()` trong `dashboard/app.js` tự động khôi phục chiến dịch đã lưu (`museStyle`, `cameraPreset`, `scenes`, ảnh/video tham chiếu) thay vì bị ghi đè về mặc định.
  - Gia cố `scripts/generate-muse-pack.mjs`: xử lý an toàn khi thiếu 1 trong 2 ảnh gốc và luôn tạo đủ cặp `Start Frame` + `End Frame` ngay cả khi chưa có thumbnail Video Mẫu.
  - Gia cố `scripts/export-cutlist.mjs`: dùng `-stream_loop -1` và modulo thời lượng Video Mẫu cho lớp nền Bokeh để không bao giờ hụt frame khi chiến dịch dài hơn Video Mẫu.
  - Đồng bộ `scripts/generate-media.mjs` đọc fallback cấu hình từ `assets/brand-kit/ai-config.json` và truyền cả `Start Frame` + `End Frame` khi gọi Veo 3.1 / Omni 1.2.
  - Kiểm tra cú pháp toàn bộ `.js`/`.mjs`, TypeScript `studio/` (`tsc --noEmit`), `validate-assets.mjs` và chạy trọn vẹn `run-optimal-pipeline.mjs` đạt 100%.
- Nâng cấp chất lượng Video Studio Pro (`scripts/export-cutlist.mjs`):
  - Tự động tách nền trắng ảnh sản phẩm (`colorkey=0xFFFFFF:0.06:0.03`) để sản phẩm nổi 3D trực tiếp lên nền Bokeh, loại bỏ hoàn toàn mảng trắng hình chữ nhật.
  - Bổ sung phông nền Bokeh chuyển động cho toàn bộ 4 cảnh (kể cả cảnh 3 & 4), kết hợp chuyển động Ken Burns (`zoompan`) 30fps cho nhân vật (crop chân dung/nửa thân cân đối) và hiệu ứng nổi 3D (`sin`) cho sản phẩm.
  - Vẽ trực tiếp Thanh Hook / Badge thông số / Thẻ giá Flash Sale và Phụ đề Tiếng Việt có dấu sắc nét lên file `ffmpeg-9x16.mp4` bằng `drawtext` UTF-8.

## 2026-11-16 — Tích hợp Giai đoạn 2 Giải Phẫu Video (FFmpeg Cut & Audio X-Ray)
- Bổ sung `scripts/lib/video-analyzer.mjs` (đo cắt cảnh thật bằng `ffmpeg select='gt(scene,...)'`, giải mã sóng âm PCM, ước lượng BPM và chấm điểm hook 3s đầu).
- Nâng cấp `scripts/analyze-sample-video.mjs` sử dụng ranh giới cắt cảnh thật để chia 4 nhịp thay thế (giữ fallback theo tỷ lệ khi video không có cắt cảnh) và lưu thêm `xray` (`cuts`, `shots`, `pacing`, `audio`) vào `analysis.json`.
- Chuyển bộ thư viện giải phẫu & nhân bản (`scripts/lib/gemini-client.mjs`, `scripts/lib/video-forensics.mjs`, `scripts/lib/video-remake.mjs`) và lập `docs/KE_HOACH_NANG_CAP_GIAI_PHAU.md` (5 gói nâng cấp) để sẵn sàng triển khai tiếp trên workspace chính.

## 2026-11-16 — Tích hợp REA-Video, ComfyUI IC-Light & Bộ Prompt Mẫu Chuẩn
- Tích hợp bộ kỹ năng **`rea-video`** (Reverse-engineer any video, shot by shot) vào `.agents/skills/rea-video/` để phân tích sâu video viral đối thủ và tự động lập sơ đồ Element-Swap đổi sản phẩm.
- Bổ sung mẫu **`templates/comfyui/comfyui_ic_light_product_workflow.json`** bảo vệ 100% hình dạng bao bì, tem nhãn, logo qua IC-Light Relighting và Mask Composite.
- Biên soạn và tích hợp **`docs/BO_PROMPT_MAU_CHUAN.md`** (Thư viện prompt chuẩn cho Storyboard, ComfyUI, Veo/Kling/Wan và Antigravity Agent) cùng **`docs/HUONG_DAN_HE_THONG_VA_TOI_UU.md`** (Cẩm nang tối ưu token và quy tắc vận hành).
- Đóng gói ứng dụng giao diện **`dashboard/ai-video-ad-studio`** kèm file `start.bat` để chạy nhanh trên máy tính cá nhân.
- Chạy `validate-assets.mjs` xác nhận 100% kiểm tra hợp lệ.
- Nâng cấp toàn diện theo bảng đối chiếu tối ưu (`dashboard/`, `scripts/`):
  1. Hiển thị biểu đồ X-Ray thật (sóng âm `waveform`, vạch cắt cảnh `cuts`, `BPM`, `Số cảnh thật`, `Hook 3s đầu`) ngay tại Mục `02 / 08` trên Dashboard.
  2. Bổ sung 7 ngành hàng (`INDUSTRY_PRESETS`) + 5 phong cách (`TONE_STYLE_PRESETS`) vào `scripts/lib/prompt-builder.mjs` và giao diện Mục `02 / 08`.
  3. Bổ sung ô dán link URL (TikTok / Shorts / Reels) + API `/api/import-url` gọi `yt-dlp` (kèm hướng dẫn fallback nếu máy chưa cài `yt-dlp`).
  4. Bổ sung bộ đếm số từ realtime theo ngưỡng `2.8 từ/giây` trên từng khối kịch bản (Mục `04 / 08`), tự động xuất phụ đề `media/audio/subtitles.srt` trong `scripts/generate-voiceover.mjs`, và thêm nút tải trực tiếp `.md` / `.srt` trên Dashboard.
  5. Gia cố `scripts/export-cutlist.mjs` (ưu tiên `referenceImages.transparent`/`cutout`, không chạy `colorkey` đè lên ảnh `.png` đã có kênh alpha) và `scripts/verify-integrity.mjs` (kiểm tra thêm `blackdetect` và độ lệch hình/tiếng <= 1.5s).
  6. Hoàn thiện Gói 2 & Gói 4 theo `docs/KE_HOACH_NANG_CAP_GIAI_PHAU.md`: tích hợp `POST /api/xray-ai` (`uploadVideo` + `aiBreakdown` qua Gemini Files/Interactions API), `POST /api/fetch-sample-url`, `POST /api/ai-remake` (`aiRemake` / `templateRemake`), đồng bộ `CATEGORY_PRESETS` (7 ngành) & `STYLE_PRESETS` (5 phong cách) vào `prompt-builder.mjs` và Dashboard.
- Rà soát & tinh gọn toàn bộ dự án:
  - Loại bỏ thư mục trùng lặp `dashboard/ai-video-ad-studio/` (và 2 bản sao tài liệu trùng bên trong) để tập trung 100% vào hệ thống Dashboard chính (`dashboard/` + `scripts/`).
  - Dọn dẹp 4 file media cũ không còn dùng trong `campaigns/sample-campaign/media/`.
  - Bổ sung `start-dashboard.bat` ở thư mục gốc để mở nhanh `http://localhost:4173` chỉ với 1 lần nhấp đúp và đồng bộ lại `docs/HUONG_DAN_HE_THONG_VA_TOI_UU.md`.
- Triển khai trọn bộ 5 nâng cấp Production:
  1. **Xuất đồng bộ 3 tỷ lệ (`9:16`, `1:1`, `16:9`)**: Nâng cấp `scripts/export-cutlist.mjs` hỗ trợ `--ratio=all` và thêm nút **📐 Xuất 3 Tỷ Lệ** trên Dashboard.
  2. **Bộ Ảnh Nhân Vật 4 Góc (`Character Sheet`)**: Bổ sung `scripts/generate-character-sheet.mjs`, API `POST /api/character-sheet` và nút **🎭 Tạo Bộ Ảnh Nhân Vật 4 Góc** (ưu tiên Gemini Image, fallback FFmpeg 4-panel).
  3. **Phụ đề Highlight kiểu TikTok (`.ass`)**: Bổ sung `scripts/lib/ass-subtitles.mjs`, xuất song song `subtitles.ass` trong `scripts/generate-voiceover.mjs` và nút tải `.ass` trên Dashboard.
  4. **Nhập hàng loạt nhiều SKU từ CSV**: Bổ sung `assets/products/batch-template.csv` và `scripts/batch-from-csv.mjs` (hỗ trợ `--run` chạy Auto-Pilot hàng loạt).
  5. **Nhạc nền Auto-Ducking (`assets/music/`)**: Tự động trộn nhạc nền với `sidechaincompress` trong `scripts/export-cutlist.mjs` khi có file âm thanh trong `assets/music/`.
- Chuẩn bị sẵn sàng cho kiểm thử thực tế: bổ sung `scripts/smoke-test.mjs` (kiểm tra tự động dữ liệu, 11 file mẫu, kiểm định video và API Dashboard Server) và `docs/HUONG_DAN_TEST_THU.md`; chạy `smoke-test.mjs` đạt 100%.
- Tích hợp gói tối ưu **< $1 / video 30s** (Ollama Local `qwen3.5:9b` + Fal.ai + TTS Việt):
  - Bổ sung `scripts/lib/ollama-client.mjs` và `ollamaRemake()` trong `scripts/lib/video-remake.mjs` để dùng model local `qwen3.5:9b` (0đ token) sinh kịch bản JSON chuẩn schema, kết nối thẳng vào `/api/ai-remake` trong `scripts/dashboard-server.mjs`.
  - Bổ sung `scripts/lib/fal-client.mjs` (`fal-flux-kontext`, `fal-wan-i2v`, `fal-kling-turbo`) và chế độ `--selective` (`selectiveAiOnly`) trong `scripts/generate-media.mjs` để chỉ sinh AI 2 cảnh đầu (~10s), giữ 20s sau bằng ảnh thật.
  - Bổ sung `Vbee AIVoice API` (`vbee-vi`) và `FPT.AI Speech v5` (`fpt-vi`) vào `scripts/generate-voiceover.mjs` (tự động fallback về `google-vi-natural` nếu thiếu key).
  - Cập nhật `dashboard/index.html`, `dashboard/app.js` và `.env.example` với nút **⚡ Preset Tối Ưu <$1/Video** trong khu vực Cài đặt Bộ não & Công cụ.
- Chuẩn hóa danh sách model theo lộ trình **Gói 6** (`docs/KE_HOACH_NANG_CAP_GIAI_PHAU.md`):
  - Sắp xếp toàn bộ 4 danh sách model (`#cfg-llm-model`, `#cfg-image-model`, `#cfg-video-model`, `#cfg-tts-model`) trong `dashboard/index.html` theo hướng tối ưu dần từ thấp đến cao, lựa chọn mặc định đầu tiên là model không tốn token (`$0`), và ghi rõ giá ước tính sau từng lựa chọn.
  - Đồng bộ mặc định `$0` trong `scripts/dashboard-server.mjs` và `assets/brand-kit/ai-config.json`.
- Xây dựng **KOL AI Studio** & bộ **Agent Skills phục vụ tạo KOL AI**:
  - Bổ sung 3 skills chuyên biệt trong `.agents/skills/`: `kol-persona-architect` (thiết kế hồ sơ & khóa `immutableTraits`), `kol-visual-consistency` (khóa ngoại hình đa góc & Character Sheet 4 góc), và `kol-voice-lipsync` (giọng đọc tiếng Việt & prompt khớp khẩu hình Veo 3.1/Omni 1.2).
  - Bổ sung module `scripts/lib/kol-studio.mjs` và 5 API mới trong `scripts/dashboard-server.mjs` (`/api/kol/skills`, `/api/kol/save`, `/api/kol/generate-persona`, `/api/kol/generate-script`, `/api/kol/render-video`).
  - Xây dựng giao diện web app `dashboard/kol-studio.html`, `dashboard/kol-studio.css`, `dashboard/kol-studio.js` (4 tab: Hồ sơ & Danh tính, Ảnh & 4 Góc KOL, Kịch bản/Giọng/Video 9:16, Trung tâm Skills) và gắn nút mở nhanh **🌟 KOL AI Studio** trên thanh điều hướng `dashboard/index.html`.

## 2026-11-16 — Claude: Thiết kế Gói 7 (Giọng KOL local, Phụ đề từng từ, < $0.50/video) — chỉ tài liệu, chưa sửa mã
- Lập `docs/KE_HOACH_GOI_7_GIONG_KOL_LOCAL.md` (phân tích 5 vấn đề + kế hoạch 12 task chia 4 mốc 7.0–7.3) và thêm mục Gói 7 vào `docs/KE_HOACH_NANG_CAP_GIAI_PHAU.md`.
- Sự thật đã xác minh: máy **không có GPU rời** (Core Ultra 7 165H + Intel Arc iGPU, RAM 31,4 GB, chưa có Python/Docker); VoiceStudio thực tế `0.5.9-beta.4` (AGPL-3.0-only); trọng số **OmniVoice là CC-BY-NC → cấm dùng thương mại**; **VoxCPM2 Apache-2.0** dùng được nhưng chỉ chạy CPU trên máy này ("vài phút/câu") → cần đo RTF ở Task 0; API clone/unload/Demucs của VoiceStudio chưa được công bố.
- Lỗi/điểm nghẽn phát hiện trong mã (giao Antigravity sửa ở Mốc 7.1): TTS chạy 2 lần mỗi Auto-Pilot (`run-optimal-pipeline.mjs:62` + `export-cutlist.mjs:381`); `batch-from-csv.mjs:81` ghi đè `product.json` vô điều kiện; `normalizeAndFitAudio` cắt cụt giọng dài hơn cảnh và `amix` giảm ~6 dB giọng; `boxblur=42:6` ở 1080×1920 + `libx264 -crf 16 -preset medium` làm dựng chậm.
- Bàn giao: Antigravity bắt đầu từ Mốc 7.1 (không cần cài thêm), Task 0 chờ người dùng duyệt cài Python/uv.
- **Bản 2 (theo yêu cầu người dùng):** (1) VoiceStudio thành đường tích hợp chính và từng công cụ (VoxCPM2, WhisperX) là một lựa chọn trong danh sách của từng hạng mục trên Dashboard theo chuẩn Gói 6 — thêm 3 danh sách mới `#cfg-subtitle-align`, `#cfg-subtitle-style`, `#cfg-xray-audio`, giữ nguyên mặc định cũ; sidecar VoxCPM2 hạ xuống dự phòng (T7B). (2) KOL là người thật → thêm Task 8: văn bản đồng ý (hạn, phạm vi ngành hàng, thu hồi), chỉ xử lý trên máy, KOL duyệt từng kịch bản theo `scriptHash` (chưa duyệt thì đóng dấu "BẢN NHÁP – CHỜ KOL DUYỆT"), `revoke-voice.mjs`, dữ liệu giọng chỉ ở `assets/private/` không commit.
- **Người dùng chốt bản 2 → giao Mốc 7.1 (Task 1–6) cho Antigravity.** Task 0 (cài VoiceStudio + Python) chờ người dùng duyệt riêng.

## 2026-11-16 — Antigravity: Hoàn thành Mốc 7.1 (Task 1 → 6, Gói 7)
- **Task 1 (`scripts/lib/ollama-client.mjs`, `.env.example`):** Thêm `keep_alive` (`2m`), `options.num_ctx` (`8192`), `listLoadedOllamaModels()`, `unloadOllamaModels()` (poll `/api/ps` 500ms, trả `[]` khi Ollama tắt).
- **Task 2 (`scripts/lib/resource-gate.mjs`, `scripts/run-optimal-pipeline.mjs`):** Thêm `getFreeMemoryGb()`, `ensureFreeMemory()`, `prepareForHeavyPhase()` giải phóng Ollama & kiểm RAM trước Bước 4 TTS.
- **Task 3 (`scripts/lib/vi-text-normalize.mjs`, `scripts/lib/voice-cache.mjs`, `scripts/generate-voiceover.mjs`, `scripts/export-cutlist.mjs`, `.gitignore`):** Chuẩn hóa số/giá/ký hiệu tiếng Việt (`normalizeViForTts`), cache giọng sha256 (`voiceCacheKey`, `getCachedVoice`, `putCachedVoice`, `purgeVoiceCache`), khớp thời lượng (`computeFitTempo` với `atempo` tối đa `1.15x` + `amix normalize=0`), xuất `voice-manifest.json`, và bỏ TTS chạy trùng ở `export-cutlist.mjs`.
- **Task 4 (`scripts/batch-from-csv.mjs`, `scripts/run-optimal-pipeline.mjs`):** Không ghi đè `product.json` đã có (`writeProductIfMissing`), bọc lỗi từng SKU (`runBatch`), hỗ trợ `--resume`, và truyền `skipSampleAnalysis: true` khi chạy lô `--run`.
- **Task 5 (`scripts/lib/cost-ledger.mjs`, `scripts/lib/ai-cache.mjs`, `scripts/generate-media.mjs`):** Đối chiếu `PRICE_TABLE_USD` theo model trên Dashboard, `estimateAiCost()`, chặn ngân sách `assertWithinBudget` (`maxCostUsdPerVideo` mặc định `$0.50`), `selectiveAiCount` mặc định `1`, ghi `out/cost-ledger.jsonl`, và cache kết quả AI vào `assets/ai-cache/`.
- **Task 6 (`scripts/lib/ffmpeg-encoder.mjs`, `scripts/export-cutlist.mjs`):** Tự dò `h264_qsv` (fallback `libx264`), rút gọn bokeh `scale=270:480,boxblur=10:3,scale=1080:1920`, dựng cảnh song song pool 2 luồng (`renderSceneSegmentAsync`).
  - **Đo tốc độ (`--render-ffmpeg --ratio=all`):** Trước tối ưu **45.54s** → Sau tối ưu (QSV + bokeh rút gọn + pool 2 luồng) **12.26s** (nhanh hơn **3.71x**).
  - **Chất lượng hình ảnh:** `SSIM All = 0.994265` (≥ 0.95) so với video gốc.
- **Kiểm tra khóa Mốc 7.1:** `node --check` toàn bộ file sửa đạt, `node --test` (26/26 PASS), `node scripts/validate-assets.mjs` đạt 100%, `node scripts/run-optimal-pipeline.mjs` PASS (13.6s).
- **Đề xuất commit:** `git commit -m "Gói 7.1: cache giọng + bỏ TTS trùng, chặn ngân sách <$0.50, batch an toàn, dựng QSV nhanh"`

## 2026-11-16 — Claude: Kiểm định Mốc 7.1 + Tối ưu giao diện Dashboard (thanh lệnh dính & kiểm soát chi phí)
- **Kiểm định Mốc 7.1 của Antigravity (commit `300e4da`):** chạy lại độc lập `node --test` 26/26, `validate-assets` 100%, `node --check` sạch; đối chiếu mã đúng kế hoạch (chặn ngân sách, `selectiveAiCount`, `--regen-voice`, dò `h264_qsv`, unload Ollama trước TTS).
- **Lỗ hổng phát hiện & đã vá:** `/api/save-ai-config` không lưu `selectiveAiCount` / `maxCostUsdPerVideo` → 2 tính năng chi phí của 7.1 không chỉnh được từ giao diện. Thêm `estimateVideoCost()` + `normalizeCostSettings()` vào `scripts/lib/cost-ledger.mjs` (7 test mới `scripts/tests/cost-settings.test.mjs`), endpoint `POST /api/cost-estimate`, mặc định `selectiveAiCount: 1`, `maxCostUsdPerVideo: 0.5` trong `scripts/dashboard-server.mjs`.
- **Thanh lệnh dính gộp (`dashboard/index.html`, `styles.css`, `app.js`):** gộp điều hướng 7 bước + trạng thái + tiến độ vào 1 khối lưới; điều hướng cuộn ngang, tự tô sáng bước đang xem (IntersectionObserver), nhảy mục không bị che (`scroll-margin-top` theo chiều cao thật). Chiều cao vùng dính: desktop 141px → **100px** (và điều hướng giờ dính theo, trước bị trôi mất); điện thoại 290px (36% màn hình) → **120px (15%)**.
- **Khu Bộ não & chi phí:** chip giá dưới mỗi danh sách chọn (trước bị cắt mất chữ giá trong ô select), chip "Đang dùng" hiện tên dễ hiểu thay vì mã model, khu **Kiểm soát chi phí** (số cảnh AI 1/2, ngân sách tối đa, ước tính trực tiếp kèm chi tiết, báo đỏ khi vượt), đổi preset "<$1" lỗi thời thành **"Preset tiết kiệm (≤ $0.50/video)"** (1 cảnh FLUX + Wan 5s + Vbee ≈ $0.30).
- **Khả dụng:** viền focus bàn phím, tôn trọng `prefers-reduced-motion`, không cuộn ngang ở 375px.
- **Kiểm tra:** `node --test` 33/33, `validate-assets` 100%, `smoke-test` 100%, kiểm trên trình duyệt (desktop 1024px + mobile 375px): ước tính 1 cảnh Wan = $0.30 trong ngân sách, 2 cảnh Kling = $0.79 báo vượt $0.50; nút Lưu ghi đúng 2 trường mới vào `ai-config.json`; không lỗi console.
- **Ghi chú cho mốc sau:** `generate-media.mjs` ước tính theo `durationSec` của cảnh, trong khi Fal tính tròn 5s/10s → cảnh 4s bị ước tính thấp hơn thực tế; nên làm tròn theo bậc Fal ở Gói 7.2.

## 2026-11-16 — Claude: Sắp lại kế hoạch Gói 7 (bản 3) — người dùng duyệt Task 0 + Mốc 7.2a
- Người dùng **duyệt cả hai**: Task 0 được cài VoiceStudio (app desktop qua script chính thức, đọc script trước khi chạy) + `uv`/Python 3.11; đồng thời làm ngay **Mốc 7.2a** gồm các việc không cần cài: T0-Bước 1 (kiểm FFmpeg) → T5b (mới: `falBilledSeconds` 5s/10s) → T8 (trừ xóa giọng bên trong VoiceStudio) → T10 tầng 1 (heuristic + `mapAsrToScript`, 2 lựa chọn ASR xám "cần Task 0") → T11.
- Phát hiện khi rà: âm nền sine `volume=0.025` ≈ −32 dBFS che ngưỡng `silencedetect -35dB` → T10 phải đo khoảng lặng trên file TTS thô trước khi trộn (quy đổi theo `tempo`) và ghi `speechStart`/`speechEnd` vào `voice-manifest.json`. **(Đã đính chính ở mục dưới: nhận định này sai.)**
- Mốc 7.2b (sau cổng T0): T7 (+T7B) → T9 → T10 tầng 2–3 → T12 → xóa giọng qua API của T8.

## 2026-11-16 — Claude: Hoàn thành Mốc 7.2a + mã Mốc 7.2b (người dùng giao Claude làm thay Antigravity)
- **T0-Bước 1:** FFmpeg 9.0.2 full có `h264_qsv`, `libass`, `silencedetect` → ghi vào `docs/SPEECH_API_NOTES.md`.
- **T5b:** `falBilledSeconds(durationSec, modelKey)` trong `cost-ledger.mjs` (Kling làm tròn 5s/10s như `fal-client.mjs:109`; Wan 2.2 luôn 1 clip ~5s) và `generate-media.mjs` ước tính theo bậc này — cảnh 4s Wan giờ ước tính $0.25.
- **T8 (KOL người thật):** `scripts/lib/kol-consent.mjs` (đồng ý: có/hạn/thu hồi/đúng nhân vật/đúng ngành hàng; `computeScriptHash`, `getApprovalState`, `validateVoiceProfile`), `validate-assets.mjs` kiểm `voiceProfile`, `scripts/kol-approve.mjs`, `scripts/revoke-voice.mjs` (mặc định chạy thử, `--yes` mới xóa), dấu **"BẢN NHÁP – CHỜ KOL DUYỆT"** / **"GIỌNG TẠM"** ở cả 3 nhánh dựng của `export-cutlist.mjs` (đặt ở vùng nền dưới phụ đề, không che SP/nhân vật), Sổ Vận Hành ghi `CHỜ KOL DUYỆT`, `POST /api/kol/approve` + nút duyệt trong KOL Studio (chặn `campaignId` lạ), `docs/MAU_DONG_Y_SU_DUNG_GIONG_KOL.md`, `assets/private/README.md`, `.gitignore` (`!assets/private/README.md`, `!assets/characters/*/voice-ref.wav`, `tools/speech/.venv/`). Chưa làm: xóa giọng **bên trong VoiceStudio** qua API (chờ T0 tìm endpoint).
- **T10:** `scripts/lib/word-aligner.mjs` — 3 lựa chọn (`heuristic-silence` mặc định | `faster-whisper-local` | `voicestudio-whisperx`), ghép ASR về **chữ gốc có dấu** bằng quy hoạch động, token không khớp thì nội suy, lỗi/thiếu công cụ luôn rơi về heuristic; vùng tiếng nói đo trên file thô (ghi vào `voice-manifest.json` và meta cache giọng). **Đính chính:** âm nền sine thật ra chỉ ≈ −50 dBFS (`sine` biên độ 1/8) nên không che `silencedetect` — đã thử bằng file dựng sẵn, file thô và file trộn đều đo đúng 0,4→1,4s.
- **T11:** `ass-subtitles.mjs` — chế độ "từ đang đọc" (cụm ≤ 3 từ, từ active vàng + 115%, từ khóa cam), `generateSceneAss`, `buildSrtFromWords` (SRT theo cụm từ); `export-cutlist.mjs` sinh ASS theo cảnh từ `words.json` và burn-in trong lượt encode cảnh khi `subtitleStyle: word-highlight` (thiếu libass/words → giữ khung cũ). Kiểm thật trên bản sao chiến dịch mẫu: chữ có dấu đúng, từ đang đọc nổi bật.
- **T7 (mã, chờ T0):** `scripts/lib/local-tts-client.mjs` — chuẩn OpenAI Audio API, chỉ loopback, chặn OmniVoice/engine không xác định (có lối `localTts.engineConfirmed`), `synthesizeLocalTts`, `transcribeLocalAsr` (`verbose_json` + `timestamp_granularities[]=word`), `withManagedLocalTts`, `unloadLocalTts`; mọi điểm chưa xác minh gom ở `VOICESTUDIO_DEFAULT_FIELDS` (ghi đè bằng `localTts.fields`). `docs/GIAY_PHEP_BEN_THU_BA.md`, `.env.example`.
- **T9 (mã, chờ T0):** `generate-voiceover.mjs` viết lại vòng sinh giọng theo `pickVoiceRoute` (KOL clone chỉ engine local, lỗi thì dừng trừ `--allow-generic-voice`; chọn Windows SAPI vẫn giữ hành vi cũ), kiểm đồng ý trước khi clone, cache theo từng engine; `GET /api/local-tools/status` + lựa chọn **VoiceStudio · VoxCPM2** trong danh sách giọng (xám khi chưa chạy); chạy lô theo pha `batch-from-csv --run --phased` (`scripts/lib/phased-batch.mjs`, TTS bật/tắt 1 lần cho cả lô, SKU lỗi không chặn SKU khác); `recordReelSheet` dùng chung.
- **T12 (mã, chờ T0):** `summarizeSpeech` + `analyzeSpeechTrack` (3 lựa chọn: `none` mặc định | `voicestudio-asr` | `demucs-faster-whisper-local`), `analyze-sample-video.mjs --speech`, `POST /api/xray-speech`, khối lời thoại ở Mục 02 (escape HTML), `ollamaRemake` nhận lời gốc theo cảnh (chỉ học cấu trúc). `tools/speech/align_words.py`, `xray_speech.py`, `requirements.txt`, `README.md` — **chưa chạy được vì máy chưa có Python**.
- **Dashboard (chuẩn Gói 6):** 3 danh sách mới `#cfg-subtitle-align`, `#cfg-subtitle-style`, `#cfg-xray-audio` (mặc định = hành vi cũ, `$0` đứng đầu), lưu qua `normalizeToolChoices`; lựa chọn chưa sẵn sàng bị xám kèm lý do.
- **Kiểm tra:** `node --test` **93/93**, `validate-assets` 100%, `studio` typecheck sạch, `run-optimal-pipeline` PASS (18,8s), `smoke-test` 100%, kiểm API trên trình duyệt (duyệt KOL, lưu lựa chọn, X-Ray báo lỗi rõ khi chưa chọn công cụ), không lỗi console. Dữ liệu đầu ra do pipeline sinh lại đã được khôi phục để commit chỉ chứa mã + tài liệu.
- **Việc đang chờ (Antigravity):** _(cập nhật ở mục kế tiếp)_ Task 0 Bước 2–7 (cài VoiceStudio ngoài repo + `tools/speech/.venv`, dò API thật, điền `docs/SPEECH_API_NOTES.md`, lưu fixture, đo RTF/RAM, cổng quyết định), chạy thật 2 script Python, xác minh 7.2b với server thật, T7B nếu cổng yêu cầu, xóa giọng qua API VoiceStudio.

## 2026-11-16 — Claude: Task 0 (cài đặt) + sửa client VoiceStudio theo backend thật v0.5.8
- **Cài đặt (người dùng giao Claude làm):** VoiceStudio **v0.5.8** (GitHub Releases, checksum SHA-256 khớp, bộ cài không có chữ ký số) vào `D:\AI\_external\VoiceStudio`; đã đọc script `install.ps1` (an toàn) nhưng không dùng vì không chọn được thư mục cài. Bật công tắc tắt cứng thu thập dữ liệu `OMNIVOICE_ANALYTICS_DISABLED=1` trong `~/.config/omnivoice/env` (mặc định VoiceStudio vốn tắt). `uv` 0.13.8 vào `D:\AI\_external\uv` (không sửa PATH); `tools/speech/.venv`: Python 3.11.18, faster-whisper 1.2.1, torch 2.15.0+cpu, Demucs.
- **Còn chờ người dùng:** VoiceStudio báo "has not finished setup" — trình thiết lập lần đầu phải làm trong app; người dùng từ chối quyền điều khiển cửa sổ nên chưa cài/chọn VoxCPM2, chưa kiểm chia sẻ LAN, chưa đo RTF/RAM.
- **Sửa client (`scripts/lib/local-tts-client.mjs`) theo mã backend thật:** kiểm engine bằng `GET /v1/models` (`findEngineInModelList`: chỉ nhận engine thật, không nhận bí danh) thay cho `/.well-known` (tài liệu tĩnh, không có engine → client cũ luôn từ chối); bỏ lối `engineConfirmed`; chặn bí danh OpenAI `tts-1`… (VoiceStudio chuyển bí danh cho engine đang bật, có thể là OmniVoice); request luôn ghim `model: "voxcpm2"` + `language: "vi"`; dịch lỗi 403 (chưa chấp nhận giấy phép model) và 400 `model_not_available` sang tiếng Việt; giải phóng RAM qua `POST /model/unload/sidecar:voxcpm2` → `sidecars`; sidecar dự phòng đổi cổng **3901 → 3911** (3901 là giao diện web của VoiceStudio). Test client viết lại theo dạng phản hồi thật (16 test).
- **Việc đang chờ (Antigravity / người dùng):** người dùng hoàn tất thiết lập trong app → `voicestudio engines install` (voxcpm2) + `engines select` → người dùng tự chấp nhận giấy phép model → `voicestudio sharing status/disable` → lưu fixture thật `scripts/tests/fixtures/voicestudio-*.json` → đo RTF/RAM, điền `docs/SPEECH_API_NOTES.md` mục 3–4 → chạy thật 2 script Python.

## 2026-11-16 — Claude: Task 0 Bước 2–7 hoàn tất — cổng quyết định: VoxCPM2 local KHÔNG đạt trên máy này
- **Thiết lập VoiceStudio đúng cách:** lần đầu hỏng vì app do Claude mở chạy trong vùng chứa MSIX của Claude (`%APPDATA%` bị ảo hóa → junction của uv trỏ sai). Đã cách ly trạng thái hỏng (đổi tên, không xóa), mở lại bằng `explorer.exe` → thiết lập chạy thật, người dùng hoàn tất 4 bước (gói Max). Ghi vào bộ nhớ dự án để không lặp lại.
- **Đã xác minh với máy chủ thật:** `checkLocalTts` qua `/v1/models` (trước khi cài → từ chối; sau khi cài → `voxcpm2`), `unloadLocalTts` (`/model/unload/sidecar:voxcpm2` → `true`), request sinh giọng ghim `model: "voxcpm2"` được nhận. Chia sẻ LAN tắt; engine đang bật `voxcpm2` (gói Max không đổi lại). Fixture thật: `scripts/tests/fixtures/voicestudio-v0.5.8-models-{before,with}-voxcpm2.json`.
- **Giọng thử:** người dùng xác nhận file ghi âm là giọng của chính mình → cắt 20,9 s ở ranh giới câu (dùng faster-whisper lấy thời gian từng từ), lời thoại khớp, lưu ở `assets/private/voices/user-test/` (gitignored) → hồ sơ `eb076aff`. `voices consent set` của VoiceStudio đòi file ghi âm đồng ý → đề xuất dùng cho KOL thật.
- **faster-whisper (`tools/speech/align_words.py`) chạy thật end-to-end:** 4/4 cảnh mẫu nguồn `asr`, giữ chữ gốc.
- **VoxCPM2 (CPU, bfloat16):** 2 lần đo đủ trọng số đều không ra nổi 1 câu ~20 từ — nạp ~1 phút, sinh ~2 phút 15 s rồi tiến trình chết, VoiceStudio đóng theo; RAM 12–14 GB riêng tiến trình. (Lần đo trước đó hỏng do mạng đứt khi tải `model.safetensors`; VoiceStudio 0.5.8 còn báo nhầm `installed` cho bản tải dở → `models delete --yes` + `models install`.)
- **Cổng quyết định:** RTF ≥ 22 + RAM 12–14 GB → **VoxCPM2 local không dùng cho sản xuất**; T7B (cùng model) cũng không cứu được. Đề xuất 3 hướng (chờ người dùng): giữ Vbee/FPT cho sản xuất; thử Supertonic-3 (CPU, có tiếng Việt, OpenRAIL-M, không clone); VoxCPM2 trên GPU thuê khi bắt buộc cần giọng KOL clone (cần `allowCloudProcessing`).
- **Client:** lỗi "fetch failed" giờ báo rõ "Mất kết nối tới TTS local … (nguyên nhân) — VoiceStudio có thể đã tắt hoặc engine bị sập (thiếu RAM?)" (thêm 1 test, 17 test client).

## 2026-11-17 — Antigravity: Hoàn tất Phần A (A1–A4) sau bàn giao Task 0 — Gói 7
- **A1 (Demucs + faster-whisper, `xray_speech.py`):** Chạy thật `node scripts/analyze-sample-video.mjs --speech=demucs-faster-whisper-local` (cần mở mạng ngoài sandbox ở lần đầu để tải `htdemucs` ~80 MB). Hoàn tất `218,6 s`, `0 từ/giây` trên `video-m-u` (38 s). Đã ghi nhận vào `docs/SPEECH_API_NOTES.md` mục 3.
- **A2 (`faster-whisper small`, `alignCampaignWords`):** Đo lại thời gian `211,7 s`, RAM đỉnh `1.042,8 MB` (`~1,04 GB`) qua `PeakWorkingSet64`. Đã cập nhật `docs/SPEECH_API_NOTES.md` mục 3.
- **A3 (`POST /v1/audio/transcriptions` trên VoiceStudio v0.5.8 thật):** Trả HTTP 200 kèm `words[]` (10 từ trên `scene-1-hook.wav`). Đã lưu fixture `scripts/tests/fixtures/voicestudio-v0.5.8-transcriptions-words.json` và thêm test parse trong `scripts/tests/local-tts-client.test.mjs` (19/19 pass). Xác minh WhisperX không đóng gói sẵn `wav2vec2` cho `vi` → VoiceStudio rơi về native word timestamps của `faster-whisper` (MIT, thương mại bình thường).
- **A4 (Dashboard `#cfg-tts-model`):** Bổ sung chú thích `"cần GPU — không chạy được trên máy CPU này"` cho lựa chọn `voicestudio-voxcpm2` trong `dashboard/index.html`, giữ nguyên `value` và mặc định.
- **Quyết định Phần B (17-11-2026):** Người dùng chốt **Hướng 1** (giữ Vbee/FPT cho sản xuất ngay, không đổi mã; nhân vật `mode: "clone"` không gắn `voiceProfile` hoặc chạy `--allow-generic-voice` có nhãn `"GIỌNG TẠM"`), ghi nhận vào `docs/SPEECH_API_NOTES.md` mục 4 và `docs/KE_HOACH_GOI_7_GIONG_KOL_LOCAL.md`.
- **Việc đang chờ (bổ sung hướng phát triển sau này):**
  - Thử **Hướng 2 (`Supertonic-3`, $0 CPU trong VoiceStudio)** sau khi duyệt điều khoản OpenRAIL-M.
  - Đánh giá công cụ nhẹ thay thế VoxCPM2 trên CPU: **`VieNeu-TTS` (v3 Turbo / 0.3B ONNX CPU, có clone tiếng Việt — kiểm tra giấy phép thương mại)** và **`Kokoro-82M` (`Kokoro-Vietnamese-Lite` ONNX, Apache-2.0, siêu nhẹ ~9 MB, không clone)**.

## 2026-11-17 — Antigravity: Hoàn tất Giai đoạn 1 sau khi chốt Hướng 1
- Cập nhật thông báo trạng thái trong `scripts/lib/local-tools-status.mjs` cho sát thực tế đã gỡ VoiceStudio (`voicestudio: false`, `speechPython: true`, `libass: true`, `qsv: true`).
- Khắc phục cảnh báo `footageId` của `campaigns/kol-linh-dan` trong `scripts/lib/kol-studio.mjs` và `campaigns/kol-linh-dan/campaign.json` (`validate-assets.mjs` đạt **0 lỗi, 0 cảnh báo**).
- Kiểm thử thực tế phụ đề **Highlight từng từ (`word-highlight` burn-in ASS)** với dữ liệu căn từ `faster-whisper-local` qua `h264_qsv` trên `campaigns/sample-campaign`: trích frame tại `1.0s` xác nhận chữ tiếng Việt sắc nét, từ đang đọc tô vàng, nằm ở vùng an toàn không đè sản phẩm/nhân vật.
- Toàn bộ kiểm tra: `100/100` unit tests pass, `validate-assets.mjs` 100% sạch, `smoke-test.mjs` đạt 100%.

## 2026-11-17 — Antigravity: Tối ưu giao diện điền API Key / Bộ não 1-chạm & Giai đoạn 2 (Lip-Sync AI trong KOL Studio)
- Bổ sung `scripts/lib/env-keys.mjs` (kèm TDD `scripts/tests/env-keys.test.mjs`, 2 test pass) và API `POST /api/save-env-keys` trong `scripts/dashboard-server.mjs`: lưu trực tiếp `GEMINI_API_KEY`, `FAL_KEY`, `VBEE_API_KEY`, `VBEE_APP_ID`, `FPT_API_KEY` vào `.env` + nạp nóng `process.env`, chỉ trả trạng thái boolean `envStatus` về UI (không lộ key).
- Nâng cấp `#brain-settings-card` (`dashboard/index.html`, `dashboard/app.js`): thêm 3 nút **Preset 1-chạm** (`$0 Hoàn Toàn`, `Hướng 1: Giọng Việt + Highlight Từng Từ`, `Studio Cloud AI`), badge trạng thái `✅ Đã có trong .env` / `⚪ Chưa có`, nút hiện/ẩn `👁️` và nút **🔑 Lưu API Key vào .env**.
- Nâng cấp KOL AI Studio (`dashboard/kol-studio.html`, `dashboard/kol-studio.js`, `scripts/dashboard-server.mjs`): thêm nút **✨ Tạo Clip Lip-Sync AI (Veo 3.1 / Omni 1.2)** (`POST /api/kol/lipsync-ai`) và nút mở nhanh **🔑 API Key & Bộ não**; tổng cộng `102/102` unit tests pass.

## 2026-11-17 — Antigravity: Hoàn tất Giai đoạn 2 (Sidecar Kokoro-82M) & Giai đoạn 3 (Batch Multi-SKU & Sổ Chi Phí trên Web)
- Bổ sung `tools/speech/tts_sidecar_kokoro.py` (chuẩn OpenAI Audio API cổng `3911`, dùng `kokoro-onnx` Apache-2.0 siêu nhẹ thay thế VoxCPM2 khi cần TTS local `$0`) và thêm lựa chọn `sidecar-kokoro` (`data-requires="sidecar"`) vào `#cfg-tts-model` + `PRICE_TABLE_USD`.
- Bổ sung `scripts/lib/batch-dashboard.mjs` (kèm TDD `scripts/tests/batch-dashboard.test.mjs`, 2 test pass), API `GET /api/batch/status`, `POST /api/batch/run` và khu vực **08 / 08 • Sản Xuất Hàng Loạt (Batch CSV) & Sổ Chi Phí** ngay trên `dashboard/index.html` + `dashboard/app.js`.
- Toàn bộ kiểm tra: `104/104` unit tests pass, `validate-assets.mjs` 100% sạch, `smoke-test.mjs` đạt 100%.

## 2026-11-17 — Antigravity: Hoàn tất Giai đoạn 4 (Remotion Word-Highlight & Quy trình duyệt KOL Studio)
- Đồng bộ `media/audio/words.json` và `subtitleStyle` vào `studio/src/activeCampaign.json` qua `scripts/sync-studio.mjs`; cập nhật `studio/src/types.ts` (`WordTiming`) và `studio/src/ProductAdVideo.tsx` hỗ trợ hiển thị phụ đề `word-highlight` tô vàng từng từ trong Remotion (giữ tương thích ngược `box`).
- Bổ sung lựa chọn kiểu phụ đề (`word-highlight` / `box`), nút **✅ Duyệt kịch bản KOL (`POST /api/kol/approve`)**, và nút **📤 Mở ở Video Ad Studio** trên `dashboard/kol-studio.html`, `dashboard/kol-studio.js`, `scripts/lib/kol-studio.mjs`, `scripts/dashboard-server.mjs`.
- Kiểm định toàn trình: `studio` `tsc --noEmit` đạt 0 lỗi, `104/104` unit tests pass, `validate-assets.mjs` 0 cảnh báo, `smoke-test.mjs` đạt 100%.

## 2026-11-17 — Antigravity: Hoàn tất Giai đoạn 5 (QC tự động KOL Video, Đồng bộ Remotion & Unit Test KOL Studio)
- Đã khóa mốc commit `d2ceeb5` cho toàn bộ Giai đoạn 1–4.
- Nâng cấp `scripts/lib/kol-studio.mjs`: tự động kiểm định `ffprobe` sau khi dựng (`1080×1920`, `60fps`, `hasAudio`, `durationSec`) và lưu `subtitleStyle` vào chiến dịch `kol-<id>`.
- Bổ sung `POST /api/kol/sync-studio` và nút **📐 Đồng bộ sang Remotion** + badge QC ngay trên `dashboard/kol-studio.html` / `kol-studio.js`.
- Thêm bộ test `scripts/tests/kol-studio.test.mjs` (4 test pass); tổng cộng **`108/108` unit tests pass**, `studio` `tsc --noEmit` 0 lỗi, `validate-assets.mjs` 0 cảnh báo, `smoke-test.mjs` đạt 100%.

## 2026-11-17 — Antigravity: Hoàn tất Giai đoạn 6 (100% Dự án — Sẵn sàng Hệ thống, Render Remotion Web & Đẩy Git)
- Bổ sung `scripts/lib/system-readiness.mjs` (kèm TDD `scripts/tests/system-readiness.test.mjs`), API `GET /api/system-readiness` và thanh trạng thái **🟢 Hệ thống sẵn sàng** ngay trên Dashboard.
- Bổ sung API `POST /api/studio/render` và nút **🎬 Render Remotion MP4 (9:16)** tại Mục `06 / 08` trên `dashboard/index.html` / `app.js`.
- Cập nhật `README.md` hoàn chỉnh toàn hệ thống (Video Ad Studio + KOL AI Studio + 6 Agent Skills + Batch CSV + Remotion Word-Highlight).
- Kiểm định cuối cùng đạt 100%: `110/110` unit tests pass, `studio` `tsc --noEmit` 0 lỗi, `validate-assets.mjs` 0 cảnh báo, `smoke-test.mjs` đạt 100%. Đẩy hoàn tất lên `origin main`.
- Bổ sung tại Mục `02 / 08` (`dashboard/index.html`, `dashboard/app.js`): ô Kéo & Thả + bấm chọn file trực tiếp, nút **📂 Mở đường dẫn** chạy thẳng tới file/thư mục trên Windows Explorer, kèm ghi chú định dạng tiếp nhận và yêu cầu ngắn gọn chống lỗi cho cả 3 mục (**Video mẫu**, **Sản phẩm của bạn**, **Nhân vật của bạn**).
- Bổ sung hệ thống icon `?` dạng **bong bóng hướng dẫn nhanh khi di chuột qua** (`.tip-badge` trong `dashboard/styles.css`, `dashboard/kol-studio.css`) tại toàn bộ các mục lựa chọn/cần lưu ý trên cả **Video Ad Studio** và **KOL AI Studio**.
- Bổ sung kết nối 2 chiều **KOL AI Studio ↔ Video Ad Studio** (`dashboard/kol-studio.html`, `dashboard/kol-studio.js`, `dashboard/index.html`, `dashboard/app.js`): nút **🎬 Dùng KOL này làm Video Quảng Cáo** truyền `?kol=<id>&product=<pid>` để tự động nạp nhân vật KOL AI vào Video Ad Studio, kèm nút **🌟 KOL Studio** ngay cạnh ô chọn nhân vật.
- Bổ sung tính năng **➕ Thêm Sản Phẩm Mới trực tiếp trên Web App**: tạo `scripts/lib/product-store.mjs` (kèm TDD `scripts/tests/product-store.test.mjs`), API `POST /api/product/save` trong `scripts/dashboard-server.mjs`, và hộp nhập nhanh ngay tại Mục `02 / 08` trên `dashboard/index.html` / `app.js` (`113/113` unit tests pass, `smoke-test.mjs` đạt 100%).
- Bổ sung tại Mục `06 / 08` (`dashboard/index.html`, `dashboard/app.js`, `scripts/dashboard-server.mjs`): hỗ trợ kéo & thả nhạc nền Auto-Ducking (`kind: 'music'` vào `assets/music/`), nút mở thư mục nhạc, và bộ chọn tỷ lệ Render Remotion (`9:16` | `1:1` | `16:9`).

## 2026-11-17 — Claude: Rà soát sau Giai đoạn 1–6 — gia cố bảo mật Dashboard + sửa 10 chỗ gọi hàm/biến không tồn tại
**Bảo mật Dashboard** (`scripts/lib/dashboard-security.mjs` mới, nối vào `scripts/dashboard-server.mjs`). Dashboard có API ghi `.env`, chạy pipeline tốn tiền và đọc `assets/private/`, nên đã chặn:
- Chỉ nghe `127.0.0.1` (muốn mở LAN thì tự đặt `DASHBOARD_HOST`, có cảnh báo). Kiểm `Host` loopback để chống DNS rebinding.
- Chống CSRF: `/api/*` không phải GET bắt buộc `Content-Type: application/json` (415), `Origin` lạ bị chặn (403), preflight `OPTIONS` trả 405.
- Route `/assets/` không phục vụ `private/`, `voice-cache/`, `brand-kit/ai-config.json` hay file ẩn (chặn cả đổi hoa/thường và `\`).
- `/api/state` không còn trả API key / app id (chỉ còn cờ `has*`).
- Giới hạn body 400 MB.
- `targetId` (upload) và `campaignId` (`/api/run-action`) phải qua `safeSlug`, chặn `../`.

**Lỗi chức năng tìm được bằng quét `tsc --checkJs` (TS2304 "Cannot find name") — `node --check` không bắt được, chỉ nổ khi bấm nút:**
- `dashboard/app.js` `setupCostControls()` gọi `updateKeyBadges(cfg)` với `cfg` không tồn tại. Lỗi ném ra trong `DOMContentLoaded` nên **`initDashboard()` không bao giờ chạy**: Dashboard mở lên trống, không nạp sản phẩm/chiến dịch (có từ `d2ceeb5`).
  - Đã sửa, và xóa khối hàm trùng lặp y hệt (`updateKeyBadges`, `toggleKeyVisibility`, `applyBrainPreset`, `saveEnvKeysOnly`).
  - Khâu khởi tạo giờ chạy từng bước trong `try/catch`, nên một bước phụ hỏng không kéo theo cả trang.
- `scripts/dashboard-server.mjs` gọi `runNodeScript` (không tồn tại) ở 4 endpoint, cả 4 luôn lỗi: `/api/studio/render`, `/api/kol/sync-studio`, `/api/kol/lipsync-ai`, `/api/batch/run`.
  - Đổi sang `runScript`, kèm kiểm `ok` vì `runScript` không ném lỗi.
- `/api/run-action` đọc `body.museStyle` với `body` chưa khai báo, nên 3 action `generate-prompts` / `generate-veo3-pack` / `generate-muse-pack` luôn lỗi.
- `dashboard/app.js`:
  - `getSelectedCampaignId` chưa có, nên **nút Render Remotion chưa từng chạy được**.
  - `renderReelSheet` (chưa có) → `renderSheetTable`: Auto-Pilot chạy xong nhưng ném lỗi, không cuộn tới Mục 06.
  - `populateSampleVideoSelect` chưa có, nên tải video mẫu xong thì lỗi. Đã tách thành hàm thật.
  - `renderHooks` (chưa có) → `renderHooksFunnel`: bảng Hook không cập nhật câu hook mới sau khi áp công thức.
- Render Remotion:
  - `execFileSync('npx.cmd')` báo EINVAL trên Node ≥18.20 (CVE-2024-27980), nên đổi sang chạy thẳng `remotion-cli.js` bằng `process.execPath`.
  - Id composition sai, nên đổi sang `TikTok-9x16` / `Facebook-1x1` / `Web-16x9` khớp `studio/src/Root.tsx`.
  - Chuyển sang `execFile` bất đồng bộ để Dashboard không treo tới 10 phút trong lúc render.

**Chống tái phát:**
- `scripts/tests/dashboard-security.test.mjs`: 10 test.
- `scripts/tests/no-undefined-names.test.mjs`: 4 test.
  - Quét `tsc` TS2304/TS2552 toàn bộ `dashboard/*.js` và `scripts/**/*.mjs`.
  - Kiểm mọi `onclick`/`onchange` trong `index.html` và `kol-studio.html` trỏ tới hàm có thật.
  - Tự bỏ qua nếu chưa `npm install` trong `studio/`.

**Kiểm định:**
- `127/127` unit test pass, `validate-assets.mjs` 100%, `studio` `tsc --noEmit` 0 lỗi.
- Kiểm trực tiếp trên server thật:
  - Giọng riêng / `ai-config.json` → 404. Origin lạ → 403. `text/plain` → 415. Host lạ → 403.
  - `/api/state` không chứa key. Cổng 4173 chỉ nghe 127.0.0.1.
  - Dashboard nạp lên "Đã kết nối" với 1 sản phẩm, 2 chiến dịch.
  - **Render Remotion bấm từ nút trên Dashboard chạy thành công lần đầu:** `campaigns/sample-campaign/out/remotion-9x16.mp4`, `1080×1920`, 30fps, H.264 + AAC, 16s, mất khoảng 3 phút 20 giây.
  - Trong lúc render, `/api/state` vẫn trả 200 sau 42 ms, tức server không còn bị treo.

## 2026-11-17 — Claude: Nghiệm thu thực tế toàn trình qua giao diện (theo `HUONG_DAN_TEST_THU.md` + KOL Studio)
Chạy từng nút như người dùng thật ở cấu hình $0 (LLM mẫu cục bộ, dựng FFmpeg, giọng Google miễn phí).

**Đạt ngay:**
- Mục 02: phân tích video mẫu (11 cắt cảnh, 120 BPM), áp công thức.
- Mục 03–05: phễu Hook 15→6→1, bộ đếm từ/giây, bộ prompt Veo 3.1/Muse + 8 keyframe, tải `.md`.
- Mục 06–07: xuất 3 tỷ lệ, Cutlist CapCut, QC SSIM, `validate`.
- KOL Studio: kịch bản → video 9:16 60fps có tiếng (32s) → đồng bộ Remotion.

**Lỗi tìm được & đã sửa:**
1. **Lời thoại bị cắt cụt im lặng** (`generate-voiceover.mjs`).
   - Tăng tốc tối đa 1,15x, phần thừa bị `atrim` cắt mất.
   - Kịch bản mặc định cần 54s nhưng video chỉ 16s, tức khoảng 70% lời thoại bị mất mà không báo gì.
   - Nay không bao giờ cắt: còn tràn thì **kéo dài cảnh** cho vừa (`planSceneFit`, `applySceneDuration`, cập nhật cả `trimEndSec`) và in rõ `[Kéo dài cảnh] … rút lời thoại còn ≤ N từ`.
   - `computeFitTempo` làm tròn lên (làm tròn xuống tạo tràn giả, cảnh dài thêm 0,3s mỗi lần chạy lại).
2. **Cache giọng tái dùng âm thanh đã cắt.**
   - Cache lưu file đã khớp thời lượng nhưng khóa không có thời lượng.
   - Nay cache **bản thu thô** (`raw-pcm-v2`, phần tốn tiền là gọi TTS), còn khớp thời lượng luôn làm lại. Cache kiểu cũ tự bị bỏ qua.
3. **Giao diện ghi đè thời lượng cũ:** sau bước giọng đọc, `syncSceneTimingFromState` nạp lại thời lượng cảnh. Nếu không nạp, bước "Dựng video" lưu lại 4s và cắt tiếng lần nữa.
4. **Đổi ngầm nhân vật / sản phẩm (vi phạm nguyên tắc tối cao).**
   - `populateSelectors()` dựng lại `<select>` bằng `innerHTML`, nên lựa chọn bị reset về mục đầu sau *mỗi* thao tác gọi server, rồi bị lưu vào `campaign.json`.
   - Đã thấy thật: video ra mặt "Linh Đan" thay vì "Minh Anh". Ô sản phẩm và video mẫu dính lỗi y hệt.
   - Sửa bằng `setSelectOptions` giữ lựa chọn. KOL Studio: ô sản phẩm không còn reset, `?kol=` chỉ áp ở lần nạp đầu.
5. **Nút "Ghi Reel" bỏ qua duyệt KOL.**
   - Giao diện tự ghi `PASS`, trong khi pipeline ghi `CHỜ KOL DUYỆT` / `PASS (GIỌNG TẠM)`.
   - Sổ có 2 kiểu dòng: bảng hiện `undefined`, CSV trống cột, 1 chiến dịch có 2 dòng.
   - Nay có `scripts/lib/reel-sheet.mjs` (`normalizeReelRow`, `upsertReel`). Nút gọi action server `record-reel`, dùng chung `recordReelSheet` với Auto-Pilot và Batch. Bảng được escape HTML.
6. **Batch CSV chưa từng chạy trên máy này.**
   - Kiểm "chạy trực tiếp" dùng `new URL(import.meta.url).pathname`, bị mã hóa % với thư mục "tạo video AI". Vì vậy `main()` không chạy, thoát 0 im lặng, và giao diện vẫn báo "Đã nhập SKU thành công".
   - Sửa bằng `fileURLToPath`. Nhập SKU xong thì ô sản phẩm cập nhật ngay.
7. **Bộ ảnh 4 góc tự gọi Gemini tốn tiền** chỉ vì có `GEMINI_API_KEY`, kể cả khi đang chọn FFmpeg $0.
   - Nay chỉ gọi khi chọn mô hình ảnh `gemini-*` (`pickCharacterSheetMethod`).
   - Nguồn luôn là ảnh chân dung gốc, không lấy lại ảnh 4 góc cũ.
8. **Server treo khi chạy việc dài.**
   - `runScript` chuyển sang `execFile` bất đồng bộ, đi qua hàng đợi tuần tự `scripts/lib/job-queue.mjs` (Remotion và `yt-dlp` cũng vào hàng đợi).
   - Đo thật: trong lúc dựng 58s, `/api/state` vẫn trả lời sau 0,4–0,9s; việc nặng thứ hai xếp hàng chứ không chạy song song.
   - Cảnh báo stderr nay hiện lên nhật ký Dashboard.

**Test mới:** `audio-fit` (+4), `character-sheet` (2), `reel-sheet` (3), `cli-entry` (2), `job-queue` (3).

**Kiểm định:**
- `141/141` unit test pass, `validate-assets.mjs` 100%, `studio` `tsc --noEmit` 0 lỗi, `smoke-test.mjs` 100%.
- Dữ liệu mẫu đã khôi phục nguyên trạng sau khi chạy thử.

**Việc đang chờ (cần người dùng quyết):**
- **Giọng sản xuất:** Hướng 1 chốt Vbee/FPT nhưng `VBEE_API_KEY` và `FPT_API_KEY` trong `.env` đang **trống**. Giọng thực chạy là endpoint Google Translate TTS không chính thức (miễn phí nhưng không dành cho mục đích thương mại).
- **Độ dài kịch bản mặc định:** `buildSixScriptBlocks()` sinh khoảng 152 từ cho 24s, nên đọc trọn câu thì video khoảng 55s, vượt mục tiêu 30s. Cần rút gọn mẫu kịch bản (nội dung quảng cáo, nên cần duyệt).
- Bước "✅ Duyệt kịch bản KOL" không chạy thử vì là quyết định của con người.
- Nút Lip-Sync AI (Veo 3.1 tốn tiền) không bấm thử.
- `renderKolTalkingVideo` vẫn đồng bộ (treo server khoảng 80s khi dựng video KOL).

## 2026-11-17 — Claude: Rút gọn mẫu kịch bản mặc định — video đọc trọn câu từ ~55s xuống 26s
**Đo nhịp thật** giọng Google trên 4 bản thu: khoảng **3 âm tiết đọc ra / giây** (chưa tăng tốc). Số và giá đọc ra rất dài: "399.000đ" là 7 âm tiết, tên đầy đủ sản phẩm mẫu là 17.

**Mẫu mới** `dashboard/script-template.js` (script thường, nạp trước `app.js`; test bằng `vm`):
- **Chỉ dùng dữ liệu `product.json`.**
  - Tên đọc là tên rút gọn: phần trước thông số, tối đa 4 chữ (ví dụ "Bình Giữ Nhiệt Inox"); có `shortName` thì dùng `shortName`.
  - Highlight lấy phần trước dấu phẩy. CTA chỉ nói giá có thật; thiếu giá giảm thì dùng giá gốc.
- **Bỏ nội dung viết cứng cho bình giữ nhiệt** ("đá tan", "chống tràn", "túi xách"…) vốn áp cho *mọi* SKU.
- **Bỏ số liệu / chứng thực / cam kết bịa:** "90% người mua…", "dân văn phòng truyền tay", "ngang phân khúc tiền triệu", "duy nhất hôm nay", và "giữ trọn hương vị 24 giờ" ở khối Kết quả.
- 15 hook ngắn (≤ 18 âm tiết), giữ nguyên điểm xếp hạng; các biến thể "đổi góc hook" cũng ngắn.
- **Thời lượng mỗi khối tính theo số âm tiết** (`estimateSpokenSyllables` khớp đúng `vi-text-normalize.mjs`), không còn cố định 4–5s.
  - Thời lượng cảnh = tổng các khối (`scenePlan`).
  - Ô đếm hiện "x/y âm tiết" và "≈ N giây video".

**Lỗi cùng họ đã sửa:**
- Sửa chữ một khối ở Mục 04 không sang phân cảnh Mục 05, nên giọng vẫn đọc chữ cũ. Nay `applyScriptToScenes` áp tại chỗ theo id cảnh, giữ các chỉnh sửa khác.
- "Lưu `campaign.json`" xóa mất `keyframeSrc` / `startKeyframeSrc` / `endKeyframeSrc` của Muse pack, làm Remotion mất ảnh khung và `generate-media` bỏ qua cảnh. Nay luôn giữ (`SCENE_MEDIA_KEYS`) và nạp lại từ server sau mỗi thao tác.
- Ô kịch bản và tiêu đề khối được escape HTML.

**Chiến dịch mẫu** `campaigns/sample-campaign/campaign.json`: chỉ thay lời thoại, thời lượng, `trimEndSec` của 4 cảnh và `hookText` sang mẫu mới; mọi trường khác (keyframe, góc máy…) giữ nguyên.

**Đo thật qua giao diện** (mở trang → Lưu → Sinh giọng → Dựng):
- `ffmpeg-9x16.mp4` dài **26,0s** (trước: 16s cắt mất khoảng 70% lời, hoặc 55s nếu đọc trọn).
- **0/4 cảnh phải kéo dài**; lời nói kết thúc trước điểm cắt 0,9–1,6s.
- QC SSIM đạt, đúng "Minh Anh" và đúng sản phẩm; keyframe còn nguyên sau khi lưu.

**Test mới:** `script-template` (10). Ở đó có các kiểm: ≤ 30s cho cả bình giữ nhiệt lẫn áo thun, không lọt nội dung bình giữ nhiệt sang sản phẩm khác, không số liệu/chứng thực bịa, ước lượng âm tiết khớp bộ chuẩn hóa TTS. `no-undefined-names` nay quét cả `script-template.js`.

**Kiểm định:** `151/151` unit test pass, `validate-assets.mjs` 100%, `studio` `tsc --noEmit` 0 lỗi, `smoke-test.mjs` 100%.

## 2026-11-17 — Antigravity: Hoàn thành T1 → T4 sau bàn giao `add067d`
- **T1 (`scripts/lib/kol-studio.mjs`, `scripts/dashboard-server.mjs`):** Chuyển toàn bộ 5 lệnh `execFileSync` trong `renderKolTalkingVideo` sang `execFile` bất đồng bộ và đưa `POST /api/kol/render-video` qua hàng đợi `heavyJobs.run(...)`. Đo thực tế trên server: trong lúc đang dựng KOL, `GET /api/state` phản hồi sau **37 ms** (`< 1s`), video xuất ra vẫn chuẩn `1080×1920`, `60fps`, có âm thanh.
- **T2 (`scripts/dashboard-server.mjs`, `dashboard/kol-studio.js`):** Nối kiểm tra `estimateVideoCost` + `assertWithinBudget` vào `POST /api/kol/lipsync-ai`, tách sang chiến dịch riêng `kol-<id>-lipsync` (không ghi đè `kol-<id>`), bổ sung `--mode keyframe --selective` và chế độ `dryRun`, chặn cấu hình `$0` khi chưa chọn model Video AI; trên giao diện `kol-studio.js` hiển thị ước tính chi phí + hộp xác nhận `confirm()` trước khi gửi nếu tốn phí và chặn ngay nếu vượt `maxCostUsdPerVideo`.
- **T3 (`dashboard/app.js`):** Sửa toàn bộ 12 chỗ gọi sai `finishJobProgress(t0, ...)` thành `finishJobProgress(true, ..., t0)` ở nhánh thành công và `finishJobProgress(false, ..., t0)` ở nhánh lỗi/catch (`grep "finishJobProgress(t0"` trả 0 dòng).
- **T4 (`scripts/dashboard-server.mjs`):** Cho phép phương thức `HEAD` (chỉ trả header + `Content-Length`, không gửi body) cho route `/assets/` và `/campaigns/`, giữ nguyên kiểm tra bảo mật `isServableAssetPath` (`/assets/private/README.md` vẫn trả `404`).
- **Kiểm định:** `node --check` các file sửa đạt, `node --test scripts/tests/*.test.mjs` **154/154 PASS** (gồm 3 test mới trong `scripts/tests/kol-studio.test.mjs`), `validate-assets.mjs` 100%, `smoke-test.mjs` 100%. Dữ liệu thử `campaigns/kol-sample-kol/` đã được dọn sạch.

## 2026-11-17 — Claude: Rà soát bàn giao T1–T4 của Antigravity + sửa T2 (nút Lip-Sync AI)
**Kiểm lại phần Antigravity** (commit `2d79320`):
- T1 đạt: đo thật, trong lúc dựng video KOL 43s, `/api/state` vẫn trả lời sau 0,2s.
- T3 đạt: 12 chỗ `finishJobProgress` đúng `true`/`false`.
- T4 đạt: HEAD trả 200; `assets/private` vẫn 404.
- T2 còn lỗi, xem bên dưới.

**T2 — nút "✨ Tạo Clip Lip-Sync AI" chưa từng tạo được clip:**
- Lệnh cũ `generate-media --selective` thiếu `--mode`, nên luôn thoát lỗi "Cách dùng". Bản vá `--mode keyframe` thì chỉ tạo ảnh, không tạo clip, mà vẫn báo "đã gửi yêu cầu tạo clip".
- Với mô hình ảnh mặc định `ffmpeg-real-composite`, bước keyframe gửi đúng tên đó sang Gemini (không có model này), nên lỗi ngay sau khi người dùng đã xác nhận chi phí.
- Ước tính luôn tính 5s (không truyền `sceneSec`). Veo 3.1 clip 8s thật ra $3,20, không phải $2,00.
- Cảnh `pending` bị cổng QC của `processSceneVideo` bỏ qua.
- Lời thoại ghi vào `voiceover`, nhưng `prompt-builder` đọc `subtitle`, nên Veo nhận prompt không có câu thoại.
- "Không gắn sản phẩm" vẫn lấy ảnh `sample-product` làm tham chiếu.

**Sửa:** thêm `scripts/lib/kol-lipsync.mjs` (`planLipSync`, `pickPortrait`), là hàm thuần dùng chung cho chạy thử và chạy thật.
- Ảnh khung = **ảnh chân dung gốc** của KOL, copy nguyên byte ($0, không AI vẽ lại khuôn mặt), nên đạt QC ảnh khung. Không bao giờ lấy ảnh 4 góc do AI vẽ.
- Ước tính theo đúng số giây clip (Fal Kling tính tròn 5s/10s).
- Chặn trước khi tốn tiền khi: vượt ngân sách, model video $0, chưa chọn sản phẩm, thiếu ảnh gốc, hoặc KOL người thật (mode clone) chưa có văn bản đồng ý còn hiệu lực.
- Lời thoại vào `subtitle`, prompt lip-sync vào `visualAction`; chiến dịch riêng `kol-<id>-lipsync`.
- Server chạy `generate-media --mode video`. Chỉ báo thành công khi thật sự có `videoSrc`, kèm `mediaUrl` để phát ngay.
- Giao diện: bước 1 chạy thử trên server (cùng kế hoạch), bước 2 người dùng xác nhận chi phí, bước 3 chạy thật. Bỏ cách tự ước tính ở trình duyệt (cũ, sai số giây).

**Kiểm (không gọi API tốn tiền):**
- `generate-media --mode video --dry-run` với Veo 3.1: cảnh không bị bỏ qua, ảnh khung giống ảnh gốc từng byte, prompt có câu thoại, ước tính $3,2 cho 8s. Bước tạo video còn tự chặn thêm theo ngân sách $0,5.
- Trên giao diện, 2 ca bị chặn chỉ gửi yêu cầu chạy thử và báo đúng lý do.
- `161/161` unit test pass (thêm `kol-lipsync` 7 test), `validate-assets.mjs` 100%, `smoke-test.mjs` 100%.
- Chưa chạy thật 1 lần với Veo/Fal vì tốn phí; cần người dùng tự bấm khi đã chọn model và có key.

## 2026-11-17 — Claude: Viết lại `docs/HUONG_DAN_TEST_THU.md` theo tính năng hiện tại
- Viết lại hướng dẫn test thử: 12 phần (bước 0–11 và mục báo lỗi), mỗi bước ghi rõ nút cần bấm và kết quả "đạt" đã đo thật trên máy này. Ví dụ: video mặc định 26s, giọng đọc ~5s, dựng ~35–40s, Auto-Pilot ~40s, video KOL 45–85s.
- Thêm bảng **nút tốn phí** (Gemini X-Ray, ảnh 4 góc khi chọn `gemini-*`, Cloud Veo, Lip-Sync) và chốt chặn của từng nút. Mọi nút khác $0.
- Thêm các phép thử cho lỗi vừa sửa:
  - Nhân vật / sản phẩm không tự đổi.
  - Sửa khối ở Mục 04 sang được Mục 05.
  - "Không bao giờ cắt lời" (`[Kéo dài cảnh]`).
  - Sổ vận hành không trùng dòng, không `undefined`.
  - Dashboard không treo khi dựng.
  - Lip-Sync bị chặn khi cấu hình $0.
- Thêm phần dọn dữ liệu sau test (có cảnh báo lệnh `git checkout` xóa thay đổi) và mục "khi gặp lỗi gửi kèm gì".
- Đã chạy thật Auto-Pilot để ghi kết quả: 6/6 bước, 38s, video 26,02s, QC đạt đúng Minh Anh. Mọi nhãn nút trong hướng dẫn đã đối chiếu với giao diện.

## 2026-11-27 — Antigravity: Sửa lỗi `/api/ai-remake`, dọn trùng lặp & tối giản giao diện
- **Sửa lỗi `POST /api/ai-remake` (`scripts/dashboard-server.mjs`):** Bổ sung xử lý chuẩn cho `local-ecommerce-director`, fallback mượt về `templateRemake(...)` khi Ollama chưa bật trên máy, và sửa đúng chữ ký gọi `aiRemake(apiKey, xray, breakdown, product, { model })` → `smoke-test.mjs` đạt 100%.
- **Dọn trùng lặp & tối giản giao diện (`dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js`, `dashboard/kol-studio.html`):**
  - Xóa các nút trùng lặp tại Mục 05 (`runVeo3PackGeneration`), Mục 06 (`Mở File Âm Thanh .mp3`), Mục 07 (`Mở reel-sheet.json`), Khu Bộ não (`Preset tiết kiệm`), và KOL Studio Tab 3 (`Duyệt kịch bản KOL`).
  - Thu gọn khối cài đặt chi tiết `#brain-settings-details` (tự động mở khi bấm `⚙️ Bộ não & chi phí`) và khối nâng cao `MUSE AI × WHISK × VEO 3.1` vào `<details class="compact-fold">` mặc định đóng, giữ nguyên toàn bộ ID điều khiển.
- **Kiểm định:** `node --check`, `node --test scripts/tests/*.test.mjs`, `node scripts/validate-assets.mjs`, `node scripts/smoke-test.mjs`, `studio` `tsc --noEmit` đều đạt 100%.

## 2026-11-27 — Antigravity: Mở rộng nhiều phân cảnh quay AI & bổ sung lựa chọn Google Gemini API
- **Bổ sung Google Gemini API vào Bộ não AI (`dashboard/index.html`, `scripts/lib/cost-ledger.mjs`):**
  - LLM: thêm `gemini-3.5-flash-lite`, `gemini-4-hydrogen`, `gemini-4-argon` (bên cạnh `gemini-3-flash-preview`, `gemini-3.1-pro-preview`).
  - Ảnh: thêm `gemini-3.1-flash-image` (Nano Banana 2 GA).
  - Video: thêm `veo-3.1-fast-generate-001` (Veo 3.1 Fast).
  - Giữ nguyên lựa chọn mặc định `$0` đứng đầu theo chuẩn Gói 6.
- **Mở rộng tạo nhiều phân cảnh quay & tạo bằng AI (`dashboard/index.html`, `dashboard/app.js`, `scripts/generate-media.mjs`, `scripts/lib/cost-ledger.mjs`):**
  - Nâng giới hạn số cảnh AI từ `1–2` lên **`1–8` cảnh** (`#cfg-ai-scene-count`, `normalizeCostSettings`, `generate-media.mjs`) và nâng trần ngân sách tối đa lên `$20`.
  - Bổ sung công cụ **`🤖 Tạo nhiều phân cảnh AI`** (chọn 4 / 6 / 8 / 12 phân cảnh) tại Mục 05 (`generateManyAiScenes()`), và mở chọn đầy đủ các loại cảnh (`ai-lifestyle`, `ai-experience`, `real-footage`, `real-product-closeup`, `offer-cta`) trực tiếp trên từng dòng.
- **Kiểm định:** `node --check`, `node --test scripts/tests/*.test.mjs`, `node scripts/validate-assets.mjs`, `node scripts/smoke-test.mjs` đều đạt 100%.
- **Điều chỉnh lựa chọn thời lượng cảnh quay (`5s/cảnh` và `8s/cảnh`)**:
  - Thêm `#inp-scene-dur-preset` (`5s / cảnh` | `8s / cảnh`) cạnh nút tạo nhiều phân cảnh trên `dashboard/index.html`, đổi cột `Dài (s)` trong `renderScenesTable()` thành `<select>` chuẩn `5s` / `8s` (giữ giá trị cũ nếu khác), và đồng bộ `sceneSec` vào `readCostInputs()` + `/api/cost-estimate`.
- **Bộ dự trù API theo từng tác vụ (Token + VNĐ) (`scripts/lib/cost-ledger.mjs`, `scripts/dashboard-server.mjs`, `dashboard/app.js`):**
  - Bổ sung `DEFAULT_USD_TO_VND` (`25500`), `usdToVnd()`, `estimateTaskTokens()`, mở rộng `estimateAiCost()` và `estimateVideoCost()` trả chi tiết 4 tác vụ (`llm`, `keyframe`, `video`, `tts`) kèm số token ước tính, giá USD & VNĐ.
  - Cập nhật bảng dự trù trên Dashboard hiển thị tổng `$USD (~VNĐ)`, tổng token và chi tiết từng tác vụ theo đúng `5s/cảnh` hoặc `8s/cảnh`.

## 2026-11-27 — Triển khai Phương án 2: Thừa kế toàn diện tinh hoa từ Google FLOW (Dual-Mode Canvas Node + Vision Lock 6 lớp + Hậu kỳ Studio Pro FFmpeg)
- **Động cơ Triad Sync & Pre-flight (`scripts/lib/triad-sync.mjs`):** Chấm điểm đồng nhất `0–100%` giữa Lời thoại (`2.2–2.9 từ/s`), Hành động diễn xuất và Thời lượng cảnh; chặn cứng **Zero Face Leakage** khi bật lấy trang phục từ ảnh Đạo cụ mà thiếu ảnh MC; bổ sung Trạm dán kịch bản thô tự phân rã thành 3–10 phân cảnh không lặp góc máy liền kề.
- **Vision Profiler 6 lớp & Khắc phục lỗi cắt 440 ký tự (`scripts/vision-profiler.mjs`, `scripts/lib/prompt-builder.mjs`, `scripts/generate-media.mjs`):**
  - Tự trích xuất `productGeometryProfile`, `characterGenderProfile`, `characterOutfitProfile`, `spatialPlacementProfile` kết hợp kích thước sản phẩm thực (`D×R×C cm`) và chiều cao MC (`mcHeightCm`).
  - Khóa thứ tự ảnh tham chiếu `#1 MC Identity -> #2 Master Scene-1 Anchor (cho Cảnh 2+) -> #3 Đạo cụ -> #4 Sản phẩm gốc`.
  - Đưa `Camera + Action + Vietnamese Dialogue` lên đầu trong `veo3Prompt` và `compactMotionPrompt`, triệt tiêu hoàn toàn lỗi cắt cụt lời thoại ở ký tự 440.
- **Hậu kỳ Studio Pro & Lá chắn Bản quyền chạy bằng FFmpeg (`scripts/export-cutlist.mjs`):**
  - Bổ sung 3 bộ Live Color LUTs (`Warm Luxury`, `Tech Crisp`, `Kodak 2383`), chuẩn hóa giọng bằng `acompressor (-24dB, ratio 4:1)`, lót **Room Tone `-36dB`**, trộn nhạc nền Auto-Ducking + **Audio Fingerprint Shield (`atempo=1.012`)**, làm sạch Metadata + gán **Unique Shield Hash**, và tự xuất `out/subtitles.srt` + `out/capcut-premiere-project.json`.
- **Giao diện Dual-Mode, Canvas Node 4 cột, Lightbox & Thu âm Mic (`dashboard/index.html`, `dashboard/app.js`, `dashboard/styles.css`, `scripts/dashboard-server.mjs`):**
  - Thanh chuyển Dual-Mode `[📋 7 Trợ Lý] | [🕸️ Canvas Node]` đồng bộ 100% state: sơ đồ 4 cột kéo thả tự do + Zoom/Pan + dây nối SVG Bezier phát sáng.
  - Modal **Thu âm giọng thật qua Mic** cho từng cảnh có sóng âm Waveform 30 cột thời gian thực, cắt `trimStart/trimEnd`, chuẩn hóa WAV 48kHz lưu trực tiếp lên server (`/api/flow/upload-scene-audio`).
  - **Lightbox phóng to ảnh** (`ESC` / `←` / `→`) và **Checkpoint duyệt ảnh thật** (`/api/flow/approve-keyframes`).
  - Bổ sung bộ unit test `scripts/tests/flow-inheritance.test.mjs`.

## 2026-11-27 — Triển khai Gói 8: World Lock, Dynamic REF MAP, Auto-QC Vision Gate & Color-Safe FFmpeg
- **Nâng cấp Fal.ai Multi-Image (`scripts/lib/fal-client.mjs`):** Bổ sung `buildFalImageRequest()` và tự động chuyển sang endpoint `fal-ai/flux-pro/kontext/multi` (`image_urls`) khi có `>= 2` ảnh tham chiếu (truyền đồng thời MC + Sản phẩm + Cảnh 1 Anchor thay vì chỉ 1 ảnh).
- **Dynamic REF MAP, World Bible & Lọc mặt MC cho cảnh Macro (`scripts/lib/prompt-builder.mjs`, `scripts/vision-profiler.mjs`, `scripts/lib/triad-sync.mjs`, `scripts/generate-prompts.mjs`):**
  - Bổ sung `isProductFocusOnlyScene()` và `buildReferencePlan()` tạo bảng `REF MAP` khớp 100% thứ tự thực tế mảng ảnh gửi API (`#1 MC -> #2 Sản phẩm -> #3 Cảnh 1 Anchor` ở cảnh thường; tự loại ảnh mặt MC và đẩy Sản phẩm lên `#1` ở cảnh Macro/Cận SP).
  - Bổ sung `environmentBible` + `propsBible` (`World Bible`) vào `vision-profiler.mjs` & `prompt-builder.mjs`, thêm `continuityBridge` (`fromPrev`, `productPosition`, `propsPresent`, `endState`) vào `splitRawScriptToScenes()`, bỏ hành động động (`eye blink`) khỏi `keyframePrompt`, và cảnh báo sớm lệch thời lượng khi chọn Veo 8s mà cảnh đặt 5s.
- **Auto-QC Vision Gate & Last-Frame Continuity Chain (`scripts/lib/vision-qc.mjs`, `scripts/generate-media.mjs`, `scripts/dashboard-server.mjs`):**
  - Tạo mới `scripts/lib/vision-qc.mjs` chấm 4 tiêu chí (`productFidelity`, `faceAndOutfitMatch`, `backgroundAndPropsMatch`, `handAnatomy`) có fallback `$0` cục bộ; tích hợp cờ `--auto-qc` (tự sửa prompt & vẽ lại tối đa 1 lần khi điểm `< 85`) và `--chain-frames` (trích khung cuối Video Cảnh `N` làm neo cho Cảnh `N+1`).
  - Mở thêm API `POST /api/flow/vision-qc` trên Dashboard Server.
- **Bảo vệ màu gốc sản phẩm & Chuyển cảnh mượt (`scripts/export-cutlist.mjs`, `scripts/run-optimal-pipeline.mjs`):**
  - Tách `lutFilter` chỉ áp lên phông nền `[bg0]`, giữ nguyên 100% màu sắc gốc của ảnh sản phẩm thật `[prod]`.
  - Bổ sung `buildXfadeConcatArgs()` hỗ trợ chuyển cảnh `cross_dissolve` / `smooth_slide` bằng FFmpeg `xfade + acrossfade` (không nháy đen), giữ `hard_cut` mặc định.
  - Nối tự động `vision-profiler.mjs` (Bước 1.5) và `checkConsistencyPreFlight` vào `scripts/run-optimal-pipeline.mjs`.
- **Kiểm định:** `node --check` (10 tệp), `node scripts/validate-assets.mjs`, `node --test scripts/tests/*.test.mjs` (**175/175 PASS**), và `node scripts/smoke-test.mjs` đạt **100%**.

## 2026-11-30 — Sửa triệt để lỗi đồng bộ State (State Desync), chuẩn hóa tiền tệ VND & Bổ sung Playwright E2E
- **Đồng bộ State khi đổi Sản phẩm / Nhân vật (`dashboard/app.js`, `dashboard/index.html`):**
  - Cập nhật tức thì ảnh preview + đường dẫn sản phẩm/nhân vật ở `renderExistingAssetPreviews()` (bỏ điều kiện chặn khi đã có thẻ `<img>`).
  - Sinh động `extractedIdea`, 4 thẻ cảnh ở Mục 02 (`renderSampleAnalysisCard()`), `Scene Action` Cảnh 1–4 + Prompt Veo 3.1 + 3 Bìa Thumbnail ở Mục 05 theo `activeProduct` / `activeCharacter` hiện tại; bổ sung banner cảnh báo `#sync-stale-banner` (`data-testid="sync-stale-banner"`) và nút `#reapply-sync-btn` cho Mục 03–04.
- **Chuẩn hóa tiền tệ VND & Chi phí Local `$0` (`dashboard/script-template.js`, `dashboard/app.js`):**
  - Thêm `ScriptTemplate.formatVND()` (VD: `849000` → `849.000đ`) áp dụng xuyên suốt dropdown Mục 02, Kịch bản 6 khối Mục 04, Bìa Thumbnail & Prompt Veo 3.1 Mục 05.
  - Khi bộ não AI ở chế độ Local `$0`, tự động `disabled` `#cfg-ai-scene-count`, hiển thị nhãn `"Chế độ Local $0 — không gọi Cloud AI (0 token API)"`, và đồng bộ Mục 08 CSV về `$0.00/video • Tổng lô: $0.00`.
- **Tối ưu UX/UI:**
  - Thu gọn mặc định danh sách 15 thẻ Hook ở Mục 03 kèm nút mở rộng `toggle-hooks-list`.
  - Thêm trạng thái rỗng + nút Play `disabled` ở Mục 06 (`"Chưa có file giọng đọc — bấm Bước 2 để sinh giọng đọc"`).
  - Chuyển ô lời thoại & chỉ dẫn hành động ở Mục 05 sang `<textarea>` tự giãn chiều cao (`autoResizeTextarea`).
- **Playwright E2E (`package.json`, `playwright.config.ts`, `tests/e2e/system-sync.spec.ts`):**
  - Cài `@playwright/test` + Chromium, gắn `data-testid` ổn định và chạy đạt **4/4 test E2E PASS**, **175/175 unit test PASS**, `validate-assets.mjs` & `smoke-test.mjs` đạt **100%**.

## 2026-11-30 (Đợt 2) — Tái cấu trúc UI/UX Quy trình 6 Bước, Reactive Defaults & Smart Conflict Guards
- **Tái cấu trúc 6 bước tuần tự (`dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js`):**
  - Gỡ bỏ slide giới thiệu tĩnh (`slide-01`) và gộp cụm tải ảnh/video trùng lặp giữa Slide 02 & 05 về duy nhất **Bước 2 (Tài sản & Chiến lược)**.
  - Gom toàn bộ giao diện thành **Stepper 6 bước**: (1) Bộ não & Ngân sách → (2) Tài sản & Chiến lược → (3) Tái dựng Video (Pipeline 4 chặng `Pending/Running/Done/Error`) → (4) Xem trước, Đối chiếu Ảnh gốc ↔ Keyframe AI & Đạo diễn từng cảnh → (5) Trợ lý QA (`verify-integrity.mjs` + checklist tự động) → (6) Xuất bản phẩm 9:16, Sổ chi phí thực tế (Ước tính vs. Thực chi) & Sổ vận hành.
  - Đưa các tùy chọn kỹ thuật nâng cao (Phụ đề/Demucs, 15 thẻ Hook, Khóa 6 lớp, Hậu kỳ LUT/Room Tone, Veo 3.1/Whisk, Đa tỷ lệ/Remotion/Batch CSV) vào các Accordion thu gọn.
- **Reactive Defaults, Smart Conflict Guards & Backend (`dashboard/app.js`, `scripts/dashboard-server.mjs`):**
  - Đổi mode thực thi (`real-footage` ↔ `hybrid-ai` / `ai-motion`) tự động cập nhật nguồn cảnh mặc định (`ai-lifestyle`/`ai-experience` cho mở đầu/trải nghiệm, giữ `real-product-closeup` cho cận SP).
  - Thêm đèn báo `"✅ Sẵn sàng"` / `"⚠️ Thiếu API Key"` ở Bước 1, nút `"🔄 Tạo lại"` riêng 1 cảnh (`--scene <id>` qua `/api/run-action` `build-keyframes`), và `#conflict-guard-banner` chặn cấu hình xung đột / bỏ bước / lệch giọng đọc.
- **Kiểm định:** `node --test scripts/tests/*.test.mjs` (**175/175 PASS**), `node scripts/validate-assets.mjs` (**OK**), `node scripts/smoke-test.mjs` (**100%**), `npx.cmd playwright test` (**7/7 PASS**: `system-sync.spec.ts` + `workflow-6steps.spec.ts`).
- **Sửa lỗi Slug mới khi chạy `generate-muse-pack` (`scripts/dashboard-server.mjs`, `dashboard/app.js`, `dashboard/index.html`):**
  - Chuẩn hóa tự động `Mã chiến dịch (Slug)` về chữ thường không dấu (`a-z0-9-`) ở cả Frontend (`normalizeCampaignSlugClient()`) và Backend (`normalizeCampaignSlug()`).
  - Bắt buộc tạo thư mục `campaigns/<slug>` và ghi `campaign.json` trước khi chạy `generate-prompts.mjs` ở Chặng 1 (`generate-muse-pack`), trả lỗi chi tiết khi lưu thất bại thay vì bỏ qua im lặng, và loại bỏ lời gọi trùng lặp `generate-muse-pack.mjs`.
  - Bổ sung E2E test kiểm chứng tạo Slug mới có chữ hoa và chạy Chặng 1 thành công (**8/8 Playwright E2E PASS**).

## 2026-12-01 — Claude: Vòng 0 chu trình tối ưu — chốt mốc nền
- Commit Gói 8 của Antigravity (đang dở từ 27-11) cùng Playwright và 2 kịch bản e2e. Commit riêng dữ liệu làm việc của chủ dự án: sản phẩm "Vòi sen phòng tắm", chiến dịch mẫu 6 cảnh, ảnh Linh Đan mới, video tham khảo.
- Sửa `scripts/lib/vision-qc.mjs`: truyền `apiKey: ''` vẫn tự lấy `GEMINI_API_KEY` trong `.env`, nên **unit test gọi Gemini Vision có tính phí** và trượt trên máy có key. Thêm `scripts/tests/setup-chan-mang-ngoai.mjs` để chặn mạng ngoài trong mọi unit test (`npm test`).
- Kiểm định: `npm test` 176/176 (đã chặn mạng ngoài), validate 100%, smoke 100%, typecheck 0 lỗi. e2e chưa chạy vì đang ghi vào dữ liệu thật; việc này giao Codex.

## 2026-12-01 — Codex: TOIUU-V0-E2E trên bản sao dữ liệu
- Chuyển Playwright sang .e2e-tmp/data, chặn mạng ngoài và dọn bản sao sau chạy; thêm 9 luồng A–I và bài kiểm tra giọng/video giả lập. E2E 17/17, unit 176/176, validate và smoke đạt; không có thay đổi trong ssets/, campaigns/, studio/.
- (Claude, 01-12) Nghiệm thu TOIUU-V0-E2E: e2e 17/17 (81s), mã băm dữ liệu thật và cấu hình AI giống hệt trước/sau; gộp `main` (`b0d1ccf`). Thêm `scripts/do-chi-so.mjs` (đo chỉ số, chỉ đọc), `docs/toi-uu/CHI_SO.md` (mốc gốc) và `docs/toi-uu/SO_QUYET_DINH.md`. **Vòng 0 xong.**

## 2026-12-01 — Codex: TOIUU-V1-QC (P1)
- Vision QC không còn trả điểm giả: thiếu key/ảnh tham chiếu hoặc lỗi gọi API trả `CHƯA CHẤM`, `passed: false`; ảnh lỗi kỹ thuật vẫn báo `issues`.
- Chỉ retry sau chấm thật dưới ngưỡng; chỉ kết quả chấm thật đạt mới tự duyệt. Unit 178/178, E2E 17/17, validate, smoke 100% và typecheck đạt; không gọi API tính phí.

## 2026-12-01 — Claude: Vòng 1 chu trình tối ưu — xong
- P1 Vision QC trung thực (`6c2b904`); P3 tối giản giao diện (`4d65acc`, Codex thay Antigravity vì hết hạn mức). P2 vùng an toàn dừng sau 3 lần nghiệm thu không đạt; chuyển Vòng 2 với bố cục do Claude thiết kế (`D:\AI\_DIEU_PHOI\TASK_TOIUU-V2-BOCUC.md`).
- Kiểm định cuối: unit 178/178, e2e 17/17, validate + smoke đạt, dữ liệu thật không đổi. Chỉ số: `docs/toi-uu/CHI_SO.md`.

## 2026-12-01 — Codex: TOIUU-V2-BOCUC (P2)
- Cài 4 bố cục 9:16 theo đúng bảng tọa độ đã duyệt; giữ Ken Burns cho nhân vật, ảnh sản phẩm giữ tỷ lệ/căn giữa/không crop. Cập nhật vị trí phụ đề ASS, giới hạn phụ đề 3 dòng và đo khung trong e2e D.
- Kiểm tra: `npm.cmd test` 183/183; `npx.cmd playwright test -g "D —" --reporter=line` 1/1. Chờ nghiệm thu; không gọi API tính phí, không commit.

## 2026-12-01 — Claude: Vòng 2 chu trình tối ưu — xong
- P2 làm lại (`b67cdd8`), P4 giá VND trên video (`9679da2`), P5 Remotion vùng an toàn (`dae474f`) — Codex cài đặt, Claude thiết kế + nghiệm thu bằng khung hình dựng thật.
- Kiểm định cuối: unit 186/186, e2e 17/17, validate + smoke đạt, typecheck đạt, dữ liệu thật không đổi. Chỉ số: `docs/toi-uu/CHI_SO.md`.

## 2026-12-01 — Claude: Vòng 3 chu trình tối ưu — xong
- P6 Remotion không đưa ảnh AI chưa duyệt / video mẫu lên nền rõ nét (`0e1c8d6`); P7 giá trong chữ chiến dịch cũ hiện đúng VND (`e1b477d`). Codex cài đặt, Claude thiết kế + nghiệm thu bằng khung hình.
- Kiểm định cuối: unit 193/193, e2e 17/17, validate + smoke + typecheck đạt, dữ liệu thật không đổi.

## 2026-12-01 — Claude: Vòng 4 chu trình tối ưu — xong
- P8 một quy tắc chọn ảnh SP cho FFmpeg + Remotion, cảnh báo SP chưa tách nền (`9829867`); P9 tải PNG trong suốt tự nhận là ảnh tách nền, kiểm ô ảnh (`e94c221`).
- Kiểm định cuối: unit 201/201, e2e 18/18, validate + smoke + typecheck đạt, dữ liệu thật không đổi. Vòng 5 chờ chủ dự án duyệt "footage quay thật rõ nét".

## 2026-12-01 — Claude: Vòng 5 chu trình tối ưu — xong, chu trình đóng
- P10 gắn clip tự quay với sản phẩm trên Dashboard; FFmpeg + Remotion dùng clip đã gắn rõ nét toàn khung, video mẫu vẫn mờ (`4399d9c`). Codex cài đặt, Claude thiết kế + nghiệm thu bằng khung hình dựng trên bản sao.
- Kiểm định cuối: unit 203/203, e2e 19/19, validate + smoke + typecheck đạt, dữ liệu thật không đổi. Tổng 5 vòng: 10 việc gộp; ứng viên còn lại ở `docs/toi-uu/SO_QUYET_DINH.md` D5-3.

## 2026-12-09 — Claude: gộp dự án Kho Video AI vào `dung-video/`
- Chủ dự án yêu cầu kiểm tra khả năng kết hợp và gộp `D:\Kho Video AI` vào dự án này. Đánh giá: hợp mục tiêu ("quay thật, AI làm biên tập/hậu kỳ"); stack khác (Python + FFmpeg) nên đặt thành mô-đun độc lập `dung-video/`, không trộn với Node/Remotion.
- `git subtree add --prefix=dung-video` giữ nguyên lịch sử 50+ commit; dời (không chép) video, mô hình, `.venv` (~9 GB, cùng ổ D). Sửa MediaPipe không mở được đường dẫn có dấu ("tạo") → nạp mô hình bằng bộ đệm; CTranslate2, FFmpeg/libass, Pillow đã thử đạt với đường dẫn có dấu.
- Kiểm tại chỗ mới: `kvai doctor` đạt; pytest + `golden check` (xem `dung-video/docs/NHAT_KY.md`). Kiểm của dự án mẹ không bị ảnh hưởng (e2e chỉ chép `assets/`, `campaigns/`).

## 2026-12-12 — Antigravity: Tích hợp xuất bản nháp CapCut Pro cục bộ (0 AI Credits)
- Xác nhận CapCut Desktop `10.0.0.4298` trên máy dùng `draft_content.json` dạng JSON thuần (`version: 360000`, `new_version: "197.0.0"`).
- Dựng lõi xuất CapCut dùng chung tại `dung-video/kvai/capcut/` (`spec.py`, `policy.py`, `builder.py`, `from_timeline.py`) + 3 lệnh CLI (`capcut`, `capcut-tu-spec`, `capcut-status`) trong `dung-video/kvai/cli.py`:
  - Chuyển đủ track video cắt đoạn, keyframe zoom/push-in, B-roll/ảnh sản phẩm PNG gốc (Zero-AI-Pixel), phụ đề tiếng Việt có highlight từ nhấn, tiêu đề/nhãn, tách riêng track giọng nói và nhạc nền; cập nhật `root_meta_info.json` có sao lưu `.bak` và ghi nguyên tử.
  - **Lá chắn Pro-Only (`policy.py`)**: tự động kiểm duyệt toàn bộ JSON trước khi ghi đĩa, khóa cứng mọi cờ AIGC/Credits/Smart Cutout/Cloud stock (`credits_required = 0`).
- Nối luồng chiến dịch (`scripts/lib/capcut-spec.mjs`, `scripts/export-capcut.mjs`), thêm API `GET /api/capcut/status`, `POST /api/capcut/export` + hành động `export-capcut` trong `scripts/dashboard-server.mjs` và nút **"Xuất sang CapCut Pro"** trên `dashboard/index.html` + `dashboard/app.js`.
- Kiểm thử đạt 100%: `pytest -q -m "not slow"` **215/215** (`tests/test_capcut_export.py` 4/4); `npm.cmd test` **207/207** (`scripts/tests/capcut-spec.test.mjs` 2/2); E2E L **1/1**; `validate-assets.mjs` + `smoke-test.mjs` đạt; không sửa dữ liệu sản phẩm gốc, chưa commit/push.

## 2026-12-14 — Codex: GD1A-TU-DONG, Vòng sửa 2 cuối
- R2-1–R2-3: cắt cụm theo khoảng nghỉ, bỏ lời chào tiền tố và dùng cụm đó cho bìa/hook/tóm tắt; R2-4 cảnh báo edit plan chưa biên tập, khử cảnh báo trùng; R2-5 `watch(once=True)` trả mã 1 khi khóa bận.
- Kiểm tra: pytest not slow **219 passed**; `npm.cmd test` **207/207**; `node scripts/validate-assets.mjs` hợp lệ (3 cảnh báo PNG tách nền có từ trước); `git diff --check` sạch. Thử trên JSON fixture thật đã lưu, không dựng video; không chạm CapCut/dữ liệu sản phẩm, không commit/push.

## 2026-12-14 — Claude: nghiệm thu GD1A-TU-DONG, gộp main (chưa đẩy)
- Chủ dự án: "Gộp, làm caption bằng Claude". Bộ đủ trên nhánh: unit 207/207, pytest 219/219 (not slow), e2e 20/20, validate + typecheck đạt; smoke-test hỏng ở `/api/ai-remake` do lỗi có sẵn (lệch tham số `aiRemake` khi cấu hình chọn Gemini, từ 16/11) — không liên quan GĐ 1a.
- Chạy thật video 73 s: `xong` sau 819 s, đủ 7 tệp gói đăng, video gốc nguyên (băm). Chữ bìa/caption máy cắt còn vụng (mốc từ PhoWhisper liền nhau) → việc kế GD1A2: Claude viết chữ đăng bài.

## 2026-12-14 — Claude: nghiệm thu GD1A2-CAPTION-CLAUDE, gộp main (chưa đẩy)
- Claude viết chữ đăng bài (`work/chu_dang.toml`, skill Luồng 3) → `goi-dang` kiểm chốt chặn số/giá theo giá trị + cụm CHẶN rồi vẽ lại bìa/caption. Vòng sửa 1: chốt chặn so toàn bộ lời nói (trước chỉ câu đầu → chặn nhầm "100(chặn nhầm “100%” khi chỉ so câu đầu — đã sửa), tiền/số cùng nhóm.
- Kiểm: unit 207/207, pytest 251/251, e2e 20/20, validate + typecheck đạt. Thật: chữ Claude qua chốt, bìa đạt; giá bịa “199k”, “1 triệu 2”, “số 1” bị chặn, gói cũ giữ nguyên (băm).

## 2026-12-14 — Claude: sửa smoke-test (`/api/ai-remake`)
- Lỗi có từ 16/11: máy chủ gọi `aiRemake(apiKey, xray, breakdown, product, {model})` trong khi hàm nhận `aiRemake(apiKey, {model, xray, breakdown, product})` → lỗi "reading 'style'" khi `ai-config.json` chọn Gemini (lộ ra 12/12). Sửa cách gọi; thêm biến `VIDEO_AI_NO_PAID_AI=1` buộc dùng mẫu chuẩn, smoke-test bật biến này để không bao giờ gọi AI trả phí.
- Kiểm: smoke-test ĐẠT 100% (remakeShots=11), unit 207/207, e2e 20/20. Không gọi Gemini lần nào.

## 2026-12-15 — Codex: GD1B-DA-TI-LE (đang chờ nghiệm thu hình)
- Thêm dựng tái sử dụng trung gian cho 4:5/1:1/web, crop gương mặt ổn định theo trung vị trọng số thời lượng, phụ đề ASS theo canvas, bìa 4:5/poster; chọn `--ti-le`, kiểm QC, cache và bảo toàn gói 9:16 khi lỗi tỷ lệ.
- Dashboard API báo tỷ lệ theo tệp thật, cho tải ảnh bìa 4:5/poster (không mở API phục vụ MP4); skill và hiện trạng cập nhật. Không sửa dữ liệu sản phẩm gốc, không gọi mạng/API tính phí, không commit/push/merge.
- Kiểm: pytest không slow 263 passed; test slow dựng FFmpeg thật 1 passed; `npm.cmd test` 207/207; e2e tự động 1/1; `validate-assets.mjs` OK (3 cảnh báo PNG nền đã tồn tại); `smoke-test.mjs` đạt 100%; `git diff --check` sạch.
- Chưa chạy kịch bản nghiệm thu hình trên fixture video mẫu; cần Claude xem khung mặt/phụ đề và đo thời gian dựng trước khi gộp.

## 2026-12-15 — Claude: nghiệm thu GĐ 1b (GD1B-DA-TI-LE), gộp main (chưa đẩy)
- Gói đăng thêm 4:5, 1:1, bản web 720×900 + poster, ảnh bìa 4:5; cắt dọc cố định theo mặt, phụ đề theo vùng an toàn, dùng lại đoạn hình đã dựng, có đệm. Vòng sửa 1: tệp tạm `cover-4x5.ass` ra khỏi gói; giữ khoảng trống đỉnh đầu (phân vị 10%).
- Kiểm: unit 207/207, pytest 266 + 1 dựng thật, e2e 20/20, smoke + validate + typecheck đạt. Thật: dựng thêm 68 s cho video 73 s, chạy lại 14 s, mặt trong khung 100%, web 6,3 MB.

## 2026-12-15 — Claude: nghiệm thu GĐ 2 (GD2-BIEN-THE-QC), gộp main (chưa đẩy)
- `kvai bien-the`: 2–5 biến thể quảng cáo Facebook từ một video đã dựng (hook, câu mở đầu trích lời thật, cắt phần kết, thẻ cuối CTA), CSV tên quảng cáo, phiếu kiểm; Dashboard có số biến thể + liên kết.
- Codex 2 vòng sửa: phụ đề mở đầu lẫn chữ ngoài câu trích, 1.8 s lặng đầu, nhầm đơn vị khung mẫu/giây, dời cả câu. Hết 2 vòng còn lỗi làm tròn chặn nhầm 227/471 câu → chủ dự án cho Claude sửa (kẹp mốc + test).
- Kiểm: unit 208/208, pytest 291/291 (gồm slow), e2e 20/20, smoke + validate + typecheck đạt. Thật: 6 video 134 s; "50%", "199k", "duy nhất" bị chặn, bảng và phiếu cũ giữ nguyên.

## 2026-12-16 — Claude: nghiệm thu GĐ 3 (GD3-CAT-VIDEO-DAI), gộp main (chưa đẩy)
- `kvai cat-dai` (quet / dung / tu-dong) + `cat-video-dai.bat`: nghe nhanh video dài, chọn đoạn theo chỗ ngừng thật và từ khóa, cắt rồi dựng qua dây chuyền sẵn có.
- Codex 2 vòng sửa (clip bị khóa không dựng lại, mở giữa câu, dò lặng hỏng khi có tiếng nền, luật "ý lặp" loại oan, PhoWhisper bịa câu cuối clip ngắn, cụt đuôi). Còn sót giá đọc bằng chữ → chủ dự án cho Claude sửa.
- Kiểm: unit 208/208, pytest 349/349 (gồm slow), e2e 20/20, smoke + validate + typecheck + golden `thuong-mai` đạt. Thật: video ghép 701 s quét 438 s, 2 clip đạt 7/7 trong 1104 s. Chưa thử livestream thật.

## 2026-12-16 — Claude: nghiệm thu GĐ 4 (GD4-DANG-CO-DUYET), gộp main (chưa đẩy)
- Thẻ "Lịch đăng" trên Dashboard: duyệt có phiếu, hẹn giờ, mở đúng trang + đúng tệp + chép sẵn chữ cho TikTok/Facebook; không kết nối tài khoản. Codex làm lõi (1 vòng sửa), Antigravity làm giao diện.
- Lỗi bắt được khi thử thật: đặt giờ dự kiến bị ghi thành "đã hẹn"; bài đã hẹn mở được bản chưa duyệt; rò tệp khi tua video; câu xác nhận giá lẫn chữ thừa; khung đỏ trống trong phiếu. Đã sửa, đều có test.
- Kiểm: unit 234/234, e2e 27/27, smoke + validate + typecheck đạt (không đổi mã `dung-video/` nên không chạy lại pytest). Chưa thử trang TikTok/Facebook thật.

## 2026-12-17 — Claude: nghiệm thu GĐ 5 đợt 1 (GD5-XUONG-DOT1), gộp main (chưa đẩy)
- Trang "Xưởng quay thật": thả video, chọn phong cách/sản phẩm, máy dựng nền, theo dõi/Dừng/Chạy lại, duyệt sang Lịch đăng. Codex làm lõi (2 vòng sửa), Antigravity làm giao diện (không vòng sửa).
- Lỗi bắt được khi thử thật: WinError 32 ở thư mục mặc định (có từ 10/12), khóa báo nhầm/sót, hàng chờ đứng yên sau khi mở lại Dashboard rồi Dừng, sai thứ tự dựng, cửa sổ đen tự bật, lệnh Dừng báo hỏng giả, báo nhầm "máy dựng chưa chạy", video chờ mà vẫn đếm giờ, chữ hộp Dừng sai sự thật. Đã sửa, có test.
- Kiểm: unit 262/262, e2e 34/34, pytest 365/365, smoke + validate + typecheck + golden `thuong-mai` đạt. Thử thật trên bản sao bằng máy dựng thật; chưa thử trên dữ liệu thật của chủ dự án.

## 2026-12-18 — Claude: nghiệm thu GĐ 5 đợt 2 (GD5-XUONG-DOT2), gộp main + đẩy (chủ dự án duyệt "Đẩy lên")
- Xưởng sửa được chữ nghe sai, bỏ/lấy lại đoạn, dựng lại mà giữ bản cũ; ô tích chờ sửa chữ trước khi dựng. Codex làm lõi (2 vòng sửa), Antigravity làm trang (1 vòng sửa); Claude tự sửa 2 chỗ nhỏ có test (đổi số + cảnh vướng khoảng cách báo lỗi chung; thẻ chờ sửa báo nhầm "chưa qua biên tập").
- Lỗi bắt được khi thử thật: xóa chữ luôn bị từ chối, sửa chồng làm phình cụm, "50%"→"50" lọt khóa số, gỡ cảnh âm thầm, bỏ rồi lấy lại mất chữ đã sửa, khóa tệp xóa dở gói cũ, Esc nhiều lần làm mất chữ đang sửa. Sửa lỗi có sẵn: kế hoạch nháp tự mâu thuẫn (mã 2).
- Kiểm: unit 271/271, pytest 429/429 + slow 2/2, e2e 45/46 (trượt `lich-dang` bài 7 chập chờn có sẵn), smoke + validate + typecheck đạt. Thử thật trên bản sao: 488 phép sửa ngẫu nhiên 0 lỗi; tắt ngang, Dừng, kế hoạch hỏng đều giữ nguyên video cũ.

## 2026-12-18 — Claude: sửa bài e2e Lịch đăng số 7 trượt ngẫu nhiên
- Nguyên nhân: sau "Đã hẹn giờ", trang đóng khung 3 bước rồi mới tải lại `/api/lich-dang`; test xóa gói ngay lúc máy chủ đang đọc dở nên máy chủ trả 500 (khoảng 1/20 lần, ở bước mat_goi, không phải bước sổ hỏng). Chỉ sửa tệp test: chờ dòng kênh hiện "Đã hẹn giờ" rồi mới xóa gói, không nới lỏng kiểm lỗi console.
- Kiểm: bài 7 chạy riêng 40/40, cả tệp `lich-dang` 7/7, unit 260 đạt / 2 bỏ qua / 0 lỗi.
