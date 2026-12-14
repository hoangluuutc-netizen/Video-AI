# HANDOVER — Tạo video AI

- **Ngày:** 2026-12-01
- **Agent:** Codex — task/GD1A-TU-DONG (thư mục tự động + gói đăng bài 9:16; TASK `D:\AI\_DIEU_PHOI\TASK_GD1A-TU-DONG.md`), giao 10/12/2026
- **Mã task:** — (chu trình tối ưu 5 vòng đã đóng)
- **Nhánh:** `main`
- **Trạng thái:** Vòng 1–5 đã gộp + đẩy (mới nhất P10 footage quay thật rõ nét). Chu trình tối ưu đóng.

## Mô-đun `dung-video/` (gộp 09/12/2026)

- Kho Video AI (skill dựng video người nói theo DNA phong cách, Python + FFmpeg) nay ở `dung-video/`; trạng thái riêng ở `dung-video/HANDOVER.md`, `dung-video/docs/HIEN_TRANG.md`. Việc kế: KVAI-M4E (`D:\AI\_DIEU_PHOI\TASK_KVAI-M4E.md`, chưa giao).
- Repo có remote: chưa đẩy phần gộp — chờ chủ dự án duyệt.

## Chu trình tối ưu — đọc ở đâu

- Đề xuất & kết quả: `docs/toi-uu/VONG_1.md`, `docs/toi-uu/VONG_2.md` · chỉ số: `docs/toi-uu/CHI_SO.md` (đo: `node scripts/do-chi-so.mjs`) · sổ quyết định: `docs/toi-uu/SO_QUYET_DINH.md`.
- TASK: `D:\AI\_DIEU_PHOI\TASK_TOIUU-*.md` · kết quả thợ: `D:\AI\_DIEU_PHOI\ket-qua-codex\`.

## Vòng 2 (01/12) — đã gộp + đẩy

- P2 làm lại: 4 bố cục 9:16 vùng an toàn, Claude thiết kế tọa độ cố định (`b67cdd8`, chủ dự án duyệt hình).
- P4: giá trên video định dạng VND lúc hiển thị, không sửa `product.json`; CTA bỏ "hôm nay" (`9679da2`).

## Bước tiếp theo

0. (10/12, GD1A-TU-DONG — Vòng sửa 1 sau Claude, chưa commit/push) Đã sửa các mục TASK 1–14: kiểm PID Windows không phát Ctrl+C; khóa giữ nguyên suốt watch; lọc việc đã xử lý trước chờ ổn định; sửa `fontsdir` đúng 1 dấu `\`; cắt hook trước cụm số/giá; nhận diện số đọc bằng chữ chỉ khi có đơn vị; thu hẹp cụm quảng cáo để tránh bắt nhầm; bỏ dòng tên SP rỗng; summary Dashboard đếm việc lỗi và không vẽ lại list khi JSON không đổi; bổ sung test gói/encoder; bìa lấy frame không cháy phụ đề từ `work/source.mp4` theo đúng crop/màu/zoom; hook/caption lấy câu đầu được giữ và viết hoa; tóm tắt Facebook lấy câu sau hook; phiếu kiểm so sánh theo câu để bắt cụm qua ranh giới caption. Tệp sửa: `dung-video/kvai/{tu_dong.py,goi_dang.py}`, `dung-video/mau-dang/tu-quang-cao.toml`, `dung-video/tests/{test_tu_dong.py,test_goi_dang.py}`, `scripts/lib/ass-subtitles.mjs`, `scripts/tests/ass-subtitles.test.mjs`, `dashboard/app.js`, `tests/e2e/luong-chinh.spec.ts` và mục này. Kiểm tra đạt: pytest not slow **211 passed**; `npm.cmd test` **205/205**; e2e L **1/1**; `git diff --check` sạch. E2E L lượt đầu đồng thời các bộ test nhận `ECONNRESET`, lượt độc lập và bản cập nhật đều đạt. Test thực-fixture đọc `timeline/sentences/resolved_plan` và qua. Không dựng lại gói đăng: CLI bị `PermissionError [WinError 5]` khi gỡ `goi-dang/video-9x16.mp4` có sẵn trong thư mục temp được chỉ định; theo TASK dừng tại đúng vị trí, không chuyển thư mục. Không chạy lại pipeline/video nguồn; không gọi mạng/API; không commit/push/merge. Rủi ro: nội dung gói thực tế chưa được tái tạo/kiểm chứng trong vòng này; cần Claude chạy lệnh `goi-dang` khi thư mục temp cho phép ghi.
0a. (14/12, GD1A-TU-DONG — Vòng sửa 2 cuối) R2-1 cắt cụm theo khoảng nghỉ lớn nhất, hòa chọn điểm muộn và giữ nguyên cụm giá; R2-2 bỏ tiền tố chào khớp dài nhất theo từ; R2-3 áp dụng cho bìa, hook và tối đa 3 cụm tóm tắt; R2-4 tự thêm cảnh báo khi `edit_plan.json` bằng draft và khử trùng; R2-5 `watch(once=True)` báo khóa bận rồi trả 1. Đã sửa: `dung-video/kvai/{goi_dang.py,tu_dong.py}`, `dung-video/mau-dang/caption.toml`, hai test tương ứng. Đạt: pytest not slow **219 passed**; `npm.cmd test` **207/207**; `node scripts/validate-assets.mjs` OK; `git diff --check` sạch. Trên fixture thật có sẵn: bìa `Siêu phẩm hot nhất mùa lễ năm nay một sản`; hook `Siêu phẩm hot nhất mùa lễ năm nay một sản phẩm bán tết noel làm quà cho ngày lễ tình nhân một chiếc ví thật sự phải nói là độc bản duy nhất?`; tom_tat `Trên thị trường chưa có mẫu mã nào được các nhà sản xuất khác đưa đến tay cho các bạn hôm nay tôi sẽ hướng dẫn các bạn sử dụng một mẫu ví. Đơn giản mục tiêu chính là. đó là thời trang và tiện dụng da thật da bò một trăm phần trăm các đường may phải nói là tinh tế đến từ những…`. Chỉ kiểm tra hàm trên JSON thật đã lưu, không dựng lại gói; validator còn 3 cảnh báo thiếu PNG tách nền có từ trước. Không sửa CapCut/sản phẩm, không gọi mạng/API, không commit/push/merge.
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
