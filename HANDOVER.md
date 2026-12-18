# HANDOVER — Tạo video AI

## GĐ 5 đợt 1 ĐÃ GỘP `main` + ĐẨY (17/12/2026) — Xưởng quay thật
- Trang mới `dashboard/xuong.{html,js,css}` (`start-dashboard.bat` mở thẳng vào đây): chọn phong cách/sản phẩm → thả nhiều video → máy dựng nền → theo dõi, Dừng, Chạy lại, Xem → "Duyệt và đặt lịch" sang Lịch đăng (sự kiện `lich-dang:mo`). Trang cũ chỉ thêm một liên kết.
- Lõi `scripts/lib/xuong.mjs`, API `/api/xuong/*`; máy dựng `python -m kvai tu-dong --den-het` chạy tách rời, tắt Dashboard vẫn dựng tiếp. Sổ việc `thanh-pham/_tu-dong/so-viec.json` **chỉ Python ghi**; khóa thật là byte lock trên `.khoa.giu`, `.khoa` chỉ để hiển thị. Hàng chờ chỉ tự chạy sau khi người dùng ra lệnh trong phiên; GET không khởi động gì.
- Cạm bẫy đã gặp: python tách rời bật cửa sổ đen → đi qua `spawnHidden`; `taskkill /T` báo lỗi giả khi ffmpeg con vừa thoát → xét tiến trình còn sống; `work_root` trùng gốc dự án từng làm hỏng `chay-tu-dong.bat`/`cat-video-dai.bat` (WinError 32, có từ 10/12, sửa ở `830467b`). Đường dẫn > 260 ký tự thì OpenCV không mở được (thư mục hiện tại dài nhất ~180).
- Kiểm: unit 262/262, e2e 34/34, pytest 365/365, smoke + validate + typecheck + golden `thuong-mai` đạt; thử thật trên bản sao bằng Edge + máy dựng thật (1366 px và 390 px). **Chưa thử:** kéo tệp từ Windows Explorer bằng tay, video > 40 MB, dữ liệu thật ở cổng 4173.
- Giới hạn đã biết: bấm Dừng rồi Chạy lại là dựng lại từ đầu; máy chưa tự chèn cảnh sản phẩm; chữ nghe sai chưa sửa được trên trang (đợt 2, mục 5 thiết kế); Lịch đăng hiện tên tệp không dấu thay vì tên gốc; "Vi Nu Den" vì danh mục cảnh chưa có tên có dấu; máy ngủ thì việc dựng tạm dừng, mở máy chạy tiếp.
- Việc tiếp: chủ dự án dùng thử đợt 1 → quyết đợt 2 (sửa phụ đề, bỏ câu thừa, dựng lại).

## GĐ 5 đợt 2 — PHẦN A Codex (17/12/2026, `task/GD5-XUONG-DOT2`)
- **Trạng thái:** Đã hoàn tất A10 (vòng sửa 2, vòng cuối) tiếp trên thay đổi A9 chưa commit; giữ nhánh `task/GD5-XUONG-DOT2`, không commit/push, không làm Phần B và không đọc dữ liệu thật trong `dau-vao/` hay `thanh-pham/`.
- **A10:** Sửa/xóa chữ theo các vùng sai khác và ID từ, giữ mục sửa nhiều chữ khi sửa chồng, xác minh chữ lặp theo ID; gộp xác nhận số và mục cần gỡ; cất rồi khôi phục mục sửa qua `chu-cat.json`; thêm thông báo lỗi tiếng Việt ở cấp ngoài; khôi phục `WARNING_UNEDITED` trước dựng kể cả khi thử lại. Test ma trận 4 câu chạy 14 dạng sửa, sửa chồng thêm lần nữa rồi trả về lời gốc.
- **TDD:** Test A10 mục tiêu chạy trước khi sửa và thất bại; sau sửa đạt. Có test cho xóa chữ, mục nhiều chữ, từ lặp, xác nhận số/cảnh, cất/khôi phục, lỗi CLI, neo mở rộng và cảnh báo thử lại.
- **Kiểm tra A7:** `.venv\Scripts\python -m pytest -q -m "not slow"` **427 passed, 2 deselected**; `node --test scripts/tests/*.test.mjs` **271/271 passed**; `node scripts/validate-assets.mjs` **OK**; `git diff --check` sạch. Lần chạy Node đồng thời với pytest có một probe FFmpeg quá hạn 5 giây; chạy lại Node riêng đạt đủ 271/271.
- **Tệp A10 bổ sung:** `dung-video/kvai/sua_chu.py`, `dung-video/kvai/tu_dong.py`, `dung-video/tests/test_sua_chu.py`, `dung-video/tests/test_tu_dong.py`; giữ các thay đổi A9 hiện có và cập nhật hai HANDOVER.
- **Khác TASK:** Không phát hiện. **Rủi ro:** chỉ dùng fixture/thư mục tạm, chưa chạy video thật; validator còn 3 cảnh báo PNG tách nền có sẵn.
- Việc tiếp: chờ Claude nghiệm thu PHẦN A; chỉ sau đó mới bắt đầu PHẦN B.

