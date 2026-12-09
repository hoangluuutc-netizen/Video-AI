from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _font(paths: list[Path], size: int) -> ImageFont.ImageFont:
    for path in paths:
        try:
            return ImageFont.truetype(str(path), size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def contact_sheet(frames: list[np.ndarray], labels: list[str], cols: int,
                  thumb: tuple[int, int] = (270, 480)) -> Image.Image:
    if cols < 1:
        raise ValueError("cols phải lớn hơn 0")
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb[0], rows * thumb[1]), "black")
    draw = ImageDraw.Draw(sheet)
    label_font = _font([], max(14, thumb[1] // 24))
    for i, frame in enumerate(frames):
        img = Image.fromarray(frame[:, :, ::-1]).convert("RGB").resize(thumb, Image.Resampling.LANCZOS)
        x, y = (i % cols) * thumb[0], (i // cols) * thumb[1]
        sheet.paste(img, (x, y))
        label = labels[i] if i < len(labels) else ""
        draw.rectangle((x, y, x + min(thumb[0], draw.textbbox((0, 0), label, font=label_font)[2] + 12), y + label_font.size + 8), fill=(0, 0, 0))
        draw.text((x + 5, y + 3), label, fill="white", font=label_font)
    return sheet


def font_specimen(font_paths: list[Path], text: str = "Vali kéo chống trầy – GIẢM 30% hôm nay!") -> Image.Image:
    width, row_h = 1200, 90
    image = Image.new("RGB", (width, max(1, len(font_paths)) * row_h), "white")
    draw = ImageDraw.Draw(image)
    if not font_paths:
        draw.text((12, 12), text, fill="black", font=_font([], 36))
        return image
    for i, path in enumerate(font_paths):
        font = _font([path], 32)
        draw.text((12, i * row_h + 8), text, fill="black", font=font)
    return image
