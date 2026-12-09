from statistics import median

from kvai.models import FaceSample, Shot


def cuts_from_faces(samples: list[FaceSample], rel: float) -> list[float]:
    cuts = []
    previous = None
    for sample in samples:
        height = sample.box[3] if sample.box else None
        if height is None:
            continue
        if previous is not None and previous[1] > 0 and abs(height - previous[1]) / previous[1] >= rel:
            cuts.append(sample.t)
        previous = (sample.t, height)
    return cuts


def merge_cuts(a: list[float], b: list[float], merge_s: float) -> list[float]:
    result = []
    for t in sorted(a + b):
        if not result or t - result[-1] > merge_s:
            result.append(t)
    return result


def build_shots(cuts: list[float], samples: list[FaceSample], duration: float, push_in_rel: float) -> list[Shot]:
    bounds = [0.0] + sorted(t for t in cuts if 0 < t < duration) + [duration]
    result = []
    for start, end in zip(bounds, bounds[1:]):
        subset = [s for s in samples if start <= s.t < end]
        visible = [s for s in subset if s.box is not None]
        ratios = [s.box[3] for s in visible]
        face_ratio = median(ratios) if subset and len(visible) / len(subset) >= 0.5 else None
        eye_y = median(s.box[1] + s.box[3] / 2 - 0.15 * s.box[3] for s in visible) if face_ratio is not None else None
        push = False
        if len(ratios) >= 2:
            # Require a generally increasing track with meaningful end-to-start growth.
            growth = (ratios[-1] - ratios[0]) / max(ratios[0], 1e-9)
            push = growth >= push_in_rel and sum(b >= a for a, b in zip(ratios, ratios[1:])) >= (len(ratios) - 1) * 0.7
        result.append(Shot(start=start, end=end, face_ratio=face_ratio, eye_y=eye_y, push_in=push))
    return result


def section_of(t: float, duration: float):
    if t < 3.0:
        return "mo_dau"
    if duration > 0 and t >= duration * 0.85:
        return "ket"
    return "than"


def detect(src, samples, duration, cfg):
    from scenedetect import AdaptiveDetector, SceneManager, open_video
    video = open_video(str(src))
    manager = SceneManager()
    manager.add_detector(AdaptiveDetector(adaptive_threshold=cfg.params.get("scene_adaptive_threshold", 2.0)))
    manager.detect_scenes(video)
    scene_cuts = [start.get_seconds() for start, _ in manager.get_scene_list()[1:]]
    params = cfg.params
    cuts = merge_cuts(cuts_from_faces(samples, params.get("face_jump_rel", 0.12)), scene_cuts,
                      params.get("merge_cut_s", 0.2))
    return build_shots(cuts, samples, duration, params.get("push_in_rel", 0.08))
