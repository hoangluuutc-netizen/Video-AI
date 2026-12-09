from __future__ import annotations

import math
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageOps

from kvai import cache, ffmpeg, media
from kvai.measure import color
from kvai.models import BrollCatalog, BrollScene


class CatalogError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def folder(san_pham: str, cfg) -> Path:
    if not san_pham or san_pham in {".", ".."} or Path(san_pham).name != san_pham:
        raise ValueError("Mã sản phẩm không hợp lệ")
    return Path(cfg.root) / "kho-canh" / san_pham


def _paths(san_pham: str, cfg):
    root = folder(san_pham, cfg)
    return root, root / ".work", root / "danh-muc.draft.json", root / "danh-muc.json"


def _write_catalog(path: Path, cat: BrollCatalog) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(cat.model_dump_json(indent=2) + "\n", encoding="utf-8")


def _duration(path: Path) -> float:
    info = ffmpeg.probe(path)
    return float(info.get("format", {}).get("duration", 0.0))


def _slug(name: str) -> str:
    value = unicodedata.normalize("NFD", name.replace("Đ", "D").replace("đ", "d"))
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")


def _sheet(frames: list[Image.Image], path: Path) -> None:
    scaled = []
    for frame in frames:
        ratio = 240 / frame.height
        scaled.append(frame.resize((max(1, round(frame.width * ratio)), 240), Image.Resampling.LANCZOS))
    sheet = Image.new("RGB", (sum(frame.width for frame in scaled), 240), "black")
    x = 0
    for frame in scaled:
        sheet.paste(frame, (x, 0))
        x += frame.width
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, format="JPEG", quality=88)


def _thumb(image_path: Path, target: Path) -> None:
    with Image.open(image_path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        image.thumbnail((max(1, round(image.width * 240 / image.height)), 240), Image.Resampling.LANCZOS)
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, format="JPEG", quality=88)


def _image_video(source: Path, work: Path, key: str) -> tuple[Path, Path]:
    work.mkdir(parents=True, exist_ok=True)
    png = work / f"{key}.png"
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        image.save(png, format="PNG")
    stream = Image.open(png)
    width, height = stream.size
    stream.close()
    width += width % 2
    height += height % 2
    output = work / f"{key}.mp4"
    ffmpeg.run(["-loop", "1", "-framerate", "30", "-i", str(png), "-t", "4", "-vf",
                f"scale={width}:{height}:flags=lanczos,setsar=1,fps=30,format=yuv420p", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(output)])
    return png, output


def _clip_scenes(normalized: Path, cfg) -> list[tuple[float, float]]:
    from scenedetect import AdaptiveDetector, SceneManager, open_video

    video = open_video(str(normalized))
    manager = SceneManager()
    manager.add_detector(AdaptiveDetector(adaptive_threshold=float(cfg.params.get("scene_adaptive_threshold", 2.0))))
    manager.detect_scenes(video)
    duration = _duration(normalized)
    found = manager.get_scene_list()
    bounds = [(float(a.get_seconds()), float(b.get_seconds())) for a, b in found]
    if not bounds:
        bounds = [(0.0, duration)]
    minimum = float(cfg.params.get("broll_min_scene_s", 0.8))
    maximum = float(cfg.params.get("broll_max_scene_s", 8.0))
    split = min(float(cfg.params.get("broll_split_s", 6.0)), maximum)
    pieces = []
    for start, end in bounds:
        start = max(0.0, start)
        end = min(duration, end)
        length = end - start
        if length < minimum:
            continue
        if length > maximum:
            count = math.ceil(length / split)
            for index in range(count):
                part_start = start + length * index / count
                part_end = start + length * (index + 1) / count
                if part_end - part_start >= minimum:
                    pieces.append((part_start, part_end))
        else:
            pieces.append((start, end))
    return pieces


