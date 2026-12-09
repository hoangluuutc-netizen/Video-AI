from datetime import datetime, timezone

import numpy as np
from sklearn.cluster import KMeans

from kvai.measure.shots import section_of
from kvai.models import (AudioTarget, Band, CaptionStyle, StyleDNA, TextStyle)
from kvai.measure.video import MEASURE_VERSION


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _usable_highlight(color: str, main_color: str, min_chroma: int = 60, min_distance: float = 80.0) -> bool:
    """Màu nhấn phải đậm màu (không trắng/xám) và khác hẳn màu chữ chính — không thì từ khóa nhìn như chữ thường."""
    r, g, b = _rgb(color)
    chroma = max(r, g, b) - min(r, g, b)
    distance = sum((x - y) ** 2 for x, y in zip((r, g, b), _rgb(main_color))) ** 0.5
    return chroma >= min_chroma and distance >= min_distance


def band(values: list[float]) -> Band:
    if not values:
        raise ValueError("Không thể tổng hợp Band từ danh sách rỗng")
    p25, med, p75 = np.percentile(np.asarray(values, dtype=float), [25, 50, 75])
    return Band(p25=float(p25), median=float(med), p75=float(p75))


def framing_levels(ratios: list[float]) -> list[float]:
    values = np.asarray(ratios, dtype=float)
    if not len(values):
        return []
    if len(values) == 1 or np.ptp(values) <= 1e-12:
        return [float(values.mean())]
    model = KMeans(n_clusters=2, random_state=0, n_init=10).fit(values.reshape(-1, 1))
    centers = sorted(float(x) for x in model.cluster_centers_.ravel())
    if abs(centers[1] - centers[0]) / max(abs(np.mean(centers)), 1e-9) < 0.10:
        return [float(values.mean())]
    return centers


def _all(metrics, getter):
    return [v for m in metrics if (v := getter(m)) is not None]


def text_style(metrics: list) -> TextStyle | None:
    available = [m.text for m in metrics if m.text is not None]
    if len(available) < len(metrics) / 2:
        return None
    boxes = sum(value.box for value in available) > len(available) / 2
    color = max((value.color for value in available), key=lambda x: sum(v.color == x for v in available))
    box_colors = [value.box_color for value in available if value.box and value.box_color]
    box_color = max(box_colors, key=box_colors.count) if boxes and box_colors else None
    return TextStyle(y_center=band([x for value in available for x in value.y_center]),
                     height=band([x for value in available for x in value.height]),
                     color=color, box=boxes, box_color=box_color)


def _nhip_band(nhip: dict, key: str) -> Band:
    values = nhip[key]
    if len(values) == 3:
        return Band(p25=values[0], median=values[1], p75=values[2])
    if len(values) == 2:
        return Band(p25=values[0], median=sum(values) / 2, p75=values[1])
    raise ValueError(f"Thông số [nhip_noi].{key} phải có 2 hoặc 3 giá trị")


def _synthesize_huong3(metrics: list, style: str, version: int, nhip: dict) -> StyleDNA:
    if not metrics:
        raise ValueError("Cần ít nhất một video mẫu để tổng hợp DNA")
    lengths = [shot.end - shot.start for item in metrics for shot in item.shots]
    color_names = ("yavg", "ylow", "yhigh", "satavg", "uavg", "vavg")
    color = {name: band([float(getattr(m.color, name)) for m in metrics]) for name in color_names}
    graphic_style = text_style(metrics)
    main_color = nhip["caption_main_color"]
    candidates = ([graphic_style.box_color] if graphic_style and graphic_style.box and graphic_style.box_color else []) + \
                 ([graphic_style.color] if graphic_style else [])
    highlight = next((c for c in candidates if _usable_highlight(c, main_color)), nhip["caption_highlight_color"])
    caption = CaptionStyle(
        y_center=_nhip_band(nhip, "caption_y_center"), height=_nhip_band(nhip, "caption_height"),
        words_per_chunk=_nhip_band(nhip, "words_per_chunk"), lines=nhip["caption_lines"],
        mode=nhip["caption_mode"], main_color=nhip["caption_main_color"], highlight_color=highlight,
        uppercase=False, font_file=nhip["caption_font_file"], font_size=0, outline_px=6,
        outline_color="#000000", shadow_px=2)
    return StyleDNA(
        style=style, version=version, built_at=datetime.now(timezone.utc).isoformat(), n_refs=len(metrics),
        measure_version=MEASURE_VERSION,
        shot_len={name: _nhip_band(nhip, f"shot_len_{name}") for name in ("mo_dau", "than", "ket")},
        pause=_nhip_band(nhip, "pause"), speech_rate=None,
        framing_levels=[float(x) for x in nhip["framing_levels"]], eye_y=_nhip_band(nhip, "eye_y"),
        cut_framing_change_ratio=_nhip_band(nhip, "cut_framing_change_ratio"),
        push_in_ratio=float(nhip["push_in_ratio"]), caption=caption, color=color,
        audio=AudioTarget(lufs=float(nhip["lufs"]), has_music=sum(m.audio.lufs > -45.0 for m in metrics) > len(metrics) / 2,
                          music_offset_db=float(nhip["music_offset_db"])),
        has_title=False, broll_ratio=float(np.mean([m.broll_ratio for m in metrics])),
        broll_shot_len=band(lengths) if lengths else None, text_style=graphic_style)


