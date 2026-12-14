from decimal import Decimal

import pytest

from kvai.chu_dang import ChuDang, ChuDangError, doc_chu_dang, gia_tri_so, kiem_chu_dang


@pytest.mark.parametrize(("text", "expected"), [
    ("199", (Decimal(199), "so")),
    ("199.000", (Decimal(199000), "so")),
    ("199,000", (Decimal(199000), "so")),
    ("1,5", (Decimal("1.5"), "so")),
    ("199k", (Decimal(199000), "so")),
    ("1tr", (Decimal(1000000), "so")),
    ("1 triệu 2", (Decimal(1200000), "so")),
    ("1,5 triệu", (Decimal(1500000), "so")),
    ("199.000 đồng", (Decimal(199000), "tien")),
    ("1,5 tỷ", (Decimal(1500000000), "so")),
    ("100%", (Decimal(100), "phan_tram")),
    ("một trăm phần trăm", (Decimal(100), "phan_tram")),
    ("một trăm chín mươi chín nghìn", (Decimal(199000), "so")),
    ("hai trăm lẻ năm", (Decimal(205), "so")),
    ("một triệu hai", (Decimal(1200000), "so")),
    ("2 ngăn", (Decimal(2), "so")),
    ("vài ngăn", None),
])
def test_gia_tri_so(text, expected):
    assert gia_tri_so(text) == expected


def _terms():
    return {"chan": {"cum": ["tốt nhất", "100% không"]},
            "canh_bao": {"cum": ["da thật"]}}


def test_kiem_chu_dang_accepts_equivalent_spoken_number_forms():
    copy = ChuDang(version=1, chu_bia="Món quà thủ công", hook="Ví giá 199k",
                   tom_tat="Chất lượng một trăm phần trăm", hashtag=["vidabo"])
    assert kiem_chu_dang(copy, "Ví giá một trăm chín mươi chín nghìn, chất lượng một trăm phần trăm", _terms()) == []


@pytest.mark.parametrize(("copy_number", "spoken_number"), [
    ("199.000đ", "một trăm chín mươi chín nghìn"),
    ("199.000", "199.000đ"),
])
def test_money_and_plain_numbers_match_by_value(copy_number, spoken_number):
    copy = ChuDang(version=1, chu_bia=f"Ví giá {copy_number}")
    assert kiem_chu_dang(copy, f"Ví giá {spoken_number}", _terms()) == []


def test_percentage_does_not_match_plain_number_or_money():
    copy = ChuDang(version=1, chu_bia="Giảm 50%")
    assert any('Số "50%"' in error for error in kiem_chu_dang(copy, "Giảm 50 nghìn", _terms()))
    assert any('Số "50%"' in error for error in kiem_chu_dang(copy, "Giảm 50", _terms()))


def test_canh_bao_terms_do_not_block_copy():
    copy = ChuDang(version=1, chu_bia="Ví da thật", hook="", tom_tat="", hashtag=[])
    assert kiem_chu_dang(copy, "", _terms()) == []


def test_kiem_chu_dang_rejects_unspoken_or_changed_number_and_blocked_term():
    copy = ChuDang(version=1, chu_bia="Ví giá 299k tốt nhất", hook="", tom_tat="", hashtag=[])
    errors = kiem_chu_dang(copy, "Ví giá một trăm chín mươi chín nghìn", _terms())
    assert any('Số "299k" (chu_bia)' in error for error in errors)
    assert any('"tốt nhất" (chu_bia)' in error for error in errors)


def test_kiem_chu_dang_rejects_limits_cover_overflow_and_empty_normalized_hashtag():
    copy = ChuDang(version=1, chu_bia=("a" * 31) + " " + ("b" * 31) + " " + ("c" * 31), hook="h" * 151,
                   tom_tat="t" * 301, ten_san_pham="s" * 61, hashtag=["🔥"])
    errors = kiem_chu_dang(copy, "", _terms())
    assert any("chu_bia" in error and "2 dòng" in error for error in errors)
    assert any("hook" in error for error in errors)
    assert any("tom_tat" in error for error in errors)
    assert any("ten_san_pham" in error for error in errors)
    assert any("hashtag" in error and "rỗng" in error for error in errors)


def test_doc_chu_dang_missing_file_and_invalid_schema(tmp_path):
    assert doc_chu_dang(tmp_path) is None
    (tmp_path / "chu_dang.toml").write_text('version = 1\nextra = "no"\n', encoding="utf-8")
    with pytest.raises(ChuDangError):
        doc_chu_dang(tmp_path)
    (tmp_path / "chu_dang.toml").write_text('version = 2\n', encoding="utf-8")
    with pytest.raises(ChuDangError):
        doc_chu_dang(tmp_path)