def scan(san_pham: str, cfg) -> Path:
    root, work, draft_path, catalog_path = _paths(san_pham, cfg)
    if not root.is_dir():
        raise FileNotFoundError(f"Không tìm thấy kho cảnh: {root}")
    work.mkdir(parents=True, exist_ok=True)
    existing = load(san_pham, cfg)
    fingerprints = {scene.fingerprint for scene in existing.scenes} if existing else set()
    scenes: list[BrollScene] = []
    clip_exts = {".mp4", ".mov"}
    image_exts = {".jpg", ".jpeg", ".png", ".webp"}
    sources = sorted((p for p in root.iterdir() if p.is_file() and p.suffix.lower() in clip_exts | image_exts),
                     key=lambda p: p.name.casefold())
    image_seen: set[str] = set()
    for source in sources:
        fingerprint = cache.fingerprint([source], {})
        if fingerprint in fingerprints:
            continue
        base = _slug(source.stem) or "canh"
        if source.suffix.lower() in image_exts:
            ident = f"{base}-anh"
            if ident in image_seen:
                continue
            image_seen.add(ident)
            png, output = _image_video(source, work, ident)
            _thumb(png, work / "sheets" / f"{ident}.jpg")
            scenes.append(BrollScene(id=ident, file=output.relative_to(cfg.root).as_posix(), bat_dau=0,
                                     ket_thuc=4.0, fingerprint=fingerprint, kind="anh"))
            continue
        normalized = work / f"{base}-normalized.mp4"
        media.normalize(source, normalized, max_side=1920)
        video_only = work / f"{base}.mp4"
        ffmpeg.run(["-i", str(normalized), "-an", "-c:v", "copy", str(video_only)])
        normalized.unlink(missing_ok=True)
        for number, (start, end) in enumerate(_clip_scenes(video_only, cfg), start=1):
            ident = f"{base}-{number:02d}"
            color_stats = color.signalstats(video_only, start, end)
            duration = _duration(video_only)
            sample_times = [min(duration - 1 / 30, start + (end - start) * ratio) for ratio in (.15, .5, .85)]
            frames = media.frames_at(video_only, sample_times, 1920)
            _sheet([Image.fromarray(frame[:, :, ::-1]) for frame in frames], work / "sheets" / f"{ident}.jpg")
            scenes.append(BrollScene(id=ident, file=video_only.relative_to(cfg.root).as_posix(),
                                     bat_dau=start, ket_thuc=end, fingerprint=fingerprint,
                                     color=color_stats, kind="video"))
    _write_catalog(draft_path, BrollCatalog(san_pham=san_pham, scenes=scenes))
    return draft_path


def _valid(scene: BrollScene) -> list[str]:
    errors = []
    words = scene.mo_ta.split()
    if not 1 <= len(words) <= 12:
        errors.append("mô tả phải có 1–12 từ")
    if not scene.the:
        errors.append("cần ít nhất một thẻ")
    if any(not re.fullmatch(r"[a-z0-9-]+", tag) for tag in scene.the):
        errors.append("thẻ phải theo dạng [a-z0-9-]+")
    if not 0 <= scene.chu_the_x <= 1:
        errors.append("chu_the_x phải trong [0, 1]")
    return errors


def merge(san_pham: str, cfg) -> BrollCatalog:
    _, _, draft_path, catalog_path = _paths(san_pham, cfg)
    if not draft_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy bản nháp danh mục: {draft_path}")
    draft = BrollCatalog.model_validate_json(draft_path.read_text(encoding="utf-8"))
    errors = [f"{scene.id}: {message}" for scene in draft.scenes for message in _valid(scene)]
    if errors:
        raise CatalogError(errors)
    existing = load(san_pham, cfg)
    # Gộp theo MÃ CẢNH: nhiều cảnh cắt từ cùng một clip có chung fingerprint của tệp nguồn
    # (gộp theo fingerprint làm mất hết trừ cảnh cuối của mỗi clip).
    by_id = {scene.id: scene for scene in existing.scenes} if existing else {}
    by_id.update({scene.id: scene for scene in draft.scenes})
    merged = BrollCatalog(san_pham=san_pham, scenes=list(by_id.values()))
    _write_catalog(catalog_path, merged)
    draft_path.unlink()
    return merged


def load(san_pham: str, cfg) -> BrollCatalog | None:
    root, _, _, catalog_path = _paths(san_pham, cfg)
    if not root.is_dir() or not catalog_path.is_file():
        return None
    return BrollCatalog.model_validate_json(catalog_path.read_text(encoding="utf-8"))


def brief(cat: BrollCatalog) -> str:
    return "\n".join(f"{scene.id} [{scene.ket_thuc - scene.bat_dau:.1f}s] {scene.mo_ta} "
                     f"{' '.join('#' + tag for tag in scene.the)} ({scene.chat_luong})"
                     for scene in cat.scenes)