def synthesize(metrics: list, style: str, version: int, nhip: dict | None = None) -> StyleDNA:
    if nhip is not None:
        return _synthesize_huong3(metrics, style, version, nhip)
    if not metrics:
        raise ValueError("Cần ít nhất một video mẫu để tổng hợp DNA")
    section_lengths = {name: [] for name in ("mo_dau", "than", "ket")}
    for item in metrics:
        for shot in item.shots:
            section_lengths[section_of((shot.start + shot.end) / 2, item.duration)].append(shot.end - shot.start)
    all_lengths = [shot.end - shot.start for item in metrics for shot in item.shots]
    shot_len = {name: band(values or all_lengths) for name, values in section_lengths.items()}

    caps = [m.caption for m in metrics if m.caption is not None]
    if not caps:
        raise ValueError("Không đo được phụ đề trong video mẫu nào")
    caption = CaptionStyle(
        y_center=band([v for c in caps for v in c.y_center]),
        height=band([v for c in caps for v in c.height]),
        words_per_chunk=band([v for c in caps for v in c.words_per_chunk]),
        # p75 thay cho max: một khung đếm nhầm không được kéo số dòng lên.
        lines=max(1, round(float(np.percentile([n for c in caps for n in c.lines] or [1], 75)))),
        mode=max((c.mode for c in caps), key=lambda x: sum(c.mode == x for c in caps)),
        main_color=max((c.main_color for c in caps), key=lambda x: sum(c.main_color == x for c in caps)),
        highlight_color=max(([c.highlight_color for c in caps if c.highlight_color] or ["#FFD400"]),
                            key=lambda x: sum(c.highlight_color == x for c in caps)),
        uppercase=False, font_file="", font_size=0, outline_px=6,
        outline_color="#000000", shadow_px=2)
    color_names = ("yavg", "ylow", "yhigh", "satavg", "uavg", "vavg")
    color = {name: band([float(getattr(m.color, name)) for m in metrics]) for name in color_names}
    offsets = [m.audio.music_offset_db for m in metrics if m.audio.music_offset_db is not None]
    eye_values = [s.eye_y for m in metrics for s in m.shots if s.eye_y is not None]
    face_ratios = [s.face_ratio for m in metrics for s in m.shots if s.face_ratio is not None]
    framing = _all(metrics, lambda m: m.cut_framing_change_ratio)
    if not framing:
        framing = [0.0]
    face_shots = [s for m in metrics for s in m.shots if s.face_ratio is not None]   # cảnh phụ không có mặt không tính
    push_shots = sum(s.push_in for s in face_shots)
    shot_count = len(face_shots)
    return StyleDNA(
        style=style, version=version, built_at=datetime.now(timezone.utc).isoformat(), n_refs=len(metrics),
        measure_version=MEASURE_VERSION, shot_len=shot_len,
        pause=band([v for m in metrics for v in m.pauses] or [0.0]),
        speech_rate=band([m.speech_rate for m in metrics if m.speech_rate is not None]) if any(m.speech_rate is not None for m in metrics) else None,
        framing_levels=framing_levels(face_ratios),
        eye_y=band(eye_values or [0.33]), cut_framing_change_ratio=band(framing),
        push_in_ratio=push_shots / shot_count if shot_count else 0.0, caption=caption,
        color=color,
        audio=AudioTarget(lufs=band([m.audio.lufs for m in metrics]).median,
                          has_music=len(offsets) > len(metrics) / 2,
                          music_offset_db=band(offsets).median if offsets else None),
        has_title=sum(m.hook.has_title for m in metrics) > len(metrics) / 2,
        broll_ratio=float(np.mean([m.broll_ratio for m in metrics])))


def apply_overrides(dna: StyleDNA, ov) -> StyleDNA:
    data = dna.model_dump()
    caption_fields = {"font_file", "uppercase", "outline_px", "outline_color", "shadow_px", "main_color", "highlight_color", "mode"}
    for name in caption_fields:
        value = getattr(ov, name, None)
        if value is not None:
            target = "main_color" if name == "main_color" else name
            data["caption"][target] = value
    if ov.has_title is not None:
        data["has_title"] = ov.has_title
    if ov.lut_file is not None:
        data["lut_file"] = ov.lut_file
    if data.get("text_style") is not None:
        if ov.text_color is not None:
            data["text_style"]["color"] = ov.text_color
        if ov.text_box_color is not None:
            data["text_style"]["box_color"] = ov.text_box_color
    return StyleDNA.model_validate(data)
