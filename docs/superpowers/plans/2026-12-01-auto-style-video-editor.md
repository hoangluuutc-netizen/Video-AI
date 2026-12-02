# Kế hoạch thi công: Skill tự làm sạch & dựng video nói trước máy theo DNA phong cách

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gói Python `kvai` + skill `auto-style-video-editor`: học "DNA phong cách" từ 5–10 video mẫu một lần, rồi tự làm sạch và dựng mọi video nói trước máy theo DNA đó.

**Architecture:** Một bộ đo dùng chung (`kvai.measure`) chạy trên video mẫu (để học DNA) và trên video vừa dựng (để chấm). Khâu dựng tách "quyết định" (Claude sửa `edit_plan.json` dựa trên bản chữ) khỏi "thi hành" (script tất định: `timeline.json` → FFmpeg). Mọi dữ liệu trao đổi giữa các khâu là mô hình pydantic trong `kvai/models.py`.

**Tech Stack:** Python 3.12, faster-whisper (CPU int8), MediaPipe Face Detector, PySceneDetect, RapidOCR (chỉ dò vùng chữ), NumPy, OpenCV, Pillow, pydantic v2, fontTools, scikit-learn, jiwer, pytest; FFmpeg 9.0.2 (libass, `h264_qsv`); DeepFilterNet (tệp chạy độc lập).

**Spec:** `docs/superpowers/specs/2026-12-01-auto-style-video-editor-design.md`

## Global Constraints

- Windows 11, CPU (Intel Core Ultra 7 165H, 32 GB), **không CUDA**; FFmpeg 9.0.2 full; Python 3.12 trong `.venv`.
- Xuất **1080×1920**, khung hình/giây theo gốc **tối đa 30**, H.264 `h264_qsv` (dự phòng `libx264`), AAC 48 kHz.
- Độ to trong **±1 LU** so với mục tiêu DNA, đỉnh thật **≤ −1 dBTP**.
- Vùng an toàn TikTok/Reels (chép từ `D:\AI\tạo video AI\scripts\lib\safe-zone.mjs`): khung 1080×1920, `top 120`, `bottom 480`, `left 60`, `right 150` → chữ phải nằm trong x ∈ [60, 930], y ∈ [120, 1440]. Phụ đề không chồng hộp mặt.
- **Không bao giờ cắt trong một từ.** Không đổi ý người nói. Câu lặp: giữ **lần trọn vẹn cuối**.
- DNA lưu mỗi chỉ số dạng `{p25, median, p75}`; dựng nhắm **trung vị**; chấm đạt khi trong **[p25, p75]** nới dung sai.
- Nhịp theo 3 đoạn: **mở đầu** 0–3 s, **thân**, **kết** = 15% cuối.
- Video gốc chuẩn hóa về khung hình/giây cố định + **SDR BT.709** trước mọi phép cắt. Thiết kế cho video gốc tới **~10 phút**, một người nói (nhiều mặt → mặt lớn nhất).
- Chỉ dùng mô hình/công cụ/font/nhạc có giấy phép **thương mại**; mọi lượt tải về phải được chủ dự án xác nhận trước; không chép `.env`/khóa API từ dự án cũ.
- Tiếng Việt có dấu ở mọi khâu; font phải được fontTools xác nhận đủ dấu.
- Nhạc nền chỉ khi DNA có nhạc **và** `assets\music\` có bài; **SFX tắt mặc định**.
- **Luật commit của chủ dự án:** không commit từng task; chỉ commit ở task cuối mỗi mốc (Task 3, 11, 20, 21) sau khi test đạt 100%, kèm ghi `docs/NHAT_KY.md`. Không `git push`.
- Lệnh test mặc định: `.venv\Scripts\python -m pytest -q -m "not slow"`. Test `slow` (cần mô hình thật) chỉ chạy ở task nghiệm thu.

## Review Focus

1. **Đường dẫn có ổ đĩa, dấu cách, tiếng Việt** (`D:\Kho Video AI\thanh-pham\Video bán vali\…`) lọt vào filter `ass=` của FFmpeg → dấu `:` của `D:` phải được thoát, nếu không FFmpeg báo lỗi tham số. Người dùng mong video vẫn dựng bình thường. → test ở Task 18.
2. **Video điện thoại VFR/HDR** → sau chuẩn hóa, tiếng và hình không lệch quá 1 khung trên toàn bộ thời lượng, màu không bạc. → test ở Task 4.
3. **Đoạn không thấy mặt** (người nói quay đi, đưa sản phẩm sát ống kính) → khung giữ vị trí mặt gần nhất, không lỗi, phụ đề về vị trí mặc định của DNA. → test ở Task 15.
4. **Video không có lời / nhận dạng ra 0 từ** → `prep` dừng với thông báo rõ, không sinh video rỗng. → test ở Task 12.
5. **Whisper "bịa chữ" trong quãng im lặng dài** → luôn bật `vad_filter=True`; từ tin cậy thấp được đánh dấu cho Claude. → test ở Task 3.

---

## Cấu trúc tệp

```
pyproject.toml  kvai.toml  .gitignore
kvai/__init__.py  __main__.py  cli.py  config.py  models.py  ffmpeg.py  cache.py
kvai/media.py        # chuẩn hóa CFR/SDR, tách âm, lấy khung, thăm dò
kvai/text.py         # tách câu, dò lặp, từ đệm, đếm âm tiết, chuẩn hóa chữ
kvai/sheets.py       # ảnh lưới khung hình, bảng mẫu font
kvai/fonts.py        # kiểm dấu tiếng Việt, tên họ font, hiệu chỉnh cỡ chữ
kvai/asr.py  kvai/denoise.py  kvai/bench.py
kvai/measure/faces.py  shots.py  captions.py  color.py  audio.py  video.py
kvai/dna/synth.py  consistency.py  build.py  skillblock.py  report.py
kvai/prep/run.py  transcript_md.py
kvai/plan/draft.py  resolve.py
kvai/timeline/cuts.py  framing.py  captions.py  color.py  audio.py  build.py
kvai/render/ass.py  video.py  audio.py  final.py
kvai/qc/checks.py  score.py  report.py
kvai/pipeline.py  kvai/golden.py
.claude/skills/auto-style-video-editor/SKILL.md
tests/conftest.py  tests/test_*.py
docs/NHAT_KY.md  docs/GIAY_PHEP.md  docs/HUONG_DAN.md
```

## Kiểu dữ liệu dùng chung (`kvai/models.py`, tạo ở Task 1)

Tất cả là `pydantic.BaseModel`. Thời gian tính bằng giây (float). Màu dạng `"#RRGGBB"`.

```python
Section = Literal["mo_dau", "than", "ket"]

class Word(BaseModel): id: int; start: float; end: float; text: str; prob: float
class Sentence(BaseModel): id: int; word_ids: list[int]; start: float; end: float; text: str; flags: list[str] = []
class FaceSample(BaseModel): t: float; box: tuple[float, float, float, float] | None   # x,y,w,h chuẩn hóa 0..1
class Rect(BaseModel): x: int; y: int; w: int; h: int
class Band(BaseModel): p25: float; median: float; p75: float
class Shot(BaseModel): start: float; end: float; face_ratio: float | None; eye_y: float | None; push_in: bool = False

class CaptionMetrics(BaseModel):
    y_center: list[float]; height: list[float]          # tỉ lệ theo chiều cao khung; height = chiều cao 1 dòng
    words_per_chunk: list[float]; lines: list[int]
    mode: Literal["cum", "tung-tu"]; main_color: str; highlight_color: str | None
class ColorStats(BaseModel): yavg: float; ylow: float; yhigh: float; satavg: float; uavg: float; vavg: float
class AudioStats(BaseModel): lufs: float; true_peak: float; music_offset_db: float | None
class HookStats(BaseModel): first_sentence_s: float | None; caption_from_zero: bool; has_title: bool
class VideoMetrics(BaseModel):
    duration: float; fps: float; width: int; height: int
    shots: list[Shot]; pauses: list[float]; speech_rate: float | None
    cut_framing_change_ratio: float | None
    caption: CaptionMetrics | None; color: ColorStats; audio: AudioStats
    broll_ratio: float; hook: HookStats

class CaptionStyle(BaseModel):
    y_center: Band; height: Band; words_per_chunk: Band; lines: int
    mode: Literal["cum", "tung-tu"]; main_color: str; highlight_color: str
    uppercase: bool; font_file: str; font_size: int
    outline_px: int; outline_color: str; shadow_px: int
class AudioTarget(BaseModel): lufs: float; true_peak_max: float = -1.0; has_music: bool; music_offset_db: float | None
class StyleDNA(BaseModel):
    style: str; version: int; built_at: str; n_refs: int; measure_version: str
    shot_len: dict[Section, Band]; pause: Band; speech_rate: Band | None
    framing_levels: list[float]; eye_y: Band; cut_framing_change_ratio: Band; push_in_ratio: float
    caption: CaptionStyle; color: dict[str, Band]; audio: AudioTarget
    has_title: bool; broll_ratio: float; lut_file: str | None = None
class DnaOverrides(BaseModel):                       # Claude viết ở bước build, mọi trường tùy chọn
    font_file: str | None = None; uppercase: bool | None = None
    outline_px: int | None = None; outline_color: str | None = None; shadow_px: int | None = None
    main_color: str | None = None; highlight_color: str | None = None
    mode: Literal["cum", "tung-tu"] | None = None; has_title: bool | None = None; lut_file: str | None = None

class Anchor(BaseModel): cau: int; tu: str | None = None; lan: int = 1     # tu=None → cả câu
class Removal(Anchor): ly_do: Literal["lap", "vap", "dem", "khac"]; ghi_chu: str = ""
class CaptionFix(Anchor): thanh: str; doi_so: bool = False
class EditPlan(BaseModel):
    version: Literal[1] = 1; style: str
    bo: list[Removal] = []; sua_chu: list[CaptionFix] = []
    tu_khoa: list[Anchor] = []; nhan: list[Anchor] = []
    tieu_de: str | None = None; nhac: str | None = None
class ResolvedPlan(BaseModel):
    removed: set[int]; fixes: list[tuple[list[int], str]]; keywords: set[int]
    emphasis: list[int]; title: str | None; music: str | None; number_warnings: list[str]

class Segment(BaseModel): src_start: float; src_end: float; crop: Rect; crop_end: Rect | None = None
class Token(BaseModel): text: str; highlight: bool = False
class CaptionEvent(BaseModel): start: float; end: float; lines: list[list[Token]]; y_center: int; visible_count: int | None = None
class TitleEvent(BaseModel): text: str; start: float; end: float
class ColorParams(BaseModel): brightness: float = 0; contrast: float = 1; saturation: float = 1; rm: float = 0; bm: float = 0
class MusicPlan(BaseModel): path: str; gain_db: float
class SfxHit(BaseModel): t: float; path: str; gain_db: float
class AudioPlan(BaseModel): voice_wav: str; fade_ms: int; lufs: float; true_peak: float; music: MusicPlan | None; sfx: list[SfxHit] = []
class Timeline(BaseModel):
    version: Literal[1] = 1; fps: int; width: int = 1080; height: int = 1920; source: str
    segments: list[Segment]; captions: list[CaptionEvent]; title: TitleEvent | None
    color: ColorParams; lut_file: str | None = None; audio: AudioPlan; caption_style: CaptionStyle
