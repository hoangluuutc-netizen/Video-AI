# Kế hoạch bổ sung: Hướng 3 — làm sạch video nói + chất hình TVC + cảnh phụ

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đổi `kvai` sang hướng 3: DNA "chất hình" học từ TVC (màu, nhịp cảnh, chữ đồ họa), "nhịp nói" lấy từ thông số mặc định, và chèn cảnh quay sản phẩm (cảnh phụ) từ kho của chủ dự án.

**Architecture:** Giữ nguyên lược đồ `StyleDNA` cho khâu dựng, chỉ đổi nguồn: trường nhịp nói điền từ `kvai.toml [nhip_noi]`, trường chất hình đo từ TVC, thêm `broll_shot_len` + `text_style`. Kho cảnh có danh mục chữ do Claude viết một lần; khâu quyết định chọn cảnh bằng neo chữ (`canh_phu`), timeline đặt cảnh phụ "thay hình, giữ tiếng", FFmpeg chồng cảnh phụ theo thời gian.

**Tech Stack:** như kế hoạch gốc (Python 3.12, FFmpeg 9.0.2, RapidOCR, PySceneDetect, pydantic, pytest).

**Spec:** `docs/superpowers/specs/2026-12-02-huong-3-ket-hop-design.md` (bổ sung cho `docs/superpowers/specs/2026-12-01-auto-style-video-editor-design.md`). Kế hoạch gốc: `docs/superpowers/plans/2026-12-01-auto-style-video-editor.md` — **mọi mục chung của kế hoạch gốc vẫn áp dụng**; tệp này chỉ ghi phần thêm/sửa.

## Global Constraints (bổ sung)

- Nhịp nói (khoảng nghỉ, độ dài cú máy, mức khung, zoom, phụ đề, độ to, nhạc) lấy từ `kvai.toml [nhip_noi]`, **không học từ mẫu**.
- Không dùng hình hay nhạc của TVC mẫu trong video ra.
- Cảnh phụ: tổng **≤ 40%** thời lượng ra, cách nhau **≥ 3 s**, không bắt đầu trước **2 s**; **thay hình, giữ tiếng**; âm gốc của clip cảnh phụ bị bỏ.
- Nhãn tính năng **≤ 5 từ**, mọi từ phải có trong câu neo (so sau `text.norm`).
- Độ to ra **−14 LUFS**, đỉnh ≤ −1 dBTP (không lấy theo TVC).
- Kho cảnh `kho-canh/<ma-san-pham>/`: video và `.work/` không vào git; `danh-muc.json` vào git.

## Review Focus

1. **TVC có viền đen letterbox** (Chanel/Dior 2.39:1 trong khung 16:9) → màu và chữ đo trên phần hình thật, không lẫn viền đen. → test ở Task 23.
2. **Video mẫu không lời / không phụ đề / không mặt** → `build-dna` vẫn chạy hết, không đòi mô hình ASR. → test ở Task 23.
3. **Clip kho cảnh ngang 16:9, sản phẩm lệch một bên** → khung dọc cắt theo `chu_the_x`, không cắt mất sản phẩm. → test ở Task 26.
4. **Cảnh phụ phủ qua nhiều mối nối đoạn nói** → hình cảnh phụ liền, tiếng người nói liền, độ dài tiếng = hình. → test ở Task 27.
5. **Thêm clip mới vào kho đã có danh mục** → chỉ cảnh mới vào bản nháp, mô tả cũ giữ nguyên. → test ở Task 24.

---

## Kiểu dữ liệu bổ sung (`kvai/models.py`, Task 22) — mọi trường mới có mặc định, mô hình cũ vẫn đọc được

```python
class TextMetrics(BaseModel): y_center: list[float]; height: list[float]; color: str; box: bool; box_color: str | None
# VideoMetrics thêm:  text: TextMetrics | None = None;  letterbox: Rect | None = None
class TextStyle(BaseModel): y_center: Band; height: Band; color: str; box: bool; box_color: str | None; font_file: str = ""; font_size: int = 0
# StyleDNA thêm:      broll_shot_len: Band | None = None;  text_style: TextStyle | None = None
# DnaOverrides thêm:  text_color: str | None = None;  text_box_color: str | None = None
class BrollScene(BaseModel):
    id: str; file: str; bat_dau: float; ket_thuc: float; fingerprint: str
    mo_ta: str = ""; the: list[str] = []; chu_the_x: float = 0.5
    chat_luong: Literal["tot", "rung", "mo"] = "tot"; color: ColorStats | None = None
class BrollCatalog(BaseModel): san_pham: str; scenes: list[BrollScene] = []
class BrollPick(Anchor): canh: str; nhan: str | None = None
# EditPlan thêm:      canh_phu: list[BrollPick] = []
class ResolvedBroll(BaseModel): word_ids: list[int]; scene: BrollScene; label: str | None
# ResolvedPlan thêm:  broll: list[ResolvedBroll] = []
class BrollOverlay(BaseModel):
    out_start: float; out_end: float; file: str; src_start: float
    crop: Rect; crop_end: Rect | None = None; color: ColorParams = ColorParams()
class LabelEvent(BaseModel): text: str; start: float; end: float; y_center: int
# Timeline thêm:      broll: list[BrollOverlay] = [];  labels: list[LabelEvent] = [];  text_style: TextStyle | None = None
```

