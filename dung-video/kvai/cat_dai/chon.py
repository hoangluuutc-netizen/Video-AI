from __future__ import annotations

from dataclasses import dataclass, field
from collections import Counter
import re
import unicodedata


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str
    compression_ratio: float = 0.0
    words: list[dict] | None = None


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
    repeated_regions: int = 0


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value).casefold()
    value = value.replace("%", " phantram ")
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
        if start is not None:
            gap = segment.start - end
            punctuated = bool(parts and parts[-1].rstrip().endswith((".", "?", "!", "…")))
            if gap >= gap_s or (end - start >= 20 and gap >= .2) or (punctuated and gap >= .15):
                output.append(Sentence(start, end, " ".join(parts).strip()))
                start, end, parts = None, None, []
        if start is None:
            start = segment.start
        end = max(end or segment.end, segment.end)
        parts.append(segment.text.strip())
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
    # A phone-like digit sequence must be a Vietnamese mobile prefix, or a service number.
    for match in re.finditer(r"(?<![\d.])(?:\+?84|0)(?:[\s.()-]*\d){8,10}(?!\d)", text):
        digits = re.sub(r"\D", "", match.group())
        if len(digits) in {9, 10, 11, 11 if digits.startswith("84") else -1}:
            return True
    if re.search(r"(?<!\d)(?:1900|1800)[\s.-]*\d{4,6}(?!\d)", text):
        return True
    tokens = normalize_text(text).split()
    run = 0
    digits: list[int] = []
    for token in tokens:
        if token in PHONE_WORDS:
            run += 1
            digits.append(int(PHONE_WORDS[token]))
            if run >= 8:
                sequence = digits[-run:]
                if not all(b == a + 1 for a, b in zip(sequence, sequence[1:])):
                    return True
        else:
            run = 0
            digits = []
    return False


def _number_edge(text: str, from_start: bool) -> str:
    tokens = text.split()
    if from_start:
        selected = []
        for token in tokens:
            clean = normalize_text(token).strip()
            if clean in PHONE_WORDS or re.fullmatch(r"\+?\d+[.\-]?", token):
                selected.append(token)
            else:
                break
        return " ".join(selected)
    selected = []
    for token in reversed(tokens):
        clean = normalize_text(token).strip()
        if clean in PHONE_WORDS or re.fullmatch(r"\+?\d+[.\-]?", token):
            selected.insert(0, token)
        else:
            break
    return " ".join(selected)


def _has_price(text: str) -> bool:
    from kvai.chu_dang import gia_tri_so
    from kvai.goi_dang import _number_spans
    for start, end in _number_spans(text):
        phrase = unicodedata.normalize("NFC", text[start:end]).casefold()
        parsed = gia_tri_so(phrase)
        # Người bán thường bỏ chữ "đồng": "hai trăm năm mươi nghìn", "199 ngàn". So có dấu để "ngăn" không lẫn "ngàn";
        # từ 5.000 trở lên để năm đọc bằng chữ ("hai nghìn không trăm hai sáu") không thành giá.
        if parsed and (parsed[1] == "tien" or (
                parsed[0] >= 5000 and re.search(r"\b(?:nghìn|ngàn|triệu|tỷ|tỉ)\b", phrase))):
            return True
    normalized = unicodedata.normalize("NFC", text).casefold()
    folded = normalize_text(text)
    folded = unicodedata.normalize("NFD", folded)
    folded = "".join(char for char in folded if unicodedata.category(char) != "Mn").replace("đ", "d")
    if re.search(r"\b(?:\d+(?:[.,]\d+)?\s*(?:k|nghin|trieu|ty|dong|vnd)|\d+\s+trieu\s+\d+|\d+\s+nghin)\b", folded):
        return True
    if re.search(r"\bgiá\b", normalized) and not re.search(
            r"\b(?:giá\s+trị|đánh\s+giá|giá\s+đỡ|giá\s+treo|giá\s+rét)\b", normalized):
        return True
    if re.search(r"\bgiảm\s*(?:\d|một|hai|ba|bốn|năm|sáu|bảy|tám|chín)", normalized):
        return True
    return any(phrase in normalized for phrase in
               ("giảm giá", "khuyến mãi", "ưu đãi", "sale", "miễn phí vận chuyển", "freeship"))


def _trigrams(text: str) -> set[tuple[str, ...]]:
    tokens = normalize_text(text).split()
    return {tuple(tokens[i:i + 3]) for i in range(max(0, len(tokens) - 2))}


