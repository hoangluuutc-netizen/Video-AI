from typing import Literal

from pydantic import BaseModel, Field


class RectSpec(BaseModel):
    x: int
    y: int
    w: int
    h: int


class ColorAdjustSpec(BaseModel):
    brightness: float = 0.0
    contrast: float = 1.0
    saturation: float = 1.0


class VideoClipSpec(BaseModel):
    path: str
    kind: Literal["video", "photo"] = "video"
    out_start: float
    out_end: float
    src_start: float = 0.0
    src_duration: float | None = None
    src_width: int = 1080
    src_height: int = 1920
    crop: RectSpec | None = None
    crop_end: RectSpec | None = None
    scale_x: float | None = None
    scale_y: float | None = None
    pos_x: float | None = None
    pos_y: float | None = None
    alpha: float = 1.0
    volume: float = 0.0
    track: int = 0
    color: ColorAdjustSpec | None = None
    name: str = ""


class AudioClipSpec(BaseModel):
    path: str
    out_start: float
    out_end: float
    src_start: float = 0.0
    src_duration: float | None = None
    volume: float = 1.0
    fade_in_ms: int = 0
    fade_out_ms: int = 0
    track: int = 0
    name: str = ""


class TextSpanSpec(BaseModel):
    text: str
    color: str | None = None
    bold: bool = True


class TextClipSpec(BaseModel):
    text: str
    spans: list[TextSpanSpec] = Field(default_factory=list)
    out_start: float
    out_end: float
    y_center_px: int
    x_center_px: int | None = None
    font_size: float = 7.5
    color: str = "#FFFFFF"
    stroke_color: str | None = "#000000"
    stroke_width: float = 0.08
    shadow: bool = True
    box_color: str | None = None
    box_alpha: float = 0.78
    track: int = 0
    kind: Literal["subtitle", "text"] = "subtitle"


class CapCutSpec(BaseModel):
    version: Literal[1] = 1
    name: str
    width: int = 1080
    height: int = 1920
    fps: float = 30.0
    source_origin: Literal["kvai", "campaign", "custom"] = "kvai"
    videos: list[VideoClipSpec] = Field(default_factory=list)
    audios: list[AudioClipSpec] = Field(default_factory=list)
    texts: list[TextClipSpec] = Field(default_factory=list)
    lut_file: str | None = None