## Thông số mới (`kvai.toml`, Task 22)

`[nhip_noi]` (đúng bảng chủ dự án duyệt; mảng 3 số = `[p25, median, p75]`):

```toml
[nhip_noi]
pause = [0.15, 0.25, 0.40]
shot_len_mo_dau = [1.2, 1.8, 2.5]
shot_len_than = [1.5, 3.0, 4.5]
shot_len_ket = [1.5, 3.0, 4.5]
framing_levels = [0.22, 0.26]
eye_y = [0.31, 0.33, 0.35]
cut_framing_change_ratio = [0.5, 0.6, 0.7]
push_in_ratio = 0.2
caption_y_center = [0.64, 0.66, 0.68]
caption_height = [0.037, 0.04, 0.043]
words_per_chunk = [3, 4, 5]
caption_lines = 2
caption_mode = "cum"
caption_main_color = "#FFFFFF"
caption_highlight_color = "#FFD400"
caption_font_file = "assets/fonts/BeVietnamPro-ExtraBold.ttf"
lufs = -14.0
music_offset_db = -20.0
broll_max_ratio = 0.4
broll_min_gap_s = 3.0
broll_start_after_s = 2.0
broll_push_in = 0.05
broll_default_len_s = 2.0
```

`[params]` thêm: `graphic_text_s=1.0` · `graphic_text_max_s=8.0` (dài hơn = logo, loại) · `letterbox_min_frac=0.04` · `text_box_ring=0.4` · `text_box_std_max=18` · `text_box_contrast_min=60` · `broll_min_scene_s=0.8` · `broll_max_scene_s=8.0` · `broll_split_s=6.0`.

`Config` thêm thuộc tính `nhip_noi: dict` (đọc `data.get("nhip_noi", {})`).

---

# Mốc M1C — Bộ đo & DNA cho TVC (giao Codex: Task 22 + 23)

### Task 22: Kiểu dữ liệu, `[nhip_noi]`, tổng hợp DNA kiểu hướng 3

**Files:**
- Modify: `kvai/models.py`, `kvai.toml`, `kvai/config.py`, `kvai/dna/synth.py`, `kvai/dna/consistency.py`, `tests/conftest.py` (fixture)
- Test: `tests/test_models.py`, `tests/test_config.py`, `tests/test_dna_synth.py`

**Interfaces:**
- Produces: mô hình mục "Kiểu dữ liệu bổ sung"; `Config.nhip_noi`; `synth.text_style(metrics: list[VideoMetrics]) -> TextStyle | None` (None nếu < một nửa số video có `text`; `box` theo đa số; `color`, `box_color` lấy giá trị xuất hiện nhiều nhất); `synth.synthesize(metrics, style, version, nhip: dict | None = None) -> StyleDNA`:
  - `nhip is None` → **giữ nguyên hành vi cũ** (test cũ phải đạt).
  - `nhip` có → chất hình từ `metrics`: `color` (như cũ), `broll_shot_len = band(độ dài mọi cú máy của mọi video)`, `text_style`, `has_music` = đa số video có `audio.lufs > MUSIC_MIN_LUFS` (hằng số `-45.0` trong `synth.py`; TVC không lời nên không dùng `music_offset_db` được), `broll_ratio` (trung bình). Nhịp nói từ `nhip`: `pause`, `shot_len` 3 đoạn, `framing_levels`, `eye_y`, `cut_framing_change_ratio`, `push_in_ratio`, `caption` (y_center, height, words_per_chunk, lines, mode, main_color, font_file = `caption_font_file`), `audio.lufs = nhip.lufs`, `audio.music_offset_db = nhip.music_offset_db`, `speech_rate=None`, `has_title=False`. **Không bao giờ báo lỗi vì thiếu phụ đề** khi có `nhip`.
  - Màu nhấn phụ đề khi có `nhip`: `text_style.box_color` nếu `text_style.box`; ngược lại `text_style.color` nếu khác `#FFFFFF`; ngược lại `caption_highlight_color`.
  - `consistency._features` đổi sang: trung vị độ dài cú máy, `yavg`, `satavg`, `uavg`, `vavg`, `lufs`, có chữ đồ họa (0/1), trung vị `text.height` (thiếu → NaN, như cũ).
- Fixture `tvc_metrics`: 3 `VideoMetrics` không lời (`pauses=[]`, `speech_rate=None`), không phụ đề (`caption=None`), cú máy không mặt có độ dài `[1.0, 1.5, 2.0, 2.5]`, `text=TextMetrics(y_center=[0.2], height=[0.05], color="#FFFFFF", box=True, box_color="#0E7C86")`, `audio.lufs=-16`. Fixture `tvc_metrics_no_text` = như trên nhưng `text=None`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_config_has_nhip_noi():
    assert load_config().nhip_noi["pause"] == [0.15, 0.25, 0.40]

