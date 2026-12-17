# HANDOVER — Kho Video AI

## GD5-XUONG-DOT2 — PHẦN A Codex (17/12/2026, `task/GD5-XUONG-DOT2`)
- **Trạng thái:** Đã hoàn tất A10 (vòng sửa 2, vòng cuối) tiếp trên thay đổi A9 chưa commit ở `task/GD5-XUONG-DOT2`. Không commit/push/đổi nhánh, không làm Phần B và không đọc dữ liệu thật trong `dau-vao/` hoặc `thanh-pham/`.
- **A9 giữ nguyên:** Bảo toàn mục sửa/chỉnh cục bộ, khóa số NFC, xác nhận cảnh, phục hồi giao dịch dựng lại, lỗi theo video và hàng đợi/API nguồn.
- **A10:** So sai khác bằng `SequenceMatcher`, ghép lại theo ID từ, sửa vùng bị chồng mà giữ mục cũ, kiểm tra từ lặp theo ID; gộp xác nhận số với mục cần gỡ; lưu/hiện/khôi phục mục sửa trong `chu-cat.json`; thông báo tiếng Việt cấp ngoài cho lỗi CLI; khôi phục `WARNING_UNEDITED` trước dựng khi thử lại. Ma trận 4 câu phủ 14 dạng sửa, sửa chồng thêm và trả về lời gốc.
- **TDD:** Test mục tiêu A10 đã trượt trước sửa và đạt sau; gồm xóa chữ, sửa chồng, lặp từ, xác nhận số/cảnh, cất/khôi phục, lỗi CLI, mở rộng neo và cảnh báo thử lại.
- **Kiểm tra A7:** `.venv\Scripts\python -m pytest -q -m "not slow"` **427 passed, 2 deselected**; `node --test scripts/tests/*.test.mjs` **271/271 passed**; `node scripts/validate-assets.mjs` **OK**; `git diff --check` sạch. Probe FFmpeg quá hạn trong lần Node chạy đồng thời với pytest; lượt Node chạy riêng đạt đủ.
- **Tệp:** Giữ mọi tệp A9 đã sửa; A10 thêm `kvai/sua_chu.py`, `kvai/tu_dong.py`, `tests/test_sua_chu.py`, `tests/test_tu_dong.py` và hai HANDOVER.
- **Khác TASK:** Không phát hiện. **Rủi ro:** chỉ dùng fixture/thư mục tạm, chưa chạy video thật; kiểm thử khóa/khôi phục bằng mô phỏng. Validator còn 3 cảnh báo PNG tách nền có sẵn.

## GD5-XUONG-DOT1 — đã nghiệm thu, gộp `main` và đẩy 17/12/2026
- `kvai tu-dong --den-het`: làm hết hàng chờ rồi thoát; phong cách từng video lấy từ tệp kèm `<video>.kvai.json`; lệnh chạy lại ở `thanh-pham/_tu-dong/lenh/`; nhịp sống `nhip.json`; dựng theo thứ tự thả. Khóa hệ điều hành trên `.khoa.giu`.
- Sửa lỗi có từ 10/12: chạy ở thư mục mặc định báo WinError 32 ngay video đầu (`pipeline.run`, commit `830467b`).
- pytest not-slow 365/365, golden `thuong-mai` đạt. Chi tiết phía Dashboard: `HANDOVER.md` gốc, mục GĐ 5.
## Bàn giao Codex — GD3-CAT-VIDEO-DAI (15/12/2026)
- **Trạng thái:** Vòng sửa 1 và vòng sửa 2 (cuối) hoàn tất trên `task/GD3-CAT-VIDEO-DAI`; giữ nhánh, không commit/push/merge, không dùng video hay mô hình thật.
- **Vòng 2, đủ 8 mục:** bỏ hai luật loại lặp trong cùng cửa sổ, chỉ trừ 4 điểm theo ngưỡng TASK và giữ khử trùng giữa clip đã chọn; nhận diện giá/khuyến mãi không bỏ dấu, không tính “hôm nay/chỉ còn” đơn lẻ; bỏ báo tên khách với xưng hô số nhiều; nhận im lặng số tuyệt đối ≤ −70 dBFS; làm tròn timestamp trước khi tách phút, đếm vùng riêng tư và vùng lặp theo khoảng thời gian đã gộp; lọc đoạn ASR bịa ở lượt chính; dùng RMS khung 60 ms quanh mép cắt khi không có khoảng lặng; cảnh báo cửa sổ dài hơn 60 giây.
- **TDD:** test theo ví dụ của TASK đã FAIL trước sửa rồi PASS. Chỉ điều chỉnh test vòng 1 đang kiểm luật lặp nội bộ đã bị bỏ, theo ngoại lệ mục “Không làm”; kiểm tra lại khử trùng giữa clip đã chọn.
- **Tệp:** `kvai/asr.py`, `kvai/cat_dai/{chon,dung,quet}.py`, `tests/test_asr.py`, `tests/test_cat_dai.py`, hai HANDOVER.
- **Kiểm tra:** pytest not-slow **347 passed, 2 deselected**; `git diff --check` sạch (Git báo chuẩn hóa LF→CRLF trên một số tệp Python/test).
- **Khác TASK:** không có; không đọc/đụng vùng cấm, không mạng/gói/mô hình, không chạy trên video thật.
- **Rủi ro/tiếp nhận:** chưa nghiệm thu thời gian, nghe clip hoặc đối chiếu kết quả trên video dài thật; cần chủ dự án đánh giá các clip đã chọn và mép cắt trên fixture được phép.

## Bàn giao Codex — GD2 vòng sửa 2 (15/12/2026)
- Sửa thời gian coalesce WAV, xác thực span theo audio/thân video, kẹp từng từ phụ đề mở đầu và lỗi tiếng Việt khi thiếu `audio_final.wav`; thêm test full-flow câu trích giữa video có 1,8 giây lặng đầu.
- Kiểm tra: pytest mục tiêu **46 passed** (kèm slow); `npm.cmd test` **208/208**; `git diff --check` sạch (Git báo quy đổi LF→CRLF).
- Không commit/push/merge; chưa dựng/xem lại video mẫu thật vòng này.

## Bàn giao Codex — GD1B-DA-TI-LE (15/12/2026)
- **Vòng sửa 1:** ASS ảnh bìa 4:5 lưu trong `work/`, gói không còn `.ass`; `chon_y` dùng thêm phân vị đầu 10% có trọng số để giữ đỉnh tóc. Kiểm: pytest **266 passed**, Node **207/207**, `git diff --check` sạch; không có test slow riêng trong `test_ti_le.py`. Chưa xem hình trên fixture thật; không commit/push/merge.
- Nhánh `task/GD1B-DA-TI-LE`, HEAD ban đầu `3cda8cf`; đang làm A–F theo TASK đã duyệt, không commit/push/merge.
- A–F đã viết: đa tỷ lệ dựng lại từ trung gian, vị trí cắt theo trung vị có trọng số mặt, ASS theo canvas, gói đăng/CLI/cache/phiếu kiểm, API + thẻ Dashboard, cập nhật skill và tài liệu.
- Kiểm đạt: pytest not slow **263 passed**; FFmpeg thật 4:5 **1 passed**; Node **207/207**; e2e tự động **1/1**; validate-assets OK (3 cảnh báo PNG có sẵn); smoke-test đạt; `git diff --check` sạch.
- Chưa chạy kịch bản nghiệm thu hình trên fixture video mẫu; Claude cần xem khung hình/phụ đề và đo thời gian thêm. Không commit/push/merge.

> **Vị trí mới (09/12/2026):** `D:\AI\tạo video AI\dung-video` — mô-đun của dự án tạo video AI (repo chung, có remote GitHub; không push khi chưa duyệt). `D:\Kho Video AI` chỉ còn bản cũ, không dùng.

