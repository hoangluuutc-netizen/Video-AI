# HANDOVER — Tạo video AI

## GĐ 5 — Xưởng quay thật, đợt 1 / PHẦN A ĐÃ NGHIỆM THU, PHẦN B ĐÃ HOÀN THÀNH CHỜ NGHIỆM THU (16/12/2026)
- **Antigravity (PHẦN B — giao diện `xuong.html` + e2e):**
  - Đã tạo: `dashboard/xuong.html`, `dashboard/xuong.css`, `dashboard/xuong.js`, `tests/e2e/xuong.spec.ts`.
  - Đã sửa gọn trong phạm vi TASK: `dashboard/index.html` (+1 liên kết `🎬 Xưởng quay thật` cạnh `🌟 KOL Studio`), `dashboard/lich-dang.js` (+9 dòng móc lắng nghe sự kiện `lich-dang:mo` mở/tải lại/làm nổi clip và tự tải lại khi có việc vừa xong lúc Lịch đăng đang mở), `start-dashboard.bat` (mở `http://localhost:4173/xuong.html`). Không sửa `scripts/`, `dung-video/`, `dashboard/app.js`, `docs/NHAT_KY.md`, không thêm thư viện, không commit/push/đổi nhánh.
  - Tính năng B1–B7: 1 cột ~1100 px dùng biến màu và lớp `lich-dang-btn*` từ `styles.css`; dựng DOM 100% bằng `createElement`/`textContent` (không `innerHTML`); chọn phong cách `radio` có nhớ `localStorage` + `Xem mẫu` trong `<dialog>` (Esc đóng, dừng video, gỡ `src`, trả tiêu điểm); chọn sản phẩm ẩn khi rỗng; thả nhiều tệp gửi tuần tự XHR chốt phong cách/sản phẩm lúc thả, tiến độ thật, Hủy/Gửi lại, chặn sai đuôi trước khi gửi, chặn thả ngoài vùng, cảnh báo vàng giữ tới khi bấm `×`, `beforeunload` khi đang gửi; danh sách 4 nhóm (Đang làm/Cần xem/Xong cắt 5 + `Xem thêm N video`/Lỗi) cập nhật tại chỗ theo `id` giữ tiêu điểm bàn phím, đếm giây chạy không hiện %/ETA, hộp Dừng bằng `<dialog>`, dải "Chạy ngay" sau > 2 lần hỏi rỗi, dải mất kết nối tự hồi phục, `aria-live="polite"` + nhãn `Mới` khi việc vừa xong.
  - Kiểm tra B8 (cổng thử Playwright 4179, không chạy cổng 4173 dữ liệu thật): `npx.cmd playwright test xuong lich-dang --reporter=line` — **14/14 passed** (43.4 giây: 7 `lich-dang` + 7 `xuong`, gồm bài gửi tệp `.mp4` hỏng đi qua máy chủ thật nhận đúng `"Không nhận được: Tệp này không phải video đọc được."`); `npm.cmd test` — **262/262 passed** (46.7 giây); `node scripts/validate-assets.mjs` — đạt mã 0 (3 cảnh báo PNG tách nền sẵn có); `git diff --check` — đạt mã 0.
  - Nghiệm thu B9: đã mở và chụp đủ 5 trạng thái (trang trống, đang gửi, đủ bốn nhóm, hộp Dừng, Lịch đăng mở) ở cả 1366 px và 390 px (0 tràn ngang, nút ≥ 44 px trên điện thoại; đã soi ảnh sửa lỗi `loading="lazy"` ẩn ảnh bìa và giữ mũi tên mở Lịch đăng trên 390 px); đã kiểm đi bàn phím (`Tab`) từ chọn phong cách tới `"Duyệt và đặt lịch"` và bấm `Enter` mở đúng clip.
  - Khác TASK / Rủi ro / Chưa kiểm: Không có khác biệt so với B1–B8 (nút chính `.xuong .lich-dang-btn--primary` dùng cam đậm `#C94111` để đạt tương phản chữ trắng ≥ 4.5:1 theo B7). Chưa thử kéo thả tệp thật từ Windows Explorer vào trình duyệt (e2e dùng `setInputFiles`), chưa chạy dựng video thật trên Dashboard cổng 4173 (theo giới hạn TASK — chờ Claude nghiệm thu tổng thể).
