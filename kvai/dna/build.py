import json
import re
import time
from pathlib import Path

from kvai import fonts, media, sheets
from kvai.config import load_config
from kvai.dna import consistency, report, synth, skillblock
from kvai.measure.video import measure_video
from kvai.models import DnaOverrides, StyleDNA, Word
from kvai.render import ass

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".webm"}


def _versions(style_root: Path) -> list[int]:
    return [int(match.group(1)) for p in style_root.glob("v*")
            if (match := re.fullmatch(r"v(\d+)", p.name)) and p.is_dir()]


def _next_version(style_root: Path) -> int:
    return max(_versions(style_root), default=0) + 1


def draft(refs_dir: Path, style: str, cfg) -> Path:
    refs_dir = Path(refs_dir)
    refs = sorted(p for p in refs_dir.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS)
    if not refs:
        raise ValueError(f"Không tìm thấy video mẫu trong {refs_dir}")
    style_root = Path(cfg.root) / "dna" / style
    version = _next_version(style_root)
    version_dir = style_root / f"v{version}"
    draft_dir = version_dir / "draft"
    metrics_dir, sheets_dir = (draft_dir / n for n in ("metrics", "sheets"))
    for folder in (metrics_dir, sheets_dir): folder.mkdir(parents=True, exist_ok=True)
    measured, names = [], []
    for ref in refs:
        started = time.perf_counter()
        name = ref.stem
        work = draft_dir / "work" / name
        normalized = media.normalize(ref, work / "normalized.mp4", cfg.render.get("max_fps", 30), max_side=1280)
        metric = measure_video(normalized, cfg, words=[], work=work / "measure", normalized=True)
        measured.append(metric); names.append(name)
        (metrics_dir / f"{name}.json").write_text(metric.model_dump_json(indent=2), encoding="utf-8")
        duration = metric.duration
        times = [duration * (i + .5) / 16 for i in range(16)]
        frames = media.frames_at(normalized, times, 720)
        sheets.contact_sheet(frames, [f"{t // 60:02.0f}:{t % 60:04.1f}" for t in times], 4).save(sheets_dir / f"{name}.png")
        print(f"Đo xong {name} ({duration:.1f} s video) trong {time.perf_counter() - started:.1f} s")
    check = consistency.check(dict(zip(names, measured)))
    (draft_dir / "consistency.md").write_text(check.table_md, encoding="utf-8")
    font_paths = fonts.candidates(Path(cfg.root) / "assets" / "fonts")
    specimen = sheets.font_specimen(font_paths)
    from PIL import ImageDraw
    draw = ImageDraw.Draw(specimen)
    for index, font_path in enumerate(font_paths):
        draw.rectangle((850, index * 90 + 2, 1198, index * 90 + 28), fill="white")
        draw.text((855, index * 90 + 5), font_path.name, fill="black")
    specimen.save(draft_dir / "fonts.png")
    dna = synth.synthesize(measured, style, version, nhip=cfg.nhip_noi)
    (draft_dir / "dna_measured.json").write_text(dna.model_dump_json(indent=2), encoding="utf-8")
    return version_dir


def _draft_dir(style: str, cfg, version: int | None = None) -> Path:
    style_root = Path(cfg.root) / "dna" / style
    if version is None:
        versions = _versions(style_root)
        if not versions: raise FileNotFoundError(f"Chưa có bản nháp DNA cho phong cách {style}")
        version = max(versions)
    return style_root / f"v{version}" / "draft"


def finalize(style: str, cfg, version: int | None = None) -> StyleDNA:
    draft_dir = _draft_dir(style, cfg, version)
    measured_path, overrides_path = draft_dir / "dna_measured.json", draft_dir / "claude_overrides.json"
    rules_path = draft_dir / "rules.md"
    if not rules_path.is_file():
        raise ValueError("Thiếu rules.md trong thư mục draft")
    if not measured_path.is_file() or not overrides_path.is_file():
        raise ValueError("Thiếu dna_measured.json hoặc claude_overrides.json trong thư mục draft")
    measured = StyleDNA.model_validate_json(measured_path.read_text(encoding="utf-8"))
    ov = DnaOverrides.model_validate_json(overrides_path.read_text(encoding="utf-8"))
    if not ov.font_file:
        raise ValueError("claude_overrides.json bắt buộc có font_file")
    result = synth.apply_overrides(measured, ov)
    font_path = Path(result.caption.font_file)
    if not font_path.is_absolute(): font_path = Path(cfg.root) / font_path
    result.caption.font_size = fonts.calibrate_size(font_path, result.caption.height.median * 1920)
    if result.text_style is not None:
        result.text_style.font_file = result.caption.font_file
        result.text_style.font_size = fonts.calibrate_size(font_path, result.text_style.height.median * 1920)
    (draft_dir.parent / "style_dna.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    title_size = round(result.caption.font_size * 1.3) if result.has_title else None
    (draft_dir.parent / "captions_base.ass").write_text(ass.header(result.caption, title_size, label=result.text_style), encoding="utf-8")
    rules = rules_path.read_text(encoding="utf-8")
    # rules.md thuộc bộ DNA chính thức (v<N>/rules.md) — khâu dựng đọc ở đó, không đọc trong draft/.
    (draft_dir.parent / "rules.md").write_text(rules, encoding="utf-8")
    warning = "\n> Cảnh báo: rules.md dài hơn 60 dòng.\n" if len(rules.splitlines()) > 60 else ""
    consistency_path = draft_dir / "consistency.md"
    check = consistency.ConsistencyReport([], None, False, consistency_path.read_text(encoding="utf-8") if consistency_path.exists() else "")
    report.write(draft_dir.parent / "report.md", result, check,
                 sheet_links=[f"draft/sheets/{p.name}" for p in sorted((draft_dir / "sheets").glob("*.png"))]
                 if (draft_dir / "sheets").exists() else [], nhip_noi=cfg.nhip_noi)
    report_path = draft_dir.parent / "report.md"
    if warning:
        report_path.write_text(report_path.read_text(encoding="utf-8") + warning, encoding="utf-8")
    skill_path = Path(cfg.root) / ".claude" / "skills" / "auto-style-video-editor" / "SKILL.md"
    if skill_path.exists(): skillblock.update(skill_path, result)
    return result


def approve(style: str, version: int, root: Path) -> None:
    version_dir = Path(root) / "dna" / style / f"v{version}"
    if not (version_dir / "style_dna.json").is_file():
        raise FileNotFoundError(f"Chưa hoàn tất DNA {style} v{version}")
    (version_dir.parent / "current.txt").write_text(f"v{version}\n", encoding="utf-8")


def current(style: str, root: Path) -> Path:
    style_root = Path(root) / "dna" / style
    pointer = style_root / "current.txt"
    if not pointer.is_file():
        raise FileNotFoundError(f"Phong cách {style} chưa duyệt (chưa có current.txt)")
    version = pointer.read_text(encoding="utf-8").strip()
    path = style_root / version
    if not path.is_dir(): raise FileNotFoundError(f"Không tìm thấy phiên bản đã duyệt: {version}")
    return path


def load_dna(style: str, root: Path) -> StyleDNA:
    return StyleDNA.model_validate_json((current(style, root) / "style_dna.json").read_text(encoding="utf-8"))