- **Ngày:** 2026-12-09
- **Agent:** Claude (không có thợ đang ghi)
- **Mã task:** KVAI-M4C đã nghiệm thu (sửa nhịp `toi-gian`, ảnh soát, màu `dien-anh`; golden 3 phong cách lưu lại). Việc kế: KVAI-M4E (`D:/AI/_DIEU_PHOI/TASK_KVAI-M4E.md`, chưa giao) — sàn sáng mặt `dien-anh` 100, phụ đề/nhãn không đè sản phẩm trong cảnh phụ.
- **Nhánh:** `main`
- **Trạng thái:** Hướng 3 (làm sạch video nói + chất hình TVC + cảnh phụ) đã thi công xong Task 1–29. 3 phong cách v1 đã duyệt; kho cảnh `vi-nu-den`; video thật `thanh-pham/video-mau/` đạt 8/8 kiểm, điểm khớp 92,9%, đã lưu mẫu chuẩn `dna/thuong-mai/v1/golden/`.
- **Sổ tay:** Claude dùng `.claude/skills/auto-style-video-editor/SKILL.md`; chủ dự án dùng `docs/HUONG_DAN.md`. Sau mỗi lần sửa mã: `pytest -q -m "not slow"` + `python -m kvai golden check --style thuong-mai`.

## Bàn giao Codex — GD1A2-CAPTION-CLAUDE (14/12/2026)

- **Trạng thái:** Đã viết trong phạm vi trên `task/GD1A2-CAPTION-CLAUDE`; không commit/push/merge, không đụng CapCut hay dữ liệu/video thật.
- **Đã thêm:** `kvai/chu_dang.py` đọc TOML `extra=forbid`, kiểm độ dài/hashtag/số theo lời nói/cụm CHẶN; `goi_dang.create` từ chối trước khi ghi và áp dụng chữ hợp lệ; CLI suy style, lấy mã sản phẩm từ `pipeline.json`; Dashboard có `chu_claude`, nhãn/gợi ý; skill có Luồng 3.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` **247 passed**; `npm.cmd test` **207/207**; `npx.cmd playwright test -g "L —" --reporter=line` **1 passed**; `node scripts/validate-assets.mjs` OK (3 cảnh báo PNG tách nền đã có); `git diff --check` sạch.
- **Rủi ro/tiếp nhận:** Không chạy `goi-dang` trên fixture video mẫu thuộc mục nghiệm thu Claude; Python test bao gồm chữ hợp lệ, lỗi số và xác nhận gói cũ giữ nguyên byte. Chờ Claude kiểm trên fixture mẫu rồi duyệt.

### Vòng sửa 1 — Codex (14/12/2026)

- Chốt số giờ kiểm mọi câu giữ lại sau `removed`/`fixes`, vẫn giữ hành vi hook/tóm tắt; số thường và tiền khớp theo giá trị, phần trăm chỉ khớp phần trăm; skill có mẫu TOML 6 dòng.
- Kiểm tra: `.venv\Scripts\python -m pytest -q -m "not slow"` **251 passed**; `npm.cmd test` **207/207**.
- Rủi ro: chưa chạy tạo gói trên fixture video mẫu; không commit/push/merge.

## Bàn giao Codex — GD1A-TU-DONG, Vòng sửa 1 (10/12/2026)

- **Trạng thái:** Đã sửa các mục 1–14 trong TASK trên `task/GD1A-TU-DONG`; chưa commit/push/merge. Claude đã chạy thật trước vòng này; Codex không chạy lại pipeline/video.
- **Đã sửa:** PID Windows/khóa vòng đời/quét việc; dấu thoát `fontsdir`; hook số/giá và cắt cụm; bộ phát hiện số và cụm quảng cáo; dòng tên sản phẩm rỗng; summary Dashboard + giữ DOM; test package/encoder; frame bìa sạch phụ đề theo filter dựng; hook theo câu đầu còn giữ; tóm tắt câu sau hook; kiểm quảng cáo/số theo toàn câu.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` **211 passed**; `npm.cmd test` **205/205**; e2e `-g "L —"` **1/1**; `git diff --check` sạch. Test trên JSON thực có sẵn trong `.pytest_tmp/tu-dong-that/goc/.../work/` đạt.
- **Gói đăng:** Lệnh tạo lại bị `PermissionError [WinError 5]` khi gỡ hard link `goi-dang/video-9x16.mp4` trong đúng thư mục temp theo TASK; đã dừng, không thử đường dẫn khác. Không có thay đổi video nguồn hay chạy lại pipeline.
- **Rủi ro:** Chưa xác minh bộ caption/phiếu kiểm sau khi tạo lại gói vì quyền ghi temp; chờ Claude thử khi thư mục được phép ghi.

## Đã nghiệm thu (tóm tắt — chi tiết ở `D:\AI\_DIEU_PHOI\LICH_SU_DUYET.md`)
- **M0** (Task 1–3 phần mã): Claude sửa DeepFilterNet bị bỏ qua âm thầm (tệp tạm khác ổ), thử QSV khung quá nhỏ, `load_vocab` bỏ `#`.
- **M1A** (Task 4–8): thư mục tạm pytest theo tài khoản (`conftest.py` gốc); `prefix_frac = 0.5`; OCR nhanh ~6 lần; `change_times` đúng nghĩa đổi cụm.
- **M1B** (Task 9–10): `push_in_ratio` chỉ cú máy có mặt; đếm dòng phụ đề theo hàng; `finalize` chép `rules.md` + kiểu `Title`.
- **M2A** (Task 12–13): đạt, không sửa.
- **M1C** (Task 22–23, hướng 3): đạt; Claude thêm `graphic_text_max_s = 8` (chữ đứng yên lâu hơn = logo/watermark, loại khỏi chữ đồ họa) + test. `pytest -q -m "not slow"` **83 passed**.

- **M1D** (sửa đo trên TVC thật): đạt, không sửa; Claude kiểm thêm trên khung Sunhouse thật — khối xanh ngọc `#0E7081` nhận đúng, chữ trên tường trơn không nhận nhầm. `pytest` **88 passed**.

- **Task 11 (học DNA 3 phong cách, Claude làm):** đo xong 10 TVC trong 25 phút (trước 51). Claude sửa thêm: màu nhấn phụ đề phải đậm màu và khác chữ chính (trước ra trắng-gần-trắng → nhấn vô hình); `captions_base.ass` ghi **tên họ font** thay vì đường dẫn (libass trước đó âm thầm thay font) + cờ Bold đúng; viền nhãn tỉ lệ theo cỡ chữ. Font: A Montserrat Bold / nhấn `#E6C88F`; B Inter Bold / `#D4AF37`; C Be Vietnam Pro ExtraBold / `#FFD400`. `pytest` **95 passed**. **Chủ dự án đã duyệt cả 3 (v1, `dna/<phong-cach>/current.txt`). Mốc M1 đã chốt.**

- **M2B** (Task 14–16): đạt; Claude sửa `kept_spans`: khoảng nghỉ dài rút về đúng `pause_target` (trước còn ~0,45 s do cộng đệm ra ngoài + trừ đệm 2 lần) + 2 test hồi quy. Ghi chú cho Task 17: `push_in` cần kích thước nguồn để kẹp vùng phóng (đề xuất của Codex). `pytest` **113 passed**.

- **M2C** (Task 24–25 + ảnh tĩnh làm cảnh phụ): đạt, không sửa. Luật nhãn kiểm theo **toàn câu chứa neo** (đúng ý thiết kế). `pytest` **125 passed**.

- **M2D** (Task 17 + 26): đạt; Claude sửa `ass.write` nhận `label_style` (nhãn theo kiểu chữ đồ họa DNA, trước mượn kiểu phụ đề) + test; kế hoạch Task 27 ghi rõ cách gọi. `pytest` **140 passed**.
- **ASR (chốt M0):** PhoWhisper (WER 2,2%), chặn ảo giác, RTF thực ~0,8–1,05 khi máy rảnh; ghim nhân CPU không giúp → tắt.