def test_old_style_dna_json_still_loads():          # dna_min.json chưa có trường mới
    dna = StyleDNA.model_validate_json(Path("tests/fixtures/dna_min.json").read_text(encoding="utf-8"))
    assert dna.broll_shot_len is None and dna.text_style is None

def test_synthesize_huong3_uses_nhip(tvc_metrics):
    dna = synth.synthesize(tvc_metrics, "s", 1, nhip=load_config().nhip_noi)
    assert dna.pause == Band(p25=0.15, median=0.25, p75=0.40)
    assert dna.shot_len["mo_dau"].median == 1.8 and dna.framing_levels == [0.22, 0.26]
    assert dna.caption.words_per_chunk.median == 4 and dna.caption.lines == 2 and dna.caption.mode == "cum"
    assert dna.audio.lufs == -14.0 and dna.audio.music_offset_db == -20.0 and dna.speech_rate is None
    assert dna.broll_shot_len.median == pytest.approx(1.75) and dna.audio.has_music
    assert dna.caption.highlight_color == "#0E7C86" and dna.text_style.box

def test_synthesize_huong3_without_text(tvc_metrics_no_text):
    dna = synth.synthesize(tvc_metrics_no_text, "s", 1, nhip=load_config().nhip_noi)
    assert dna.text_style is None and dna.caption.highlight_color == "#FFD400"
    assert dna.caption.font_file == "assets/fonts/BeVietnamPro-ExtraBold.ttf"

def test_consistency_splits_dark_and_bright(tvc_metrics):
    dark = [m.model_copy(update={"color": m.color.model_copy(update={"yavg": 40, "satavg": 20})}, deep=True) for m in tvc_metrics]
    bright = [m.model_copy(update={"color": m.color.model_copy(update={"yavg": 170, "satavg": 60})}, deep=True) for m in tvc_metrics]
    r = consistency.check({f"t{i}": m for i, m in enumerate(dark + bright)})
    assert r.clusters and sorted(map(len, r.clusters)) == [3, 3]
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy toàn bộ** `pytest -q -m "not slow"` → PASS (gồm mọi test cũ).

### Task 23: Bộ đo TVC (viền đen, chữ đồ họa, không cần lời) + `build-dna` không cần ASR

**Files:**
- Modify: `kvai/media.py`, `kvai/measure/color.py`, `kvai/measure/captions.py`, `kvai/measure/video.py`, `kvai/dna/build.py`, `kvai/dna/report.py`, `kvai/render/ass.py`
- Test: `tests/test_media.py`, `tests/test_measure_color_audio.py`, `tests/test_measure_captions.py`, `tests/test_measure_video.py`, `tests/test_dna_build.py`, `tests/test_ass_style.py`

**Interfaces:**
- Consumes: Task 22.
- Produces:
  - `media.cropdetect(src: Path, duration: float) -> Rect | None` — FFmpeg `cropdetect=limit=24:round=2` trên ~10 điểm rải đều; trả vùng hình thật khi viền bị cắt ≥ `letterbox_min_frac` chiều cao **hoặc** chiều rộng; không có viền → `None`.
  - `color.signalstats(src, start, end, crop: Rect | None = None) -> ColorStats` (có `crop` → `crop=w:h:x:y` trước `signalstats`).
  - `captions.detect_all(frames) -> list[tuple[float, list[Box]]]`; `captions.analyze(frames, words, frame_h, fixed_s, detected=None)` (có `detected` → **không dò lại**); `captions.graphic_text(frames, detected, frame_h, min_s, params) -> TextMetrics | None` — track chữ đứng yên ≥ `min_s` (`graphic_text_s`); `y_center`/`height` theo tỉ lệ khung; `color` = màu chính (`dominant_colors`); **khối nền**: vành quanh hộp dày `text_box_ring` × chiều cao hộp; độ lệch chuẩn màu vành (trung bình 3 kênh) < `text_box_std_max` **và** màu vành cách màu chữ > `text_box_contrast_min` (khoảng cách RGB) → `box=True`, `box_color` = màu trung vị của vành; không có track nào → `None`.
  - `measure_video(src, cfg, words=None, faces=None, work=None, normalized: bool = False)` — `normalized=True` → không chuẩn hóa lại; `words=[]` → **không gọi ASR** (pauses rỗng, speech_rate None); có `letterbox` → cắt viền trước khi dò chữ và đo màu; dò chữ **một lần** (`detect_all`) rồi dùng cho cả `analyze` và `graphic_text`; ghi `text`, `letterbox`.
  - `build.draft(refs_dir, style, cfg)` — **không ASR, không kiểm `[asr] model`, không thư mục `transcripts/`**; gọi `measure_video(normalized, cfg, words=[], work=…, normalized=True)`; `synth.synthesize(..., nhip=cfg.nhip_noi)`.
  - `build.finalize` — nếu `text_style`: `font_file` = `font_file` của overrides (dùng chung với phụ đề), `font_size = fonts.calibrate_size(font, text_style.height.median * 1920)`; áp `text_color`/`text_box_color` của overrides nếu có; `captions_base.ass` thêm kiểu `Label`.
  - `ass.header(style, title_size, label: TextStyle | None = None)` — có `label` → `Style: Label,…` (có khối nền: `BorderStyle=3`, `BackColour` = `box_color`; không: viền 6 như phụ đề).
  - `report.md` thêm mục **"Nhịp nói (mặc định, `kvai.toml [nhip_noi]`)"** (bảng giá trị) và **"Chất hình (từ TVC)"** (màu, `broll_shot_len`, `text_style` kèm ô màu).