def _contains_repeated_idea(text: str) -> bool:
    tokens = normalize_text(text).split()
    grams = [tuple(tokens[i:i + 3]) for i in range(max(0, len(tokens) - 2))]
    counts = Counter(grams)
    return sum(count - 1 for count in counts.values() if count > 1) >= 3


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
    if _has_price(text):
        out.append("Có giá hoặc khuyến mãi theo thời điểm: kiểm còn đúng trước khi đăng")
    advertising = config.get("ad", config.get("quang_cao", config.get("canh_bao", {})))
    for group in ("chan", "canh_bao"):
        phrases = advertising.get(group, [])
        if isinstance(phrases, dict):
            phrases = phrases.get("cum", [])
        for phrase in phrases:
            if _matches_percent(text, phrase):
                note = (f'CHẶN: "{phrase}"' if group == "chan" else f'Cần giấy tờ: "{phrase}"')
                if group == "chan":
                    note += " — nên bỏ câu này khi dựng"
                out.append(note)
    if _has_customer_name(text):
        out.append("Có thể nhắc tên khách: nghe lại")
    return out


def _matches_percent(text: str, phrase: str) -> bool:
    if "%" in phrase:
        pattern = re.escape(phrase.strip()).replace("%", r"\s*%")
        return bool(re.search(rf"(?<!\w){pattern}(?!\w)", unicodedata.normalize("NFC", text), re.IGNORECASE))
    return match_phrase(text, phrase)


def _has_customer_name(text: str) -> bool:
    # Evaluate within each punctuation-delimited clause; introductory plural pronouns are not names.
    for clause in re.split(r"[.!?…;]+", text):
        tokens = clause.split()
        if tokens:
            tokens[0] = tokens[0].lower()
        for index, token in enumerate(tokens[:-1]):
            honorific = re.sub(r"[^\wÀ-ỹ]", "", token).casefold()
            if honorific not in {"chị", "anh", "bạn", "em"}:
                continue
            if honorific == "em" and index > 0 and tokens[index - 1].casefold() in {"anh", "chị"}:
                continue
            if honorific == "chị" and index + 1 < len(tokens) and tokens[index + 1].casefold() == "em":
                continue
            prefix = [re.sub(r"[^\wÀ-ỹ]", "", t).casefold() for t in tokens[max(0, index - 2):index]]
            if prefix and prefix[-1] in {"các", "mọi", "những", "quý"}:
                continue
            name = re.sub(r"[^\wÀ-ỹ-]", "", tokens[index + 1])
            if name and name[0].isupper() and index + 1 > 0:
                return True
    return False


