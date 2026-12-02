from kvai.models import CaptionStyle, TextStyle


def color(hex_rgb: str, alpha: int = 0) -> str:
    value = hex_rgb.strip().lstrip("#")
    if len(value) != 6 or any(c not in "0123456789abcdefABCDEF" for c in value):
        raise ValueError(f"Màu không hợp lệ: {hex_rgb}")
    r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def header(style: CaptionStyle, title_size: int | None, label: TextStyle | None = None) -> str:
    title_size = title_size if title_size is not None else round(style.font_size * 1.3)
    font = style.font_file.replace("\\", "\\\\").replace(",", "\\,")
    label_line = ""
    if label is not None:
        label_font = (label.font_file or style.font_file).replace("\\", "\\\\").replace(",", "\\,")
        border_style = 3 if label.box else 1
        outline = 0 if label.box else max(6, style.outline_px)
        back = color(label.box_color or "#000000")
        label_line = (f"Style: Label,{label_font},{label.font_size or style.font_size},{color(label.color)},&H000000FF,"
                      f"{color(style.outline_color)},{back},-1,0,0,0,100,100,0,0,{border_style},"
                      f"{outline},{style.shadow_px},5,60,150,0,1\n")
    return ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n"
            "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Cap,{font},{style.font_size},{color(style.main_color)},&H000000FF,"
            f"{color(style.outline_color)},{color('#000000', 0x80)},-1,0,0,0,100,100,0,0,1,"
            f"{style.outline_px},{style.shadow_px},5,60,150,0,1\n"
            f"Style: Title,{font},{title_size},{color(style.main_color)},&H000000FF,"
            f"{color(style.outline_color)},{color('#000000', 0x80)},-1,0,0,0,100,100,0,0,1,"
            f"{style.outline_px},{style.shadow_px},8,60,150,120,1\n"
            f"{label_line}\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