```

Đường dẫn trong các mô hình (`font_file`, `lut_file`, `voice_wav`, `source`…) là **tương đối so với thư mục dự án** khi nằm trong dự án, tuyệt đối khi nằm ngoài.

## Tham số mặc định (`kvai.toml` mục `[params]`, tạo ở Task 1)

`sentence_gap_s=0.6` · `near_dup_window=3` · `near_dup_ratio=0.6` · `prefix_min_tokens=2` · `prefix_frac=0.5` · `filler_words=["ờ","ơ","ừm","ờm","ừ","hmm","ầy"]` · `filler_isolation_s=0.15` · `low_prob=0.45` · `pad_before_s=0.06` · `pad_after_s=0.08` · `fade_ms=12` · `scene_adaptive_threshold=2.0` · `face_jump_rel=0.12` · `merge_cut_s=0.2` · `push_in_rel=0.08` · `face_sample_fps=5` · `caption_sample_fps=2` · `fixed_text_s=3.0` · `max_upscale=1.35` · `min_shot_floor_s=0.6` · `caption_face_margin_px=24` · `color_brightness=[-0.08,0.08]` · `color_contrast=[0.85,1.15]` · `color_saturation=[0.85,1.25]` · `color_balance=[-0.08,0.08]` · `score_tolerance_frac=0.15` · `score_warn_below=0.70` · `music_floor_dbfs=-55`

## Test & fixture dùng chung (`tests/conftest.py`, `tests/fixtures/`)

- `make_video(...)` (Task 1); `cfg_with_root(root: Path) -> Config` = `load_config()` nhưng `.root = root`.
- `tests/fixtures/vali.json`: danh sách `Word` mà `split_sentences(gap 0.6)` cho đúng 5 câu (từ `ờ` có khoảng nghỉ ≥ 0,2 s ở sau):
  - C1 `chào mọi người hôm nay mình review chiếc vali kéo này nha vali size hai mươi` (có `vali` 2 lần)
  - C2 `[00:03.9–00:06.0]` `cái vali này thì nó có`
  - C3 `cái vali này có bốn bánh xe xoay`
  - C4 `ờ giá chỉ 350k thôi`
  - C5 `bánh xe xoay ba trăm sáu mươi độ rất êm`
  Fixture `vali_words`, `vali_sentences` (đã qua `flag_sentences`); `sentences_fixture`/`words_fixture` là tên gọi khác của chúng.
- `tests/fixtures/dna_min.json`: một `StyleDNA` hợp lệ — `shot_len`: mo_dau {1.0, 1.5, 2.0}, than {1.5, 3.0, 4.5}, ket {1.2, 2.0, 3.0}; `pause` {0.15, 0.25, 0.4}; `framing_levels` [0.20, 0.28]; `eye_y` {0.30, 0.33, 0.36}; `cut_framing_change_ratio` {0.5, 0.6, 0.7}; `push_in_ratio` 0.2; caption: y_center {0.62, 0.66, 0.70}, height {0.035, 0.04, 0.045}, words_per_chunk {3, 4, 5}, lines 2, mode `cum`, main `#FFFFFF`, highlight `#FFD400`, uppercase false, font `assets/fonts/BeVietnamPro-Bold.ttf`, size 72, outline 6 `#000000`, shadow 2; color: yavg {100,110,120}, ylow {14,16,20}, yhigh {225,235,240}, satavg {30,36,42}, uavg {124,126,128}, vavg {128,131,134}; audio lufs −14, has_music false; `has_title` false. Fixture `dna`, `caption_style = dna.caption`, `target_bands = dna.color`, `dna_with_music` (has_music true, offset −20), `dna_no_music = dna`.
- `font = Path("assets/fonts/BeVietnamPro-Bold.ttf")`.
- `timeline_for(src, work, segments: list[tuple[float, float]], with_captions=False, lufs=-14.0) -> Timeline` dựng `Timeline` trực tiếp (crop = khung 9:16 lớn nhất ở giữa, màu trung tính, không nhạc).
- Fixture riêng của từng task được mô tả ngay trong task đó.

---

# Mốc M0 — Chuẩn bị

### Task 1: Khung dự án, cấu hình, kiểu dữ liệu, `doctor`

**Files:**
- Create: `pyproject.toml`, `kvai.toml`, `.gitignore`, `kvai/__init__.py`, `kvai/__main__.py`, `kvai/cli.py`, `kvai/config.py`, `kvai/models.py`, `kvai/ffmpeg.py`, `kvai/cache.py`, `tests/conftest.py`, `docs/NHAT_KY.md`
- Test: `tests/test_config.py`, `tests/test_models.py`, `tests/test_ffmpeg.py`, `tests/test_cache.py`

**Interfaces:**
- Produces: `load_config(root: Path | None = None) -> Config` (thuộc tính `.asr`, `.denoise`, `.faces`, `.render`, `.params` dạng dict, `.root: Path`); toàn bộ mô hình ở mục "Kiểu dữ liệu dùng chung"; `ffmpeg.run(args: list[str]) -> subprocess.CompletedProcess` (ném `FfmpegError` kèm stderr khi mã thoát ≠ 0); `ffmpeg.probe(path: Path) -> dict` (JSON ffprobe gồm `format`, `streams`); `ffmpeg.missing_filters(required: list[str]) -> list[str]`; `ffmpeg.pick_encoder(pref: str = "auto") -> str` (thử `h264_qsv` 1 lần, nhớ kết quả, rơi về `libx264`); `ffmpeg.filter_path(p: Path) -> str`; `cache.fingerprint(paths: list[Path], params: dict) -> str`, `cache.is_fresh(work: Path, stage: str, fp: str) -> bool`, `cache.mark(work: Path, stage: str, fp: str) -> None`; fixture `make_video(tmp_path, seconds=3.0, size="1080x1920", fps=30, audio="sine") -> Path` trong `conftest.py` (FFmpeg lavfi `testsrc2` + `sine`).

- [ ] **Step 1: `git init`, `.gitignore`** gồm `.venv/`, `mau/`, `dau-vao/`, `thanh-pham/`, `assets/models/`, `tools/`, `assets/music/`, `**/golden/source*`, `**/draft/work/`, `*.mp4`, `*.wav`, `__pycache__/`. Tạo `.venv` bằng `python -m venv .venv`, cài `pydantic pytest numpy` (chưa cần tải gì khác ở task này).
- [ ] **Step 2: Viết test hỏng**

```python
def test_config_defaults(tmp_path):
    cfg = load_config(Path.cwd())
    assert cfg.params["sentence_gap_s"] == 0.6 and cfg.params["max_upscale"] == 1.35

def test_models_roundtrip():
    plan = EditPlan(style="s", bo=[Removal(cau=2, ly_do="lap")])
    assert EditPlan.model_validate_json(plan.model_dump_json()) == plan

def test_filter_path_escapes_drive_and_quote():
    assert ffmpeg.filter_path(Path(r"D:\Kho Video AI\a'b.ass")) == r"'D\:/Kho Video AI/a'\''b.ass'"

def test_missing_filters_reports_unknown():
    assert ffmpeg.missing_filters(["ass", "khong_co_filter_nay"]) == ["khong_co_filter_nay"]

def test_probe_synthetic(make_video):
    info = ffmpeg.probe(make_video(seconds=2.0))
    assert any(s["codec_type"] == "audio" for s in info["streams"])

def test_cache_fresh_after_mark(tmp_path):
    f = tmp_path / "a.txt"; f.write_text("x")
    fp = cache.fingerprint([f], {"k": 1})
    assert not cache.is_fresh(tmp_path, "prep", fp)
    cache.mark(tmp_path, "prep", fp)
    assert cache.is_fresh(tmp_path, "prep", fp) and not cache.is_fresh(tmp_path, "prep", cache.fingerprint([f], {"k": 2}))
```

- [ ] **Step 3: Chạy test** — `.venv\Scripts\python -m pytest -q tests/test_config.py tests/test_models.py tests/test_ffmpeg.py tests/test_cache.py` → FAIL (chưa có module).
- [ ] **Step 4: Cài đặt** các tệp ở mục Files. `kvai.toml` có các mục `[asr] model="" compute_type="int8"`, `[denoise] engine="deepfilter" deepfilter_exe="tools/deep-filter.exe" arnndn_model="assets/models/rnnoise/std.rnnn"`, `[faces] model="assets/models/blaze_face_short_range.tflite"`, `[render] encoder="auto" max_fps=30 sfx=false sfx_gain_db=-10`, `[params]` theo mục Tham số. `cli.py` dùng `argparse` với lệnh con; task này chỉ có `doctor`: in danh sách filter thiếu trong `["ass","lut3d","eq","colortemperature","colorbalance","crop","scale","ebur128","loudnorm","sidechaincompress","afade","atrim","amix","alimiter","arnndn","silencedetect","blackdetect","freezedetect","signalstats","zscale","tonemap","fps","concat"]`, bộ mã hóa chọn được, và tệp mô hình/font còn thiếu; mã thoát 0 nếu đủ, 1 nếu thiếu. `cache.fingerprint` = sha1 của (đường dẫn, kích thước, `st_mtime_ns`) từng tệp + JSON tham số đã sắp khóa.
- [ ] **Step 5: Chạy lại test** → PASS. Chạy `.venv\Scripts\python -m kvai doctor` → in đủ danh sách (chỉ thiếu mô hình/font, chưa tải).

### Task 2: Tải công cụ, kiểm giấy phép, kiểm font

**Files:**
- Create: `kvai/fonts.py`, `docs/GIAY_PHEP.md`
- Modify: `pyproject.toml` (phụ thuộc)
- Test: `tests/test_fonts.py`

**Interfaces:**
- Produces: `fonts.supports_vietnamese(path: Path) -> bool` (cmap chứa đủ bộ `VI_CHARS` = mọi nguyên âm có dấu thường + hoa, `đĐ`); `fonts.family_name(path: Path) -> str` (bảng `name`, nameID 1); `fonts.candidates(fonts_dir: Path) -> list[Path]` (chỉ font `supports_vietnamese`).

- [ ] **Step 1: DỪNG — xin xác nhận tải về.** Trình cho chủ dự án danh sách (tên, nguồn, dung lượng ước tính) và chờ "đồng ý":
  - Gói pip: `faster-whisper`, `mediapipe`, `scenedetect[opencv]`, `opencv-python`, `rapidocr` (onnxruntime), `numpy`, `pillow`, `pydantic`, `fonttools`, `scikit-learn`, `jiwer`, `pytest`.
  - Mô hình nhận dạng giọng (để thử ở Task 3): `kiendt/PhoWhisper-large-ct2`, `erax-ai/EraX-WoW-Turbo-V1.1-CT2`, `large-v3-turbo` của faster-whisper (mỗi cái ~1,5–3 GB, Hugging Face).
  - `blaze_face_short_range.tflite` (MediaPipe, Google, ~0,2 MB) → `assets/models/`.
  - DeepFilterNet bản chạy Windows từ trang GitHub Releases của Rikorose/DeepFilterNet (~20 MB) → `tools/deep-filter.exe`.
  - Mô hình RNNoise cho `arnndn` (GregorR/rnnoise-models) → `assets/models/rnnoise/std.rnnn`.
  - Font Google Fonts (OFL): Be Vietnam Pro, Montserrat, Inter, Roboto, Nunito, Lexend, Oswald (bản Bold/ExtraBold/Black tĩnh) → `assets/fonts/`.
