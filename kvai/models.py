from typing import Literal

from pydantic import BaseModel

Section = Literal["mo_dau", "than", "ket"]


class Word(BaseModel):
    id: int
    start: float
    end: float
    text: str
    prob: float


class Sentence(BaseModel):
    id: int
    word_ids: list[int]
    start: float
    end: float
    text: str
    flags: list[str] = []


class FaceSample(BaseModel):
    t: float
    box: tuple[float, float, float, float] | None


class Rect(BaseModel):
    x: int
    y: int
    w: int
    h: int


class Band(BaseModel):
    p25: float
    median: float
    p75: float


class Shot(BaseModel):
    start: float
    end: float
    face_ratio: float | None
    eye_y: float | None
    push_in: bool = False


class CaptionMetrics(BaseModel):
    y_center: list[float]
    height: list[float]
    words_per_chunk: list[float]
    lines: list[int]
    mode: Literal["cum", "tung-tu"]
    main_color: str
    highlight_color: str | None


class ColorStats(BaseModel):
    yavg: float
    ylow: float
    yhigh: float
    satavg: float
    uavg: float
    vavg: float


class AudioStats(BaseModel):
    lufs: float
    true_peak: float
    music_offset_db: float | None


class HookStats(BaseModel):
    first_sentence_s: float | None
    caption_from_zero: bool
    has_title: bool


class VideoMetrics(BaseModel):
    duration: float
    fps: float
    width: int
    height: int
    shots: list[Shot]
    pauses: list[float]
    speech_rate: float | None
    cut_framing_change_ratio: float | None
    caption: CaptionMetrics | None
    color: ColorStats
    audio: AudioStats
    broll_ratio: float
    hook: HookStats


class CaptionStyle(BaseModel):
    y_center: Band
    height: Band
    words_per_chunk: Band
    lines: int
    mode: Literal["cum", "tung-tu"]
    main_color: str
    highlight_color: str
    uppercase: bool
    font_file: str
    font_size: int
    outline_px: int
    outline_color: str
    shadow_px: int


class AudioTarget(BaseModel):
    lufs: float
    true_peak_max: float = -1.0
    has_music: bool
    music_offset_db: float | None


class StyleDNA(BaseModel):
    style: str
    version: int
    built_at: str
    n_refs: int
    measure_version: str
    shot_len: dict[Section, Band]
    pause: Band
    speech_rate: Band | None
    framing_levels: list[float]
    eye_y: Band
    cut_framing_change_ratio: Band
    push_in_ratio: float
    caption: CaptionStyle
    color: dict[str, Band]
    audio: AudioTarget
    has_title: bool
    broll_ratio: float
    lut_file: str | None = None


class DnaOverrides(BaseModel):
    font_file: str | None = None
    uppercase: bool | None = None
    outline_px: int | None = None
    outline_color: str | None = None
    shadow_px: int | None = None
    main_color: str | None = None
    highlight_color: str | None = None
    mode: Literal["cum", "tung-tu"] | None = None
    has_title: bool | None = None
    lut_file: str | None = None


class Anchor(BaseModel):
    cau: int
    tu: str | None = None
    lan: int = 1


class Removal(Anchor):
    ly_do: Literal["lap", "vap", "dem", "khac"]
    ghi_chu: str = ""


class CaptionFix(Anchor):
    thanh: str
    doi_so: bool = False


class EditPlan(BaseModel):
    version: Literal[1] = 1
    style: str
    bo: list[Removal] = []
    sua_chu: list[CaptionFix] = []
    tu_khoa: list[Anchor] = []
    nhan: list[Anchor] = []
    tieu_de: str | None = None
    nhac: str | None = None


class ResolvedPlan(BaseModel):
    removed: set[int]
    fixes: list[tuple[list[int], str]]
    keywords: set[int]
    emphasis: list[int]
    title: str | None
    music: str | None
    number_warnings: list[str]


class Segment(BaseModel):
    src_start: float
    src_end: float
    crop: Rect
    crop_end: Rect | None = None


class Token(BaseModel):
    text: str
    highlight: bool = False


class CaptionEvent(BaseModel):
    start: float
    end: float
    lines: list[list[Token]]
    y_center: int
    visible_count: int | None = None


class TitleEvent(BaseModel):
    text: str
    start: float
    end: float


class ColorParams(BaseModel):
    brightness: float = 0
    contrast: float = 1
    saturation: float = 1
    rm: float = 0
    bm: float = 0


class MusicPlan(BaseModel):
    path: str
    gain_db: float


class SfxHit(BaseModel):
    t: float
    path: str
    gain_db: float


class AudioPlan(BaseModel):
    voice_wav: str
    fade_ms: int
    lufs: float
    true_peak: float
    music: MusicPlan | None
    sfx: list[SfxHit] = []


class Timeline(BaseModel):
    version: Literal[1] = 1
    fps: int
    width: int = 1080
    height: int = 1920
    source: str
    segments: list[Segment]
    captions: list[CaptionEvent]
    title: TitleEvent | None
    color: ColorParams
    lut_file: str | None = None
    audio: AudioPlan
    caption_style: CaptionStyle
