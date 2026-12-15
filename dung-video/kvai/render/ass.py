from pathlib import Path

from fontTools.ttLib import TTFont

from kvai.models import Band, CaptionEvent, CaptionStyle, LabelEvent, TextStyle, TitleEvent

_ROOT = Path(__file__).resolve().parents[2]


def _font_fields(font_file: str) -> tuple[str, int]:
    """(tên họ font, cờ Bold) cho dòng Style của ASS.

    libass chọn font theo TÊN HỌ (nameID 1), không theo đường dẫn tệp. Bản tĩnh kiểu Google Fonts:
    "Montserrat" + kiểu "Bold" → Bold=-1; "Be Vietnam Pro ExtraBold" + kiểu "Regular" → Bold=0
    (đặt -1 sẽ bị libass làm đậm giả thêm).
    """
    path = Path(font_file)
    if not path.is_absolute() and not path.exists():
        path = _ROOT / path
    if not path.is_file():
        return Path(font_file).stem, -1
    names = TTFont(str(path), lazy=True)["name"]
    family = (names.getDebugName(1) or path.stem).strip()
    subfamily = (names.getDebugName(2) or "").strip().lower()
    return family, (-1 if "bold" in subfamily else 0)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(",", "\\,")


def color(hex_rgb: str, alpha: int = 0) -> str:
    value = hex_rgb.strip().lstrip("#")
    if len(value) != 6 or any(c not in "0123456789abcdefABCDEF" for c in value):
        raise ValueError(f"Màu không hợp lệ: {hex_rgb}")
    r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def header(style: CaptionStyle, title_size: int | None, label: TextStyle | None = None,
           canvas_h: int = 1920, y_offset: int = 0) -> str:
    title_size = title_size if title_size is not None else round(style.font_size * 1.3)
    family, bold = _font_fields(style.font_file)
    font = _escape(family)
    label_line = ""
    if label is not None:
        label_family, label_bold = _font_fields(label.font_file or style.font_file)
        label_font = _escape(label_family)
        border_style = 3 if label.box else 1
        label_size = label.font_size or style.font_size
        # Viền tỉ lệ theo cỡ chữ như phụ đề (vd. 6 px cho 65 px); nhãn nhỏ mà viền dày thì nặng nề.
        outline = 0 if label.box else max(2, round(style.outline_px * label_size / max(style.font_size, 1)))
        back = color(label.box_color or "#000000")
        label_line = (f"Style: Label,{label_font},{label.font_size or style.font_size},{color(label.color)},&H000000FF,"
                      f"{color(style.outline_color)},{back},{label_bold},0,0,0,100,100,0,0,{border_style},"
                      f"{outline},{style.shadow_px},5,60,150,0,1\n")
    return ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\n"
            f"PlayResY: {canvas_h}\n"
            "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Cap,{font},{style.font_size},{color(style.main_color)},&H000000FF,"
            f"{color(style.outline_color)},{color('#000000', 0x80)},{bold},0,0,0,100,100,0,0,1,"
            f"{style.outline_px},{style.shadow_px},5,60,150,0,1\n"
            f"Style: Title,{font},{title_size},{color(style.main_color)},&H000000FF,"
            f"{color(style.outline_color)},{color('#000000', 0x80)},{bold},0,0,0,100,100,0,0,1,"
            f"{style.outline_px},{style.shadow_px},8,60,150,120,1\n"
            f"{label_line}\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")


def _time(value: float) -> str:
    centiseconds = max(0, round(value * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    seconds, centiseconds = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"


def _safe_text(value: str) -> str:
    return value.replace("{", "(").replace("}", ")")


def _caption_text(event: CaptionEvent, style: CaptionStyle) -> str:
    visible_count = event.visible_count
    lines: list[str] = []
    token_index = 0
    for line in event.lines:
        rendered: list[str] = []
        for token in line:
            visible = visible_count is None or token_index < visible_count
            value = _safe_text(token.text)
            if visible and token.highlight:
                value = "{\\c" + color(style.highlight_color) + "}" + value + "{\\c}"
            if not visible:
                value = "{\\alpha&HFF&}" + value + "{\\r}"
            rendered.append(value)
            token_index += 1
        lines.append(" ".join(rendered))
    return r"\N".join(lines)


def write(path: Path, style: CaptionStyle, events: list[CaptionEvent],
          title: TitleEvent | None, labels: list[LabelEvent] | None = None,
          label_style: TextStyle | None = None, canvas_h: int = 1920,
          y_offset: int = 0, title_y: int | None = None) -> Path:
    """Write caption, title, and optional feature-label events in ASS format."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Nhãn theo kiểu chữ đồ họa học từ TVC (Timeline.text_style); chỉ khi không có mới mượn kiểu phụ đề.
    if label_style is None:
        label_style = TextStyle(y_center=Band(p25=.5, median=.5, p75=.5),
                                height=Band(p25=.04, median=.04, p75=.04),
                                color=style.main_color, box=False, box_color=None,
                                font_file=style.font_file, font_size=style.font_size)
    elif not label_style.font_file:
        label_style = label_style.model_copy(update={"font_file": style.font_file})
    output = [header(style, title_size=None, label=label_style if labels else None,
                     canvas_h=canvas_h, y_offset=y_offset)]
    safety = None
    if canvas_h != 1920:
        from kvai.render.ti_le import VUNG_AN_TOAN
        safety = VUNG_AN_TOAN[canvas_h]

    def adjusted_y(y: int, lines: int, font_size: int, outline: int) -> int:
        if safety is None:
            return y
        half = lines * font_size * .65 + outline
        return round(min(max(y - y_offset, safety[0] + half), canvas_h - safety[1] - half))

    if title is not None:
        title_text = _safe_text(title.text)
        actual_title_y = title_y if title_y is not None else (round(120 * canvas_h / 1920) if canvas_h != 1920 else 120)
        output.append(f"Dialogue: 0,{_time(title.start)},{_time(title.end)},Title,,0,0,0,,"
                      f"{{\\an8\\pos(540,{actual_title_y})}}{title_text}\n")
    for event in events:
        text = _caption_text(event, style)
        y = adjusted_y(event.y_center, len(event.lines), style.font_size, style.outline_px)
        output.append(f"Dialogue: 0,{_time(event.start)},{_time(event.end)},Cap,,0,0,0,,"
                      f"{{\\an5\\pos(540,{y})}}{text}\n")
    for event in labels or []:
        label_size = label_style.font_size or style.font_size
        label_outline = 0 if label_style.box else max(2, round(style.outline_px * label_size / max(style.font_size, 1)))
        y = adjusted_y(event.y_center, 1, label_size, label_outline)
        output.append(f"Dialogue: 1,{_time(event.start)},{_time(event.end)},Label,,0,0,0,,"
                      f"{{\\an5\\pos(540,{y})}}{_safe_text(event.text)}\n")
    path.write_text("".join(output), encoding="utf-8")
    return path