- **M2E** (Task 18 + 27, render + chồng cảnh phụ): Codex bị ngắt lúc 17:29 khi phiên trước kết thúc (không lỗi hạn mức), đã viết xong mã + 3 test nhưng chưa chạy kiểm cuối/ghi bàn giao. Claude tiếp quản theo luật tình huống 2: không sửa đè, chạy test → 3 test render đạt, toàn bộ **143 passed**; `kvai render --help` chạy. Chưa có test đi qua nhánh `h264_qsv` (test ép libx264) → kiểm ở lần dựng video thật.

- **M2F** (Task 19 + 28, QC + `run`): đạt, không sửa. `pytest` **155 passed**. Phần mã M2 đủ; còn Task 29 (kho cảnh thật) + Task 20 (dựng video thật) do Claude làm.

- **M3A** (bộ chấm điểm khớp + Task 21 golden + HUONG_DAN): đạt, không sửa. `pytest` **174 passed**.

- **Chốt M3 (Claude):** `SKILL.md` hoàn chỉnh; khối DNA liệt kê mọi phong cách đã duyệt (`skillblock.update_all`) + test; dựng lại video thật 8/8 kiểm đạt, điểm khớp 92,9%; lưu golden `thuong-mai`. Sửa nhận dạng sót lời cuối (lấp lỗ giữa hai từ có tiếng nói + loại đoạn bịa; khóa đệm có `asr.VERSION`). `pytest` **180 passed**.

- **M3B** (Codex, golden lưu/dùng lại bản chép lời): đạt, không sửa. Claude chạy phần thật (sandbox Codex không ghi đè được tệp trong `thanh-pham/`): video 8/8, `golden check` 2/2 lần đạt. `pytest` **181 passed**. **Chốt mốc M3.**

- **M4A** (dựng `toi-gian` + `dien-anh`, golden mỗi phong cách): đạt (`5ad6ef6`). **M4B** (soát chỉ đọc): phát hiện cú máy `toi-gian` 26,5 s, ảnh soát lặp khung, `dien-anh` quá sáng.
- **M4C** (Codex, Claude nghiệm thu 09/12): `cuts._boundaries` dùng khoảng từ khi ranh giới câu quá xa; điểm cắt chỉ ở khung nằm giữa hai từ; `qc_sheet` 12 mốc trải đều; màu nới `color_brightness`/`color_contrast` + sàn `color_yavg_floor` 95 / `color_face_floor` 90 (đo trong hộp mặt). Điểm khớp: `toi-gian` 92,9%, `dien-anh` 92,9%, `thuong-mai` **100%** (đổi khung 0,35 → 0,67 vào dải). Claude lưu lại golden `thuong-mai` (chỉ số nhịp đổi có chủ đích). `pytest` **186 passed**. Còn: `pause` `toi-gian` = 0 (nguồn không có khoảng lặng giữa câu — chấp nhận). **M4D** (Antigravity soát ảnh): mặt `dien-anh` hơi tối; phụ đề/nhãn đè ví trong cảnh phụ → KVAI-M4E.
- **Lưu ý quyền:** tệp do Codex tạo trong `dna/*/v1/golden/work/` Claude không xóa được (ACL sandbox) → `golden check` lỗi `PermissionError`. Cách xử lý: dời thư mục `work` sang `.pytest_tmp/khoa-codex/` rồi chạy lại (quản trị viên xóa sau).

