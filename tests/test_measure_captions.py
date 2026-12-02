from kvai.measure import captions
from pathlib import Path

import numpy as np


def test_fixed_text_separated_from_captions():
    title = [(t / 2, [(100, 200, 800, 80)]) for t in range(10)]
    subs = [(t / 2, [(100, 1300, 300 + 40 * (t % 3), 70)]) for t in range(10)]
    tracks = captions._tracks([(t, a + b) for (t, a), (_, b) in zip(title, subs)])
    fixed, moving = captions.split_fixed(tracks, 3.0)
    assert len(fixed) == 1 and fixed[0].boxes[0][1] == 200 and moving


def test_change_times_only_when_caption_changes():
    A, A2, B, C = (100, 1300, 300, 70), (102, 1301, 298, 70), (100, 1300, 520, 70), (100, 1380, 300, 70)
    detected = [(0.0, [A]), (0.5, [A2]), (1.0, [B, C]), (1.5, [B, C]), (2.0, []), (2.5, [A]), (3.0, [A])]
    assert captions._change_times(detected) == [0.0, 1.0, 2.5]


def test_words_per_chunk_from_change_times():
    from kvai.models import Word
    ws = [Word(id=i, start=i * 0.3, end=i * 0.3 + 0.25, text="a", prob=1) for i in range(12)]
    assert captions._words_per_chunk([0.0, 1.2, 2.4, 3.6], ws) == [4, 4, 4]


def test_dominant_colors_white_and_yellow():
    import numpy as np
    img = np.full((200, 600, 3), 90, np.uint8)
    img[50:150, 20:300] = (255, 255, 255)
    img[50:150, 320:580] = (0, 220, 255)
    main, hi = captions.dominant_colors(img, [(0, 0, 600, 200)])
    assert main == "#FFFFFF" and hi is not None


def test_line_count_merges_boxes_on_same_row():
    same_row = [(100, 1300, 200, 70), (320, 1302, 260, 68)]      # một dòng bị tách 2 hộp (từ đổi màu)
    two_rows = [(100, 1300, 500, 70), (120, 1385, 460, 70)]
    assert captions._line_count(same_row) == 1 and captions._line_count(two_rows) == 2


def _blank():
    return np.full((1280, 720, 3), 90, dtype=np.uint8)


def _frame_with_label(text, box, pad=20, bg=(90, 90, 90), text_rgb=(255, 255, 255)):
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (720, 1280), bg)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(Path.cwd() / "assets" / "fonts" / "BeVietnamPro-Bold.ttf"), 56)
    bounds = draw.textbbox((0, 0), text, font=font)
    x, y = 50, 250
    if box is not None:
        draw.rectangle((x - pad, y - pad, x + bounds[2] + pad, y + bounds[3] + pad), fill=box)
    draw.text((x, y), text, font=font, fill=text_rgb)
    return np.asarray(image)[:, :, ::-1].copy()


def test_graphic_text_box_detected():
    from kvai.config import load_config
    frames = [(t / 2, _frame_with_label("CHỐNG DÍNH", box=(14, 124, 134))) for t in range(4)]
    tm = captions.graphic_text(frames, captions.detect_all(frames), 1280, 1.0, load_config().params)
    assert tm is not None and tm.box and tm.color == "#FFFFFF"


def test_graphic_text_none_when_brief():
    from kvai.config import load_config
    frames = [(0.0, _frame_with_label("CHỐNG DÍNH", box=None)), (0.5, _blank()), (1.0, _blank())]
    assert captions.graphic_text(frames, captions.detect_all(frames), 1280, 1.0, load_config().params) is None


def test_graphic_text_ignores_persistent_logo():
    # Logo/watermark đứng yên suốt 12 s không phải chữ đồ họa; nhãn tính năng chỉ hiện 2 s.
    from kvai.config import load_config
    logo_only = [(t / 2, _frame_with_label("SUNHOUSE", box=None)) for t in range(18)]
    assert captions.graphic_text(logo_only, captions.detect_all(logo_only), 1280, 1.0, load_config().params) is None


def test_box_background_tight_block_detected():
    from kvai.config import load_config
    frame = _frame_with_label("THIẾT KẾ HIỆN ĐẠI", box=(14, 124, 134), pad=4, bg=(200, 198, 190))
    (box,) = [b for b in captions.detect_boxes(frame) if b[3] > 20]
    assert captions._box_background(frame, box, "#FFFFFF", load_config().params) is not None


def test_box_background_plain_wall_is_not_block():
    from kvai.config import load_config
    frame = _frame_with_label("PHÙ HỢP MỌI CĂN BẾP", box=None, text_rgb=(14, 124, 134), bg=(200, 198, 190))
    (box,) = [b for b in captions.detect_boxes(frame) if b[3] > 20]
    assert captions._box_background(frame, box, "#0E7C86", load_config().params) is None


def test_graphic_text_ignores_tall_boxes():
    from kvai.config import load_config
    frames = [(t / 2, _blank()) for t in range(5)]
    detected = [(t, [(100, 300, 400, 474)]) for t, _ in frames]
    assert captions.graphic_text(frames, detected, 1280, 1.0, load_config().params) is None