- Claude nghiệm thu PHẦN A trên bản sao có máy chủ + video thật: trọn luồng hai video đạt (512 giây), 6/6 lần Dừng hàng chờ tự chạy tiếp, đúng thứ tự thả, không sót tiến trình. Claude sửa thêm 3 lỗi nhỏ trong `scripts/lib/xuong.mjs` (có test): kiểm hàng chờ bị lỗi không còn làm sập Dashboard; máy dựng không còn bật cửa sổ đen (`spawnHidden`); `taskkill` báo lỗi giả khi ffmpeg con vừa thoát không còn làm hỏng lệnh Dừng.
- Codex: sáu mục vòng cuối đã sửa. Không làm phần B/đợt 2, không commit/push/merge/đổi nhánh.
- Đã sửa: (1) bỏ đọc/ghi byte .khoa trước khóa; tiến trình thua nhận đúng RuntimeError("Thư mục tự động đang chạy."); (2) khóa trong tiến trình tra bằng os.path.abspath; (3) lỗi ghi/xóa .khoa không chặn việc, xóa tệp hiển thị trước khi nhả khóa; (4) một bộ theo dõi hàng chờ chỉ bật sau thao tác người dùng, kiểm tra lại mỗi 5 giây bằng timer unref, không mở thêm tiến trình; /dung chờ tối đa 5 giây rồi yêu cầu bộ theo dõi chạy tiếp; (5) Python xử lý theo (st_mtime_ns, tên); (6) bỏ lockAlive, findInputBySlug và biến dir thừa.
- TDD vòng cuối: Mã cũ mục 1 ném PermissionError: [Errno 13] tại stream.read(1); bài test khóa mục 2 buộc resolve đổi dạng và bắt được _HELD_LOCKS bị rò sau nhả; mục 3 thất bại khi .khoa bị PermissionError lúc ghi; mục 4a/4b chỉ mở 1 tiến trình thay vì 2; mục 5 chạy ba, hai, một thay vì một, hai, ba; mục 6 test tìm thấy ba đoạn mã thừa. Sau sửa: Python test mục tiêu 4 passed; Node xuong.test.mjs 24/24 passed. Tiến trình thật: 3 Python con tranh khóa 5 giây (mỗi con đạt ít nhất 50 lần lấy/nhả); 2 kịch bản Node con khôi phục hàng chờ (mỗi kịch bản mở đúng 2 lượt); 3 video có thứ tự thời gian đặt ngược thứ tự tên.
- Kiểm tra A8: .venv\Scripts\python -m pytest -q -m "not slow" — 365 passed, 2 deselected (593.29 giây). npm.cmd test — 259/259 đạt (33.83 giây); trước đó test tĩnh đã bắt tham chiếu runAgain còn sót, đã xóa và chạy lại đạt. node scripts/validate-assets.mjs đạt mã 0 (3 cảnh báo PNG tách nền đã có); git diff --check đạt mã 0 (cảnh báo chuẩn hóa LF→CRLF).
- Khác TASK: Không có thay đổi chức năng ngoài sáu mục Vòng sửa 2. Điều chỉnh test Python sidecar cũ để đặt mtime tường minh, tránh phụ thuộc thời điểm ghi file; không đổi tiêu chí test. Không sửa dashboard/, không làm phần B/đợt 2, không chạy e2e/video thật, không đụng dữ liệu thật; không cập nhật docs/NHAT_KY.md do giới hạn tệp trong TASK.
- Rủi ro: Chưa chạy máy chủ/dựng trên dữ liệu thật; tiến trình thử chỉ là fixture trong thư mục tạm. Cần Claude nghiệm thu API và xem luồng dừng/tiếp tục trên máy chủ thật trước khi giao phần B.
- API cho phần B: POST /api/xuong/tai-len?ten=Ví%20nữ%2001.MP4&phong_cach=thuong-mai&san_pham=vi-nu-den (thân application/octet-stream) trả {"ok":true,"id":"<12-hex>","slug":"vi-nu-01","ten":"Ví nữ 01.MP4","canh_bao":[]}. GET /api/xuong/viec trả {may_dang_chay, do_xuong_chay, cho_chay, loi, viec:[{id,slug,ten,phong_cach,phong_cach_ten,san_pham,tinh_trang,nhom,chu_tinh_trang,buoc_chu,bat_dau,giay,tao_luc,canh_bao,thong_diep,co_video,co_goi,dung_duoc,chay_lai_duoc}]}; GET /api/xuong/lua-chon trả phong_cach[], san_pham[], ghi_chu_san_pham. JSON thao tác: POST /api/xuong/chay {}, /api/xuong/lai {"id":"<12-hex>"}, /api/xuong/dung {"id":"<12-hex>"}, /api/xuong/mo {"slug":"vi-nu-01"}. Media: GET /api/xuong/video?slug=vi-nu-01, /api/xuong/mau?phong_cach=thuong-mai (có Range), /api/xuong/anh?slug=vi-nu-01.
## GĐ 4 ĐÃ GỘP `main` + ĐẨY (16/12/2026) — bàn duyệt và lịch đăng
- Dashboard có thẻ **🗓️ Lịch đăng** (`dashboard/lich-dang.js`): lịch theo ngày giờ VN, phiếu duyệt có video + ô xác nhận, nút Đăng chép chữ + mở thư mục chọn sẵn tệp + mở trang chính thức. **Người dùng luôn là người bấm đăng**; máy không tự đánh dấu đã hẹn/đã đăng.
- Lõi `scripts/lib/lich-dang.mjs`, API `/api/lich-dang*`; sổ `dung-video/thanh-pham/_lich-dang/lich.json` (+ `.bak`, không vào git). Trạng thái tính lúc đọc: video/chữ đổi sau duyệt → tự về chưa duyệt; cụm CHẶN bắt ghi giấy tờ chứng minh.
- Kiểm: unit 234/234, e2e 27/27, smoke + validate + typecheck đạt; dùng thử 1366 px và 390 px trên bản sao. **Chưa thử với trang TikTok/Facebook thật** (cần đăng nhập) — địa chỉ ở hằng `PAGES` trong `lich-dang.mjs`.
- TikTok không duyệt công cụ tự đăng lên tài khoản của chính mình → không làm API TikTok. Facebook tự đăng qua Graph API: để sau (TASK GD4 mục Điều tra).
- Giới hạn: phiếu kiểm không quét lại chữ nếu sửa tay tệp caption (chỉ bắt duyệt lại).

