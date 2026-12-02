from pathlib import Path

from fontTools.ttLib import TTFont

from kvai.models import CaptionStyle, TextStyle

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


def header(style: CaptionStyle, title_size: int | None, label: TextStyle | None = None) -> str:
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
    return ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n"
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