- [ ] **Step 2: Tải và cài** (sau khi được đồng ý); `pip install -e .[dev]`.
- [ ] **Step 3: Kiểm giấy phép** từng mô hình/công cụ/font trên trang gốc; ghi `docs/GIAY_PHEP.md` (tên, giấy phép, dùng thương mại được không, đường dẫn nguồn). Cái nào không rõ hoặc cấm thương mại → loại, ghi lý do, báo chủ dự án.
- [ ] **Step 4: Viết test hỏng**

```python
def test_vietnamese_font_detected():
    assert fonts.supports_vietnamese(Path("assets/fonts/BeVietnamPro-Bold.ttf"))

def test_symbol_font_rejected():
    assert not fonts.supports_vietnamese(Path(r"C:\Windows\Fonts\symbol.ttf"))

def test_candidates_only_vietnamese():
    assert all(fonts.supports_vietnamese(p) for p in fonts.candidates(Path("assets/fonts")))
```

- [ ] **Step 5: Chạy test** → FAIL; **cài đặt** `kvai/fonts.py`; **chạy lại** → PASS. `python -m kvai doctor` → mã thoát 0.

### Task 3: Lọc ồn, nhận dạng giọng, thử 3 mô hình → chọn mô hình (kết thúc M0)

**Files:**
- Create: `kvai/media.py` (chỉ `extract_audio` ở task này), `kvai/denoise.py`, `kvai/asr.py`, `kvai/bench.py`
- Test: `tests/test_asr.py`, `tests/test_denoise.py`

**Interfaces:**
- Consumes: `load_config`, `ffmpeg.run`.
- Produces: `media.extract_audio(src: Path, dst: Path, sr: int = 48000, mono: bool = False) -> Path`; `denoise.denoise(wav_in: Path, wav_out: Path, cfg: Config) -> Path` (engine `deepfilter` gọi `tools/deep-filter.exe`, lỗi hoặc thiếu tệp → `arnndn`); `asr.transcribe(wav: Path, model_id: str, vocab: list[str], cfg: Config) -> list[Word]` (id liên tục từ 0, bỏ khoảng trắng đầu từ); `asr.load_vocab(path: Path) -> list[str]`; `bench.run_bench(wav: Path, ref_text: str, model_ids: list[str], cfg) -> list[dict]` (mỗi dict: `model`, `wer`, `rtf`).

- [ ] **Step 1: Viết test hỏng** (mô hình thật được giả lập bằng đối tượng có `.transcribe`)

```python
def test_transcribe_maps_words_and_forces_vad(monkeypatch, tmp_path):
    calls = {}
    class FakeModel:
        def transcribe(self, path, **kw):
            calls.update(kw)
            seg = SimpleNamespace(words=[SimpleNamespace(start=0.1, end=0.4, word=" vali", probability=0.9),
                                         SimpleNamespace(start=0.5, end=0.9, word=" kéo", probability=0.3)])
            return iter([seg]), None
    monkeypatch.setattr(asr, "_load_model", lambda model_id, cfg: FakeModel())
    words = asr.transcribe(tmp_path / "a.wav", "m", ["TomCa"], load_config())
    assert [w.text for w in words] == ["vali", "kéo"] and [w.id for w in words] == [0, 1]
    assert calls["vad_filter"] is True and calls["word_timestamps"] is True and calls["language"] == "vi"
    assert "TomCa" in calls["initial_prompt"]

def test_wer_identical_is_zero():
    assert bench.wer("cái vali này", "cái vali này") == 0.0

def test_denoise_falls_back_to_arnndn(make_video, tmp_path, monkeypatch):
    cfg = load_config(); cfg.denoise["deepfilter_exe"] = "khong/ton/tai.exe"
    wav = media.extract_audio(make_video(seconds=1.0), tmp_path / "a.wav")
    out = denoise.denoise(wav, tmp_path / "b.wav", cfg)
    assert out.exists() and out.stat().st_size > 0
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt** các hàm theo Interfaces; `transcribe` gọi `model.transcribe(str(wav), language="vi", word_timestamps=True, vad_filter=True, initial_prompt=", ".join(vocab), beam_size=5)`; `_load_model` tạo `WhisperModel(model_id, device="cpu", compute_type=cfg.asr["compute_type"])` có nhớ đệm. **Step 4: Chạy lại** → PASS.
- [ ] **Step 5: Lệnh `asr-bench`** trong `cli.py`: `python -m kvai asr-bench <audio> --ref <txt> [--models a,b,c]` in bảng WER/RTF. (`wer` = `jiwer.wer` trên chữ đã chuẩn hóa NFC, chữ thường, bỏ dấu câu.)
- [ ] **Step 6: DỪNG — mẫu giọng của chủ dự án.** Xin chủ dự án 1–2 phút video nói trước máy thật. Claude nhận dạng thử, chủ dự án sửa bản chữ thành bản chuẩn `bench/ref.txt`. Chạy `asr-bench` với 3 mô hình. Chọn mô hình WER thấp nhất trong số có giấy phép thương mại (hòa → RTF thấp hơn); ghi vào `kvai.toml [asr] model`. Ghi kết quả bảng vào `docs/NHAT_KY.md`, kèm RTF đo được (so với mục tiêu mềm "tổng xử lý ≤ ~2× thời lượng gốc").
- [ ] **Step 7: Toàn bộ test** `pytest -q -m "not slow"` → 100% PASS. **Commit mốc M0:**

```bash
git add -A
git commit -m "feat(M0): khung kvai, doctor, lọc ồn, nhận dạng giọng; chọn mô hình ASR"
```

# Mốc M1 — Bộ đo & học DNA

### Task 4: Chuẩn hóa video, lấy khung, ảnh lưới

**Files:**
- Modify: `kvai/media.py`
- Create: `kvai/sheets.py`
- Test: `tests/test_media.py`, `tests/test_sheets.py`

**Interfaces:**
- Produces: `media.is_hdr(probe: dict) -> bool` (transfer `smpte2084` hoặc `arib-std-b67`); `media.normalize(src: Path, dst: Path, max_fps: int = 30) -> Path` (CFR = min(fps gốc làm tròn, max_fps); HDR → `zscale`+`tonemap=hable` → BT.709; giữ âm thanh AAC 48 kHz; libx264 crf 16); `media.iter_frames(src: Path, fps: float, max_side: int) -> Iterator[tuple[float, np.ndarray]]` (**generator** đọc ống rawvideo từ FFmpeg, không nạp cả video vào bộ nhớ); `media.frames_at(src: Path, times: list[float], max_side: int) -> list[np.ndarray]`; `sheets.contact_sheet(frames: list[np.ndarray], labels: list[str], cols: int, thumb: tuple[int, int] = (270, 480)) -> Image`; `sheets.font_specimen(font_paths: list[Path], text: str = "Vali kéo chống trầy – GIẢM 30% hôm nay!") -> Image`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_normalize_vfr_keeps_av_sync(make_video, tmp_path):
    src = make_video(seconds=6.0)
    vfr = tmp_path / "vfr.mp4"
    ffmpeg.run(["-y", "-i", str(src), "-vf", "setpts='if(mod(N,3),PTS,PTS+0.013/TB)'", "-fps_mode", "vfr", "-c:a", "copy", str(vfr)])
    out = media.normalize(vfr, tmp_path / "n.mp4")
    s = ffmpeg.probe(out)["streams"]; v = next(x for x in s if x["codec_type"] == "video"); a = next(x for x in s if x["codec_type"] == "audio")
    assert v["r_frame_rate"] == v["avg_frame_rate"]
    assert abs(float(v["duration"]) - float(a["duration"])) <= 1 / 30 + 1e-3

def test_normalize_hdr_tagged_to_bt709(tmp_path):
    hdr = tmp_path / "hdr.mp4"
    ffmpeg.run(["-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=1", "-pix_fmt", "yuv420p10le", "-c:v", "libx265",
                "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", str(hdr)])
    v = next(s for s in ffmpeg.probe(media.normalize(hdr, tmp_path / "n.mp4"))["streams"] if s["codec_type"] == "video")
    assert v["color_transfer"] == "bt709" and v["pix_fmt"] == "yuv420p"

def test_is_hdr():
    assert media.is_hdr({"streams": [{"codec_type": "video", "color_transfer": "arib-std-b67"}]})
    assert not media.is_hdr({"streams": [{"codec_type": "video", "color_transfer": "bt709"}]})

def test_iter_frames_is_generator(make_video):
    it = media.iter_frames(make_video(seconds=2.0), fps=5, max_side=320)
    assert inspect.isgenerator(it) and next(it)[1].shape[0] == 320

def test_contact_sheet_size():
    img = sheets.contact_sheet([np.zeros((480, 270, 3), np.uint8)] * 12, ["00:01.0"] * 12, cols=4)
    assert img.size == (4 * 270, 3 * 480)
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** Nhãn ảnh lưới vẽ bằng Pillow (font `BeVietnamPro-Bold.ttf`), góc trên-trái mỗi ô. **Step 4: Chạy lại** → PASS.

### Task 5: Xử lý chữ — tách câu, dò lặp, từ đệm, âm tiết

**Files:**
- Create: `kvai/text.py`
- Test: `tests/test_text.py`

**Interfaces:**
- Produces: `norm(s: str) -> str` (NFC, chữ thường, bỏ dấu câu, gộp khoảng trắng — **giữ dấu thanh**); `split_sentences(words: list[Word], gap_s: float) -> list[Sentence]` (ngắt khi từ kết thúc bằng `.?!` hoặc khoảng nghỉ ≥ `gap_s`; id từ 1); `flag_sentences(sentences, words, params) -> list[Sentence]` (gắn `flags`: `gan-trung:C{j}`, `lap-trong-cau:{cụm}`, `dem:{từ}`, `tin-cay-thap:{từ}`); `find_inline_repeats(tokens: list[str]) -> list[tuple[int, int]]` (cụm 2–5 token lặp liền kề → khoảng chỉ số của **lần đầu**); `is_isolated_filler(words, i, params) -> bool`; `syllables(text: str) -> int` (tiếng Việt: số token chữ).

- [ ] **Step 1: Viết test hỏng**

```python
def W(spec):  # [(text, start, end)] -> list[Word]
    return [Word(id=i, start=s, end=e, text=t, prob=0.9) for i, (t, s, e) in enumerate(spec)]

def test_split_on_gap_and_punct():
    ws = W([("chào", 0, .3), ("mọi", .35, .5), ("người.", .55, .8), ("hôm", .9, 1.0), ("nay", 1.7, 1.9)])
    assert [s.text for s in split_sentences(ws, 0.6)] == ["chào mọi người.", "hôm", "nay"]

def test_near_duplicate_prefix_flags_earlier():
    s = [Sentence(id=1, word_ids=[], start=0, end=1, text="cái vali này thì nó có"),
         Sentence(id=2, word_ids=[], start=1, end=3, text="cái vali này có bốn bánh xe xoay")]
    out = flag_sentences(s, [], load_config().params)
    assert "gan-trung:C2" in out[0].flags and out[1].flags == []

def test_inline_repeat():
    assert find_inline_repeats("cái vali này cái vali này có bốn bánh".split()) == [(0, 2)]

def test_filler_isolated_only():
    ws = W([("à", 0, .2), ("ờ", .6, .8), ("vali", 1.0, 1.3)])
    p = load_config().params
    assert is_isolated_filler(ws, 1, p) and not is_isolated_filler(ws, 0, p)   # "à" không thuộc danh sách

