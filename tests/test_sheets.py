import numpy as np

from kvai import sheets


def test_contact_sheet_size():
    img = sheets.contact_sheet([np.zeros((480, 270, 3), np.uint8)] * 12, ["00:01.0"] * 12, cols=4)
    assert img.size == (4 * 270, 3 * 480)


def test_font_specimen_returns_image():
    img = sheets.font_specimen([], "Vali kéo")
    assert img.size[0] > 0 and img.size[1] > 0
