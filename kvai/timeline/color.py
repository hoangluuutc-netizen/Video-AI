from __future__ import annotations

from kvai.models import Band, ColorParams, ColorStats


def _median(target: dict[str, Band], key: str, default: float) -> float:
    value = target.get(key)
    return float(value.median) if value is not None else default


def _clamp(value: float, bounds, default):
    if bounds is None:
        return min(default[1], max(default[0], value))
    return min(float(bounds[1]), max(float(bounds[0]), value))


def params(raw: ColorStats, target: dict[str, Band], limits: dict) -> ColorParams:
    yavg = _median(target, "yavg", raw.yavg)
    ylow = _median(target, "ylow", raw.ylow)
    yhigh = _median(target, "yhigh", raw.yhigh)
    satavg = _median(target, "satavg", raw.satavg)
    uavg = _median(target, "uavg", raw.uavg)
    vavg = _median(target, "vavg", raw.vavg)
    brightness = (yavg - raw.yavg) / 255.0
    raw_range = max(1.0, raw.yhigh - raw.ylow)
    contrast = (yhigh - ylow) / raw_range
    saturation = satavg / max(raw.satavg, 1.0)
    balance = limits.get("color_balance", [-0.08, 0.08])
    return ColorParams(
        brightness=_clamp(brightness, limits.get("color_brightness"), (-0.08, 0.08)),
        contrast=_clamp(contrast, limits.get("color_contrast"), (0.85, 1.15)),
        saturation=_clamp(saturation, limits.get("color_saturation"), (0.85, 1.25)),
        rm=_clamp((vavg - raw.vavg) / 255.0, balance, (-0.08, 0.08)),
        bm=_clamp((uavg - raw.uavg) / 255.0, balance, (-0.08, 0.08)),
    )