- [ ] **Step 1: Viết test hỏng**

```python
def test_cropdetect_finds_letterbox(tmp_path):
    src = tmp_path / "lb.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=1920x800:d=2", "-vf", "pad=1920:1080:0:140:black", str(src)])
    r = media.cropdetect(src, 2.0)
    assert r is not None and r.h == pytest.approx(800, abs=8) and r.y == pytest.approx(140, abs=8)

def test_cropdetect_none_without_bars(make_video):
    assert media.cropdetect(make_video(seconds=2.0, size="1920x1080"), 2.0) is None

def test_signalstats_crop_ignores_bars(tmp_path):        # cùng nội dung, có/không viền → yavg gần nhau khi có crop
    plain, lb = tmp_path / "p.mp4", tmp_path / "lb.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=1920x800:d=2", str(plain)])
    ffmpeg.run(["-i", str(plain), "-vf", "pad=1920:1080:0:140:black", str(lb)])
    a = color.signalstats(plain, 0, 2).yavg
    b = color.signalstats(lb, 0, 2, crop=Rect(x=0, y=140, w=1920, h=800)).yavg
    assert abs(a - b) <= 3

def test_graphic_text_box_detected():                     # khung 720x1280, hộp xanh ngọc + chữ trắng đứng yên 2 s
    frames = [(t / 2, _frame_with_label("CHỐNG DÍNH", box=(14, 124, 134))) for t in range(4)]
    tm = captions.graphic_text(frames, captions.detect_all(frames), 1280, 1.0, load_config().params)
    assert tm is not None and tm.box and tm.color == "#FFFFFF"

def test_graphic_text_none_when_brief():                  # chữ chỉ hiện 1 khung (0,5 s)
    frames = [(0.0, _frame_with_label("CHỐNG DÍNH", box=None)), (0.5, _blank()), (1.0, _blank())]
    assert captions.graphic_text(frames, captions.detect_all(frames), 1280, 1.0, load_config().params) is None

def test_measure_video_without_speech_skips_asr(make_video, monkeypatch, tmp_path):
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được gọi ASR")))
    m = measure_video(make_video(seconds=2.0), load_config(), words=[], faces=[], work=tmp_path)
    assert m.pauses == [] and m.speech_rate is None

def test_draft_runs_without_asr_model(tmp_path, make_video, monkeypatch):
    refs = tmp_path / "mau"; refs.mkdir(); shutil.copy(make_video(seconds=2.0), refs / "a.mp4")
    cfg = cfg_with_root(tmp_path); cfg.asr["model"] = ""
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được gọi ASR")))
    vdir = build.draft(refs, "s", cfg)
    assert (vdir / "draft" / "dna_measured.json").exists() and not (vdir / "draft" / "transcripts").exists()

def test_ass_label_style_with_box(caption_style):
    ts = TextStyle(y_center=Band(p25=.2, median=.2, p75=.2), height=Band(p25=.05, median=.05, p75=.05),
                   color="#FFFFFF", box=True, box_color="#0E7C86", font_file="assets/fonts/BeVietnamPro-Bold.ttf", font_size=90)
    h = ass.header(caption_style, None, label=ts)
    line = next(l for l in h.splitlines() if l.startswith("Style: Label,"))
    assert ",3," in line and ass.color("#0E7C86") in line
```

(`_frame_with_label(text, box)`, `_blank()`: hàm trợ giúp trong tệp test, trả mảng **BGR** 1280×720 (dọc) như `media.iter_frames`, nền xám 90; vẽ bằng Pillow với `assets/fonts/BeVietnamPro-Bold.ttf` cỡ 56 ở y ≈ 250; `box` = màu RGB của hộp nền phủ quanh chữ đệm 20 px, `None` = không hộp.)

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy toàn bộ** → PASS.

### Task 11 (sửa): Học DNA từ 11 TVC — Claude + chủ dự án

