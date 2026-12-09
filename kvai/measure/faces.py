from statistics import median

import numpy as np

from kvai import media
from kvai.models import FaceSample


def track(src, cfg) -> list[FaceSample]:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    model = cfg.faces.get("model", "")
    path = __import__("pathlib").Path(model)
    path = path if path.is_absolute() else cfg.root / path
    # MediaPipe không mở được đường dẫn có dấu tiếng Việt trên Windows → nạp mô hình bằng bộ đệm.
    detector = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
        base_options=BaseOptions(model_asset_buffer=path.read_bytes()),
        running_mode=vision.RunningMode.IMAGE))
    samples = []
    try:
        for t, frame in media.iter_frames(src, cfg.params.get("face_sample_fps", 5), 720):
            rgb = np.ascontiguousarray(frame[:, :, ::-1])
            result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
            detections = result.detections or []
            box = None
            if detections:
                rect = max((d.bounding_box for d in detections), key=lambda r: r.width * r.height)
                h, w = frame.shape[:2]
                box = (rect.origin_x / w, rect.origin_y / h, rect.width / w, rect.height / h)
            samples.append(FaceSample(t=t, box=box))
    finally:
        detector.close()
    return smooth(samples)


def smooth(samples: list[FaceSample], window_s: float = 0.6) -> list[FaceSample]:
    visible = [s for s in samples if s.box is not None]
    if not visible:
        return [s.model_copy(deep=True) for s in samples]
    result = []
    for i, sample in enumerate(samples):
        near = [s.box for s in samples if s.box is not None and abs(s.t - sample.t) <= window_s / 2]
        if near:
            box = tuple(median(box[k] for box in near) for k in range(4))
        else:
            box = min(visible, key=lambda s: abs(s.t - sample.t)).box
        result.append(FaceSample(t=sample.t, box=box))
    return result
