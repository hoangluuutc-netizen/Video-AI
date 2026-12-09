from pathlib import Path
import unicodedata

from fontTools.ttLib import TTFont


def _vietnamese_chars() -> set[str]:
    chars = set("đĐ")
    marks = "\u0300\u0301\u0303\u0309\u0323"
    shape_marks = "\u0302\u0306\u031b"
    for base in "aAeEoOuUiIyY":
        chars.add(base)
        for mark in marks:
            chars.add(unicodedata.normalize("NFC", base + mark))
        if base.lower() in "aeo":
            for shape in shape_marks[:2] if base.lower() == "a" else shape_marks[0:1]:
                shaped = unicodedata.normalize("NFC", base + shape)
                chars.add(shaped)
                for mark in marks:
                    chars.add(unicodedata.normalize("NFC", shaped + mark))
        if base.lower() in "ou":
            shaped = unicodedata.normalize("NFC", base + "\u031b")
            chars.add(shaped)
            for mark in marks:
                chars.add(unicodedata.normalize("NFC", shaped + mark))
    return chars


VI_CHARS = _vietnamese_chars()


def supports_vietnamese(path: Path) -> bool:
    try:
        font = TTFont(str(path), lazy=True)
        cmap = set().union(*(set(table.cmap) for table in font["cmap"].tables))
        font.close()
        return all(ord(char) in cmap for char in VI_CHARS)
    except (OSError, KeyError, TTFontError):
        return False


try:
    from fontTools.ttLib import TTLibError as TTFontError
except ImportError:  # pragma: no cover
    TTFontError = Exception


def family_name(path: Path) -> str:
    font = TTFont(str(path), lazy=True)
    try:
        for record in font["name"].names:
            if record.nameID == 1:
                try:
                    return record.toUnicode()
                except Exception:
                    continue
        return ""
    finally:
        font.close()


def candidates(fonts_dir: Path) -> list[Path]:
    return sorted((p for p in Path(fonts_dir).rglob("*") if p.is_file() and p.suffix.lower() in {".ttf", ".otf", ".ttc"} and supports_vietnamese(p)), key=lambda p: p.as_posix().lower())


def calibrate_size(font: Path, target_line_px: float) -> int:
    """Estimate a readable font size whose detected text height matches target_line_px."""
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np
    from kvai.measure.captions import detect_boxes

    if target_line_px <= 0:
        raise ValueError("target_line_px phải lớn hơn 0")
    image = Image.new("RGB", (1200, 240), "black")
    draw = ImageDraw.Draw(image)
    try:
        face = ImageFont.truetype(str(font), 100)
    except OSError as exc:
        raise ValueError(f"Không mở được font: {font}") from exc
    draw.text((10, 20), "Vali kéo", font=face, fill="white")
    boxes = detect_boxes(np.asarray(image))
    measured = max((box[3] for box in boxes), default=0)
    if measured <= 0:
        raise ValueError("Không đo được cỡ chữ bằng OCR")
    return max(24, min(200, round(100 * target_line_px / measured)))
