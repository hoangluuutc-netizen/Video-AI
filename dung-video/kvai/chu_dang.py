"""Read and validate human-written social copy without calling external services."""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

import tomllib
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ChuDang(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    chu_bia: str = ""
    hook: str = ""
    tom_tat: str = ""
    ten_san_pham: str = ""
    hashtag: list[str] = Field(default_factory=list)


class ChuDangError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def doc_chu_dang(work: Path) -> ChuDang | None:
    path = Path(work) / "chu_dang.toml"
    if not path.is_file():
        return None
    try:
        chu = ChuDang.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except OSError as exc:
        raise ChuDangError([f"Không đọc được work/chu_dang.toml: {exc}"]) from exc
    except tomllib.TOMLDecodeError as exc:
        raise ChuDangError([f"work/chu_dang.toml sai cú pháp TOML ở dòng {exc.lineno}: {exc.msg}"]) from exc
    except ValidationError as exc:
        errors = []
        for issue in exc.errors():
            field = ".".join(str(part) for part in issue["loc"]) or "tệp"
            errors.append(f"work/chu_dang.toml: trường {field} sai kiểu hoặc thiếu giá trị.")
        raise ChuDangError(errors) from exc
    if chu.version != 1:
        raise ChuDangError([f"version ({chu.version}) phải bằng 1."])
    return chu


_DIGITS = {"khong": 0, "mot": 1, "hai": 2, "ba": 3, "bon": 4,
           "tu": 4, "nam": 5, "lam": 5, "nham": 5, "sau": 6, "bay": 7,
           "tam": 8, "chin": 9}
_UNITS = {"k": Decimal(1000), "nghin": Decimal(1000), "ngan": Decimal(1000),
          "tr": Decimal(1_000_000), "trieu": Decimal(1_000_000),
          "ty": Decimal(1_000_000_000)}
_MONEY = {"d", "dong", "vnd"}


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower())
                   if unicodedata.category(c) != "Mn").replace("đ", "d")


def _words_value(tokens: list[str]) -> Decimal | None:
    total = current = 0
    pending = None
    for token in tokens:
        if token in _DIGITS:
            pending = _DIGITS[token]
        elif token == "muoi":
            current += (pending if pending is not None else 1) * 10
            pending = None
        elif token == "tram":
            current += (pending if pending is not None else 1) * 100
            pending = None
        elif token in {"le", "linh"}:
            continue
        elif token in {"nghin", "ngan", "trieu", "ty"}:
            scale = {"nghin": 1000, "ngan": 1000, "trieu": 1_000_000, "ty": 1_000_000_000}[token]
            total += (current + (pending or 0)) * scale
            current = pending = 0
        else:
            return None
    return Decimal(total + current + (pending or 0))


def gia_tri_so(cum: str) -> tuple[Decimal, str] | None:
    """Normalize a digit or Vietnamese spoken-number cluster to value and kind."""
    folded = _fold(str(cum))
    raw_tokens = re.findall(r"\d+(?:[.,]\d+)*|[a-z]+|%", folded)
    if not raw_tokens:
        return None
    kind = "phan_tram" if "%" in raw_tokens or "phan tram" in folded else (
        "tien" if any(token in _MONEY for token in raw_tokens) else "so")
    multiplier = Decimal(1)
    for token in raw_tokens:
        if token in _UNITS and not (token == "ngan" and re.search(r"\bngăn\b", str(cum), re.I)):
            multiplier = _UNITS[token]
    digit = next((token for token in raw_tokens if token[0].isdigit()), None)
    if digit:
        number = digit
        if "." in number or "," in number:
            sep = "." if "." in number else ","
            parts = number.split(sep)
            if len(parts) > 1 and all(len(part) == 3 for part in parts[1:]):
                number = "".join(parts)
            elif len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) >= 1:
                number = "".join(parts)
            else:
                number = number.replace(",", ".")
        try:
            value = Decimal(number) * multiplier
        except InvalidOperation:
            return None
        # Mixed forms such as "1 triệu 2" mean 1,200,000.
        unit_index = max((i for i, token in enumerate(raw_tokens) if token in _UNITS and not
                          (token == "ngan" and re.search(r"\bngăn\b", str(cum), re.I))), default=-1)
        following = raw_tokens[unit_index + 1] if unit_index >= 0 and unit_index + 1 < len(raw_tokens) else None
        if unit_index >= 0 and following and following.isdigit():
            value += Decimal(following) * (multiplier / Decimal(10))
        return value, kind
    word_tokens = list(raw_tokens)
    if len(word_tokens) >= 2 and word_tokens[-2:] == ["phan", "tram"]:
        word_tokens = word_tokens[:-2]
    words = [token for token in word_tokens if token not in _MONEY and token != "%"]
    value = _words_value(words)
    if value is None:
        return None
    # The final spoken group after a large scale is the fractional group: "một triệu hai".
    folded_words = " ".join(words)
    if " trieu " in f" {folded_words} " or " ty " in f" {folded_words} ":
        match = re.search(r"\b(?:trieu|ty)\s+([a-z]+)\s*$", folded_words)
        if match and match.group(1) in _DIGITS:
            value += Decimal(_DIGITS[match.group(1)]) * Decimal(100_000 if "trieu" in folded_words else 100_000_000) - Decimal(_DIGITS[match.group(1)])
    return value, kind


