from __future__ import annotations

from dataclasses import dataclass, field
import re
import unicodedata


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str
    compression_ratio: float = 0.0


@dataclass(frozen=True)
class Sentence:
    start: float
    end: float
    text: str


@dataclass
class Candidate:
    start: float
    end: float
    score: float
    text: str
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return self.end - self.start

    def model_dump(self) -> dict:
        return {"start": self.start, "end": self.end, "score": self.score, "text": self.text,
                "reasons": list(self.reasons), "warnings": list(self.warnings)}


@dataclass
class Selection:
    candidates: list[Candidate]
    discarded_repeated: int = 0
    discarded_private: int = 0


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value).casefold()
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def match_phrase(text: str, phrase: str) -> bool:
    normalized, target = normalize_text(text), normalize_text(phrase)
    return bool(target) and f" {target} " in f" {normalized} "


def group_sentences(segments: list[TranscriptSegment], gap_s: float = 0.8) -> list[Sentence]:
    output: list[Sentence] = []
    start = end = None
    parts: list[str] = []
    for segment in sorted(segments, key=lambda item: (item.start, item.end)):
        if start is not None and (segment.start - end >= gap_s or end - start >= 20):
            output.append(Sentence(start, end, " ".join(parts).strip()))
            start, parts = None, []
        if start is None:
            start = segment.start
        end = max(end or segment.end, segment.end)
        parts.append(segment.text.strip())
        if segment.text.rstrip().endswith((".", "?", "!", "…")) or end - start >= 20:
            output.append(Sentence(start, end, " ".join(parts).strip()))
            start, end, parts = None, None, []
    if start is not None:
        output.append(Sentence(start, end, " ".join(parts).strip()))
    return output


PHONE_WORDS = {
    "khong": "0", "không": "0", "mot": "1", "một": "1", "hai": "2", "ba": "3",
    "bon": "4", "bốn": "4", "tu": "4", "tư": "4", "nam": "5", "năm": "5",
    "lam": "5", "lăm": "5", "sau": "6", "sáu": "6", "bay": "7", "bảy": "7",
    "tam": "8", "tám": "8", "chin": "9", "chín": "9",
}


def _has_private_number(text: str) -> bool:
    if re.search(r"(?<!\d)(?:\d[ .-]?){8,}\d(?!\d)", text):
        # Currency values remain allowed when their unit is explicit.
        numbers = re.findall(r"(?<!\d)(?:\d[ .-]?){8,}\d(?!\d)", text)
        for number in numbers:
            start = text.find(number)
            context = text[max(0, start - 12):start + len(number) + 16].casefold()
            if not re.search(r"(?:đồng|nghìn|triệu|tỷ|\bk\b|\bvnd\b)", context):
                return True
    tokens = normalize_text(text).split()
    run = 0
    for token in tokens:
        if token in PHONE_WORDS:
            run += 1
            if run >= 8:
                return True
        else:
            run = 0
    return False


def _trigrams(text: str) -> set[tuple[str, ...]]:
    tokens = normalize_text(text).split()
    return {tuple(tokens[i:i + 3]) for i in range(max(0, len(tokens) - 2))}


def _coverage_ratio(segments: list[TranscriptSegment], start: float, end: float) -> float:
    intervals = sorted((max(start, row.start), min(end, row.end)) for row in segments
                       if row.end > start and row.start < end)
    if not intervals or end <= start:
        return 0.0
    covered = 0.0
    left, right = intervals[0]
    for a, b in intervals[1:]:
        if a > right:
            covered += right - left
            left, right = a, b
        else:
            right = max(right, b)
    covered += right - left
    return min(1.0, covered / (end - start))


def _warnings(text: str, config: dict) -> list[str]:
    out = []
    if any(match_phrase(text, phrase) for phrase in ("giá", "giảm", "hôm nay", "chỉ còn")):
        out.append("Có giá hoặc khuyến mãi theo thời điểm: kiểm còn đúng trước khi đăng")
    advertising = config.get("canh_bao", {})
    for group in ("chan", "canh_bao"):
        for phrase in advertising.get(group, []):
            if match_phrase(text, phrase):
                note = f"Cụm {group}: {phrase}"
                if group == "chan":
                    note += " — nên bỏ câu này khi dựng"
                out.append(note)
    if re.search(r"\b(?:chị|anh|bạn|em)\s+[A-ZÀ-Ỹ][\wÀ-ỹ-]+", text):
        out.append("Có thể nhắc tên khách: nghe lại")
    return out