- [ ] **Step 1:** `python -m kvai build-dna mau --style tam` (đo cả 11 video để xem nhóm). Đọc `consistency.md` + ảnh lưới; đề xuất nhóm cho chủ dự án (dự đoán: `sang-trong`, `gia-dung`; video hướng dẫn unboxing, Coca-Cola có thể đứng riêng; video 09 là tổng hợp 10 TVC dài 6 phút).
- [ ] **Step 2: DỪNG — chủ dự án chốt nhóm** → chuyển video vào `mau/<phong-cach>/` (Claude làm sau khi được đồng ý), xóa `dna/tam/`.
- [ ] **Step 3:** Mỗi phong cách: `build-dna mau/<phong-cach> --style <phong-cach>` → Claude xem ảnh lưới + `fonts.png` → `claude_overrides.json` (font gần chữ đồ họa nhất, sửa `text_color`/`text_box_color` nếu đo lệch) + `rules.md` (loại từ tô màu, mật độ zoom nhấn ≤ 1 lần/6 s, khi nào chèn cảnh phụ, giọng nhãn tính năng) → `--finalize`.
- [ ] **Step 4: DỪNG — chủ dự án đọc `report.md`** từng phong cách → `--approve`. Commit `dna/` (trừ `draft/work/`), ghi nhật ký. **Chốt mốc M1.**

# Mốc M2 (phần còn lại) — dựng có cảnh phụ

Thứ tự giao: **M2B** = Task 14–16 gốc · **M2C** = Task 24 + 25 · **M2D** = Task 17 gốc + Task 26 · **M2E** = Task 18 gốc + Task 27 · **M2F** = Task 19 gốc + Task 28. Task 14–19 gốc làm đúng như kế hoạch gốc, trừ chỗ các task dưới đây sửa.

### Task 24: Kho cảnh phụ — quét, ảnh lưới, danh mục

**Files:**
- Create: `kvai/broll/__init__.py`, `kvai/broll/catalog.py`
- Modify: `kvai/cli.py` (`kho-canh quet|duyet|xem <ma>`), `.gitignore` (thêm `kho-canh/**/.work/`)
- Test: `tests/test_broll_catalog.py`

**Interfaces:**
- Produces: `catalog.folder(san_pham: str, cfg) -> Path` (= `cfg.root/"kho-canh"/san_pham`); `catalog.scan(san_pham, cfg) -> Path` → ghi `danh-muc.draft.json` (một `BrollCatalog` **chỉ gồm cảnh mới**, `mo_ta` rỗng) và trả đường dẫn; mỗi clip gốc (`.mp4/.mov`) chuẩn hóa vào `.work/<slug>.mp4` (CFR/SDR, bỏ tiếng, giữ hướng); tách cảnh bằng `AdaptiveDetector`, bỏ cảnh < `broll_min_scene_s`, cảnh > `broll_max_scene_s` chia đều thành phần ≤ `broll_split_s`; `id = f"{slug(stem)}-{n:02d}"`; `file` = đường dẫn tương đối (từ `cfg.root`) tới bản chuẩn hóa; `fingerprint = cache.fingerprint([clip_gốc], {})`; `color = signalstats` của cảnh; ảnh soát `.work/sheets/<id>.jpg` = 3 khung (15%, 50%, 85% cảnh) xếp ngang, cao 240 px. Clip có `fingerprint` đã nằm trong `danh-muc.json` → bỏ qua. `catalog.merge(san_pham, cfg) -> BrollCatalog` — kiểm bản nháp (`mo_ta` 1–12 từ; `the` ≥ 1 thẻ dạng `[a-z0-9-]+`; `0 ≤ chu_the_x ≤ 1`), lỗi gom thành `CatalogError(errors)` tiếng Việt nêu `id`; hợp lệ → gộp vào `danh-muc.json`, xóa bản nháp. `catalog.load(san_pham, cfg) -> BrollCatalog | None` (không có thư mục hoặc danh mục → `None`). `catalog.brief(cat) -> str` — mỗi cảnh một dòng `"{id} [{dài:.1f}s] {mo_ta} #{thẻ…} ({chat_luong})"`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_scan_only_new_clips(tmp_path, make_video, cfg_with_root):
    cfg = cfg_with_root(tmp_path); d = catalog.folder("vali-a", cfg); d.mkdir(parents=True)
    shutil.copy(make_video(seconds=3.0), d / "banh-xe.mp4")
    draft = catalog.scan("vali-a", cfg); _fill(draft)              # _fill: điền mo_ta/the hợp lệ
    catalog.merge("vali-a", cfg)
    shutil.copy(make_video(seconds=3.0, size="1920x1080"), d / "khoa.mp4")
    new = BrollCatalog.model_validate_json(catalog.scan("vali-a", cfg).read_text(encoding="utf-8"))
    assert new.scenes and all(s.id.startswith("khoa-") for s in new.scenes)
    assert all(s.mo_ta for s in catalog.load("vali-a", cfg).scenes)

def test_long_scene_split(tmp_path, make_video, cfg_with_root):   # testsrc2 chạy liền 14 s = một cảnh → 3 phần ≤ 6 s
    cfg = cfg_with_root(tmp_path); d = catalog.folder("vali-a", cfg); d.mkdir(parents=True)
    shutil.copy(make_video(seconds=14.0), d / "dai.mp4")
    scenes = BrollCatalog.model_validate_json(catalog.scan("vali-a", cfg).read_text(encoding="utf-8")).scenes
    assert len(scenes) == 3 and max(s.ket_thuc - s.bat_dau for s in scenes) <= 6.0 + 1e-6

