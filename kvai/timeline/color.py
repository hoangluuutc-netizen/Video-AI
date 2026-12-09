from __future__ import annotations

from kvai.models import Band, ColorParams, ColorStats


def _median(target: dict[str, Band], key: str, default: float) -> float:
    value = target.get(key)
    return float(value.median) if value is not None else default


def _clamp(value: float, bounds, default):
    if bounds is None:
        return min(default[1], max(default[0], value))
    return min(float(bounds[1]), max(float(bounds[0]), value))


def params(raw: ColorStats, target: dict[str, Band], limits: dict,
          face_yavg: float | None = None) -> ColorParams:
    yavg = _median(target, "yavg", raw.yavg)
    ylow = _median(target, "ylow", raw.ylow)
    yhigh = _median(target, "yhigh", raw.yhigh)
    satavg = _median(target, "satavg", raw.satavg)
    uavg = _median(target, "uavg", raw.uavg)
    vavg = _median(target, "vavg", raw.vavg)
    raw_range = max(1.0, raw.yhigh - raw.ylow)
    contrast = (yhigh - ylow) / raw_range
    contrast = _clamp(contrast, limits.get("color_contrast"), (0.85, 1.15))
    brightness = (yavg - raw.yavg) / 255.0
    brightness = _clamp(brightness, limits.get("color_brightness"), (-0.08, 0.08))
    if limits.get("color_yavg_floor") is not None:
        yavg_floor = float(limits["color_yavg_floor"])
        min_brightness = (yavg_floor - ((raw.yavg - 127.5) * contrast + 127.5)) / 255.0
        brightness = max(brightness, min_brightness)
    if face_yavg is not None and limits.get("color_face_floor") is not None:
        face_floor = float(limits["color_face_floor"])
        min_brightness = (face_floor - ((face_yavg - 127.5) * contrast + 127.5)) / 255.0
        brightness = max(brightness, min_brightness)
    saturation = satavg / max(raw.satavg, 1.0)
    balance = limits.get("color_balance", [-0.08, 0.08])
    return ColorParams(
        brightness=brightness,
        contrast=contrast,
        saturation=_clamp(saturation, limits.get("color_saturation"), (0.85, 1.25)),
        rm=_clamp((vavg - raw.vavg) / 255.0, balance, (-0.08, 0.08)),
        bm=_clamp((uavg - raw.uavg) / 255.0, balance, (-0.08, 0.08)),
    )
