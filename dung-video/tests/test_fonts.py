from pathlib import Path

from kvai import fonts


def test_vietnamese_font_detected():
    assert fonts.supports_vietnamese(Path("assets/fonts/BeVietnamPro-Bold.ttf"))


def test_symbol_font_rejected():
    assert not fonts.supports_vietnamese(Path(r"C:\Windows\Fonts\symbol.ttf"))


def test_candidates_only_vietnamese():
    assert all(fonts.supports_vietnamese(p) for p in fonts.candidates(Path("assets/fonts")))