def test_merge_rejects_bad_entries(tmp_path, cfg_with_root):
    cfg = cfg_with_root(tmp_path); d = catalog.folder("vali-a", cfg); d.mkdir(parents=True)
    bad = [BrollScene(id="banh-xe-01", file="x", bat_dau=0, ket_thuc=2, fingerprint="f", mo_ta="", the=["banh-xe"]),
           BrollScene(id="banh-xe-02", file="x", bat_dau=2, ket_thuc=4, fingerprint="f", mo_ta="bánh xe", the=["Bánh Xe"]),
           BrollScene(id="banh-xe-03", file="x", bat_dau=4, ket_thuc=6, fingerprint="f", mo_ta="bánh xe", the=["banh-xe"], chu_the_x=1.4)]
    (d / "danh-muc.draft.json").write_text(BrollCatalog(san_pham="vali-a", scenes=bad).model_dump_json(), encoding="utf-8")
    with pytest.raises(CatalogError) as e: catalog.merge("vali-a", cfg)
    assert len(e.value.errors) == 3 and "banh-xe-01" in e.value.errors[0]

def test_brief_and_missing():
    cat = BrollCatalog(san_pham="v", scenes=[BrollScene(id="b-01", file="x", bat_dau=0, ket_thuc=2.4, fingerprint="f",
                                                        mo_ta="cận cảnh bánh xe xoay", the=["banh-xe"])])
    assert catalog.brief(cat) == "b-01 [2.4s] cận cảnh bánh xe xoay #banh-xe (tot)"
```

`test_scan_only_new_clips` cũng là test Review Focus #5. **Step 2–4** như thường lệ.

### Task 25: Prep + kế hoạch dựng có cảnh phụ

**Files:**
- Modify: `kvai/prep/run.py`, `kvai/plan/resolve.py`, `kvai/cli.py` (`prep … --san-pham <ma>`)
- Test: `tests/test_prep.py`, `tests/test_resolve.py`

**Interfaces:**
- Consumes: Task 24.
- Produces: `prep.run(raw, style, cfg, san_pham: str | None = None) -> PrepResult` — `PrepResult` thêm `san_pham: str | None = None`; có danh mục → ghi `work/canh_phu.md` (dòng đầu `# Kho cảnh phụ — <ma>`, dòng luật tóm tắt: "Chèn khi người nói nhắc tính năng; ≤ 40%, cách ≥ 3 s, không trước 2 s; nhãn ≤ 5 từ lấy từ câu neo", rồi `catalog.brief`), không có → không tạo tệp. `resolve(plan, sentences, words, dna, music_dir, catalog: BrollCatalog | None = None) -> ResolvedPlan` — thêm luật `canh_phu`: `catalog is None` mà có `canh_phu` → lỗi "không có kho cảnh cho sản phẩm"; `canh` phải có trong danh mục; `chat_luong == "mo"` → lỗi; `tu` bắt buộc; neo không rơi vào phần bị bỏ; một `canh` không dùng hai lần; `nhan` ≤ 5 từ và mọi từ (sau `norm`) có trong câu neo. **Luật thời gian (2 s, 3 s, 40%) kiểm ở Task 26** vì cần thời gian ra.

- [ ] **Step 1: Viết test hỏng**

```python
def test_prep_writes_broll_brief(prep_project_with_catalog):
    r = prep.run(prep_project_with_catalog.raw, "s", prep_project_with_catalog.cfg, san_pham="vali-a")
    md = (r.work / "canh_phu.md").read_text(encoding="utf-8")
    assert md.startswith("# Kho cảnh phụ — vali-a") and "banh-xe-01 [" in md

def test_broll_pick_resolves(ctx, cat):
    r = resolve(EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01", nhan="bốn bánh xe xoay")]), *ctx, catalog=cat)
    assert r.broll[0].scene.id == "banh-xe-01" and r.broll[0].label == "bốn bánh xe xoay"

def test_label_with_new_words_rejected(ctx, cat):
    with pytest.raises(PlanError, match="nhãn"):
        resolve(EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01", nhan="bánh xe siêu bền")]), *ctx, catalog=cat)

def test_unknown_scene_and_no_catalog(ctx, cat):
    with pytest.raises(PlanError, match="khong-co-01"):
        resolve(EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="khong-co-01")]), *ctx, catalog=cat)
    with pytest.raises(PlanError, match="không có kho cảnh"):
        resolve(EditPlan(style="s", canh_phu=[BrollPick(cau=3, tu="bốn bánh xe", canh="banh-xe-01")]), *ctx, catalog=None)
```

(`cat`: `BrollCatalog` 2 cảnh `banh-xe-01` (tốt), `mo-01` (`chat_luong="mo"`). **Step 2–4** như thường lệ.)

### Task 26: Timeline có cảnh phụ + nhãn

Làm sau Task 14–17 gốc.

