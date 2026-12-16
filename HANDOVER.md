# HANDOVER — Tạo video AI

## GĐ 5 — Xưởng quay thật, đợt 1 / PHẦN A Codex (16/12/2026)
- **Trạng thái:** Vòng sửa 1 đủ 15 mục đã sửa; chờ Claude nghiệm thu. Không làm phần B/đợt 2, không commit/push/merge/đổi nhánh.
- **Đã sửa:** Khóa byte hệ điều hành `.khoa.giu` là căn cứ độc quyền (Windows `msvcrt`, POSIX `flock`), `.khoa` chỉ ghi PID; `_atomic` thử lại tối đa 5 giây; Node đọc lại lỗi chia sẻ tạm; `start()` single-flight, giữ mã xưởng và chạy tiếp hàng chờ sau khi tiến trình cũ thoát. Giữ video + sidecar khi khởi động lỗi; dữ liệu luôn ở `ROOT/dung-video`, kể cả khi `XUONG_KVAI_ROOT` riêng; mở đúng video đã dựng. Sửa nhãn/trạng thái, thông báo lỗi tiếng Việt + traceback nhật ký, đọc `stderr` song song, xác định video/gói hoàn tất, slug trùng, cảnh báo >300 giây, bỏ chờ ổn định với sidecar xưởng, làm gọn mô tả phong cách/tên sản phẩm.
- **Kiểm tra cuối:** `.venv\Scripts\python -m pytest -q -m "not slow"` — **361 passed, 2 deselected** (894.82 giây); khóa OS với 8 tiến trình × 10 vòng, giết tiến trình Python con thật rồi lấy lại khóa; `stderr` thật >200 KB không treo. `npm.cmd test` — **255/255 passed**; runner Node thật single-flight, giữ mã ổn định và tiếp tục hàng chờ; Node đọc khi Python ghi sổ 500 lần, **0 lỗi đọc**. `node scripts/validate-assets.mjs` — mã 0, 3 cảnh báo PNG tách nền đã có; `git diff --check` — mã 0 (Git cảnh báo chuẩn hóa LF→CRLF).
- **Khác TASK/thiết kế:** Mục 8 của thiết kế cũ mô tả `--mot-lan`, trường `cho_sua` và nhiều lệnh dừng/tiếp tục; TASK GD5-XUONG-DOT1 A1–A8 được ưu tiên: dùng `--den-het`, sidecar `version/phong_cach/ten_goc`, lệnh `chay-lai`; theo TASK, không làm API sửa chữ/đợt 2. Không sửa `dashboard/` dù phần 4 thiết kế có trang mới. Không cập nhật `docs/NHAT_KY.md`: danh sách tệp được phép sửa trong TASK chỉ gồm hai `HANDOVER.md` cho phần ghi nhận.
- **Rủi ro/tiếp nhận:** Chưa chạy e2e (TASK cấm), chưa chạy trên video/dữ liệu thật, chưa bật tiến trình dựng nền trong máy chủ thật. Phần B chưa có giao diện; cần Claude nghiệm thu API rồi mới giao Antigravity.
- **Khác TASK:** Không có thay đổi ngoài PHẦN A/Vòng sửa 1. Không sửa `dashboard/`, `kvai/pipeline.py`, `kvai/render/`, `kvai/asr.py`; không chạy e2e, không dùng dữ liệu/video thật. Theo khóa OS mới, Node không còn coi PID trong `.khoa` là chủ khóa; heartbeat/mã xưởng dùng để hiển thị và điều phối dừng.
- **Rủi ro:** Chưa chạy máy chủ với bộ dựng/video người dùng thật; chưa nghiệm thu giao diện (thuộc phần B). Các luồng kiểm tra dùng thư mục tạm và video/tiến trình tổng hợp.
- **API cho phần B (ví dụ JSON):**
  - `POST /api/xuong/tai-len?ten=Ví%20nữ%2001.MP4&phong_cach=thuong-mai&san_pham=vi-nu-den` — thân `application/octet-stream`; trả `{"ok":true,"id":"<12-hex>","slug":"vi-nu-01","ten":"Ví nữ 01.MP4","canh_bao":[]}`.
  - `GET /api/xuong/viec` → `{"may_dang_chay":true,"do_xuong_chay":true,"cho_chay":false,"loi":null,"viec":[{"id":"<12-hex>","slug":"vi-nu-01","ten":"Ví nữ 01.MP4","phong_cach":"thuong-mai","phong_cach_ten":"Thương mại","san_pham":"vi-nu-den","tinh_trang":"dang-dung","nhom":"dang-lam","chu_tinh_trang":"Đang dựng và kiểm tra","buoc_chu":null,"bat_dau":"<ISO-8601>","giay":12.4,"tao_luc":"<ISO-8601>","canh_bao":[],"thong_diep":"","co_video":false,"co_goi":false,"dung_duoc":true,"chay_lai_duoc":false}]}`.
  - `GET /api/xuong/lua-chon` → `{"phong_cach":[{"ma":"thuong-mai","ten":"Thương mại","mo_ta":"Cảm giác gần gũi, hữu ích, thuyết phục mua.","mac_dinh":true,"co_mau":true}],"san_pham":[{"ma":"vi-nu-den","ten":"Ví nữ đen","so_canh":11}],"ghi_chu_san_pham":"Dùng cho chữ đăng bài. Máy chưa tự chèn cảnh sản phẩm khi dựng tự động."}`.
  - JSON thao tác: `POST /api/xuong/chay {}`; `/api/xuong/lai {"id":"<12-hex>"}`; `/api/xuong/dung {"id":"<12-hex>"}`; `/api/xuong/mo {"slug":"vi-nu-01"}`. Lỗi chưa chạy khi dừng trả `{"ok":false,"output":"Việc này không còn chạy."}`.
  - Xem media: `GET /api/xuong/video?slug=vi-nu-01` (hỗ trợ `Range`), `GET /api/xuong/mau?phong_cach=thuong-mai` (hỗ trợ `Range`), `GET /api/xuong/anh?slug=vi-nu-01`.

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
- **Agent:** Codex đã viết GĐ 5 đợt 1, phần A; chờ Claude nghiệm thu — `GD5-XUONG-DOT1`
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
