from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from kvai.dna import build as dna_build
from kvai.qc.score import ScoreReport


@dataclass
class GoldenResult:
    ok: bool
    diffs: list[str]


def flat_metrics(score: ScoreReport) -> dict[str, float]:
    return {item.name: float(item.value) for item in score.items}


def compare(saved: dict[str, float], new: dict[str, float]) -> GoldenResult:
    diffs = []
    for name, saved_value in saved.items():
        if name not in new:
            diffs.append(f"Thiếu chỉ số {name} trong lần dựng mới.")
            continue
        value = float(new[name])
        baseline = float(saved_value)
        difference = abs(value - baseline)
        relative = difference / abs(baseline) if baseline else (0.0 if difference == 0 else float("inf"))
        if difference > 0.05 and relative > 0.05:
            diffs.append(f"{name}: bản chuẩn {baseline:.6g}, lần dựng mới {value:.6g} (lệch {difference:.6g}).")
    return GoldenResult(ok=not diffs, diffs=diffs)


def _metrics_from_score(path: Path) -> dict[str, float]:
    value = json.loads(path.read_text(encoding="utf-8"))
    return {str(item["name"]): float(item["value"]) for item in value.get("items", [])}


def save(slug: str, style: str, cfg) -> Path:
    version_dir = dna_build.current(style, cfg.root)
    work = Path(cfg.root) / "thanh-pham" / slug / "work"
    metadata_path = work / "pipeline.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
    raw = Path(metadata["raw_path"]) if metadata.get("raw_path") else None
    if raw is None or not raw.is_file():
        raise FileNotFoundError(f"Không tìm thấy video gốc để lưu mẫu chuẩn cho {slug}.")
    plan_path, score_path = work / "edit_plan.json", work / "score.json"
    transcript_path = work / "transcript.json"
    if not plan_path.is_file() or not score_path.is_file() or not transcript_path.is_file():
        raise FileNotFoundError(f"Thiếu edit_plan.json, score.json hoặc transcript.json trong {work}.")
    score_data = json.loads(score_path.read_text(encoding="utf-8"))
    metrics = _metrics_from_score(score_path)
    if not metrics:
        raise ValueError(f"Không có chỉ số QC để lưu mẫu chuẩn: {score_path}")
    target = version_dir / "golden"
    target.mkdir(parents=True, exist_ok=True)
    source_name = f"source{raw.suffix.lower()}"
    for old_source in target.glob("source.*"):
        if old_source.name != source_name and old_source.is_file():
            old_source.unlink()
    shutil.copy2(raw, target / source_name)
    shutil.copy2(plan_path, target / "edit_plan.json")
    shutil.copy2(transcript_path, target / "transcript.json")
    (target / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    (target / "score.json").write_text(json.dumps(score_data, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    meta = {"raw_name": metadata.get("raw_name") or raw.name,
            "san_pham": metadata.get("san_pham"),
            "saved_at": datetime.now(timezone.utc).isoformat()}
    (target / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    return target


def check(style: str, cfg) -> GoldenResult:
    version_dir = dna_build.current(style, cfg.root)
    golden_dir = version_dir / "golden"
    saved_path = golden_dir / "metrics.json"
    plan_path = golden_dir / "edit_plan.json"
    meta_path = golden_dir / "meta.json"
    transcript_path = golden_dir / "transcript.json"
    sources = sorted(golden_dir.glob("source.*"))
    if not transcript_path.is_file():
        raise FileNotFoundError(f"Mẫu chuẩn thiếu transcript.json; hãy lưu lại mẫu chuẩn bằng golden save: {golden_dir}.")
    if not saved_path.is_file() or not plan_path.is_file() or not meta_path.is_file() or not sources:
        raise FileNotFoundError(f"Mẫu chuẩn chưa đầy đủ trong {golden_dir}.")
    source = sources[0]
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    saved = {str(key): float(value) for key, value in json.loads(saved_path.read_text(encoding="utf-8")).items()}
    work_root = golden_dir / "work"
    if work_root.exists():
        resolved_root = work_root.resolve()
        if resolved_root.parent != golden_dir.resolve() or resolved_root.name != "work":
            raise ValueError(f"Thư mục chạy golden không hợp lệ: {work_root}")
        shutil.rmtree(work_root)
    work_root.mkdir(parents=True, exist_ok=True)
    from kvai.prep.run import slug
    output_work = work_root / "thanh-pham" / slug(source.stem) / "work"
    output_work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(plan_path, output_work / "edit_plan.json")

    from kvai import pipeline
    exit_code = pipeline.run(source, style, cfg, cont=True,
                             san_pham=metadata.get("san_pham"), work_root=work_root,
                             transcript=transcript_path)
    if exit_code != 0:
        return GoldenResult(ok=False, diffs=[f"Kiểm bắt buộc QC không đạt (mã thoát {exit_code})."])
    score_path = output_work / "score.json"
    if not score_path.is_file():
        return GoldenResult(ok=False, diffs=[f"Không tìm thấy điểm QC mới: {score_path}."])
    return compare(saved, _metrics_from_score(score_path))