**Files:**
- Create: `kvai/timeline/broll.py`
- Modify: `kvai/timeline/build.py`, `kvai/render/ass.py` (`write(..., labels=[])` ghi sự kiện kiểu `Label`)
- Test: `tests/test_timeline_broll.py`

**Interfaces:**
- Consumes: Task 14 (`cuts.map_time`), Task 16 (`captions.SAFE`, `text_width`), Task 17 (`color.params`), Task 25.
- Produces: `broll.place(resolved, segments, words, sentences, dna, nhip, out_duration) -> list[tuple[BrollOverlay, str | None]]` — bắt đầu = `map_time(start của từ đầu neo)`; dài = `dna.broll_shot_len.median` kẹp `[p25, p75]` (DNA không có → `broll_default_len_s`), cắt tại `map_time(end câu neo) + 0.5` và `out_duration`; vi phạm `broll_start_after_s` / `broll_min_gap_s` / `broll_max_ratio` → `PlanError` (thông báo nêu `C<n>` và `id` cảnh); `crop` = khung 9:16 cao bằng clip, tâm ngang tại `chu_the_x` (kẹp trong clip); `crop_end` nhỏ hơn `broll_push_in` quanh cùng tâm; `color = color.params(scene.color, dna.color, params)` (scene.color None → `ColorParams()`). `broll.label_events(placed, text_style, caption_events, font, caption_style) -> list[LabelEvent]` — DNA không có `text_style` → `[]`; y = `text_style.y_center.median × 1920` kẹp trong `SAFE`; hộp nhãn chồng hộp một phụ đề cùng thời điểm → y = `SAFE.y + SAFE.h // 3`. `build_timeline` gắn `broll`, `labels`, `text_style`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_broll_before_2s_rejected(place_ctx):      # neo ở từ bắt đầu 1.2 s thời gian ra
    with pytest.raises(PlanError, match="2"): broll.place(*place_ctx(anchor_out=1.2))

def test_broll_gap_and_ratio(place_ctx):
    with pytest.raises(PlanError, match="3"): broll.place(*place_ctx(anchors_out=[4.0, 6.5]))
    # 3 cảnh × 2 s, cách nhau đúng 3 s (hợp lệ), tổng 6 / 14.5 = 41.4 % > 40 %
    with pytest.raises(PlanError, match="40"): broll.place(*place_ctx(anchors_out=[2.0, 7.0, 12.0], out_duration=14.5))

def test_broll_length_clamped_to_sentence_end(place_ctx):   # câu neo kết thúc ở 4.1 s ra, median 2.0 → tới 4.6
    (ov, _), = broll.place(*place_ctx(anchor_out=3.0, sentence_end_out=4.1))
    assert ov.out_end == pytest.approx(4.6, abs=1 / 30)

def test_crop_follows_subject():                   # clip 1920x1080, chu_the_x 0.8 → khung 9:16 chứa x = 1536
    r = broll.crop_for_scene(1920, 1080, 0.8)
    assert r.x <= 1536 <= r.x + r.w and abs(r.w / r.h - 9 / 16) < 0.01 and r.x + r.w <= 1920

def test_label_moves_off_caption(label_ctx):
    (ev,) = broll.label_events(*label_ctx(text_y=0.66))   # trùng chỗ phụ đề
    assert ev.y_center == captions.SAFE.y + captions.SAFE.h // 3