def test_norm_keeps_tone_marks():
    assert norm("Bốn  BÁNH, xe!") == "bốn bánh xe"
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** Luật "gần trùng": với câu i và j ∈ (i, i+`near_dup_window`], gắn `gan-trung:Cj` cho i nếu (a) `norm(j)` bắt đầu bằng ≥ max(`prefix_min_tokens`, ⌈`prefix_frac`·len(i)⌉) token đầu của i, hoặc (b) `difflib.SequenceMatcher` trên danh sách token ≥ `near_dup_ratio` và len(i) ≤ len(j) + 2. Từ đệm "cô lập" = token thuộc `filler_words` có khoảng nghỉ ≥ `filler_isolation_s` trước **hoặc** sau. **Step 4: Chạy lại** → PASS.

### Task 6: Bộ đo hình — mặt, cú máy, zoom

**Files:**
- Create: `kvai/measure/__init__.py`, `kvai/measure/faces.py`, `kvai/measure/shots.py`
- Test: `tests/test_shots.py`

**Interfaces:**
- Consumes: `media.iter_frames`, `FaceSample`, `Shot`.
- Produces: `faces.track(src: Path, cfg) -> list[FaceSample]` (MediaPipe Face Detector Tasks API, mô hình `cfg.faces["model"]`, `face_sample_fps`; nhiều mặt → hộp lớn nhất); `faces.smooth(samples, window_s: float = 0.6) -> list[FaceSample]` (trung vị trượt; mẫu `None` điền bằng mẫu gần nhất có mặt, không có mặt nào → `None`); `shots.cuts_from_faces(samples, rel: float) -> list[float]`; `shots.merge_cuts(a: list[float], b: list[float], merge_s: float) -> list[float]`; `shots.build_shots(cuts, samples, duration, push_in_rel) -> list[Shot]` (`face_ratio` = trung vị chiều cao hộp mặt / chiều cao khung, `None` khi < 50% mẫu có mặt; `push_in` = face_ratio tăng đơn điệu ≥ `push_in_rel`); `shots.section_of(t: float, duration: float) -> Section`; `shots.detect(src: Path, samples, duration, cfg) -> list[Shot]` (PySceneDetect `AdaptiveDetector(adaptive_threshold=scene_adaptive_threshold)` hợp với `cuts_from_faces`).

- [ ] **Step 1: Viết test hỏng**

```python
def F(t, h):  return FaceSample(t=t, box=(0.4, 0.2, h * 0.56, h))

def test_face_jump_is_cut():
    samples = [F(i / 5, 0.20) for i in range(10)] + [F(2 + i / 5, 0.27) for i in range(10)]
    assert shots.cuts_from_faces(samples, 0.12) == pytest.approx([2.0], abs=0.2)

def test_merge_close_cuts():
    assert shots.merge_cuts([1.0, 3.0], [1.1, 5.0], 0.2) == [1.0, 3.0, 5.0]

def test_push_in_detected_and_no_face_shot():
    s = [F(i / 5, 0.20 + i * 0.004) for i in range(15)] + [FaceSample(t=3 + i / 5, box=None) for i in range(10)]
    out = shots.build_shots([3.0], s, 5.0, 0.08)
    assert out[0].push_in and out[1].face_ratio is None

def test_sections():
    assert [shots.section_of(t, 20.0) for t in (1.0, 10.0, 18.0)] == ["mo_dau", "than", "ket"]
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** `eye_y` = y tâm hộp mặt − 0,15·chiều cao hộp (tỉ lệ khung). **Step 4: Chạy lại** → PASS.

### Task 7: Bộ đo phụ đề, màu, âm thanh

**Files:**
- Create: `kvai/measure/captions.py`, `kvai/measure/color.py`, `kvai/measure/audio.py`
- Test: `tests/test_measure_captions.py`, `tests/test_measure_color_audio.py`

**Interfaces:**
- Produces: `captions.detect_boxes(frame: np.ndarray) -> list[tuple[int, int, int, int]]` (RapidOCR chỉ dò, `use_det=True, use_cls=False, use_rec=False`); `captions.analyze(frames: list[tuple[float, np.ndarray]], words: list[Word], frame_h: int, fixed_s: float) -> tuple[CaptionMetrics | None, bool]` (trả kèm `has_title`); `captions._tracks(frames_boxes: list[tuple[float, list[box]]]) -> list[Track]` với `Track(times: list[float], boxes: list[box])` (bám hộp qua các khung liên tiếp khi IoU ≥ 0.9); `captions.split_fixed(tracks: list[Track], fixed_s: float) -> tuple[list[Track], list[Track]]` (track tồn tại ≥ `fixed_s` → chữ cố định, còn lại → phụ đề); `captions.dominant_colors(frame, boxes) -> tuple[str, str | None]`; `color.signalstats(src: Path, start: float, end: float) -> ColorStats`; `audio.loudness(wav: Path) -> tuple[float, float]` (LUFS tích hợp, đỉnh thật từ `ebur128=peak=true`); `audio.music_offset_db(samples: np.ndarray, sr: int, speech: list[tuple[float, float]], floor_dbfs: float) -> float | None` (RMS dB quãng im − RMS dB quãng nói; `None` nếu quãng im < floor hoặc tổng quãng im < 2 s).

- [ ] **Step 1: Viết test hỏng**

```python
def test_fixed_text_separated_from_captions():
    title = [(t / 2, [(100, 200, 800, 80)]) for t in range(10)]                      # đứng yên 5 s
    subs = [(t / 2, [(100, 1300, 300 + 40 * (t % 3), 70)]) for t in range(10)]         # đổi liên tục
    tracks = captions._tracks([(t, a + b) for (t, a), (_, b) in zip(title, subs)])
    fixed, moving = captions.split_fixed(tracks, 3.0)
    assert len(fixed) == 1 and fixed[0].boxes[0][1] == 200 and moving

def test_words_per_chunk_from_change_times():
    ws = [Word(id=i, start=i * 0.3, end=i * 0.3 + 0.25, text="a", prob=1) for i in range(12)]
    assert captions._words_per_chunk([0.0, 1.2, 2.4, 3.6], ws) == [4, 4, 4]

def test_dominant_colors_white_and_yellow():
    img = np.full((200, 600, 3), 90, np.uint8); img[50:150, 20:300] = (255, 255, 255); img[50:150, 320:580] = (0, 220, 255)  # BGR vàng
    main, hi = captions.dominant_colors(img, [(0, 0, 600, 200)])
    assert main == "#FFFFFF" and hi is not None

def test_music_offset():
    sr = 16000; t = np.arange(sr * 6) / sr
    x = 0.01 * np.sin(2 * np.pi * 220 * t)                   # nhạc nền -40 dBFS
    x[: sr * 4] += 0.3 * np.sin(2 * np.pi * 180 * t[: sr * 4])  # giọng 4 s đầu
    assert audio.music_offset_db(x, sr, [(0, 4)], -55) == pytest.approx(-29.5, abs=1.5)

def test_no_music_when_silent_gaps():
    sr = 16000; x = np.zeros(sr * 6); x[: sr * 4] = 0.3
    assert audio.music_offset_db(x, sr, [(0, 4)], -55) is None
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** Đổi cụm phụ đề = tập hộp đang chạy đổi (IoU < 0.5 hoặc đổi số hộp). `mode="tung-tu"` khi trong ≥ 30% số cụm, hộp rộng dần ≥ 2 lần, mỗi lần ≥ 10%. `has_title` = có chữ cố định nằm ở 35% trên của khung trong 3 s đầu. `words_per_chunk` = số từ có trung điểm rơi vào mỗi khoảng giữa hai lần đổi. `ColorStats` = trung bình `YAVG, YLOW, YHIGH, SATAVG, UAVG, VAVG` của `signalstats` (thang 8 bit). **Step 4: Chạy lại** → PASS.

### Task 8: `measure_video` + lệnh `measure`

**Files:**
- Create: `kvai/measure/video.py`
- Modify: `kvai/cli.py`
- Test: `tests/test_measure_video.py`

**Interfaces:**
- Consumes: Task 4–7, `asr.transcribe`.
- Produces: `measure_video(src: Path, cfg, words: list[Word] | None = None, faces: list[FaceSample] | None = None, work: Path | None = None) -> VideoMetrics` (thiếu `words` → tự chạy ASR trên âm gốc; thiếu `faces` → `faces.track`); `pauses` = khoảng nghỉ giữa các câu liền kề; `speech_rate` = tổng âm tiết / tổng thời gian nói; `cut_framing_change_ratio` = tỉ lệ vết cắt mà `face_ratio` hai bên lệch ≥ `face_jump_rel`; `broll_ratio` = tổng thời lượng cú máy `face_ratio is None` / thời lượng; `MEASURE_VERSION = "1"`. Lệnh `python -m kvai measure <video> -o metrics.json`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_measure_synthetic_with_given_words(make_video, tmp_path):
    src = make_video(seconds=4.0)
    ws = [Word(id=0, start=0.2, end=0.6, text="chào", prob=1), Word(id=1, start=1.5, end=1.9, text="bạn.", prob=1),
          Word(id=2, start=2.8, end=3.2, text="mua", prob=1)]
    m = measure_video(src, load_config(), words=ws, faces=[FaceSample(t=i / 5, box=None) for i in range(20)], work=tmp_path)
    assert m.duration == pytest.approx(4.0, abs=0.05) and m.broll_ratio == pytest.approx(1.0)
    assert m.pauses and m.audio.lufs < 0 and m.color.yavg > 0
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy lại** → PASS.

### Task 9: Tổng hợp DNA & kiểm độ đồng nhất

**Files:**
- Create: `kvai/dna/__init__.py`, `kvai/dna/synth.py`, `kvai/dna/consistency.py`
- Test: `tests/test_dna_synth.py`

**Interfaces:**
- Consumes: `VideoMetrics`, `StyleDNA`, `DnaOverrides`.
- Produces: `synth.band(values: list[float]) -> Band` (numpy percentile 25/50/75; danh sách rỗng → lỗi `ValueError`); `synth.framing_levels(ratios: list[float]) -> list[float]` (k-means k=2; hai tâm lệch < 10% → 1 mức; tăng dần); `synth.synthesize(metrics: list[VideoMetrics], style: str, version: int) -> StyleDNA` (độ dài cú máy gộp theo `section_of`; chỉ số theo video như `lufs` lấy phân phối giữa các video; `has_music` = đa số video có `music_offset_db`; `has_title` = đa số; `font_file=""`, `font_size=0` chờ finalize); `synth.apply_overrides(dna: StyleDNA, ov: DnaOverrides) -> StyleDNA`; `consistency.check(metrics: dict[str, VideoMetrics]) -> ConsistencyReport` với `ConsistencyReport(outliers: list[str], clusters: list[list[str]] | None, needs_decision: bool, table_md: str)`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_band():
    assert synth.band([1, 2, 3, 4, 5]) == Band(p25=2, median=3, p75=4)

def test_two_framing_levels():
    assert synth.framing_levels([0.20, 0.21, 0.19, 0.28, 0.29, 0.30]) == pytest.approx([0.20, 0.29], abs=0.01)

def test_single_framing_level():
    assert len(synth.framing_levels([0.20, 0.205, 0.21])) == 1

def test_synthesize_sections(fake_metrics):          # fixture: 3 VideoMetrics dựng tay
    dna = synth.synthesize(fake_metrics, "s", 1)
    assert set(dna.shot_len) == {"mo_dau", "than", "ket"} and dna.n_refs == 3

