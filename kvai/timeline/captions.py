from __future__ import annotations

from pathlib import Path

from PIL import ImageFont

from kvai.models import CaptionEvent, CaptionStyle, Rect, ResolvedPlan, Segment, TitleEvent, Token, Word
from kvai.timeline.cuts import map_time

SAFE = Rect(x=60, y=120, w=870, h=1320)
_ROOT = Path(__file__).resolve().parents[2]


def _font_path(font: Path) -> Path:
    path = Path(font)
    return path if path.is_absolute() else _ROOT / path


def text_width(text: str, font: Path, size: int) -> float:
    return float(ImageFont.truetype(str(_font_path(font)), size=size).getlength(text))


def _word_limit(style: CaptionStyle) -> int:
    return max(1, round(style.words_per_chunk.median))


def _build_chunks(words_out: list[tuple[Word, str, bool]], style: CaptionStyle,
                  font: Path) -> list[list[list[Token]]]:
    chunks: list[list[list[Token]]] = []
    lines: list[list[Token]] = [[]]
    chunk_count = 0
    previous: Word | None = None

    def finish() -> None:
        nonlocal lines, chunk_count, previous
        if chunk_count:
            chunks.append(lines)
        lines = [[]]
        chunk_count = 0
        previous = None

    for word, original_text, highlight in words_out:
        text = original_text.upper() if style.uppercase else original_text
        token = Token(text=text, highlight=highlight)
        if chunk_count and previous is not None:
            punctuated = previous.text.rstrip().endswith((".", "!", "?", ",", ";", ":", "…"))
            if punctuated or word.start - previous.end >= 0.35 or chunk_count >= _word_limit(style):
                finish()

        current = lines[-1]
        proposed = " ".join([*(item.text for item in current), token.text])
        if current and text_width(proposed, font, style.font_size) > SAFE.w:
            if len(lines) < max(1, style.lines):
                lines.append([])
            else:
                finish()
            current = lines[-1]
        current.append(token)
        chunk_count += 1
        previous = word
    finish()
    return chunks


def chunk(words_out: list[tuple[Word, str, bool]], style: CaptionStyle,
          font: Path) -> list[list[list[Token]]]:
    return _build_chunks(words_out, style, font)


def place(y_center_dna: float, block_h: int, face_box_out: Rect | None, margin: int) -> int:
    half = max(0, block_h) / 2
    low = SAFE.y + half
    high = SAFE.y + SAFE.h - half
    desired = y_center_dna * 1920 if 0 <= y_center_dna <= 1 else y_center_dna
    if face_box_out is not None and desired - half < face_box_out.y + face_box_out.h + margin \
            and desired + half > face_box_out.y - margin:
        below = face_box_out.y + face_box_out.h + margin + half
        above = face_box_out.y - margin - half
        desired = below if below <= high else above
    return round(min(high, max(low, desired)))


def _fix_by_id(resolved: ResolvedPlan) -> dict[int, tuple[list[int], str]]:
    return {ids[0]: (ids, text) for ids, text in resolved.fixes if ids}


def _faces_union(start: float, end: float, seg_ranges: list[tuple[float, float]],
                 faces_out: list[Rect | None]) -> Rect | None:
    """Hộp bao mọi mặt (tọa độ ra) của các đoạn hình mà cụm phụ đề [start, end) kéo dài qua."""
    boxes = [faces_out[i] for i, (a, b) in enumerate(seg_ranges)
             if i < len(faces_out) and faces_out[i] is not None and start < b - 1e-3 and end > a + 1e-3]
    if not boxes:
        return None
    x0, y0 = min(b.x for b in boxes), min(b.y for b in boxes)
    x1, y1 = max(b.x + b.w for b in boxes), max(b.y + b.h for b in boxes)
    return Rect(x=x0, y=y0, w=x1 - x0, h=y1 - y0)


def build_events(words: list[Word], resolved: ResolvedPlan, segments: list[Segment],
                 style: CaptionStyle, font: Path, faces_out: list[Rect | None]) -> list[CaptionEvent]:
    by_id = {word.id: word for word in words}
    fixes = _fix_by_id(resolved)
    consumed: set[int] = set()
    items: list[tuple[Word, str, bool, float, float]] = []
    for word in sorted(words, key=lambda item: (item.start, item.id)):
        if word.id in resolved.removed or word.id in consumed:
            continue
        text = word.text
        ids = [word.id]
        if word.id in fixes:
            ids, text = fixes[word.id]
            consumed.update(ids)
            source_start = min(by_id[item].start for item in ids if item in by_id)
            source_end = max(by_id[item].end for item in ids if item in by_id)
        else:
            source_start, source_end = word.start, word.end
        out_start = map_time(source_start, segments)
        out_end = map_time(source_end, segments)
        if out_start is None or out_end is None or out_end <= out_start:
            continue
        items.append((word, text, any(item in resolved.keywords for item in ids), out_start, out_end))

    if not items:
        return []

    # faces_out là danh sách THEO ĐOẠN HÌNH (trước đây bị tra theo thứ tự từ → né nhầm mặt).
    seg_ranges, cursor = [], 0.0
    for segment in segments:
        length = segment.src_end - segment.src_start
        seg_ranges.append((cursor, cursor + length)); cursor += length
    word_triplets = [(word, text, highlight) for word, text, highlight, _, _ in items]
    groups = _build_chunks(word_triplets, style, font)
    item_cursor = 0
    events: list[CaptionEvent] = []
    for group in groups:
        count = sum(len(line) for line in group)
        group_items = items[item_cursor:item_cursor + count]
        item_cursor += count
        if not group_items:
            continue
        start, end = group_items[0][3], group_items[-1][4]
        first_face = _faces_union(start, end, seg_ranges, faces_out)
        block_h = max(1, style.font_size + style.outline_px * 2) * len(group)
        y = place(style.y_center.median, block_h, first_face, 24)
        if style.mode == "tung-tu":
            prefix: list[Token] = []
            for index, line in enumerate(group_items, 1):
                token = Token(text=line[1].upper() if style.uppercase else line[1], highlight=line[2])
                prefix.append(token)
                events.append(CaptionEvent(start=line[3], end=line[4], lines=[prefix.copy()],
                                           y_center=y, visible_count=index))
        else:
            events.append(CaptionEvent(start=start, end=end, lines=group, y_center=y))
    return events


def title_event(title: str | None, first_sentence_end_out: float) -> TitleEvent | None:
    if title is None:
        return None
    return TitleEvent(text=title, start=0.0, end=max(0.0, first_sentence_end_out))