```

(`broll.crop_for_scene(w: int, h: int, chu_the_x: float) -> Rect` là hàm con công khai. `test_crop_follows_subject` là test Review Focus #3. Fixture `place_ctx(anchor_out=None, anchors_out=None, sentence_end_out=None, out_duration=20.0)` trả bộ đối số cho `broll.place`: một `Segment` duy nhất `src 0→out_duration` (thời gian nguồn = thời gian ra), mỗi neo là một câu riêng bắt đầu đúng ở mốc cho trước, câu kết thúc ở `sentence_end_out` (mặc định neo + 3 s), cảnh `banh-xe-01` của `cat`, `dna` có `broll_shot_len` {1.5, 2.0, 2.5}. Fixture `label_ctx(text_y)` trả đối số cho `broll.label_events`: 1 cảnh phụ 3–5 s, `text_style.y_center` = `text_y`, một sự kiện phụ đề 3–5 s ở y = 0.66 × 1920.) **Step 2–4** như thường lệ.

### Task 27: Render có cảnh phụ

Làm sau Task 18 gốc.

**Files:**
- Create: `kvai/render/broll.py`
- Modify: `kvai/render/final.py`
- Test: `tests/test_render_broll.py`

**Interfaces:**
- Produces: `render.broll.render_overlays(tl: Timeline, work: Path) -> list[Path]` — mỗi `BrollOverlay`: `-ss src_start -i file -frames:v N` (N = round((out_end−out_start)·fps)), `crop` → `scale=1080:1920` → `eq`/`colorbalance` theo `overlay.color` → zoom trượt tới `crop_end` (`scale=…:eval=frame` + crop cố định) → `fps`, **không tiếng**, libx264 crf 14 → `work/broll/<i>.mp4`. `final.render` chồng từng tệp bằng `setpts=PTS+out_start/TB` + `overlay=enable='between(t,out_start,out_end)':eof_action=pass`; **tiếng giữ nguyên** `audio_final.wav`; phụ đề + nhãn (ASS) đè lên sau cùng — ghi ASS bằng `ass.write(..., labels=tl.labels, label_style=tl.text_style)` (nhãn theo kiểu chữ đồ họa của DNA, không mượn kiểu phụ đề).

- [ ] **Step 1: Viết test hỏng**

```python
def test_overlay_replaces_picture_keeps_audio(tmp_path, make_video, timeline_for):   # Review Focus #4
    base = make_video(seconds=6.0, size="1920x1080")
    red = tmp_path / "red.mp4"; ffmpeg.run(["-f", "lavfi", "-i", "color=c=red:s=1920x1080:d=4", str(red)])
    tl = timeline_for(base, tmp_path, segments=[(0, 1.5), (2.0, 3.5), (4.0, 5.5)])       # 3 đoạn → 2 mối nối
    tl.broll = [BrollOverlay(out_start=1.0, out_end=3.0, file=str(red), src_start=0.0,
                             crop=Rect(x=656, y=0, w=608, h=1080))]
    out = final.render(tl, tmp_path, tmp_path / "o.mp4")
    mid, before = media.frames_at(out, [2.0, 0.5], 64)
    assert mid[..., 2].mean() > 180 and mid[..., 1].mean() < 60          # BGR: đỏ trong cửa sổ cảnh phụ
    assert not (before[..., 2].mean() > 180 and before[..., 1].mean() < 60)
    s = ffmpeg.probe(out)["streams"]; v = next(x for x in s if x["codec_type"] == "video"); a = next(x for x in s if x["codec_type"] == "audio")
    assert abs(float(v["duration"]) - float(a["duration"])) <= 1 / 30 + 0.025
```

**Step 2–4** như thường lệ.

### Task 28: QC + pipeline có cảnh phụ

Làm sau Task 19 gốc.

**Files:**
- Modify: `kvai/qc/checks.py`, `kvai/qc/score.py`, `kvai/pipeline.py`, `kvai/cli.py` (`run … --san-pham <ma>`)
- Test: `tests/test_qc.py`, `tests/test_pipeline.py`

**Interfaces:**
- Produces: `checks.check_broll(tl: Timeline, catalog: BrollCatalog | None, nhip: dict) -> CheckResult` tên `canh-phu` (mọi `overlay.file` thuộc danh mục; bắt đầu ≥ 2 s; cách ≥ 3 s; tổng ≤ 40%; nhãn trong `SAFE` và không chồng phụ đề); `run_all` gọi thêm khi `tl.broll`; `score.conformance` thêm mục `broll_shot_len` khi DNA có và video có cảnh phụ. `pipeline.run(raw, style, cfg, cont=False, preview=False, san_pham: str | None = None) -> int` — truyền `san_pham` cho `prep.run` và `resolve(..., catalog=catalog.load(san_pham, cfg))`; `PlanError` từ `broll.place` cũng trả mã **2**.

- [ ] **Step 1: Viết test hỏng**

```python
def test_check_broll_flags_foreign_clip(tl_with_broll, cat):   # tl_with_broll = tl_fixture + 1 BrollOverlay 3–5 s dùng file của banh-xe-01
    tl_with_broll.broll[0].file = "kho-canh/vali-khac/.work/x.mp4"
    r = checks.check_broll(tl_with_broll, cat, load_config().nhip_noi)
    assert r.name == "canh-phu" and not r.ok

def test_run_without_catalog_still_works(tmp_project):
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg, san_pham="khong-co") == 0
    assert not (tmp_project.work / "canh_phu.md").exists()
```

**Step 2–4** như thường lệ.

### Task 29: Danh mục kho cảnh thật — Claude + chủ dự án

- [ ] **Step 1: DỪNG — chủ dự án đặt cảnh quay sản phẩm** vào `kho-canh/<ma-san-pham>/`.
- [ ] **Step 2:** `python -m kvai kho-canh quet <ma>` → Claude xem từng `.work/sheets/<id>.jpg` **một lần**, điền `danh-muc.draft.json` (`mo_ta`, `the`, `chu_the_x`, `chat_luong`) → `kho-canh duyet <ma>` → commit `danh-muc.json`.

### Task 20, 21 (sửa nhỏ)

- Task 20: lệnh dựng thêm `--san-pham <ma>`; Claude đọc thêm `canh_phu.md`, ghi `canh_phu` trong `edit_plan.json`.
- Task 21 Step 5 (`SKILL.md`) thêm: quy trình kho cảnh (Task 29), luật `canh_phu` (Global Constraints ở trên), nơi chỉnh nhịp nói (`kvai.toml [nhip_noi]`); ngân sách token thêm `canh_phu.md` và ảnh soát kho cảnh (chỉ khi quét clip mới).