def test_overrides_win(fake_metrics):
    dna = synth.apply_overrides(synth.synthesize(fake_metrics, "s", 1), DnaOverrides(uppercase=True, font_file="a.ttf"))
    assert dna.caption.uppercase and dna.caption.font_file == "a.ttf"

def test_consistency_flags_outlier(fake_metrics_with_outlier):   # 5 mẫu giống + 1 mẫu nhịp gấp 3, LUFS lệch 10
    r = consistency.check(fake_metrics_with_outlier)
    assert r.outliers == ["m6"] and r.needs_decision

def test_consistency_two_clusters(fake_metrics_two_groups):     # 3 mẫu nhanh + 3 mẫu chậm
    r = consistency.check(fake_metrics_two_groups)
    assert r.clusters and sorted(map(len, r.clusters)) == [3, 3] and r.needs_decision
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** Véc-tơ đặc trưng mỗi mẫu: trung vị độ dài cú máy, `speech_rate`, trung vị khoảng nghỉ, trung vị `caption.y_center`, `lufs`, `satavg`, `cut_framing_change_ratio`. Ngoại lai: z-score dựa MAD > 2,5 trên ≥ 2 đặc trưng. Hai nhóm: k-means k=2 trên đặc trưng chuẩn hóa, mỗi nhóm ≥ 2 mẫu và silhouette ≥ 0,5. **Step 4: Chạy lại** → PASS.

### Task 10: Lệnh `build-dna` (nháp → Claude → hoàn tất → duyệt)

**Files:**
- Create: `kvai/dna/build.py`, `kvai/dna/skillblock.py`, `kvai/dna/report.py`, `kvai/render/ass.py` (phần header/kiểu), `.claude/skills/auto-style-video-editor/SKILL.md` (bản khung có 2 dòng đánh dấu)
- Modify: `kvai/fonts.py` (thêm hiệu chỉnh cỡ), `kvai/cli.py`
- Test: `tests/test_dna_build.py`, `tests/test_ass_style.py`

**Interfaces:**
- Consumes: Task 4–9.
- Produces:
  - `build.draft(refs_dir: Path, style: str, cfg) -> Path` → tạo `dna/<style>/v<N>/draft/` (N = phiên bản lớn nhất + 1) gồm `metrics/<ref>.json`, `sheets/<ref>.png` (4×4 khung rải đều, nhãn mm:ss.s), `transcripts/<ref>.md` (danh sách câu có mốc giờ), `consistency.md`, `fonts.png` (bảng mẫu mọi `fonts.candidates`, mỗi hàng ghi tên tệp), `dna_measured.json`. Trả đường dẫn thư mục `v<N>`. CLI thoát mã **4** nếu `needs_decision`.
  - `build.finalize(style: str, cfg, version: int | None = None) -> StyleDNA` → đọc `draft/dna_measured.json` + `draft/claude_overrides.json` (bắt buộc có `font_file`) + `rules.md` (bắt buộc có, cảnh báo nếu > 60 dòng); tính `font_size` bằng `fonts.calibrate_size`; ghi `style_dna.json`, `captions_base.ass`, `report.md`; gọi `skillblock.update`.
  - `build.approve(style: str, version: int, root: Path) -> None` → ghi `dna/<style>/current.txt` = `v<N>`; `build.current(style: str, root: Path) -> Path` (thư mục `v<N>` đã duyệt; chưa có `current.txt` → `FileNotFoundError("Phong cách … chưa duyệt …")`); `build.load_dna(style: str, root: Path) -> StyleDNA`.
  - `fonts.calibrate_size(font: Path, target_line_px: float) -> int` (vẽ "Vali kéo" cỡ 100 bằng Pillow, đo bằng `captions.detect_boxes`, tỉ lệ thuận).
  - `ass.color(hex_rgb: str, alpha: int = 0) -> str` (`"#FFD400"` → `"&H0000D4FF"`); `ass.header(style: CaptionStyle, title_size: int | None) -> str` (`PlayResX: 1080`, `PlayResY: 1920`, `WrapStyle: 2`, kiểu `Cap` và `Title`; `Title` cỡ = 1,3 × cỡ phụ đề).
  - `skillblock.update(skill_md: Path, dna: StyleDNA) -> None` (thay nội dung giữa `<!-- DNA:BAT-DAU -->` và `<!-- DNA:KET-THUC -->`, ≤ 15 dòng, chạy lại nhiều lần cho cùng kết quả).
  - CLI: `build-dna <mau-dir> --style s`, `build-dna --finalize --style s`, `build-dna --approve --style s --version N`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_ass_color_bgr():
    assert ass.color("#FFD400") == "&H0000D4FF"

def test_ass_header_playres(caption_style):
    h = ass.header(caption_style, title_size=None)
    assert "PlayResX: 1080" in h and "PlayResY: 1920" in h and "Style: Cap," in h

def test_skillblock_idempotent(tmp_path, dna):
    p = tmp_path / "SKILL.md"; p.write_text("a\n<!-- DNA:BAT-DAU -->\ncu\n<!-- DNA:KET-THUC -->\nb\n", encoding="utf-8")
    skillblock.update(p, dna); first = p.read_text(encoding="utf-8"); skillblock.update(p, dna)
    assert p.read_text(encoding="utf-8") == first and "cu" not in first and first.startswith("a\n")

def test_finalize_requires_rules_and_font(tmp_path, measured_draft):   # fixture: dna/s/v1/draft/ có dna_measured.json + claude_overrides.json, KHÔNG có rules.md
    with pytest.raises(ValueError, match="rules.md"):
        build.finalize("s", cfg_with_root(tmp_path))

def test_current_requires_approval(tmp_path):
    with pytest.raises(FileNotFoundError, match="chưa duyệt"):
        build.current("s", tmp_path)
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** `report.md` gồm: bảng mọi chỉ số `{p25, median, p75}`, mức khung, phụ đề (màu có ô màu chữ), âm thanh, kết quả đồng nhất, link tới `draft/sheets/*.png`. **Step 4: Chạy lại** → PASS.

### Task 11: Nghiệm thu M1 trên video mẫu thật (kết thúc M1)

- [ ] **Step 1: DỪNG — chủ dự án đặt 5–10 video mẫu** vào `mau/<ten-phong-cach>/` và cho biết tên phong cách.
- [ ] **Step 2:** `python -m kvai build-dna mau/<ten> --style <ten>`. Mã 4 → trình `consistency.md` cho chủ dự án, làm theo quyết định (bỏ mẫu / tách 2 phong cách) rồi chạy lại.
- [ ] **Step 3: Claude đọc ngữ nghĩa:** xem `draft/sheets/*.png`, `draft/transcripts/*.md`, `draft/fonts.png`, `draft/dna_measured.json` → viết `draft/claude_overrides.json` (font gần nhất, viết hoa, viền, bóng, xác nhận màu, `has_title`) và `rules.md` (≤ 1 trang: loại từ được tô màu, khi nào zoom nhấn và mật độ, cách ngắt cụm, giọng điệu tiêu đề nếu có).
- [ ] **Step 4:** `build-dna --finalize --style <ten>`; kiểm tay: mặt đo được trên ≥ 80% cú máy có người; số cụm phụ đề khớp mắt thường trên 1 ảnh lưới.
- [ ] **Step 5: DỪNG — chủ dự án đọc `report.md`** và duyệt → `build-dna --approve --style <ten> --version N`.
- [ ] **Step 6:** Toàn bộ test 100% PASS; ghi `docs/NHAT_KY.md`. **Commit mốc M1:**

```bash
git add -A
git commit -m "feat(M1): bộ đo dùng chung và build-dna; DNA <ten> v1 đã duyệt"
```

# Mốc M2 — Dựng video

### Task 12: `prep` — bóc băng, bản chữ cho Claude, bản nháp kế hoạch

**Files:**
- Create: `kvai/prep/__init__.py`, `kvai/prep/run.py`, `kvai/prep/transcript_md.py`, `kvai/plan/__init__.py`, `kvai/plan/draft.py`, `assets/tu-dien.txt` (chỉ một dòng chú thích `# mỗi dòng một tên sản phẩm/thương hiệu/từ hay bị nhận sai`)
- Modify: `kvai/cli.py` (lệnh `prep <video> --style s`)
- Test: `tests/test_prep.py`, `tests/test_draft.py`

**Interfaces:**
- Consumes: `media.normalize`, `media.extract_audio`, `denoise.denoise`, `asr.transcribe`, `asr.load_vocab` (bỏ dòng trống và dòng bắt đầu `#`; tệp không có → `[]`), `faces.track`, `faces.smooth`, `text.*`, `color.signalstats`.
- Produces: `prep.run(raw: Path, style: str, cfg) -> PrepResult` với `PrepResult(work: Path, source: Path, voice_wav: Path, words: list[Word], sentences: list[Sentence], faces: list[FaceSample], raw_color: ColorStats, fps: float, width: int, height: int, duration: float)` (số đo của `source.mp4` đã chuẩn hóa); ghi `work/` gồm `source.mp4`, `voice.wav` (48 kHz mono đã lọc ồn), `voice16k.wav`, `transcript.json`, `faces.json`, `sentences.json`, `raw_color.json`, `transcript_for_claude.md`, `edit_plan.draft.json`. Thư mục: `thanh-pham/<slug>/work/`, `slug(name: str) -> str` (bỏ dấu, chữ thường, ký tự khác chữ-số → `-`). Không nhận được từ nào → `PrepError("Không nhận được lời nói nào trong video …")`. `transcript_md.render(sentences, duration, style) -> str` (cờ hiển thị: `gan-trung:Cn`→`⚠gần-trùng:Cn`, `lap-trong-cau:x`→`⚠lặp-trong-câu:"x"`, `dem:x`→`⚠đệm:"x"`, `tin-cay-thap:x`→`⚠tin-cậy-thấp:"x"`; mốc giờ `mm:ss.s`; đầu tệp ghi thời lượng, số từ, số câu và chú giải ký hiệu). `draft.make(sentences, words, params) -> EditPlan` (bỏ câu có `gan-trung` với `ly_do="lap"`, bỏ lần đầu của `lap-trong-cau` với `ly_do="vap"`, bỏ từ đệm cô lập với `ly_do="dem"`, `tu_khoa` = mọi từ chứa chữ số).

- [ ] **Step 1: Viết test hỏng**

