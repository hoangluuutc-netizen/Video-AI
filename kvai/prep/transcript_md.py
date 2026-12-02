from pathlib import Path

from kvai.models import Sentence


def _stamp(seconds: float) -> str:
    minutes = int(seconds // 60)
    remainder = seconds - minutes * 60
    return f"{minutes:02d}:{remainder:04.1f}"


def _flag(flag: str) -> str:
    if flag.startswith("gan-trung:"):
        return "⚠gần-trùng:" + flag.split(":", 1)[1]
    if flag.startswith("lap-trong-cau:"):
        return f'⚠lặp-trong-câu:"{flag.split(":", 1)[1]}"'
    if flag.startswith("dem:"):
        return f'⚠đệm:"{flag.split(":", 1)[1]}"'
    if flag.startswith("tin-cay-thap:"):
        return f'⚠tin-cậy-thấp:"{flag.split(":", 1)[1]}"'
    return flag


def render(sentences: list[Sentence], duration: float, style: str) -> str:
    word_count = sum(len(sentence.text.split()) for sentence in sentences)
    lines = [f"# Bản chép lời — phong cách {style}", "",
             f"Thời lượng: {_stamp(duration)} · Số từ: {word_count} · Số câu: {len(sentences)}",
             "Ký hiệu: ⚠gần-trùng (câu lặp/vấp), ⚠lặp-trong-câu, ⚠đệm, ⚠tin-cậy-thấp.", ""]
    for index, sentence in enumerate(sentences):
        end = sentence.end
        duplicate = next((flag.split(":", 1)[1] for flag in sentence.flags if flag.startswith("gan-trung:")), None)
        if duplicate:
            next_sentence = next((s for s in sentences if f"C{s.id}" == duplicate), None)
            if next_sentence is not None:
                end = next_sentence.start
        flags = " ".join(_flag(flag) for flag in sentence.flags)
        suffix = f" {flags}" if flags else ""
        lines.append(f"C{sentence.id} [{_stamp(sentence.start)}–{_stamp(end)}] {sentence.text}{suffix}")
    return "\n".join(lines) + "\n"