def _matches(text: str, phrase: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.I))


def kiem_cac_truong(chu: list[tuple[str, str, int]], spoken_text: str, terms: dict) -> list[str]:
    """Shared length, spoken-number, and restricted-claim checks for user-authored copy."""
    errors: list[str] = []
    for name, text, limit in chu:
        if len(text) > limit:
            errors.append(f"{name} ({text}) dài quá {limit} ký tự.")
    spoken_values = set()
    from kvai.goi_dang import _number_spans
    for start, end in _number_spans(spoken_text):
        parsed = gia_tri_so(spoken_text[start:end])
        if parsed:
            spoken_values.add(parsed)
    for name, text, _ in chu:
        for start, end in _number_spans(text):
            phrase = text[start:end]
            parsed = gia_tri_so(phrase)
            matches_spoken = parsed is not None and any(
                value == parsed[0] and ((kind == "phan_tram") == (parsed[1] == "phan_tram"))
                for value, kind in spoken_values
            )
            if not matches_spoken:
                errors.append(f'Số "{phrase}" ({name}) không có trong lời nói — chỉ dùng số/giá người nói đã đọc.')
    for name, text, _ in chu:
        for term in terms.get("chan", {}).get("cum", []):
            if _matches(text, str(term)):
                errors.append(f'"{term}" ({name}) là khẳng định tuyệt đối bị Luật Quảng cáo hạn chế — bỏ khỏi chữ đăng bài.')
    return errors


def kiem_chu_dang(chu: ChuDang, spoken_text: str, terms: dict) -> list[str]:
    errors: list[str] = []
    fields = [("chu_bia", chu.chu_bia), ("hook", chu.hook), ("tom_tat", chu.tom_tat),
              ("ten_san_pham", chu.ten_san_pham)]
    limits = {"chu_bia": 42, "hook": 150, "tom_tat": 300, "ten_san_pham": 60}
    for name, text in fields:
        if len(text) > limits[name]:
            errors.append(f"{name} ({text}) dài quá {limits[name]} ký tự.")
    from kvai.goi_dang import _cover_line, _number_spans
    lines = _cover_line(chu.chu_bia).split(r"\N") if chu.chu_bia else []
    if len(lines) > 2 or " ".join(lines) != " ".join(chu.chu_bia.split()):
        errors.append(f"chu_bia ({chu.chu_bia}) không vừa tối đa 2 dòng bìa, không rơi chữ.")

    # Length was already reported above to keep legacy error order and wording unchanged.
    errors.extend(kiem_cac_truong([(name, text, len(text)) for name, text in fields], spoken_text, terms))
    for term in terms.get("chan", {}).get("cum", []):
        if _matches(" ".join(chu.hashtag), str(term)):
            errors.append(f'"{term}" (hashtag) là khẳng định tuyệt đối bị Luật Quảng cáo hạn chế — bỏ khỏi chữ đăng bài.')
    if len(chu.hashtag) > 10:
        errors.append(f"hashtag (có {len(chu.hashtag)} mục) vượt quá 10 mục.")
    for tag in chu.hashtag:
        normalized = re.sub(r"[^a-z0-9]", "", _fold(tag))
        if not normalized:
            errors.append(f"hashtag ({tag}) rỗng sau chuẩn hóa.")
    return errors