## GĐ 3 ĐÃ GỘP `main` + ĐẨY (16/12/2026) — cắt video dài / livestream thành clip ngắn
- `kvai cat-dai quet <video>` nghe nhanh bằng `large-v3-turbo` (~0,6 lần thời lượng, ngắt giữa chừng chạy tiếp được) → `thanh-pham/_video-dai/<slug>/ung-vien.md`; viết `clip.toml` (skill Luồng 6) → `cat-dai dung <slug>` cắt rồi đưa qua `tu_dong.process_once` (có gói đăng, hiện trên Dashboard). Làm trọn một lệnh: `cat-dai tu-dong` hoặc kéo thả vào `dung-video/cat-video-dai.bat`.
- Chọn đoạn 20–75 s theo chỗ ngừng thật + từ khóa (`mau-dang/cat-dai.toml`); loại đoạn có số điện thoại, bỏ đoạn nói lặp; cảnh báo giá theo thời điểm, cụm CHẶN, tên khách, dài hơn 60 s.
- Nghiệm thu thật (video ghép 701 s): quét 438 s; dựng 2 clip (71 s + 23 s) 1104 s, đều đạt 7/7. **Chưa thử trên livestream thật.** Thư mục tự động đang chạy thì `dung` trả mã 4, đóng nó rồi chạy lại.
- Sửa chung kèm theo: `kvai/asr.py` lọc câu bịa ở lần nghe chính (không tăng `VERSION` để giữ bản chép cũ); kiểm thời lượng chấp nhận clip đã cắt sát.

## GĐ 2 ĐÃ GỘP `main` + ĐẨY (15/12/2026) — biến thể quảng cáo Facebook
- Claude viết `thanh-pham/<slug>/work/bien_the.toml` (skill Luồng 5, 2–5 biến thể) → `kvai bien-the <slug>` kiểm chữ (số/giá phải có trong lời nói, cụm CHẶN, câu trích phải có thật) → `thanh-pham/<slug>/bien-the/`: mỗi biến thể 9:16 + 4:5, `quang-cao.csv` (tên quảng cáo cho Ads Manager), `kiem-tra.md`. Lỗi chữ → mã 2, thư mục cũ nguyên. Máy không tự chạy quảng cáo.
- Mỗi biến thể: chữ hook 2–3.5 s; tùy chọn `mo_dau` (câu đã nói đưa lên đầu, 1.5–6 s, tự bỏ khoảng lặng); tùy chọn `cat_tu` (bỏ phần kết, trong 30% cuối); thẻ cuối 2 s có CTA.
- Nghiệm thu thật (video 73 s, 3 biến thể = 6 video): 134 s. Giới hạn đã biết: chạy lại với `--ti-le 9x16` sẽ thay cả thư mục `bien-the/` (mất bản 4:5 cũ, dựng lại được).