def select_candidates(segments: list[TranscriptSegment], duration: float, so_clip: int = 8,
                      tho_min_s: float = 20, tho_max_s: float = 75, config: dict | None = None,
                      product_names: list[str] | None = None,
                      silences: list[tuple[float, float]] | None = None) -> Selection:
    config = config or {}
    silences = silences or []
    # Word timestamps preserve real pauses even when Whisper returns adjacent segment times.
    word_rows = []
    for row in segments:
        words = getattr(row, "words", None)
        if words:
            for word in words:
                start, end = float(word["start"]), float(word["end"])
                remaining = [(start, end)]
                for a, b in silences:
                    next_parts = []
                    for left, right in remaining:
                        if b <= left or a >= right:
                            next_parts.append((left, right))
                        else:
                            if left < a: next_parts.append((left, a))
                            if b < right: next_parts.append((b, right))
                    remaining = next_parts
                if remaining:
                    left, right = max(remaining, key=lambda pair: pair[1] - pair[0])
                    word_rows.append(TranscriptSegment(left, right, str(word["text"])))
        else:
            word_rows.append(row)
    sentences = group_sentences(word_rows, gap_s=0.5)
    windows: list[Candidate] = []
    repeated_intervals: list[tuple[float, float]] = []
    private_intervals: list[tuple[float, float]] = []
    discarded_repeated = 0
    for first in range(len(sentences)):
        for last in range(first, len(sentences)):
            group = sentences[first:last + 1]
            start, end = group[0].start, group[-1].end
            span = end - start
            if span > tho_max_s:
                break
            if span < tho_min_s or any(b.start - a.end > 4 for a, b in zip(group, group[1:])):
                continue
            text = " ".join(s.text for s in group)
            tokens = normalize_text(text).split()
            all_trigrams = [tuple(tokens[i:i + 3]) for i in range(max(0, len(tokens) - 2))]
            trigram_counts = Counter(all_trigrams)
            repeated_count = sum(count for count in trigram_counts.values() if count > 1)
            repeated_ratio = repeated_count / len(all_trigrams) if all_trigrams else 0.0
            phone_edges = set(PHONE_WORDS) | {"0", "84", "+84"}
            context = [text]
            if first > 0 and tokens and tokens[0] in phone_edges:
                prefix = _number_edge(text, True)
                suffix = _number_edge(sentences[first - 1].text, False)
                if prefix and suffix and not _has_private_number(suffix):
                    context.insert(0, suffix)
            if last + 1 < len(sentences) and tokens and tokens[-1] in phone_edges:
                suffix = _number_edge(text, False)
                prefix = _number_edge(sentences[last + 1].text, True)
                if prefix and suffix and not _has_private_number(prefix):
                    context.append(prefix)
            if _has_private_number(" ".join(context)):
                private_intervals.append((start, end))
                continue
            reasons, score, hits = [], 0.0, set()
            category_hits: dict[str, list[str]] = {}
            product_hit = bool(product_names and any(match_phrase(text, name) for name in product_names))
            for name, entry in config.items():
                if name in {"bo_qua", "canh_bao", "mo_dau_yeu", "tru_chuyen_phu"} or not isinstance(entry, dict):
                    continue
                for phrase in entry.get("cum", []):
                    if name == "gia" and phrase in {"giá", "giảm giá", "nghìn", "triệu", "đồng"} and not _has_price(text):
                        continue
                    if phrase not in hits and match_phrase(text, phrase):
                        hits.add(phrase)
                        category_hits.setdefault(name, []).append(phrase)
                        reasons.append(phrase)
                category_phrases = category_hits.get(name, [])
                if category_phrases:
                    weight = float(entry.get("trong_so", 1))
                    score += weight * (1 + .5 * (min(len(category_phrases), 3) - 1))
            if _has_price(text) and not category_hits.get("gia"):
                category_hits["gia"] = ["giá/giá tiền"]
                reasons.append("giá/giá tiền")
                score += float(config.get("gia", {}).get("trong_so", 3))
                hits.add("giá/giá tiền")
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
                score -= 2
            for phrase in config.get("tru_chuyen_phu", []):
                if match_phrase(text, phrase):
                    score -= abs(float(config.get("tru_chuyen_phu_trong_so", 2)))
                    reasons.append(f"trừ: {phrase}")
            if repeated_count >= 12 and repeated_ratio >= .35:
                score -= 4
                reasons.append("trừ 4 điểm: lặp nhiều cụm từ trong cửa sổ")
            if _coverage_ratio(word_rows, start, end) < 0.6:
                score -= 2
            if not hits and not product_hit and not _has_price(text):
                continue
            if 25 <= span <= 45:
                score += 0.5
            elif span > 45:
                score -= .08 * (span - 45)
            for boundary_index, is_start in ((first, True), (last, False)):
                if is_start:
                    gap = sentences[boundary_index].start - (sentences[boundary_index - 1].end if boundary_index else 0)
                    punctuated = boundary_index > 0 and sentences[boundary_index - 1].text.rstrip().endswith((".", "?", "!", "…"))
                else:
                    gap = (sentences[boundary_index + 1].start if boundary_index + 1 < len(sentences) else duration) - sentences[boundary_index].end
                    punctuated = sentences[boundary_index].text.rstrip().endswith((".", "?", "!", "…"))
                if gap >= 1.5 or (is_start and boundary_index == 0) or (not is_start and boundary_index == len(sentences) - 1):
                    score += 3
                elif punctuated and gap >= .25:
                    score += 2
                elif gap >= .8:
                    pass
                else:
                    score -= 3
            warnings = _warnings(text, config)
            if _has_price(text):
                if "Có giá hoặc khuyến mãi theo thời điểm: kiểm còn đúng trước khi đăng" not in warnings:
                    warnings.append("Có giá hoặc khuyến mãi theo thời điểm: kiểm còn đúng trước khi đăng")
            if span > 60:
                warnings.append("Dài hơn 60 giây: cân nhắc cắt bớt khi dựng")
            windows.append(Candidate(start, end, score, text, reasons, warnings))
    windows.sort(key=lambda item: (-item.score, item.start, item.end))
    selected: list[Candidate] = []
    for candidate in windows:
        if any(candidate.start < old.end and candidate.end > old.start for old in selected):
            continue
        tris = _trigrams(candidate.text)
        if any(tris and old_tris and len(tris & old_tris) / max(1, min(len(tris), len(old_tris))) >= 0.5
               for old, old_tris in ((old, _trigrams(old.text)) for old in selected)):
            discarded_repeated += 1
            repeated_intervals.append((candidate.start, candidate.end))
            continue
        selected.append(candidate)
        if len(selected) >= max(0, min(20, int(so_clip))):
            break
    merged = []
    for start, end in sorted(repeated_intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    private_regions = []
    for start, end in sorted(private_intervals):
        if private_regions and start <= private_regions[-1][1]:
            private_regions[-1] = (private_regions[-1][0], max(private_regions[-1][1], end))
        else:
            private_regions.append((start, end))
    return Selection(sorted(selected, key=lambda item: item.start), discarded_repeated, len(private_regions), len(merged))