```python
def test_transcript_md_format(sentences_fixture):
    md = transcript_md.render(sentences_fixture, 192.0, "s")
    assert "C2 [00:03.9–00:06.0] cái vali này thì nó có ⚠gần-trùng:C3" in md

def test_draft_removes_earlier_duplicate_and_filler(sentences_fixture, words_fixture):
    plan = draft.make(sentences_fixture, words_fixture, load_config().params)
    assert Removal(cau=2, ly_do="lap") in plan.bo
    assert any(r.ly_do == "dem" and r.tu == "ờ" for r in plan.bo)
    assert Anchor(cau=4, tu="350k") in plan.tu_khoa

def test_prep_no_speech_stops(make_video, monkeypatch, tmp_path):
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: [])
    with pytest.raises(PrepError, match="Không nhận được lời nói"):
        prep.run(make_video(seconds=2.0), "s", cfg_with_root(tmp_path))

def test_slug():
    assert slug("Video bán Vali 01") == "video-ban-vali-01"
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt;** `prep.run` dùng `cache` cho từng bước nặng (chuẩn hóa, lọc ồn, ASR, mặt). **Step 4: Chạy lại** → PASS.

### Task 13: Kiểm & giải kế hoạch dựng (`edit_plan.json` → `ResolvedPlan`)

**Files:**
- Create: `kvai/plan/resolve.py`
- Test: `tests/test_resolve.py`

**Interfaces:**
- Fixture `ctx`: `NamedTuple(sentences, words, dna, music_dir)` dựng từ `vali.json` + `dna`, kèm phương thức `word_id(text, lan) -> int` (id của lần xuất hiện thứ `lan` trong C1).
- Produces: `resolve(plan: EditPlan, sentences: list[Sentence], words: list[Word], dna: StyleDNA, music_dir: Path) -> ResolvedPlan`; lỗi gom thành `PlanError(errors: list[str])` (thông báo tiếng Việt, mỗi lỗi chỉ rõ mục). Luật: `cau` phải tồn tại; `tu` tìm theo `text.norm` trên dãy token của câu, lần thứ `lan`, không thấy → lỗi; các khoảng `bo` không chồng nhau; `sua_chu`/`tu_khoa`/`nhan` không rơi vào phần bị bỏ; `sua_chu.tu` bắt buộc; nếu chữ số trong từ gốc ≠ chữ số trong `thanh` và `doi_so=False` → lỗi; nếu từ gốc không có chữ số mà `thanh` có → ghi `number_warnings` (kèm câu gốc); `tieu_de` khác `None` khi `dna.has_title=False` → lỗi; `nhac` phải là tệp có trong `music_dir`; bỏ hết mọi từ → lỗi.

- [ ] **Step 1: Viết test hỏng**

```python
def test_text_anchor_resolves_occurrence(ctx):
    r = resolve(EditPlan(style="s", tu_khoa=[Anchor(cau=1, tu="vali", lan=2)]), *ctx)
    assert r.keywords == {ctx.word_id("vali", 2)}

def test_missing_anchor_reports_sentence(ctx):
    with pytest.raises(PlanError, match="C1.*không tìm thấy \"xe đạp\""):
        resolve(EditPlan(style="s", bo=[Removal(cau=1, tu="xe đạp", ly_do="khac")]), *ctx)

def test_digit_change_needs_flag(ctx):            # từ gốc "350k"
    with pytest.raises(PlanError, match="đổi số"):
        resolve(EditPlan(style="s", sua_chu=[CaptionFix(cau=4, tu="350k", thanh="530k")]), *ctx)

def test_spoken_number_to_digits_warns(ctx):      # từ gốc "ba trăm sáu mươi độ"
    r = resolve(EditPlan(style="s", sua_chu=[CaptionFix(cau=5, tu="ba trăm sáu mươi độ", thanh="360°")]), *ctx)
    assert r.number_warnings and "ba trăm sáu mươi độ" in r.number_warnings[0]

def test_title_forbidden_without_dna(ctx):        # dna_min có has_title=false
    with pytest.raises(PlanError, match="tiêu đề"):
        resolve(EditPlan(style="s", tieu_de="Vali siêu bền"), *ctx)

def test_overlapping_removals_rejected(ctx):
    with pytest.raises(PlanError, match="chồng"):
        resolve(EditPlan(style="s", bo=[Removal(cau=1, ly_do="lap"), Removal(cau=1, tu="vali", ly_do="vap")]), *ctx)
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy lại** → PASS.

### Task 14: Timeline — danh sách cắt

**Files:**
- Create: `kvai/timeline/__init__.py`, `kvai/timeline/cuts.py`
- Test: `tests/test_cuts.py`

**Interfaces:**
- Produces: `Span = tuple[float, float]`; `kept_spans(words, removed: set[int], pause_target: float, pause_max: float, pad_before: float, pad_after: float) -> list[Span]` (từ giữ liền kề gộp thành span; khoảng nghỉ giữa hai từ giữ > `pause_max` → tách span và rút khoảng nghỉ còn `pause_target`, chia đều hai bên; đệm không vượt giữa hai từ); `quantize(spans, fps) -> list[Span]` (mép về lưới khung: đầu làm tròn **xuống**, cuối làm tròn **lên**, không được cắt vào từ); `split_long(spans, words, sentences, dna: StyleDNA, duration_out: float) -> list[tuple[Span, bool]]` (span dài hơn `shot_len[section].p75` → chia tại ranh giới câu, rồi ranh giới từ có khoảng nghỉ lớn nhất, nhắm `median`; cờ `True` = điểm chia này là "đổi khung không cắt nội dung"); `enforce_min(spans, min_len: float) -> list` (gộp đoạn ngắn hơn `max(min_shot_floor_s, shot_len[section].p25)` vào đoạn kề nếu chúng liền nhau trong nguồn); `map_time(t_src: float, segments: list[Segment]) -> float | None`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_never_cuts_inside_kept_word(words_fixture):
    spans = cuts.quantize(cuts.kept_spans(words_fixture, {3, 4}, 0.25, 0.4, 0.06, 0.08), 30)
    for w in words_fixture:
        if w.id not in {3, 4}:
            assert any(s <= w.start and w.end <= e for s, e in spans)

def test_long_pause_trimmed_to_target():
    ws = [Word(id=0, start=0, end=1, text="a", prob=1), Word(id=1, start=3, end=4, text="b", prob=1)]
    spans = cuts.kept_spans(ws, set(), 0.25, 0.4, 0.0, 0.0)
    out_gap = (spans[0][1] - ws[0].end) + (ws[1].start - spans[1][0])
    assert len(spans) == 2 and out_gap == pytest.approx(0.25, abs=0.01)

def test_quantize_on_frame_grid():
    s, e = cuts.quantize([(0.517, 1.204)], 30)[0]
    assert round(s * 30, 6) == int(round(s * 30)) and s <= 0.517 and e >= 1.204

def test_split_long_prefers_sentence_boundary(long_span_fixture, dna):   # 1 span 16 s ở đoạn thân, 4 câu mỗi câu 4 s
    f = long_span_fixture
    parts = cuts.split_long(f.spans, f.words, f.sentences, dna, 60.0)
    assert len(parts) == 4 and not parts[0][1] and all(flag for _, flag in parts[1:])
    assert parts[1][0][0] == pytest.approx(f.sentence_starts[1], abs=0.1)

def test_map_time():
    R = Rect(x=0, y=0, w=9, h=16)
    segs = [Segment(src_start=1, src_end=2, crop=R), Segment(src_start=5, src_end=6, crop=R)]
    assert cuts.map_time(5.5, segs) == pytest.approx(1.5) and cuts.map_time(3.0, segs) is None
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy lại** → PASS.

### Task 15: Timeline — khung hình & zoom

**Files:**
- Create: `kvai/timeline/framing.py`
- Test: `tests/test_framing.py`

**Interfaces:**
- Consumes: `faces.smooth` output, `StyleDNA.framing_levels`, `eye_y`, `cut_framing_change_ratio`, `push_in_ratio`.
- Produces: `crop_for(face: tuple | None, level: float, src_w: int, src_h: int, eye_y: float, max_upscale: float, last_face: tuple | None) -> Rect` (khung 9:16 trong tọa độ nguồn; cỡ sao cho chiều cao mặt / chiều cao khung ≈ `level`, mắt ở `eye_y`; không vượt biên nguồn; phóng ≤ `max_upscale` so với khung 9:16 lớn nhất vừa nguồn; `face=None` → dùng `last_face`, không có → khung 9:16 lớn nhất ở giữa); `assign_levels(n_cuts: int, change_ratio: float, levels: list[float], seed: int = 0) -> list[float]` (trả `n_cuts + 1` mức, một mức cho mỗi đoạn, đoạn đầu = `levels[0]`; tất định; đổi mức ở đúng `round(n_cuts*change_ratio)` vết cắt, phân bố đều; 1 mức → không đổi); `choose_push_in(segments: list[Segment], ratio: float, min_len: float = 1.5) -> list[bool]` (chỉ xét đoạn dài ≥ `min_len`; chọn đều `round(số đoạn đủ dài × ratio)` đoạn, tất định); `emphasis_split(segments, emphasis_word_starts: list[float], min_len: float) -> list[Segment]` (tách đoạn tại từ nhấn, nửa sau dùng mức sát hơn kế tiếp, bỏ qua nếu nửa nào < `min_len`); `push_in(seg: Segment, face: tuple | None) -> Segment` (đặt `crop_end` nhỏ hơn 8% quanh mặt, vẫn trong biên nguồn và trong giới hạn phóng).

- [ ] **Step 1: Viết test hỏng**

```python
def test_crop_is_9x16_and_inside_source():
    r = framing.crop_for((0.4, 0.2, 0.1, 0.18), 0.22, 1920, 1080, 0.33, 1.35, None)
    assert abs(r.w / r.h - 9 / 16) < 0.01 and r.x >= 0 and r.y >= 0 and r.x + r.w <= 1920 and r.y + r.h <= 1080

def test_upscale_capped():
    r = framing.crop_for((0.45, 0.3, 0.03, 0.05), 0.40, 1080, 1920, 0.33, 1.35, None)
    assert 1920 / r.h <= 1.35 + 1e-6

def test_no_face_uses_last_then_center():
    last = (0.1, 0.2, 0.1, 0.18)
    assert framing.crop_for(None, 0.22, 1920, 1080, 0.33, 1.35, last) == framing.crop_for(last, 0.22, 1920, 1080, 0.33, 1.35, None)
    c = framing.crop_for(None, 0.22, 1920, 1080, 0.33, 1.35, None)
    assert abs((c.x + c.w / 2) - 960) <= 1

def test_assign_levels_ratio_and_deterministic():
    a = framing.assign_levels(10, 0.6, [0.2, 0.28]); b = framing.assign_levels(10, 0.6, [0.2, 0.28])
    changes = sum(1 for x, y in zip(a, a[1:]) if x != y)
    assert a == b and len(a) == 11 and changes == 6

def test_choose_push_in_ratio_skips_short():
    segs = [Segment(src_start=i * 3, src_end=i * 3 + (1.0 if i % 2 else 2.5), crop=Rect(x=0, y=0, w=9, h=16)) for i in range(10)]
    pick = framing.choose_push_in(segs, 0.4)
    assert sum(pick) == 2 and not any(p for p, s in zip(pick, segs) if s.src_end - s.src_start < 1.5)
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** Mặt trong mỗi đoạn = trung vị các mẫu `faces.smooth` trong đoạn (khung tĩnh trong đoạn). **Step 4: Chạy lại** → PASS.

### Task 16: Timeline — phụ đề & tiêu đề; ghi tệp `.ass`

**Files:**
- Create: `kvai/timeline/captions.py`
- Modify: `kvai/render/ass.py`
- Test: `tests/test_captions_layout.py`, `tests/test_ass_events.py`

**Interfaces:**
- Consumes: `ResolvedPlan`, `cuts.map_time`, `CaptionStyle`, `fonts`, hộp mặt theo đoạn (tọa độ ra).
- Produces: `SAFE = Rect(x=60, y=120, w=870, h=1320)`; `text_width(text: str, font: Path, size: int) -> float` (Pillow `ImageFont.getlength`); `chunk(words_out: list[tuple[Word, str, bool]], style: CaptionStyle, font: Path) -> list[list[list[Token]]]` (cụm theo `words_per_chunk.median` làm tròn, ngắt sớm ở dấu câu hoặc khoảng nghỉ ≥ 0,35 s; xuống dòng khi rộng > `SAFE.w`; tối đa `style.lines` dòng; `uppercase` → viết hoa); `place(y_center_dna: float, block_h: int, face_box_out: Rect | None, margin: int) -> int` (trả `y_center` px; chồng mặt → dời xuống dưới cằm + margin nếu còn trong `SAFE`, không thì lên trên đỉnh đầu − margin; luôn kẹp trong `SAFE`); `build_events(words: list[Word], resolved: ResolvedPlan, segments: list[Segment], style: CaptionStyle, font: Path, faces_out: list[Rect | None]) -> list[CaptionEvent]` (bỏ từ bị xóa, thay chữ theo `resolved.fixes`, đánh dấu `resolved.keywords`, đổi thời gian bằng `cuts.map_time`; chế độ `tung-tu` → mỗi từ một sự kiện, `visible_count` tăng dần); fixture `resolved_ctx` = `(vali_words, resolved_fixture, <đoạn của tl_fixture>, caption_style, font, <faces_out_fixture>)`; `title_event(title: str | None, first_sentence_end_out: float) -> TitleEvent | None` (hiện từ 0 tới hết câu đầu, ở đỉnh `SAFE`); `ass.write(path: Path, style: CaptionStyle, events: list[CaptionEvent], title: TitleEvent | None) -> Path` (từ ẩn viết `{\alpha&HFF&}`; từ khóa `{\c<màu nhấn>}`; `\an5\pos(540,y)`).

- [ ] **Step 1: Viết test hỏng**

```python
def test_caption_moves_below_face():
    y = captions.place(0.55, 160, Rect(x=300, y=700, w=480, h=500), 24)
    assert y - 80 >= 700 + 500 + 24 and y + 80 <= 1440