def select_candidates(segments: list[TranscriptSegment], duration: float, so_clip: int = 8,
                      tho_min_s: float = 20, tho_max_s: float = 75, config: dict | None = None,
                      product_names: list[str] | None = None, speech_ratio: float = 1.0) -> Selection:
    config = config or {}
    sentences = group_sentences(segments)
    windows: list[Candidate] = []
    discarded_private = 0
    for first in range(len(sentences)):
        for last in range(first, len(sentences)):
            group = sentences[first:last + 1]
            start, end = group[0].start, group[-1].end
            span = end - start
            if span > tho_max_s:
                break
            if span < tho_min_s or any(b.start - a.end > 6 for a, b in zip(group, group[1:])):
                continue
            text = " ".join(s.text for s in group)
            if _has_private_number(text):
                discarded_private += 1
                continue
            reasons, score, hits = [], 0.0, set()
            category_hits: dict[str, list[str]] = {}
            product_hit = bool(product_names and any(match_phrase(text, name) for name in product_names))
            for name, entry in config.items():
                if name in {"bo_qua", "canh_bao", "mo_dau_yeu", "tru_chuyen_phu"} or not isinstance(entry, dict):
                    continue
                for phrase in entry.get("cum", []):
                    if phrase not in hits and match_phrase(text, phrase):
                        hits.add(phrase)
                        category_hits.setdefault(name, []).append(phrase)
                        score += float(entry.get("trong_so", 1))
                        reasons.append(phrase)
            first_has_product = bool(product_names and any(match_phrase(group[0].text, name) for name in product_names))
            if first_has_product:
                score += 2
                reasons.append("tên sản phẩm ở câu đầu")
            elif any(match_phrase(group[0].text, phrase)
                     for category in ("loi_ich", "cau_hoi") for phrase in category_hits.get(category, [])):
                score += 1
                reasons.append("lợi ích hoặc câu hỏi ở câu đầu")
            if any(match_phrase(group[-1].text, phrase) for phrase in category_hits.get("keu_goi", [])):
                score += 1
                reasons.append("kêu gọi ở câu cuối")
            first_text = normalize_text(group[0].text)
            if first_has_product:
                pass
            elif any(first_text.startswith(normalize_text(word) + " ") for word in config.get("mo_dau_yeu", [])):
                score -= 1
            for phrase in config.get("tru_chuyen_phu", []):
                if match_phrase(text, phrase):
                    score -= abs(float(config.get("tru_chuyen_phu_trong_so", 2)))
                    reasons.append(f"trừ: {phrase}")
            if _coverage_ratio(segments, start, end) < 0.6 or speech_ratio < 0.6:
                score -= 2
            if not hits and not product_hit:
                continue
            if 25 <= span <= 50:
                score += 0.5
            warnings = _warnings(text, config)
            if any(match_phrase(text, phrase) for phrase in config.get("gia", {}).get("cum", [])) or any(
                    match_phrase(text, phrase) for phrase in ("giảm", "hôm nay", "chỉ còn")):
                if "Có giá hoặc khuyến mãi theo thời điểm: kiểm còn đúng trước khi đăng" not in warnings:
                    warnings.append("Có giá hoặc khuyến mãi theo thời điểm: kiểm còn đúng trước khi đăng")
            windows.append(Candidate(start, end, score, text, reasons, warnings))
    windows.sort(key=lambda item: (-item.score, item.start, item.end))
    selected: list[Candidate] = []
    discarded_repeated = 0
    for candidate in windows:
        if any(candidate.start < old.end and candidate.end > old.start for old in selected):
            continue
        tris = _trigrams(candidate.text)
        if any(tris and old_tris and len(tris & old_tris) / max(1, min(len(tris), len(old_tris))) >= 0.5
               for old, old_tris in ((old, _trigrams(old.text)) for old in selected)):
            discarded_repeated += 1
            continue
        selected.append(candidate)
        if len(selected) >= max(0, min(20, int(so_clip))):
            break
    return Selection(sorted(selected, key=lambda item: item.start), discarded_repeated, discarded_private)