## Quyết định mới (02/12/2026)
- Chủ dự án chốt 3 phong cách: `mau/toi-gian/` (A: 01 Dior xưởng, 03 Chanel ELLE, 04 LV, 11 Jennie), `mau/dien-anh/` (B: 05 Chanel N°5, 06 Dior J'adore), `mau/thuong-mai/` (C: 07 Coca-Cola, 08 Sunhouse, 09 Top10 gia dụng, 10 Enchanteur); `mau/_khong-dung/` (02 hướng dẫn quay unboxing).

## Ghi chú cho thợ
- Không commit (sandbox `.git` chỉ đọc); ghi tệp UTF-8; không lách test (xem `AGENTS.md`).
- Không chạy `build-dna` trên video thật trong `mau/`; test dùng video tổng hợp.
- Học DNA ~6–8 phút/video mẫu 5 phút (OCR chiếm phần lớn).

## Bàn giao của thợ (ghi bên dưới)


### Bàn giao của thợ — KVAI-M1C (Task 22–23)

- **Trạng thái:** Hoàn tất Task 22 và Task 23 trên nhánh `task/KVAI-M1C`; không commit/push.
- **Đã làm:** Thêm các model hướng 3 với mặc định tương thích DNA cũ; thêm `[nhip_noi]` và cấu hình đọc; tổng hợp DNA dùng nhịp mặc định, học màu/độ dài cú máy/chữ đồ họa từ mẫu; cập nhật đặc trưng consistency. Bổ sung `cropdetect`, cắt viền trước dò chữ/đo màu, dùng chung kết quả OCR cho phụ đề và chữ đồ họa; `measure_video` hỗ trợ đầu vào đã chuẩn hóa và video không lời; `build.draft` chuẩn hóa một lần, bỏ ASR/transcript, tạo report nhịp nói/chất hình; ASS có kiểu `Label`.
- **Tệp đã sửa:** `kvai/models.py`, `kvai.toml`, `kvai/config.py`, `kvai/media.py`, `kvai/measure/color.py`, `kvai/measure/captions.py`, `kvai/measure/video.py`, `kvai/dna/synth.py`, `kvai/dna/consistency.py`, `kvai/dna/build.py`, `kvai/dna/report.py`, `kvai/render/ass.py`, `tests/conftest.py`, `tests/test_models.py`, `tests/test_config.py`, `tests/test_dna_synth.py`, `tests/test_media.py`, `tests/test_measure_color_audio.py`, `tests/test_measure_captions.py`, `tests/test_measure_video.py`, `tests/test_dna_build.py`, `tests/test_ass_style.py`, `HANDOVER.md`.
- **Kiểm tra và kết quả:**
  - `.venv\Scripts\python -m pytest -q tests/test_models.py tests/test_config.py tests/test_dna_synth.py` → **18 passed**.
  - `.venv\Scripts\python -m pytest -q tests/test_media.py tests/test_measure_color_audio.py tests/test_measure_captions.py tests/test_measure_video.py tests/test_dna_build.py tests/test_ass_style.py` → **28 passed**.
  - `.venv\Scripts\python -m pytest -q -m "not slow"` → **82 passed**.
  - `.venv\Scripts\python -m kvai build-dna --help` → chạy thành công.
  - `git diff --check` → không có lỗi whitespace; `git status` chỉ có các tệp được Task cho phép; nhánh vẫn là `task/KVAI-M1C`.
- **Rủi ro/giới hạn:** Test `build.draft` dùng video tổng hợp và thay `faces.track` bằng kết quả rỗng vì `cfg_with_root(tmp_path)` khiến đường dẫn mô hình khuôn mặt trỏ vào thư mục tạm. Khi chạy dự án thật, phép đo vẫn cần mô hình mặt đã cấu hình; nhánh này chỉ bỏ yêu cầu mô hình ASR. Không chạy test `slow` và không chạy trên TVC trong `mau/`.
- **Đề xuất sửa kế hoạch:** Test `test_draft_runs_without_asr_model` nên ghi rõ stub `faces.track` trả mẫu không mặt khi fixture đổi `cfg.root` sang `tmp_path`, hoặc cung cấp đường dẫn mô hình mặt hợp lệ. Nếu không, test thất bại do fixture môi trường trước khi kiểm tra hành vi ASR.



### Bàn giao của thợ — KVAI-M1D

- **Trạng thái:** Hoàn tất phạm vi KVAI-M1D trên nhánh `task/KVAI-M1D`; không commit/push.
- **Đã làm:** Thêm đủ 5 test bắt buộc và xác nhận cả 5 FAIL trước khi sửa. Thay phát hiện khối nền chữ bằng vùng nền trong hộp và dải cảnh xa; thêm ngưỡng chiều cao 0,15 cho chữ đồ họa và phụ đề; thử phân cụm consistency với k=2/3, chọn silhouette đạt ngưỡng cao hơn; bổ sung `max_side` khi chuẩn hóa, dùng 1280 và preset `veryfast`/CRF 20 trong `build.draft`, đồng thời in thời gian đo mỗi video.
- **Tệp đã sửa:** `kvai/measure/captions.py`, `kvai/dna/consistency.py`, `kvai/media.py`, `kvai/dna/build.py`, `kvai.toml`, `tests/test_measure_captions.py`, `tests/test_dna_synth.py`, `tests/test_media.py`, `HANDOVER.md`.
- **Kiểm tra và kết quả:**
  - `.venv\Scripts\python -m pytest -vv --tb=short tests/test_measure_captions.py::test_box_background_tight_block_detected tests/test_measure_captions.py::test_box_background_plain_wall_is_not_block tests/test_measure_captions.py::test_graphic_text_ignores_tall_boxes tests/test_dna_synth.py::test_consistency_finds_three_groups tests/test_media.py::test_normalize_max_side` → **5 failed** trước khi sửa (đúng TDD).
  - `.venv\Scripts\python -m pytest -q tests/test_measure_captions.py::test_box_background_tight_block_detected tests/test_measure_captions.py::test_box_background_plain_wall_is_not_block tests/test_measure_captions.py::test_graphic_text_ignores_tall_boxes tests/test_dna_synth.py::test_consistency_finds_three_groups tests/test_media.py::test_normalize_max_side` → **5 passed** sau khi sửa.
  - `.venv\Scripts\python -m pytest -q -m "not slow"` → **88 passed**, không cảnh báo.
  - `git diff --check` → sạch.
  - `git status --short --branch` → nhánh `task/KVAI-M1D`; chỉ các tệp trong danh sách được phép đang sửa (`HANDOVER.md` cùng 8 tệp mã/cấu hình/test nêu trên).
- **Rủi ro/giới hạn:** Chỉ xác minh trên test tổng hợp; không chạy `build-dna` trên 11 TVC thật theo phạm vi TASK. Thời gian thực tế 3075 giây cần được đánh giá lại ở lượt chạy video thật do Claude thực hiện.
- **Đề xuất sửa kế hoạch:** Không có.
### Bàn giao của thợ — KVAI-M2B (Task 14–16)

- **Trạng thái:** Đã triển khai Task 14, 15, 16 trên nhánh `task/KVAI-M2B`; không commit/push/đổi nhánh. Toàn bộ test `not slow` đạt **111 passed**.
- **Đã làm:**
  - Task 14: tạo `timeline.cuts` với `kept_spans`, lượng tử hóa theo lưới khung, chia span dài theo ranh giới câu/từ, gộp span ngắn liền nhau và ánh xạ thời gian nguồn → đầu ra.
  - Task 15: tạo `timeline.framing` với crop 9:16 có giới hạn biên/phóng, giữ mặt gần nhất hoặc căn giữa khi không có mặt, phân mức khung tất định, chọn push-in theo tỷ lệ và tách tại từ nhấn.
  - Task 16: tạo `timeline.captions` với đo chữ Pillow theo tệp font/cỡ chỉ định, chia cụm và dòng theo bề rộng, né mặt/vùng an toàn, áp dụng sửa chữ/từ khóa; thêm `ass.write` cho phụ đề/tiêu đề, từ ẩn, màu nhấn, vị trí và thoát dấu ngoặc. Giữ nguyên thân hàm `header`, `color`, `_font_fields`.
  - Bổ sung test hồi quy để xác nhận từ bị xóa không lọt vào span giữ.
- **Tệp đã sửa/tạo:** `kvai/timeline/__init__.py`, `kvai/timeline/cuts.py`, `kvai/timeline/framing.py`, `kvai/timeline/captions.py`, `kvai/render/ass.py`, `tests/conftest.py`, `tests/test_cuts.py`, `tests/test_framing.py`, `tests/test_captions_layout.py`, `tests/test_ass_events.py`, `HANDOVER.md`.
- **Lệnh và kết quả:**
  - `.venv\Scripts\python -m pytest -q tests/test_cuts.py` → **5 passed**.
  - `.venv\Scripts\python -m pytest -q tests/test_framing.py` → **5 passed**.
  - `.venv\Scripts\python -m pytest -q tests/test_captions_layout.py tests/test_ass_events.py` → **5 passed**.
  - Test đầu mỗi nhóm báo FAIL lúc thu thập do module chưa tồn tại; sau khi cài đặt, các test nhóm đạt. Test bổ sung `test_removed_word_stays_out_of_kept_spans` cũng đã chạy FAIL trước khi sửa logic và PASS sau sửa.
  - `.venv\Scripts\python -m pytest -q -m "not slow"` → **111 passed in 381.32s**.
  - `git diff --check` → sạch trước khi cập nhật mục bàn giao này.
- **Rủi ro/giới hạn:** `git status` cho thấy `kho-canh/vi-nu-den/` untracked, xuất hiện sau trạng thái sạch lúc bắt đầu. Đây là dữ liệu hình/video ngoài phạm vi; không đọc nội dung, sửa hay xóa. Vì thế tiêu chí chỉ có tệp được phép trong status chưa đạt. Không chạy test `slow`.
- **Đề xuất sửa kế hoạch:** Task 15 ghi tiêu thụ mẫu mặt đã làm mượt nhưng chưa nêu interface dựng crop theo từng đoạn; `push_in(seg, face)` thiếu kích thước nguồn để tính/kiểm biên crop tuyệt đối, còn `emphasis_split` không nhận danh sách mức khung để chọn chính xác mức sát kế tiếp. Nên làm rõ ở Task 17 cách truyền kích thước nguồn, mẫu mặt và mức khung vào các helper này.


### Bàn giao của thợ — KVAI-M2C (Task 24–25)

- **Trạng thái:** Hoàn tất Task 24 và Task 25 trên nhánh `task/KVAI-M2C`; không commit/push/đổi nhánh. Không quét, đọc hay sửa dữ liệu thật trong `kho-canh/`.
- **Đã làm:**
  - Task 24: thêm `BrollScene.kind` mặc định `video`; tạo `kvai.broll.catalog` để quét clip `.mp4/.mov` và ảnh `.jpg/.jpeg/.png/.webp`, chuẩn hóa clip tối đa 1920 px và bỏ âm, chia cảnh dài, tạo ảnh soát cao 240 px, dựng ảnh thành video 4 giây có áp dụng EXIF, tạo bản nháp chỉ chứa cảnh mới, kiểm tra và gộp danh mục, đọc tóm tắt.
  - Task 25: prep nhận `san_pham`, ghi `canh_phu.md` theo danh mục đã duyệt và xóa bản tóm tắt cũ nếu không có catalog; resolve xử lý `canh_phu`, yêu cầu kho cảnh, cảnh hợp lệ/chất lượng dùng được, neo không bị xóa, cảnh không lặp và nhãn có tối đa 5 từ; thêm các lệnh CLI `kho-canh quet|duyet|xem` và `prep --san-pham`.
  - TDD: test catalog ban đầu FAIL vì chưa có `kvai.broll`; test prep/resolve mới FAIL vì thiếu tham số `san_pham`/`catalog`; sau cài đặt các bộ test đều PASS.
- **Tệp đã sửa/tạo:** `kvai/models.py`, `kvai/broll/__init__.py`, `kvai/broll/catalog.py`, `kvai/prep/run.py`, `kvai/plan/resolve.py`, `kvai/cli.py`, `tests/conftest.py`, `tests/test_broll_catalog.py`, `tests/test_prep.py`, `tests/test_resolve.py`, `HANDOVER.md`.
- **Lệnh và kết quả:**
  - `.venv\Scripts\python -m pytest -q tests\test_broll_catalog.py` → **6 passed**.
  - `.venv\Scripts\python -m pytest -q tests\test_prep.py tests\test_resolve.py` → **17 passed**.
  - `.venv\Scripts\python -m kvai kho-canh --help` → chạy thành công, hiện `quet`, `duyet`, `xem`.
  - `.venv\Scripts\python -m kvai prep --help` → chạy thành công, hiện `--san-pham`.
  - `.venv\Scripts\python -m pytest -q -m "not slow"` → **125 passed in 191.00s**.
  - `git diff --check` → sạch. `git status --short --branch` → nhánh `task/KVAI-M2C`, chỉ các tệp được TASK cho phép đang sửa/tạo.
- **Rủi ro/giới hạn:** Chỉ dùng media tổng hợp trong thư mục tạm; chưa quét kho cảnh thật theo đúng phạm vi (Task 29 do Claude/chủ dự án thực hiện). Mỗi test quét clip tổng hợp mất khoảng 50–60 giây.
- **Đề xuất sửa kế hoạch:** Test mẫu yêu cầu neo `tu="bốn bánh xe"` nhưng nhãn `"bốn bánh xe xoay"`, trong khi câu mô tả luật “mọi từ phải có trong câu neo”. Để giữ test bắt buộc, implementation kiểm tra từ nhãn có trong toàn bộ câu chứa neo. Nên làm rõ luật là kiểm tra theo toàn câu hay chính xác cụm từ neo.


### Bàn giao của thợ — KVAI-M2D (Task 17 + Task 26)

- **Trạng thái:** Hoàn tất Task 17 gốc và Task 26 trên nhánh `task/KVAI-M2D`; không commit/push/merge/đổi nhánh.
- **Đã làm:** Task 17 thêm logic kẹp màu, lập kế hoạch audio (chỉ có nhạc khi DNA bật và có tệp; SFX tắt mặc định), lắp timeline từ cắt/khung/zoom/phụ đề, LUT và tiêu đề; cập nhật `push_in` có kích thước nguồn và giới hạn phóng; thêm lệnh `timeline <slug> --style s [--san-pham ma]`. Task 26 thêm bố trí/crop cảnh phụ, kiểm luật 2 s / 3 s / 40%, màu cảnh và event nhãn ASS né phụ đề.
- **TDD:** Các test mới báo FAIL ban đầu vì module/chữ ký chưa có; sau cài đặt, nhóm test phạm vi đạt 19 passed. Có test crop theo chủ thể và kiểm 40% tại các mốc `[2.0, 7.0, 12.0]` / 14,5 s.
- **Tệp đã sửa/tạo:** `kvai/timeline/color.py`, `kvai/timeline/audio.py`, `kvai/timeline/build.py`, `kvai/timeline/broll.py`, `kvai/timeline/framing.py` (chỉ `push_in`), `kvai/render/ass.py`, `kvai/cli.py`, `tests/conftest.py`, `tests/test_timeline_build.py`, `tests/test_timeline_broll.py`, `tests/test_framing.py`, `tests/test_ass_events.py`, `HANDOVER.md`.
- **Lệnh và kết quả:** `.venv\Scripts\python -m pytest -q -m "not slow"` → **139 passed in 481.45s** trên cây cuối cùng; `.venv\Scripts\python -m kvai timeline --help` thành công, hiển `slug`, `--style`, `--san-pham`; `git diff --check` sạch.
- **Rủi ro/giới hạn:** `ass.write` theo interface chỉ nhận thêm `labels`, nên style ASS của nhãn hiện dẫn xuất từ caption, chưa thể nhận riêng `Timeline.text_style`. CLI mới được kiểm tra `--help`, chưa chạy end-to-end trên dữ liệu thật.
- **Đề xuất sửa kế hoạch:** Làm rõ cách chuyển `Timeline.text_style` đến ASS trong Task 26/27 khi interface chỉ cho phép thêm tham số `labels` cho `ass.write`; quy định nhãn dùng Caption style hay có nguồn style khác.


### Bàn giao của thợ — KVAI-M2F (Task 19 + Task 28)

- **Trạng thái:** Hoàn tất Task 19 và Task 28 trên nhánh `task/KVAI-M2F`; không commit/push/đổi nhánh.
- **Đã làm:** Thêm kiểm bắt buộc cho thời lượng, từ nguyên vẹn, độ to, vùng an toàn, che mặt, chữ khớp lời, đen/đứng hình và cảnh phụ; thêm chấm điểm khớp DNA, báo cáo QC có cảnh báo điểm thấp, số/giá cần soát và ảnh `qc_sheet.png` 12 khung 4×3. Thêm `pipeline.run` với bước dừng chờ Claude, tiếp tục resolve/timeline/render/QC và mã thoát 0/2/3; nối catalog cảnh phụ, `san_pham`, QC cảnh phụ, và các lệnh `run`/`qc`. Đo video đã dựng ở 1 khung/giây, với từ và mặt đã ánh xạ sang thời gian đầu ra.
- **Tệp đã sửa/tạo:** `kvai/qc/__init__.py`, `kvai/qc/checks.py`, `kvai/qc/score.py`, `kvai/qc/report.py`, `kvai/pipeline.py`, `kvai/cli.py`, `tests/conftest.py` (chỉ thêm fixture), `tests/test_qc.py`, `tests/test_pipeline.py`, `HANDOVER.md`.
- **TDD và kiểm tra:** Test phạm vi ban đầu FAIL khi thu thập vì module QC/pipeline chưa có. Sau cài đặt, test phạm vi đạt **10 passed**; lượt đầu toàn bộ bắt lỗi fixture `resolved_fixture` trùng tên với fixture dùng chung, đã xóa fixture trùng và xác nhận lại. `.venv\Scripts\python -m pytest -q -m "not slow"` → **155 passed in 168.81s**. Test tích hợp `pipeline.run(..., cont=True)` dựng video trên dự án tạm, ghi `qc_report.md` và `qc_sheet.png`. `.venv\Scripts\python -m kvai run --help` và `.venv\Scripts\python -m kvai qc --help` chạy thành công. `git diff --check` sạch. `git status --short --branch` chỉ có tệp được TASK cho phép sửa/tạo; nhánh vẫn `task/KVAI-M2F`.
- **Rủi ro/giới hạn:** Chỉ xác minh với video/dự án tổng hợp theo phạm vi; không chạy trên video hoặc catalog cảnh thật. Kiểm encoder QSV và pipeline dựng video có cảnh phụ thật chưa được chạy trong lượt này.
- **Đề xuất sửa kế hoạch:** Không có.


### Bàn giao của thợ — KVAI-M3A (sửa bộ chấm + Task 21)

- **Trạng thái:** Hoàn tất phần sửa bộ chấm và Task 21 trên nhánh `task/KVAI-M3A`; không commit/push/merge/đổi nhánh. Không đọc hoặc sửa dữ liệu thật, không sửa `.claude/skills/` hay `docs/superpowers/`.
- **Đã làm:** Dải đạt dùng `[p25 − w, p75 + w]`, `w = max(tol_frac·IQR, 5%·|median|)`. Khi QC có timeline, nhịp và đổi khung lấy từ các đoạn timeline người nói sau khi trừ phần phủ cảnh phụ; phụ đề và cảnh phụ lấy trực tiếp từ timeline; chiều cao phụ đề đo OCR 1 khung/giây trong vùng quanh sự kiện phụ đề. Bổ sung `golden.save|check`, metadata mẫu, so sánh chỉ số theo dung sai 5% tương đối hoặc 0,05 tuyệt đối, workspace `golden/work/` và mã thoát CLI 0/5. Tạo `docs/HUONG_DAN.md` bằng tiếng Việt.
- **Tệp đã sửa/tạo:** `kvai/qc/score.py`, `kvai/pipeline.py`, `kvai/golden.py`, `kvai/cli.py`, `tests/conftest.py`, `tests/test_qc.py`, `tests/test_golden.py`, `docs/HUONG_DAN.md`, `HANDOVER.md`.
- **TDD:** Ba test điểm khớp ban đầu FAIL (dải `pause` hẹp và chữ ký chưa nhận timeline); test golden ban đầu FAIL thu thập vì chưa có module. Sau khi cài đặt, các test mục tiêu đạt.
- **Lệnh và kết quả:**
  - `.venv\Scripts\python -m pytest -q tests/test_golden.py tests/test_qc.py tests/test_pipeline.py` → **20 passed**.
  - `.venv\Scripts\python -m pytest -q -m "not slow"` → **174 passed in 293.73s**.
  - `.venv\Scripts\python -m kvai golden --help` → chạy thành công, hiện `save` và `check`.
  - `git diff --check` → sạch; `git status --short --branch` → vẫn `task/KVAI-M3A`, chỉ tệp trong phạm vi được phép đang sửa/tạo.
- **Rủi ro/giới hạn:** Không chạy golden trên video hoặc kho cảnh thật theo giới hạn TASK. `golden.save` cần `raw_path` đã được ghi vào `thanh-pham/<slug>/work/pipeline.json`; lần chạy cũ trước thay đổi này chưa có trường đó nên cần chạy prep/run lại từ video gốc trước khi lưu mẫu. Chưa chạy test `slow`.
- **Đề xuất sửa kế hoạch:** Không có.


### Bàn giao của thợ — KVAI-M3B (Codex)

- **Trạng thái:** Đã triển khai phần ổn định `golden check` và test; chưa thể nghiệm thu golden thật do lệnh dựng bị FFmpeg từ chối quyền đọc `thanh-pham/video-mau/work/voice.wav`. Không commit/push/đổi nhánh. Nhánh vẫn `task/KVAI-M3B`.
- **Đã làm:** `golden.save` chép `transcript.json`; `golden.check` báo rõ mẫu cũ thiếu transcript và truyền transcript đã lưu qua `pipeline.run` xuống `prep.run`, bỏ qua ASR. Thêm test golden không gọi `asr.transcribe`, lưu transcript, và từ chối mẫu thiếu transcript. Cập nhật 1 dòng trong hướng dẫn. Không sửa `asr.py`: phép đo không tìm được cấu hình vừa ổn định vừa đạt ngưỡng áp dụng.
- **Tệp đã sửa:** `kvai/golden.py`, `kvai/pipeline.py`, `kvai/prep/run.py`, `tests/test_golden.py`, `docs/HUONG_DAN.md`, `HANDOVER.md`.
- **TDD/kiểm tra:** Các test mới ban đầu FAIL (3 lỗi: không chép transcript, golden check gọi ASR, lỗi thiếu transcript chưa rõ); sau cài đặt `.venv\Scripts\python -m pytest -q tests/test_golden.py` → **7 passed**. `.venv\Scripts\python -m pytest -q -m "not slow"` → **181 passed in 443.80s**. `git diff --check` → sạch.
- **Đo ASR:** Tệp `thanh-pham/video-mau/work/voice16k.wav`, từng tiến trình riêng và tuần tự. Script đặt ngoài repo tại `%TEMP%\kvai_m3b_asr_measure.py` (không thể ghi vào thư mục điều phối do quyền sandbox).

  | Cấu hình | Hash khác nhau | Thời gian mỗi lượt | Kết quả |
  |---|---:|---|---|
  | Đối chứng, bỏ `MKL_CBWR` | 1/3 | 324.90s, 318.17s, 324.46s | Cùng hash `5712fd3b8569490bb2a4accd60bd2adccf94ab363d554b34929b81642b822fa3`, 186 từ |
  | `MKL_CBWR=AUTO,STRICT` | 2/3 | 212.50s, 212.50s, 207.23s | Hash `b63e40139f36a2d3c00c55c1ab48e4e2ea8266ba1389877e26851ba5bf12b6e9` (182 từ) hai lần; hash `75a39d6360768798af5fa0baf2b35279ab3b23ce79609cf9ae5341aba357bd39` (186 từ) một lần |
  | `MKL_CBWR=COMPATIBLE` | Không đủ dữ liệu | Một lượt vượt 20 phút rồi bị dừng; lượt kế tiếp bị dừng ngay | Không có hash hợp lệ; không áp dụng |

  `AUTO,STRICT` nhanh hơn đối chứng nhưng cho hai kết quả khác nhau trong ba tiến trình nên không chạy thêm đến năm lượt. `COMPATIBLE` vượt xa ngưỡng chậm cho phép. Tài liệu `faster_whisper` trong site-packages ghi `cpu_threads` khác 0 sẽ ghi đè `OMP_NUM_THREADS`; cấu hình dự án đang đặt `cpu_threads=4`, nên OMP không phải ứng viên để chỉnh. Không cấu hình nào đạt điều kiện 1 hash/5 lượt; không thay đổi `asr.py`.
- **Lệnh dựng thật:** Chạy tương đương `python -m kvai run "bench/Video mẫu.mp4" --style thuong-mai --san-pham vi-nu-den`; lệnh dừng mã **1** ở `media.extract_audio`, FFmpeg báo `Permission denied` khi mở `thanh-pham/video-mau/work/voice.wav`. Tệp có tồn tại, không có tiến trình FFmpeg còn chạy; sandbox không cho đọc ACL để tìm nguyên nhân. Vì vậy chưa chạy được `run --continue`, chưa lưu lại golden, và chưa chứng minh `golden check` thật đạt 2 lần. Golden đang có từ trước thiếu `transcript.json`; code mới sẽ yêu cầu lưu lại trước khi check.
- **Kết quả ngoài repo:** Không ghi được `D:\AI\_DIEU_PHOI\ket-qua-codex\KVAI-M3B\TRA_LOI.md`; phép thử ghi tệp trả `PermissionError [Errno 13]`. Bảng đo, lệnh và giới hạn đã được ghi tại mục bàn giao này.
- **Trạng thái Git:** Chỉ có 6 tệp sửa trong phạm vi và thư mục `dna/thuong-mai/v1/golden/` chưa được theo dõi từ đầu lượt; không sửa `edit_plan.json` hay tệp ngoài phạm vi.
- **Rủi ro/đề xuất:** Cần xử lý quyền đọc FFmpeg trên `thanh-pham/video-mau/work/voice.wav`, sau đó chạy `run --continue`, `golden save`, và hai `golden check` liên tiếp. Cần cấp quyền ghi thư mục kết quả điều phối để tạo `TRA_LOI.md`. Không sửa kế hoạch.


### Bàn giao của thợ — KVAI-M4A

- **Trạng thái:** Hoàn tất phạm vi dựng video thật cho `toi-gian` và `dien-anh` trên nhánh `task/KVAI-M4A`; không sửa mã, không commit/push/đổi nhánh. Đã tiếp tục từ đúng điểm `LÀM TIẾP`: không chạy lại prep hoặc ghi lại kế hoạch `toi-gian`.
- **Đã làm:** Tiếp tục render `toi-gian`, lưu và kiểm golden; chạy prep `dien-anh`, đọc các tệp prep được phép, viết `edit_plan.json`, render, lưu và kiểm golden. Không mở/xem video. Không chạy test vì task chỉ yêu cầu dựng dữ liệu, không sửa mã.

| Phong cách | Lệnh dựng tiếp | Điểm khớp | Chỉ số lệch | Cảnh báo số | Mục `bo / sua_chu / tu_khoa / nhan / canh_phu` | Thời gian gần đúng |
|---|---|---:|---|---|---|---|
| `toi-gian` | `run ... --continue` mã 0; 8/8 kiểm bắt buộc đạt; video 70.900 s | 84,6% | `pause` 0.000 (dải 0.112–0.438); `shot_len_than` 26.500 (dải 1.050–4.950) | C2: đổi “một trăm phần trăm” thành `100%` | 0 / 5 / 1 / 0 / 1 | `--continue` ~5 phút; `golden save` ~4 giây; `golden check` ~4 phút |
| `dien-anh` | `run ... --continue` mã 0; 8/8 kiểm bắt buộc đạt; video 71.833 s | 84,6% | `color_yavg` 116.855 (dải 60.198–68.394); `cut_framing_change_ratio` 0.429 (dải 0.470–0.730) | C2: đổi “một trăm phần trăm” thành `100%` | 0 / 5 / 5 / 3 / 2 | prep `run` ~4 phút; `--continue` ~5 phút; `golden save` ~4 giây; `golden check` ~5 phút |

- **Tệp đã tạo/sửa:** Tạo `thanh-pham/video-mau-dien-anh/work/edit_plan.json`; `golden save` tạo `dna/toi-gian/v1/golden/` và `dna/dien-anh/v1/golden/`; cập nhật `HANDOVER.md`. Hai video đầu ra nằm tại `thanh-pham/video-mau-toi-gian/video-mau-toi-gian__toi-gian.mp4` và `thanh-pham/video-mau-dien-anh/video-mau-dien-anh__dien-anh.mp4`.
- **Lệnh và kết quả:**
  - `.venv\Scripts\python.exe -m kvai run "dau-vao/video-mau-toi-gian.mp4" --style toi-gian --san-pham vi-nu-den --continue` → mã 0, 8/8 đạt.
  - `.venv\Scripts\python.exe -m kvai golden save video-mau-toi-gian --style toi-gian` → mã 0; `golden check --style toi-gian` → mã 0, “Mẫu chuẩn đạt”.
  - `.venv\Scripts\python.exe -m kvai run "dau-vao/video-mau-dien-anh.mp4" --style dien-anh --san-pham vi-nu-den` → mã 0, prep xong.
  - `.venv\Scripts\python.exe -m kvai run "dau-vao/video-mau-dien-anh.mp4" --style dien-anh --san-pham vi-nu-den --continue` → mã 0, 8/8 đạt.
  - `.venv\Scripts\python.exe -m kvai golden save video-mau-dien-anh --style dien-anh` → mã 0; `golden check --style dien-anh` → mã 0, “Mẫu chuẩn đạt”. Trước mỗi golden check đã xác nhận không có `golden/work/` cần xóa.
  - `git diff --check` → sạch trước khi cập nhật bàn giao. `git status --short --branch` sau khi tạo golden: nhánh `task/KVAI-M4A`, chỉ có hai thư mục golden mới; `HANDOVER.md` là tệp đã theo dõi và được cập nhật trong mục này. Không chạy pytest vì không sửa mã.
- **Rủi ro/giới hạn:** Golden check cho cả hai phong cách đạt, nhưng điểm khớp tổng thể là 84,6% và các chỉ số lệch đã liệt kê ở bảng; QC vẫn đạt toàn bộ kiểm bắt buộc. Mỗi báo cáo có một cảnh báo đổi chữ thành số tại C2, cần người duyệt nghe lại. Theo yêu cầu task, không xem `qc_sheet.png` hay video.
- **Đề xuất sửa kế hoạch:** Không có.

### Bàn giao của thợ — KVAI-M4C

- **Trạng thái:** Đã triển khai và dựng lại `toi-gian`, `dien-anh` trên nhánh `task/KVAI-M4C`; không commit/push/đổi nhánh. Hai phong cách đạt QC bắt buộc 8/8 và golden check mã 0. Golden `thuong-mai` không được lưu lại; check cuối QC đạt nhưng ba chỉ số khác mẫu đã duyệt để Claude quyết định.
- **Nguyên nhân gốc:**
  - `cuts._boundaries()` trả về ngay khi có ranh giới câu, không xét khoảng từ. Với `toi-gian`, ranh giới tại khoảng 30,14 s và 60,00 s làm `split_long()` chọn cú máy 29,74 s; QC ghi `shot_len_than=26,5 s`. Nay ưu tiên ranh giới câu gần, nhưng dùng khoảng từ an toàn khi ranh giới câu quá xa. Chọn section theo thời gian đầu ra để áp dụng nhịp mở/thân/kết đúng vị trí.
  - `_qc()` lấy mốc ảnh bằng phép lặp modulo trên mối cắt. Ít mối cắt làm 12 ô lặp khung; nhiều mối cắt khiến 12 mốc đầu chỉ phủ nửa video. Nay lấy 12 mốc trải đều toàn video và lấy đều mối cắt khi có hơn 12.
  - Màu `dien-anh` bị kẹp `color_brightness` ở −0,08 trong khi Y nguồn là 140,0 và DNA nhắm 64,3, khiến đầu ra cũ đạt Y=116,855. Đã nới dải sáng/tương phản và thêm sàn Y toàn khung 95 cùng sàn luma mặt 90; luma mặt đo trong hộp từ `faces.json`.
  - Cắt cú máy ở điểm giữa từ hoặc từ nhấn có thể nằm giữa khung. FFmpeg làm tròn khung riêng từng đoạn, gây lệch thời lượng hoặc cắt từ. Nay điểm cắt chỉ chọn khung nằm giữa hai từ; điểm nhấn không có khung an toàn thì bỏ qua.
- **Kết quả trước/sau:**

  | Phong cách | Điểm khớp | `shot_len_than` | `pause` | `color_yavg` | Chỉ số khác |
  |---|---:|---:|---:|---:|---|
  | `toi-gian` | 84,6% → 92,9% | 26,500 → 3,350 s | 0,000 → 0,000 s | 125,009 → 124,393 | Đoạn mở 2,100 s; 20 đoạn; duration 70,900 s |
  | `dien-anh` | 84,6% → 92,9% | 3,060 → 3,100 s | 0,137 → 0,137 s | 116,855 → 99,656 | `cut_framing_change_ratio` 0,429 → 0,722; duration 71,833 s |

  Luma mặt `dien-anh` đo trên 12 khung có mặt được nhận diện: đầu vào **123,66**, đầu ra **91,88** (trung vị); đạt sàn cấu hình 90. `color_yavg` nằm ngoài dải DNA cũ có chủ đích để đạt mục tiêu ~90–100 và giữ mặt đủ sáng.
- **Còn dở / giới hạn:** `pause` của `toi-gian` vẫn 0,000. Khoảng giữa câu sau dựng là **[0,000; 0,000; 0,273] s**, trung vị bằng 0; transcript có hai ranh giới câu liền nhau và không có khoảng lặng nguồn để giữ. Muốn đạt `pause>0` cần quyết định thêm khoảng lặng đầu ra hoặc đổi phép chấm; cả hai vượt phạm vi tệp được phép (không sửa `kvai/models.py`, `kvai/qc/score.py` hay render audio). Không làm giả số đo.
- **Golden:** `golden save` và `golden check` của `toi-gian` và `dien-anh` đều mã 0, “Mẫu chuẩn đạt”. `golden check --style thuong-mai` dựng QC 8/8 nhưng so khớp golden báo ba chỉ số lệch: `shot_len_mo_dau` 1,29 → 2,10 s (Δ0,81); `shot_len_than` 1,64 → 2,26 s (Δ0,62); `cut_framing_change_ratio` 0,35 → 0,666667 (Δ0,316667). Đây là thay đổi có chủ đích do chia cú máy/đổi khung an toàn; **không lưu lại golden `thuong-mai`** để Claude quyết định.
- **Ảnh soát:** Đã chạy `kvai qc` tạo lại sheet và xem ảnh. Mỗi sheet có 12 mốc khác nhau phủ toàn video (`toi-gian` 1,81–67,23 s; `dien-anh` 1,81–68,78 s), với mối cắt lấy mẫu đều. Mặt trong sheet `dien-anh` vẫn rõ.
- **Tệp mã/cấu hình/test đã sửa:** `kvai/timeline/cuts.py`, `kvai/timeline/build.py`, `kvai/timeline/color.py`, `kvai/pipeline.py`, `kvai.toml`, `tests/test_timeline_build.py`, `tests/test_pipeline.py`.
- **Đầu ra được phép đã cập nhật:** video, `work/timeline.json`, `work/score.json`, `work/qc_report.md`, `work/qc_sheet.png` của hai video; golden riêng của `toi-gian` và `dien-anh`. Không cập nhật golden `thuong-mai`.
- **Lệnh và kết quả:**
  - TDD: test cú máy dài, mốc sheet và căn khung ban đầu FAIL; sau sửa các test đạt. `.venv\Scripts\python -m pytest -q -m "not slow"` → **186 passed in 504.72s**.
  - `.venv\Scripts\python -m kvai run "dau-vao/video-mau-toi-gian.mp4" --style toi-gian --san-pham vi-nu-den --continue` → QC **8/8**, duration 70,900 s khớp timeline, từ nguyên vẹn.
  - `.venv\Scripts\python -m kvai run "dau-vao/video-mau-dien-anh.mp4" --style dien-anh --san-pham vi-nu-den --continue` → QC **8/8**, duration 71,833 s khớp timeline, từ nguyên vẹn.
  - `golden save video-mau-toi-gian --style toi-gian`; `golden check --style toi-gian` → **mã 0**.
  - `golden save video-mau-dien-anh --style dien-anh`; `golden check --style dien-anh` → **mã 0**.
  - `golden check --style thuong-mai` → QC **8/8**, so khớp golden báo ba chỉ số lệch ở trên; không lưu lại.
  - `kvai qc video-mau-toi-gian --style toi-gian` và `kvai qc video-mau-dien-anh --style dien-anh` → tạo sheet; xác nhận 12 mốc không lặp.
  - `git diff --check` → sạch. `git status --short --branch` → nhánh `task/KVAI-M4C`, thay đổi chỉ trong mã/test/cấu hình và golden được phép. Không commit/push.
- **Đề xuất sửa kế hoạch:** Claude xem xét ba chênh lệch golden `thuong-mai`. Nên làm rõ cách xử lý yêu cầu `pause>0` khi âm thanh nguồn không có khoảng nghỉ và truyền FPS vào `split_long()` để chọn điểm cắt nguyên khung trong khoảng giữa hai từ.
### Bàn giao của thợ — GD1A-TU-DONG (10/12/2026)

- **Trạng thái:** Đã triển khai A–D và test trên `task/GD1A-TU-DONG`; không commit/push. Lượt chạy thật chưa thực hiện được.
- **Đã thêm:** `kvai/tu_dong.py`, `kvai/goi_dang.py`, lệnh `tu-dong`/`goi-dang`, mẫu `mau-dang/`, cấu hình `[tu_dong]`, hỗ trợ VideoToolbox + fontsdir theo nền tảng, API/thẻ Dashboard và e2e L. Gói đăng sinh video-9x16, SRT, hai ảnh bìa, hai caption và phiếu kiểm.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` **199 passed**; `npm.cmd test` **205/205**; `npx.cmd playwright test -g "L —" --reporter=line` **1 passed**; validate-assets, smoke-test, studio typecheck và `git diff --check` mã 0. Validator/smoke còn cảnh báo thiếu PNG tách nền ở hai sản phẩm đã có từ trước.
- **Chạy thật:** Chưa bắt đầu, 0 giây, chưa có trạng thái/gói đăng. Tạo `.pytest_tmp/tu-dong-that` bị Windows trả `Access denied`, nên không thể đặt hard link đúng đường dẫn yêu cầu. Video nguồn được băm trước/sau, cùng SHA256 `2503D20DBFE478EE3827B41680EFBF95F335EDE0FD98D0E1A505FE5AA038A6F1`; không tạo link và không sửa video.
- **Rủi ro:** Cần cho phép ghi vào thư mục temp chỉ định và chạy lại để xác nhận hình/âm thanh, cover, SRT và nội dung gói trên video thật.

### Bàn giao Codex — GD1A-TU-DONG, Vòng sửa 2 cuối (14/12/2026)

- **Đã làm:** R2-1 cắt cụm theo khoảng nghỉ lớn nhất (hòa lấy điểm muộn, không cắt cụm giá); R2-2 bỏ lời chào đầu theo tiền tố dài nhất; R2-3 áp dụng cho chữ bìa/hook/tóm tắt; R2-4 tự cảnh báo edit plan còn là draft và không lặp cảnh báo; R2-5 khóa bận ở chế độ `once` in thông báo, trả 1.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` **219 passed**; `npm.cmd test` **207/207**; `node scripts/validate-assets.mjs` OK (3 cảnh báo PNG tách nền đã có); `git diff --check` sạch.
- **Fixture thật có sẵn:** bìa `Siêu phẩm hot nhất mùa lễ năm nay một sản`; hook `Siêu phẩm hot nhất mùa lễ năm nay một sản phẩm bán tết noel làm quà cho ngày lễ tình nhân một chiếc ví thật sự phải nói là độc bản duy nhất?`; `tom_tat` `Trên thị trường chưa có mẫu mã nào được các nhà sản xuất khác đưa đến tay cho các bạn hôm nay tôi sẽ hướng dẫn các bạn sử dụng một mẫu ví. Đơn giản mục tiêu chính là. đó là thời trang và tiện dụng da thật da bò một trăm phần trăm các đường may phải nói là tinh tế đến từ những…`.
- **Rủi ro:** chỉ chạy hàm nội dung trên JSON fixture, không dựng lại gói/video. Không sửa CapCut hoặc dữ liệu sản phẩm; không gọi mạng/API; không commit/push/merge.

### Tích hợp xuất bản nháp CapCut Pro cục bộ — 0 AI Credits (12/12/2026, Antigravity — chưa commit)

- **Đã thêm:** Gói `kvai/capcut/` (`spec.py`, `policy.py`, `builder.py`, `from_timeline.py`), 3 lệnh CLI (`kvai capcut`, `kvai capcut-tu-spec`, `kvai capcut-status`) và test `tests/test_capcut_export.py`.
- **An toàn Pro-Only:** `policy.assert_pro_only` kiểm duyệt 100% JSON trước khi ghi đĩa, khóa cứng toàn bộ cờ AIGC/AI Credits/Smart Cutout/URL từ xa; cập nhật `root_meta_info.json` luôn sao lưu `.bak` và ghi nguyên tử.
- **Kiểm tra:** `.venv\Scripts\python -m pytest -q -m "not slow"` **215 passed** (gồm 4 test mới trong `tests/test_capcut_export.py`). Không thay đổi video nguồn hay dữ liệu CapCut thật trên máy; chưa commit/push.

### Bàn giao — GD2-BIEN-THE-QC (15/12/2026)
- **Đã viết:** A–F: TOML 2–5 biến thể; chốt chữ dùng chung; khớp `mo_dau`/`cat_tu` bằng `_word_times`; renderer tạo 9:16 + 4:5 từ video không phụ đề và `audio_final.wav`, dời/cắt phụ đề/nhãn/cảnh phụ, hook và CTA; CSV BOM + phiếu kiểm + cache + cô lập lỗi; CLI, Dashboard API/thẻ, skill Luồng 5 và tài liệu.
- **Tệp:** `kvai/bien_the.py`, `kvai/render/bien_the.py`, `kvai/chu_dang.py`, `kvai/cli.py`, `kvai/config.py`, `kvai.toml`, `kvai/render/ass.py`, `tests/test_bien_the.py`, `scripts/dashboard-server.mjs`, `dashboard/app.js`, `tests/e2e/luong-chinh.spec.ts`, skill `auto-style-video-editor`, `docs/HIEN_TRANG.md`, `docs/NHAT_KY.md`, hai HANDOVER.
- **Kiểm tra:** pytest not-slow 276 passed; test dựng FFmpeg slow 1 passed; Node 207/207; Playwright e2e tự động 1/1. Validator/smoke-test/diff-check sẽ được ghi sau lượt cuối.
- **Đầu ra thật:** Chưa tạo trên video thật; chỉ fixture nhỏ cho test dựng. Không gọi mạng/API, không phát sinh chi phí, không đăng quảng cáo.
- **Rủi ro:** Chờ chủ dự án xem/nghe 3 giây đầu và thẻ CTA ở hai tỉ lệ, kiểm chỗ nối tiếng trên bản dựng được phép. Không commit/push/merge.

### GD2 — Vòng sửa 1 (15/12/2026)
- Đã sửa phụ đề/cắt chữ, co lặng WAV, đếm CSV chuẩn, cảnh báo theo biến thể, vị trí hook 4:5 và cỡ CTA.
- Kiểm tra: pytest mục tiêu 73 passed; Node 208/208; e2e 1/1; diff-check sạch (cảnh báo Git LF→CRLF).
- Rủi ro: chưa xem/nghe fixture quảng cáo thật; không chạy full pytest.