## 0. GĐ 1b ĐÃ GỘP `main` + ĐẨY (15/12/2026) — đa tỉ lệ cho Facebook
- `kvai goi-dang` (và thư mục tự động) xuất thêm `video-4x5.mp4` (bảng tin/quảng cáo FB), `video-1x1.mp4`, `video-web.mp4` 720×900 + `poster-web.jpg` (landing page), `anh-bia-4x5.png`; chọn bằng `--ti-le 4x5,1x1,web` / `khong`, mặc định trong `kvai.toml [goi_dang]`. Dùng lại đoạn hình đã dựng (`work/segments`), cắt dọc cố định theo mặt (`kvai/render/ti_le.py`), phụ đề đặt lại theo vùng an toàn; có bộ nhớ đệm.
- Nghiệm thu thật (video 73 s): dựng thêm 68–87 s, chạy lại 14 s; phiếu kiểm "Đa tỉ lệ" ĐẠT (mặt trong khung 100%, web 6,3 MB). Giới hạn đã biết: cảnh quay cận (~10% thời lượng) ở 4:5 tóc chạm mép trên — ưu tiên giữ tay cầm sản phẩm; chỉnh bằng hằng `DINH_DAU_PHAN_VI` nếu cần.

- **Ngày:** 2026-12-16
- **Agent:** Antigravity đã xong PHẦN B (trang `xuong.html` + e2e); chưa commit, chờ Claude nghiệm thu — `GD5-XUONG-DOT1`
- **Nhánh:** `task/GD5-XUONG-DOT1`

## Mô-đun `dung-video/` (gộp 09/12/2026)

- Kho Video AI (skill dựng video người nói theo DNA phong cách, Python + FFmpeg) nay ở `dung-video/`; trạng thái riêng ở `dung-video/HANDOVER.md`, `dung-video/docs/HIEN_TRANG.md`. Việc kế: KVAI-M4E (`D:\AI\_DIEU_PHOI\TASK_KVAI-M4E.md`, chưa giao).
- Repo có remote: đã đẩy phần gộp cùng GĐ 1a/GD1A2 (14/12/2026, chủ dự án duyệt "Đẩy lên").

## Chu trình tối ưu — đọc ở đâu