## GĐ 5 đợt 2 — PHẦN B Antigravity (17/12/2026, `task/GD5-XUONG-DOT2`)
- **Trạng thái:** Đã hoàn tất PHẦN B (B1–B8) trên nhánh `task/GD5-XUONG-DOT2`; chưa commit/push, không đụng `scripts/`, `dung-video/`, `dashboard/{app.js,lich-dang.js,index.html}`, `.env` hay dữ liệu thật.
- **Đã làm:**
  - `dashboard/xuong.html`: thêm ô tích "Cho tôi sửa chữ trước khi dựng" (mặc định tắt, không lưu lại) ngay trên khung thả, 3 thẻ `<dialog>` cho hộp sửa chữ / hộp xác nhận con số & gỡ cảnh / hộp xác nhận bỏ thay đổi, và nạp `xuong-sua-chu.js`.
  - `dashboard/xuong.js`: chốt `cho_sua=1` tại lúc thả (chỉ gửi khi tích); thêm huy hiệu `Có n chỗ sửa chưa dựng. Video đang xem là bản cũ.` khi `cho_dung > 0` ngoài nhóm `dang-lam`; bảng nút B3 (`Sửa chữ`, `Dựng luôn`, `Dựng lại`, ẩn `Chạy lại`/`Thử lại` và hạ `Duyệt và đặt lịch` thành nút thường khi có `Dựng lại`/`Dựng luôn`, giữ thứ tự `Sửa chữ` trước `Dựng luôn`); nhãn `Mới` + `aria-live` khi chuyển sang `cho-sua` hoặc dựng lại xong.
  - `dashboard/xuong-sua-chu.js` + `dashboard/xuong.css`: hộp sửa chữ `window.XuongSuaChu.open({ job, trigger, onChanged })` dựng DOM thuần bằng `el()`/`textContent` (0 `innerHTML`); trạng thái chờ + chống trả lời về muộn; video gốc đồng bộ chữ đè theo nội dung đang sửa, phát từng đoạn ▶ dừng đúng `ket_thuc` (kể cả đoạn bị bỏ), phát liên tục nhảy qua dãy đoạn bỏ; danh sách cập nhật tại chỗ mượt 200 đoạn; nhãn vàng `Nghe chưa chắc`, thanh `Có n chỗ nghe chưa chắc` + `Tới chỗ tiếp theo`, `Enter`/`Shift+Enter`; bỏ/lấy lại + gạch ngang + `Gỡ kèm`; chặn ô trống; xác nhận con số + gỡ cảnh (`can-xac-nhan`), `da-doi`, `khong-hop-le`, lỗi mạng giữ nguyên chữ; hỏi `Bỏ các chỗ vừa sửa?` + `beforeunload`; đáp ứng 1366 px và 390 px (nút & ô ≥ 44 px, chữ ô ≥ 16 px, không tràn ngang).
  - `tests/e2e/xuong-sua-chu.spec.ts` (8 bài mới, gồm 1 bài đi qua máy chủ thử thật thấy 503 tiếng Việt) và `tests/e2e/xuong.spec.ts` (thêm bài 8 cho ô tích `cho_sua`).
- **Kiểm tra & Ảnh chụp B8:**
  - `npx.cmd playwright test xuong --reporter=line`: **16/16 passed** (23,9 giây).
  - `npm.cmd test`: **271/271 passed**.
  - `node scripts/validate-assets.mjs`: **OK** (còn 3 cảnh báo PNG tách nền có sẵn).
  - `git diff --check`: sạch.
  - Đã chụp và soi từng ảnh ở **1366 px** và **390 px** (thẻ việc có huy hiệu, đang mở, danh sách đủ 5 trạng thái dòng, hộp con số + gỡ cảnh, hộp `Bỏ các chỗ vừa sửa?`); qua ảnh phát hiện và đã sửa 2 lỗi: chữ đè chạm thanh điều khiển video và thiếu `flex: 1 1 0` cho `.xsc-list-col` ở `< 900 px` làm thu gọn vùng cuộn danh sách (đã chụp và soi lại đạt). Kiểm tra đi bàn phím từ `Sửa chữ` → `Lưu và dựng lại`: đạt.
- **Chưa làm / Rủi ro / Chưa kiểm được:** Chưa thử thủ công trên iPhone/Safari thật có bàn phím ảo mở lên và chưa chạy dựng lại cùng `kvai.sua_chu` thật trên video thật (máy chủ e2e tắt KVAI bằng `DASHBOARD_KHONG_CHAY_KVAI=1`). Không phát hiện chỗ khác phiếu hay API thiếu.
- **Việc tiếp:** Chờ Claude nghiệm thu PHẦN B và commit.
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