def test_caption_always_inside_safe():
    y = captions.place(0.90, 160, None, 24)
    assert 120 <= y - 80 and y + 80 <= 1440

def test_chunk_wraps_within_safe_width(style, font):
    words = [(Word(id=i, start=i, end=i + .5, text="chốngtrầyxướcsiêubền", prob=1), "chốngtrầyxướcsiêubền", False) for i in range(4)]
    for lines in captions.chunk(words, style, font):
        assert len(lines) <= style.lines
        for line in lines:
            assert captions.text_width(" ".join(t.text for t in line), font, style.font_size) <= 870

def test_keyword_highlight_and_fix_applied(resolved_ctx):
    ev = captions.build_events(*resolved_ctx)
    toks = [t for e in ev for line in e.lines for t in line]
    assert any(t.text == "360°" for t in toks) and any(t.highlight for t in toks)

def test_ass_hidden_words_and_escape(tmp_path, style):
    e = CaptionEvent(start=0, end=1, lines=[[Token(text="vali"), Token(text="{kéo}", highlight=True)]], y_center=1300, visible_count=1)
    txt = ass.write(tmp_path / "a.ass", style, [e], None).read_text(encoding="utf-8")
    assert r"{\alpha&HFF&}" in txt and "{kéo}" not in txt and r"\pos(540,1300)" in txt
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** Dấu `{`, `}` trong chữ được thay bằng `(`, `)`; xuống dòng bằng `\N`. **Step 4: Chạy lại** → PASS.

### Task 17: Timeline — màu, âm thanh, lắp ráp + lệnh `timeline`

**Files:**
- Create: `kvai/timeline/color.py`, `kvai/timeline/audio.py`, `kvai/timeline/build.py`
- Modify: `kvai/cli.py`
- Test: `tests/test_timeline_build.py`

**Interfaces:**
- Produces: `color.params(raw: ColorStats, target: dict[str, Band], limits: dict) -> ColorParams` (kéo điểm đen/trắng và độ sáng về trung vị, bão hòa = target/raw, `rm`/`bm` theo lệch `VAVG`/`UAVG`; mọi giá trị kẹp theo `color_*`); `audio.plan(voice_wav: Path, dna: StyleDNA, music: str | None, music_dir: Path, fade_ms: int, sfx_cfg: dict, sfx_dir: Path, emphasis_out: list[float]) -> AudioPlan` (nhạc chỉ khi `dna.audio.has_music` **và** có tệp; `music` = `None` thì lấy tệp đầu tiên theo tên; `gain_db = dna.audio.music_offset_db`; `true_peak = -2.0` (đổi từ −1,5 sau khi đo video thật: chừa đệm cho đỉnh nhô sau AAC); SFX chỉ khi `sfx_cfg["sfx"]` **và** `sfx_dir` có tệp `.wav/.mp3` → một `SfxHit` tại mỗi thời điểm zoom nhấn, xoay vòng các tệp theo tên, `gain_db = sfx_cfg["sfx_gain_db"]`); `build.build_timeline(prep: PrepResult, resolved: ResolvedPlan, dna: StyleDNA, cfg) -> Timeline` (gọi Task 14 → 15 → 16, fps = min(fps nguồn, `max_fps`), `lut_file = dna.lut_file`); fixture `prep_fixture` = `PrepResult` dựng tay từ `vali.json` + video tổng hợp 1920×1080 dài 30 s, mặt giả cố định; `resolved_fixture` = bỏ C2, sửa C5 `ba trăm sáu mươi độ`→`360°`, từ khóa `350k`, nhấn `bốn`; lệnh `python -m kvai timeline <slug> --style s` ghi `work/timeline.json`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_color_clamped():
    raw = ColorStats(yavg=40, ylow=5, yhigh=120, satavg=10, uavg=110, vavg=150)
    p = color.params(raw, target_bands, load_config().params)
    assert -0.08 <= p.brightness <= 0.08 and 0.85 <= p.contrast <= 1.15 and 0.85 <= p.saturation <= 1.25
    assert -0.08 <= p.rm <= 0.08 and -0.08 <= p.bm <= 0.08

OFF = {"sfx": False, "sfx_gain_db": -10}

def test_no_music_without_file(dna_with_music, tmp_path):
    assert audio.plan(tmp_path / "v.wav", dna_with_music, None, tmp_path, 12, OFF, tmp_path, []).music is None

def test_no_music_when_dna_has_none(dna_no_music, tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"x")
    assert audio.plan(tmp_path / "v.wav", dna_no_music, "a.mp3", tmp_path, 12, OFF, tmp_path, []).music is None

def test_sfx_off_by_default_and_on_when_enabled(dna, tmp_path):
    (tmp_path / "pop.wav").write_bytes(b"x")
    assert audio.plan(tmp_path / "v.wav", dna, None, tmp_path, 12, OFF, tmp_path, [1.0, 4.0]).sfx == []
    on = audio.plan(tmp_path / "v.wav", dna, None, tmp_path, 12, {**OFF, "sfx": True}, tmp_path, [1.0, 4.0])
    assert [h.t for h in on.sfx] == [1.0, 4.0] and all(h.gain_db == -10 for h in on.sfx)

def test_build_timeline_end_to_end(prep_fixture, resolved_fixture, dna):
    tl = build.build_timeline(prep_fixture, resolved_fixture, dna, load_config())
    assert tl.fps <= 30 and tl.segments and all(c.end > c.start for c in tl.captions)
    assert sum(s.src_end - s.src_start for s in tl.segments) < prep_fixture.words[-1].end
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy lại** → PASS.

### Task 18: Render FFmpeg

**Files:**
- Create: `kvai/render/video.py`, `kvai/render/audio.py`, `kvai/render/final.py`
- Modify: `kvai/cli.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `Timeline`, `ass.write`, `ffmpeg.run`, `ffmpeg.pick_encoder`, `ffmpeg.filter_path`.
- Produces: `video.render_segments(tl: Timeline, work: Path) -> Path` (mỗi đoạn: `-ss src_start -i source.mp4 -frames:v N` với N = round((src_end−src_start)·fps), `crop`→`scale=1080:1920:flags=lanczos`→`eq`/`colorbalance`→(`lut3d=<filter_path>` nếu `tl.lut_file`)→`setsar=1`→`fps`; đoạn có `crop_end` dùng `scale=…:eval=frame` + `crop` cố định để zoom trượt tuyến tính; libx264 `-preset veryfast -crf 14`, không âm thanh; nối bằng concat demuxer `-c copy` → `work/video_noaudio.mp4`); `audio.render(tl: Timeline, work: Path) -> Path` (mỗi đoạn `atrim` + `afade` vào/ra `fade_ms` → `concat` → `loudnorm` 2 lượt về `tl.audio.lufs` (TP −1,5) → SFX (nếu có) trộn bằng `adelay` + `volume` → nếu có nhạc: `-stream_loop -1`, `volume`, `sidechaincompress` với giọng làm khóa, `amix=normalize=0`, mờ ra 0,5 s cuối → `alimiter` → `work/audio_final.wav`, 48 kHz stereo); `final.render(tl: Timeline, work: Path, out: Path, preview: bool = False) -> Path` (ghép hình + tiếng + `ass=<filter_path>:fontsdir=<filter_path>`; bộ mã hóa `pick_encoder`; `h264_qsv -global_quality 20` hoặc `libx264 -crf 18`; AAC 192k 48 kHz; `-movflags +faststart`; `preview` → 540×960, libx264 ultrafast). CLI `python -m kvai render <slug> --style s [--preview]`.
- Ghi chú: thiết kế nói "crossfade rất ngắn" ở mối nối âm; ở đây dùng **mờ vào/ra 12 ms không chồng lấn** để tổng độ dài âm thanh luôn bằng tổng độ dài hình (crossfade chồng lấn làm âm ngắn dần so với hình qua mỗi mối nối). Tác dụng chống tiếng "bụp" là như nhau.

- [ ] **Step 1: Viết test hỏng**

```python
def test_render_unicode_space_drive_path(tmp_path, make_video, timeline_for):
    work = tmp_path / "Video bán vali" / "work"; work.mkdir(parents=True)
    src = make_video(seconds=6.0, size="1920x1080")
    tl = timeline_for(src, work, segments=[(0.5, 1.5), (2.0, 3.0), (4.0, 5.5)], with_captions=True)
    out = final.render(tl, work, work.parent / "kq.mp4")
    s = ffmpeg.probe(out)["streams"]; v = next(x for x in s if x["codec_type"] == "video"); a = next(x for x in s if x["codec_type"] == "audio")
    assert (v["width"], v["height"]) == (1080, 1920)
    assert float(v["duration"]) == pytest.approx(3.5, abs=1 / 30 + 1e-3)
    assert abs(float(v["duration"]) - float(a["duration"])) <= 1 / 30 + 0.025

def test_render_loudness_on_target(tmp_path, make_video, timeline_for):   # measure_audio = kvai.measure.audio
    tl = timeline_for(make_video(seconds=6.0), tmp_path, segments=[(0, 5)], lufs=-14.0)
    lufs, tp = measure_audio.loudness(media.extract_audio(final.render(tl, tmp_path, tmp_path / "o.mp4"), tmp_path / "o.wav"))
    assert abs(lufs + 14.0) <= 1.0 and tp <= -1.0
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy lại** → PASS. (Test này chạy thật FFmpeg; giữ video thử ≤ 6 s để cả tệp test < 60 s.)

### Task 19: QC, chấm điểm, ảnh soát; lệnh `qc` và `run`

**Files:**
- Create: `kvai/qc/__init__.py`, `kvai/qc/checks.py`, `kvai/qc/score.py`, `kvai/qc/report.py`, `kvai/pipeline.py`
- Modify: `kvai/cli.py`
- Test: `tests/test_qc.py`, `tests/test_pipeline.py`