- Đề xuất & kết quả: `docs/toi-uu/VONG_1.md`, `docs/toi-uu/VONG_2.md` · chỉ số: `docs/toi-uu/CHI_SO.md` (đo: `node scripts/do-chi-so.mjs`) · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md`.
- TASK: `D:\AI\_DIEU_PHOI\TASK_TOIUU-*.md` · kết quả thợ: `D:\AI\_DIEU_PHOI\ket-qua-codex\`.

## Vòng 2 (01/12) — đã gộp + đẩy

- P2 làm lại: 4 bố cục 9:16 vùng an toàn, Claude thiết kế tọa độ cố định (`b67cdd8`, chủ dự án duyệt hình).
- P4: giá trên video định dạng VND lúc hiển thị, không sửa `product.json`; CTA bỏ "hôm nay" (`9679da2`).

## Bước tiếp theo

0. (14/12) **GĐ 1a ĐÃ GỘP `main` + ĐẨY (14/12)**: thư mục tự động `dung-video/dau-vao/tu-dong/<mã SP>/` + `chay-tu-dong.bat` → dựng 9:16 + gói đăng 7 tệp (`goi-dang/`: video, ảnh bìa có/không chữ, caption TikTok/Facebook, SRT, phiếu kiểm Luật QC + số/giá); thẻ "Video tự động" trên Dashboard; bộ mã hóa/phông không phụ thuộc Windows; kèm xuất bản nháp CapCut Pro (Antigravity 12/12) và SP ví da bò (chỉ tệp nhẹ). Chạy thật 73 s video: xong, 819 s (chuẩn bị 6,5 ph + dựng/kiểm 7,2 ph). Hạn chế đã biết: chữ bìa/hook/tóm tắt do máy cắt còn vụng (PhoWhisper trả mốc từ liền nhau, không có khoảng nghỉ) → việc kế GD1A2: Claude viết chữ đăng bài (`TASK_GD1A2-CAPTION-CLAUDE.md`). Đã sửa 14/12: `/api/ai-remake` gọi `aiRemake` đúng tham số (lỗi từ 16/11 khi chọn Gemini); smoke-test bật `VIDEO_AI_NO_PAID_AI=1` → luôn dùng mẫu chuẩn, không gọi AI trả phí.
   - **GD1A2 ĐÃ GỘP `main` + ĐẨY (14/12):** Claude viết chữ đăng bài vào `thanh-pham/<slug>/work/chu_dang.toml` (skill Luồng 3) → `kvai goi-dang <slug>` kiểm chốt chặn (số/giá phải có trong lời nói đã giữ, so theo giá trị: "100%" = "một trăm phần trăm", "199k" = "một trăm chín mươi chín nghìn"; cụm CHẶN bị từ chối; lỗi → mã 2, gói cũ giữ nguyên) rồi vẽ lại bìa + caption; thẻ Dashboard có nhãn "✍️ Chữ do Claude viết". Nghiệm thu thật trên video ví da mẫu: bìa "Ví da bò thật, may thủ công / làm quà Noel" đạt; giá bịa "199k", "1 triệu 2" và "số 1" đều bị chặn. Tồn nhỏ: mục "Số và giá" của phiếu kiểm liệt kê trùng cụm chồng nhau ("một trăm" + "một trăm phần trăm").
1. Chủ dự án: tải ảnh PNG nền trong suốt cho vòi sen; quay clip thật rồi bấm "📌 Đây là clip tôi tự quay" ở cảnh quay thật (Bước 4).

## P5 Remotion (01/12) — Codex làm, Claude nghiệm thu đạt

- `studio/src/safeZone.ts` giữ padding dọc cố định 120/150/480/60; `ProductAdVideo.tsx` dùng hằng số này riêng cho khung dọc, khung ngang/vuông giữ nguyên.
- Thêm `scripts/tests/remotion-safe-zone.test.mjs` để đối chiếu bốn cạnh với `scripts/lib/safe-zone.mjs`.
- Đã chạy: `cd studio && npm.cmd run typecheck` đạt; `npm.cmd test` đạt 186/186. `npm test` bị PowerShell chặn `npm.ps1`, nên chạy cùng script qua `npm.cmd`.
- Claude render 4 khung (68/248/405/525): chữ trong vùng an toàn. Cảnh 3/4: ảnh nền keyframe có sẵn tràn sát mép (ảnh, không phải chữ) — có từ trước, đưa vào Vòng 3.

## P6 Remotion nền chưa duyệt (01/12) — Codex làm, Claude nghiệm thu đạt (`0e1c8d6`)

- Lượt 1: nền chưa duyệt bị làm mờ cho cả video và keyframe; gradient và lớp trước giữ nguyên.
- Lượt 2: chỉ footage đã tin cậy (productId khớp hoặc chiến dịch đặt `replaceSampleWithOwnAssets: false`) mới sắc nét; footage khác bị làm mờ kể cả QC approved. `sync-studio` chỉ thêm `footageTrusted` cho cảnh `real-footage`.
- Đã chạy: `cd studio && npm.cmd run typecheck` đạt; `npm.cmd test` đạt 192/192.
- Không render theo phạm vi Codex; Claude nghiệm thu hình ảnh.

## Lệnh kiểm tra

`npm test` (unit, chặn mạng ngoài) · `npm run test:e2e` (bản sao dữ liệu) · `node scripts/validate-assets.mjs` · `node scripts/smoke-test.mjs` · `cd studio && npm.cmd run typecheck`

## Lưu ý

- Không chạy Playwright hay AI tính phí trên dữ liệu thật; e2e luôn dùng `.e2e-tmp/data`.
- Codex chạy trong sandbox không ghi được `.git` → Claude commit khi nghiệm thu.

## P7 Giữ định dạng giá trong chữ chiến dịch cũ (01/12)

- Thêm `formatPriceMentions` cho hook/CTA/badge/phụ đề và chữ highlight; chỉ định dạng cụm số trùng giá sản phẩm. Bản đưa vào TTS và dữ liệu gốc giữ nguyên.
- Đã chạy `npm.cmd test` (193/193) và `npx.cmd playwright test -g "D —" --reporter=line` (1/1, bản sao dữ liệu). Chờ Claude nghiệm thu; không commit.

## P8 Một nguồn chọn ảnh sản phẩm (01/12)

- Thêm helper dùng chung để FFmpeg và Remotion chọn cùng ảnh theo thứ tự transparent/cutout/cutoutPng/front; validator cảnh báo sản phẩm thiếu ảnh tách nền.
- Đã chạy: unit 197/197; validator OK nhưng hiện cảnh báo cả `sample-product` và `voi-sen-phong-tam` (cần đối chiếu tiêu chí chỉ cảnh báo voi sen); Playwright 1/1 trên bản sao. Chờ Claude nghiệm thu; không commit.

## P9 PNG trong suốt tự nhận ảnh tách nền (01/12)

- Thêm nhận diện alpha PNG bằng `node:zlib`; upload sản phẩm chặn slot lạ, tự ghi PNG trong suốt vào `transparent`, cảnh báo rõ khi ảnh `front` có nền. UI hiển thị thông báo từ máy chủ.
- Đã chạy `npm.cmd test` (201/201) và `npx.cmd playwright test -g "J — PNG trong suốt vào ô tách nền và chặn slot không hợp lệ" --reporter=line` (1/1, bản sao dữ liệu); `git diff --check` đạt. Không commit; chờ Claude nghiệm thu.

## P10 Gắn footage tự quay với sản phẩm (01/12)

- Thêm gắn/bỏ gắn clip theo sản phẩm trên Dashboard; clip `real-footage` đáng tin cậy được FFmpeg dựng rõ toàn khung, giữ phụ đề an toàn và âm thanh; clip chưa gắn giữ nhánh làm mờ cũ. Remotion tiếp tục dùng chính sách tin cậy hiện có.
- Đã chạy: `npm.cmd test` 203/203; `npx.cmd playwright test -g "K —" --reporter=line` 1/1; `npx.cmd playwright test -g "D —" --reporter=line` 1/1, e2e trên bản sao.
- Claude nghiệm thu đạt: bản sao gắn clip qua API → FFmpeg + Remotion cảnh đó rõ nét toàn khung, clip chưa gắn vẫn mờ; Dashboard gắn/hủy/bỏ gắn đúng, 390px không tràn trang. Claude sửa: hộp xác nhận không escape HTML; đổi SP thì vẽ lại bảng cảnh. Đủ bộ: unit 203/203, e2e 19/19, validate + smoke + typecheck đạt, dữ liệu thật không đổi.

## Tích hợp CapCut Pro cục bộ — 0 AI Credits (12/12/2026, Antigravity — chưa commit)

- **Đã làm:** Xây dựng bộ xuất bản nháp CapCut Desktop 10.0 dùng chung cho cả `dung-video/` (`kvai`) và Dashboard chiến dịch (`campaigns/`), có lá chắn `policy.py` kiểm duyệt bắt buộc khóa cứng 0 tính năng AI Credits / trả phí thêm.
- **Tệp tạo mới:** `dung-video/kvai/capcut/{__init__.py,spec.py,policy.py,builder.py,from_timeline.py}`, `dung-video/tests/test_capcut_export.py`, `scripts/lib/capcut-spec.mjs`, `scripts/export-capcut.mjs`, `scripts/tests/capcut-spec.test.mjs`.
- **Tệp chỉnh sửa gọn:** `dung-video/kvai/cli.py`, `scripts/dashboard-server.mjs`, `dashboard/index.html`, `dashboard/app.js`, `docs/NHAT_KY.md`, `HANDOVER.md`, `dung-video/HANDOVER.md`.
- **Kiểm tra đạt 100%:** `pytest -q -m "not slow"` **215 passed**; `npm.cmd test` **207/207**; Playwright E2E `L —` **1/1**; `validate-assets.mjs` + `smoke-test.mjs` đạt; `git diff --check` sạch; không sửa dữ liệu sản phẩm gốc, chưa commit/push.
- **Bước kế (nếu chủ dự án muốn kiểm chứng trực tiếp):** Xuất thử 1 bản nháp mẫu vào `%LocalAppData%\CapCut\User Data\Projects\com.lveditor.draft` rồi mở trên CapCut Pro `10.0.0.4298` để xác nhận mở mượt và Export 0 AI Credits.
