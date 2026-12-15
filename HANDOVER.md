# HANDOVER — Tạo video AI

## GD2 — Biến thể quảng cáo Facebook (15/12/2026, task/GD2-BIEN-THE-QC)
- **Làm tiếp (Claude, 15/12):** còn 1 lỗi ở `coalesce_to_sound` — chặn nhầm câu mở đầu có tiếng ngay từ đầu (227/471 câu thử) do làm tròn mẫu; cách sửa 1 dòng + test ghi cuối `D:\AI\_DIEU_PHOI\TASK_GD2-BIEN-THE-QC.md`. Chưa chạy đủ bộ kiểm tra, chưa gộp `main`.
- **Đã viết:** Pipeline Python `kvai bien-the` (TOML nghiêm ngặt, kiểm số/giá và cụm CHẶN dùng chung với GD1A2, khớp cụm từ theo thời gian `_word_times`, dựng 9:16/4:5 từ video/tiếng đã dựng, biến đổi phụ đề/nhãn/cảnh phụ, thẻ CTA cuối, CSV BOM, phiếu kiểm và cache). Thêm endpoint/thẻ Dashboard chỉ đọc, Luồng 5 skill, tài liệu và test.
- **Kiểm tra:** pytest not-slow 276 passed; test dựng FFmpeg slow 1 passed; `npm.cmd test` 207/207; Playwright e2e tự động 1/1; validate-assets, smoke-test và diff-check chờ ghi số ở bản bàn giao cuối sau khi chạy.
- **Trạng thái:** Chưa commit/push/merge. Bản dựng chờ chủ dự án xem/nghe theo kịch bản nghiệm thu trong TASK.

### GD2 — Vòng sửa 2 (15/12/2026)
- Sửa quy đổi frame WAV sang giây, chặn span vượt audio/thân video, kẹp từ phụ đề mở đầu vào khoảng tiếng thực, và báo `BienTheError` rõ khi thiếu WAV.
- Test: pytest mục tiêu **46 passed** (có test slow); `npm.cmd test` **208/208**; `git diff --check` sạch (Git báo quy đổi LF→CRLF).
- Rủi ro: chưa dựng/xem lại video mẫu thật ở vòng này; không commit/push/merge.

### GD2 — Vòng sửa 1 (15/12/2026)
- Đã sửa: phụ đề mở đầu/cắt câu bám từ lời nói; co khoảng lặng WAV trước khi kiểm thời lượng; Dashboard đếm CSV nhiều dòng đúng; cảnh báo theo trường biến thể; title 4:5 y=90 và CTA tự co vừa vùng an toàn.
- Kiểm tra: pytest mục tiêu **73 passed** (kèm render slow); `npm.cmd test` **208/208**; e2e tự động **1/1**; `git diff --check` sạch (Git báo quy đổi LF→CRLF).
- Rủi ro: chưa nghiệm thu hình/tiếng trên fixture quảng cáo thật; không chạy cả bộ pytest hoặc validate-assets theo phạm vi vòng sửa. Không commit/push/merge.

## 0. GĐ 1b ĐÃ GỘP `main` + ĐẨY (15/12/2026) — đa tỉ lệ cho Facebook
- `kvai goi-dang` (và thư mục tự động) xuất thêm `video-4x5.mp4` (bảng tin/quảng cáo FB), `video-1x1.mp4`, `video-web.mp4` 720×900 + `poster-web.jpg` (landing page), `anh-bia-4x5.png`; chọn bằng `--ti-le 4x5,1x1,web` / `khong`, mặc định trong `kvai.toml [goi_dang]`. Dùng lại đoạn hình đã dựng (`work/segments`), cắt dọc cố định theo mặt (`kvai/render/ti_le.py`), phụ đề đặt lại theo vùng an toàn; có bộ nhớ đệm.
- Nghiệm thu thật (video 73 s): dựng thêm 68–87 s, chạy lại 14 s; phiếu kiểm "Đa tỉ lệ" ĐẠT (mặt trong khung 100%, web 6,3 MB). Giới hạn đã biết: cảnh quay cận (~10% thời lượng) ở 4:5 tóc chạm mép trên — ưu tiên giữ tay cầm sản phẩm; chỉnh bằng hằng `DINH_DAU_PHAN_VI` nếu cần.

- **Ngày:** 2026-12-01
- **Agent:** không có thợ đang ghi — GĐ 2 dừng sau vòng sửa 2, chờ chủ dự án quyết (15/12/2026)
- **Mã task:** — (chu trình tối ưu 5 vòng đã đóng)
- **Nhánh:** `main`
- **Trạng thái:** Vòng 1–5 đã gộp + đẩy (mới nhất P10 footage quay thật rõ nét). Chu trình tối ưu đóng.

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