**Interfaces:**
- Consumes: tất cả ở trên; `measure_video(out, cfg, words=<từ giữ đã map sang thời gian ra>, faces=<faces đã map>)`.
- Produces:
  - Từng hàm kiểm trả `CheckResult(name: str, ok: bool, detail: str)`: `check_duration(out_dur: float, tl, src_dur: float)`, `check_words_intact(tl, prep, resolved)` (detail ghi "từ <id>"), `check_loudness(lufs: float, tp: float, target: float)`, `check_safe_zone(tl)`, `check_face(tl, faces_out: list[Rect | None])` (hộp mặt theo đoạn, tọa độ ra), `check_caption_text(tl, prep, resolved)`, `check_black_freeze(out: Path, tl)`; `checks.run_all(out: Path, tl: Timeline, prep: PrepResult, resolved: ResolvedPlan) -> list[CheckResult]` gọi tất cả; tên kiểm: `thoi-luong` (|thực − Σ đoạn| ≤ 1/fps và < thời lượng gốc), `tu-nguyen-ven` (mọi từ giữ nằm trọn trong một đoạn), `do-to` (|LUFS − mục tiêu| ≤ 1, đỉnh ≤ −1 dBTP), `vung-an-toan` (hộp từng sự kiện phụ đề/tiêu đề trong `SAFE`), `khong-che-mat`, `chu-khop-loi` (dãy token phụ đề ở sự kiện đầy đủ, sau `norm`, = dãy từ giữ sau sửa chữ), `den-dung-hinh` (`blackdetect d=0.1`, `freezedetect n=0.003:d=0.5` trong ±0,2 s quanh mối nối).
  - `score.conformance(m: VideoMetrics, dna: StyleDNA, tol_frac: float) -> ScoreReport` với `ScoreReport(score: float, items: list[ScoreItem])`, `ScoreItem(name: str, value: float, band: Band, ok: bool)`; chấm: trung vị độ dài cú máy từng đoạn, trung vị khoảng nghỉ, `cut_framing_change_ratio`, trung vị `caption.y_center`/`height`/`words_per_chunk`, `color.yavg/satavg/uavg/vavg`, `lufs`; nới `w = max(tol_frac·(p75−p25), 0.05·|median|)`; **không chấm** `speech_rate`.
  - `report.write(work: Path, checks, score, resolved, sheet: Path) -> Path` → `qc_report.md` (kiểm bắt buộc, điểm khớp + cảnh báo nếu < `score_warn_below`, `number_warnings` cần soát, link ảnh soát `qc_sheet.png` = 12 khung tại vết cắt, 4×3).
  - `pipeline.run(raw: Path, style: str, cfg, cont: bool = False, preview: bool = False) -> int`: không `cont` → `prep` + nháp, in hướng dẫn "Sửa `work/edit_plan.draft.json` → lưu `work/edit_plan.json`, rồi chạy `python -m kvai run <video> --style <s> --continue`", trả 0; `cont` → resolve (lỗi → in lỗi, trả **2**) → timeline → render → qc; trả 0 nếu mọi kiểm bắt buộc đạt, **3** nếu không. Kết quả `thanh-pham/<slug>/<slug>__<style>.mp4`. DNA lấy bằng `build.load_dna(style, cfg.root)`.
  - CLI: `python -m kvai run <video> --style s [--continue] [--preview]`, `python -m kvai qc <slug> --style s`.
  - Fixture: `tl_fixture = build_timeline(prep_fixture, resolved_fixture, dna, cfg)`; `faces_out_fixture` = hộp mặt từng đoạn (tọa độ ra); `metrics_in_band` = `VideoMetrics` mà mọi chỉ số được chấm bằng trung vị của `dna`; `tmp_project` = thư mục dự án tạm có `dna/s/current.txt` + `dna_min.json`, video tổng hợp làm `raw`, `asr.transcribe` trả `vali.json`, `faces.track` trả mặt cố định; thuộc tính `.raw`, `.cfg`, `.work`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_word_cut_detected(tl_fixture, prep_fixture, resolved_fixture):
    tl_fixture.segments[0].src_end = prep_fixture.words[2].start + 0.05      # cắt giữa từ 2
    r = checks.check_words_intact(tl_fixture, prep_fixture, resolved_fixture)
    assert r.name == "tu-nguyen-ven" and not r.ok and "từ 2" in r.detail

def test_caption_outside_safe_detected(tl_fixture):
    tl_fixture.captions[0].y_center = 1700
    assert not checks.check_safe_zone(tl_fixture).ok

def test_caption_over_face_detected(tl_fixture, faces_out_fixture):
    tl_fixture.captions[0].y_center = faces_out_fixture[0].y + 50
    assert not checks.check_face(tl_fixture, faces_out_fixture).ok

def test_loudness_check_bounds():
    assert checks.check_loudness(-14.8, -1.2, -14.0).ok and not checks.check_loudness(-12.5, -1.2, -14.0).ok
    assert not checks.check_loudness(-14.0, -0.5, -14.0).ok

def test_score_excludes_speech_rate_and_counts(metrics_in_band, dna):
    s = score.conformance(metrics_in_band, dna, 0.15)
    assert s.score == 1.0 and all(i.name != "speech_rate" for i in s.items)

def test_run_stops_for_claude_then_continue_bad_plan_exit2(tmp_project, monkeypatch):
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg) == 0
    (tmp_project.work / "edit_plan.json").write_text('{"version":1,"style":"s","bo":[{"cau":999,"ly_do":"khac"}]}', encoding="utf-8")
    assert pipeline.run(tmp_project.raw, "s", tmp_project.cfg, cont=True) == 2
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt** (`tmp_project` giả lập `asr.transcribe` và `faces.track` để không cần mô hình). **Step 4: Chạy lại** → PASS.

### Task 20: Nghiệm thu M2 trên video gốc thật (kết thúc M2)

- [ ] **Step 1: DỪNG — chủ dự án đưa 1 video gốc thật** (nói trước máy, khuyến khích quay điện thoại để thử VFR/HDR).
- [ ] **Step 2:** `python -m kvai run <video> --style <ten>` → Claude đọc `transcript_for_claude.md` + `rules.md`, sửa nháp → `edit_plan.json` → `run --continue`. Ghi lại: thời gian từng khâu so với thời lượng gốc, số token Claude dùng ở khâu quyết định.
- [ ] **Step 3:** Claude xem `qc_sheet.png` một lần; kiểm bắt buộc phải đạt hết; điểm khớp ghi vào nhật ký. Lỗi → sửa đúng task gây lỗi (thêm test tái hiện trước), chạy lại.
- [ ] **Step 4: DỪNG — chủ dự án xem video** và duyệt (hoặc nêu chỗ chưa ưng → sửa → lặp).
- [ ] **Step 5:** Lưu mẫu chuẩn: `python -m kvai golden save <slug> --style <ten>` (lệnh tạo ở Task 21 — nếu chưa có thì làm Task 21 Step 1–4 trước rồi quay lại).
- [ ] **Step 6:** Toàn bộ test 100% PASS; ghi `docs/NHAT_KY.md`. **Commit mốc M2:**

```bash
git add -A
git commit -m "feat(M2): prep, kế hoạch dựng, timeline, render, QC; video thật đầu tiên đạt"
```

# Mốc M3 — Hoàn thiện skill

### Task 21: Mẫu chuẩn hồi quy, SKILL.md hoàn chỉnh, hướng dẫn (kết thúc M3)

**Files:**
- Create: `kvai/golden.py`, `docs/HUONG_DAN.md`
- Modify: `kvai/cli.py`, `.claude/skills/auto-style-video-editor/SKILL.md`
- Test: `tests/test_golden.py`

**Interfaces:**
- Produces: `golden.compare(saved: dict[str, float], new: dict[str, float]) -> GoldenResult` (so từng khóa; chỉ số mới thiếu khóa → lỗi); `golden.flat_metrics(score: ScoreReport) -> dict[str, float]` (tên → giá trị các chỉ số được chấm); fixture `golden_fixture.saved_metrics` = dict ~10 chỉ số dương; `golden.save(slug: str, style: str, cfg) -> Path` (chép video gốc → `dna/<style>/<v>/golden/source<ext>`, cùng `edit_plan.json`, `metrics.json` đầu ra, `score.json`); `golden.check(style: str, cfg) -> GoldenResult` với `GoldenResult(ok: bool, diffs: list[str])` (dựng lại bằng kế hoạch đã lưu, bỏ qua khâu quyết định; đạt khi mọi kiểm bắt buộc đạt và mỗi chỉ số được chấm lệch ≤ 5% tương đối hoặc ≤ 0,05 tuyệt đối so với bản lưu). CLI `golden save|check`; mã thoát 0/5.

- [ ] **Step 1: Viết test hỏng**

```python
def test_golden_detects_regression(golden_fixture):
    golden_fixture.saved_metrics["pause_median"] = 0.25
    assert not golden.compare(golden_fixture.saved_metrics, {**golden_fixture.saved_metrics, "pause_median": 0.40}).ok

def test_golden_tolerates_tiny_drift(golden_fixture):
    m = golden_fixture.saved_metrics
    assert golden.compare(m, {k: v * 1.02 for k, v in m.items()}).ok
```

- [ ] **Step 2: Chạy test** → FAIL. **Step 3: Cài đặt.** **Step 4: Chạy lại** → PASS.
- [ ] **Step 5: Viết `SKILL.md` hoàn chỉnh** (≤ 120 dòng, ngoài khối DNA tự sinh):
  - Frontmatter `name: auto-style-video-editor`; `description`: "Dựng/làm sạch video người nói trước máy theo phong cách đã học (cắt khoảng lặng, câu vấp, câu lặp; zoom che vết cắt; phụ đề tiếng Việt; màu; âm thanh). Dùng khi người dùng đưa video gốc cần dựng, hoặc muốn học phong cách từ video mẫu."
  - Quy trình **Học phong cách** (Task 11 Step 2–5, đúng lệnh) và **Dựng video** (Task 20 Step 2–3, đúng lệnh, mã thoát 0/2/3).
  - Quy tắc khâu quyết định: chỉ bỏ vấp/lặp/khoảng lặng/từ đệm; không đổi ý, không ghép từ hai câu; câu lặp giữ lần trọn vẹn cuối; sửa chính tả theo `assets/tu-dien.txt`; mọi số/giá trên phụ đề phải khớp lời nói — đổi chữ số phải đặt `doi_so: true` và tự đối chiếu; soát hết `number_warnings` trong `qc_report.md`; tiêu đề chỉ khi DNA có và lấy từ lời nói.
  - Ngân sách token: chỉ đọc `transcript_for_claude.md`, `rules.md`, `edit_plan.draft.json`, `qc_report.md`, một ảnh `qc_sheet.png`. Không đọc `transcript.json`, `timeline.json`, không xem video mẫu.
  - Kiểm bắt buộc trượt → không báo xong; sửa hoặc báo chủ dự án.
  - Khối `<!-- DNA:BAT-DAU -->…<!-- DNA:KET-THUC -->`.
- [ ] **Step 6: `docs/HUONG_DAN.md`** (≤ 1 trang, cho chủ dự án): cài đặt, thêm phong cách, dựng video, thêm từ vào `tu-dien.txt`, thêm nhạc, chạy `golden check` sau mỗi lần sửa mã.
- [ ] **Step 7:** `python -m kvai golden check --style <ten>` → mã 0. Toàn bộ test (gồm `slow`) 100% PASS. Ghi `docs/NHAT_KY.md`. **Commit mốc M3:**

```bash
git add -A
git commit -m "feat(M3): skill auto-style-video-editor hoàn chỉnh, hồi quy golden, hướng dẫn"
```
