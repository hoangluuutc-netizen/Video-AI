from __future__ import annotations

import json
import statistics
import copy
import shutil
from pathlib import Path
from types import SimpleNamespace

from kvai import ffmpeg, media
from kvai.broll import catalog
from kvai.config import Config
from kvai.dna import build as dna_build
from kvai.measure.video import measure_video
from kvai.models import EditPlan, FaceSample, Rect, ResolvedPlan, Sentence, Timeline, Word
from kvai.plan.resolve import PlanError, resolve
from kvai.prep.run import PrepResult, run as prep_run
from kvai.qc import checks, report, score
from kvai.render import final as render_final
from kvai.sheets import contact_sheet
from kvai.timeline import build as timeline_build
from kvai.timeline import cuts


def _mapped_faces(prep, tl: Timeline) -> list[FaceSample]:
    result = []
    for sample in prep.faces:
        mapped = cuts.map_time(sample.t, tl.segments)
        if mapped is None:
            continue
        if any(item.out_start <= mapped <= item.out_end for item in tl.broll):
            continue
        segment = next((seg for seg in tl.segments if seg.src_start <= sample.t <= seg.src_end), None)
        if segment is None or sample.box is None:
            result.append(FaceSample(t=mapped, box=None))
            continue
        x, y, w, h = sample.box
        # Face samples are normalized to the source; convert through the segment crop.
        box = (max(0.0, (x * prep.width - segment.crop.x) / segment.crop.w),
               max(0.0, (y * prep.height - segment.crop.y) / segment.crop.h),
               w * prep.width / segment.crop.w, h * prep.height / segment.crop.h)
        result.append(FaceSample(t=mapped, box=box))
    return result


def _word_times(prep, resolved: ResolvedPlan, segments):
    by_id = {word.id: word for word in prep.words}
    fixed = {ids[0]: (ids, replacement) for ids, replacement in resolved.fixes if ids}
    consumed = set()
    result = []
    for word in sorted(prep.words, key=lambda item: (item.start, item.id)):
        if word.id in resolved.removed or word.id in consumed:
            continue
        if word.id in fixed:
            ids, replacement = fixed[word.id]
            consumed.update(ids)
            start = min(by_id[i].start for i in ids if i in by_id)
            end = max(by_id[i].end for i in ids if i in by_id)
            text = replacement
        else:
            start, end, text = word.start, word.end, word.text
        out_start, out_end = cuts.map_time(start, segments), cuts.map_time(end, segments)
        if out_start is not None and out_end is not None and out_end > out_start:
            result.append(Word(id=word.id, start=out_start, end=out_end, text=text, prob=word.prob))
    return result


def _faces_for_checks(prep, tl: Timeline) -> list[Rect | None]:
    result = []
    for seg in tl.segments:
        samples = [sample.box for sample in prep.faces if sample.box is not None
                   and seg.src_start <= sample.t <= seg.src_end]
        if not samples:
            result.append(None)
            continue
        box = tuple(statistics.median(item[i] for item in samples) for i in range(4))
        x, y, w, h = box
        result.append(Rect(x=max(0, round((x * prep.width - seg.crop.x) * tl.width / seg.crop.w)),
                           y=max(0, round((y * prep.height - seg.crop.y) * tl.height / seg.crop.h)),
                           w=max(1, round(w * prep.width * tl.width / seg.crop.w)),
                           h=max(1, round(h * prep.height * tl.height / seg.crop.h))))
    return result


def _caption_heights(out: Path, tl: Timeline, duration: float) -> list[float]:
    if not tl.captions or duration <= 0:
        return []
    times = [float(value) for value in range(max(1, int(duration) + 1)) if value < duration]
    frames = media.frames_at(out, times, 720)
    from kvai.measure.captions import detect_boxes

    heights = []
    for timestamp, frame in zip(times, frames):
        event = next((item for item in tl.captions if item.start <= timestamp < item.end), None)
        if event is None:
            continue
        scale = frame.shape[0] / tl.height
        center = round(event.y_center * scale)
        block_height = max(1, round((tl.caption_style.font_size + 2 * tl.caption_style.outline_px) *
                                    max(1, len(event.lines)) * scale))
        top = max(0, center - block_height // 2)
        bottom = min(frame.shape[0], center + (block_height + 1) // 2)
        if bottom <= top:
            continue
        crop = frame[top:bottom]
        heights.extend(box[3] / frame.shape[0] for box in detect_boxes(crop) if box[3] > 0)
    return heights


def _qc_sheet_times(duration: float, cuts_out: list[float], fps: int, count: int = 12) -> list[float]:
    if duration <= 0 or count <= 0:
        return []
    last = max(0.0, duration - 1 / max(1, fps))
    times = [last * (index + 0.5) / count for index in range(count)]
    protected: list[float] = []
    anchors = sorted(cuts_out)
    if len(anchors) > count:
        if count == 1:
            anchors = [anchors[len(anchors) // 2]]
        else:
            anchors = [anchors[round(index * (len(anchors) - 1) / (count - 1))]
                       for index in range(count)]
    for cut in anchors:
        point = min(last, max(0.0, float(cut)))
        if any(abs(point - old) <= 1 / max(1, fps) for old in protected):
            continue
        if len(protected) >= count:
            break
        replace = min((index for index, value in enumerate(times)
                       if not any(abs(value - old) <= 1e-9 for old in protected)),
                      key=lambda index: abs(times[index] - point), default=None)
        if replace is None:
            break
        times[replace] = point
        protected.append(point)
    return sorted(times)


def _isolated_config(cfg: Config, style: str, work_root: Path,
                     san_pham: str | None = None) -> Config:
    root = Path(work_root)
    root.mkdir(parents=True, exist_ok=True)
    source_version = dna_build.current(style, cfg.root)
    style_root = root / "dna" / style
    style_root.mkdir(parents=True, exist_ok=True)
    staged_version = style_root / source_version.name
    staged_version.mkdir(parents=True, exist_ok=True)
    for name in ("style_dna.json", "rules.md", "captions_base.ass"):
        source_file = source_version / name
        if source_file.is_file():
            shutil.copy2(source_file, staged_version / name)
    (style_root / "current.txt").write_text(f"{source_version.name}\n", encoding="utf-8")

    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    vocabulary = Path(cfg.root) / "assets" / "tu-dien.txt"
    if vocabulary.is_file():
        shutil.copy2(vocabulary, assets / vocabulary.name)
    source_dna = dna_build.load_dna(style, cfg.root)
    for reference in (source_dna.caption.font_file, source_dna.lut_file,
                      source_dna.text_style.font_file if source_dna.text_style else None):
        if not reference:
            continue
        path = Path(reference)
        if not path.is_absolute():
            path = Path(cfg.root) / path
        if path.is_file():
            try:
                relative = path.relative_to(Path(cfg.root))
            except ValueError:
                relative = Path("assets") / path.name
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
    staged = copy.deepcopy(cfg)
    staged.root = root
    # Keep configured model/tool paths valid while the project work tree is isolated.
    for section, keys in ((staged.asr, ("model",)),
                          (staged.faces, ("model",)),
                          (staged.denoise, ("arnndn_model", "deepfilter_exe"))):
        for key in keys:
            value = section.get(key)
            if value:
                path = Path(value)
                if not path.is_absolute() and (Path(cfg.root) / path).exists():
                    section[key] = str(Path(cfg.root) / path)
    if san_pham:
        from kvai.broll.catalog import folder as catalog_folder
        catalog_path = catalog_folder(san_pham, cfg) / "danh-muc.json"
        if catalog_path.is_file():
            product_dir = root / "kho-canh" / san_pham
            product_dir.mkdir(parents=True, exist_ok=True)
            catalog_data = json.loads(catalog_path.read_text(encoding="utf-8"))
            for scene in catalog_data.get("scenes", []):
                scene_path = Path(scene["file"])
                if not scene_path.is_absolute():
                    scene_path = Path(cfg.root) / scene_path
                scene["file"] = str(scene_path)
            (product_dir / "danh-muc.json").write_text(
                json.dumps(catalog_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return staged


def _qc(out: Path, tl: Timeline, prep, resolved: ResolvedPlan, dna, cfg: Config, cat=None):
    params = dict(cfg.params)
    params["caption_sample_fps"] = 1
    measure_cfg = copy.copy(cfg)
    measure_cfg.params = params
    mapped_words = _word_times(prep, resolved, tl.segments)
    mapped_faces = _mapped_faces(prep, tl)
    metrics = measure_video(out, measure_cfg, words=mapped_words, faces=mapped_faces,
                            work=prep.work / "qc_measure", normalized=True)
    results = checks.run_all(out, tl, prep, resolved, metrics=metrics,
                             faces_out=_faces_for_checks(prep, tl), catalog=cat, nhip=cfg.nhip_noi)
    info = ffmpeg.probe(out)
    duration = float(info.get("format", {}).get("duration", metrics.duration))
    caption_heights = _caption_heights(out, tl, duration)
    scored = score.conformance(metrics, dna, float(cfg.params.get("score_tolerance_frac", .15)),
                               tl=tl, caption_heights=caption_heights)
    cuts_out = []
    cursor = 0.0
    for segment in tl.segments[:-1]:
        cursor += segment.src_end - segment.src_start
        cuts_out.append(max(0.0, cursor - 1 / max(1, tl.fps)))
    times = _qc_sheet_times(duration, cuts_out, tl.fps)
    frames = media.frames_at(out, times, 480)
    sheet = contact_sheet(frames, [f"{t:.2f}s" for t in times], cols=4, thumb=(270, 480))
    sheet_path = prep.work / "qc_sheet.png"
    sheet.save(sheet_path, format="PNG")
    (prep.work / "metrics.json").write_text(metrics.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (prep.work / "score.json").write_text(json.dumps({
        "score": scored.score,
        "items": [{"name": item.name, "value": item.value, "band": item.band.model_dump(), "ok": item.ok}
                  for item in scored.items],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report.write(prep.work, results, scored, resolved, sheet_path)
    return results, scored


def run(raw: Path, style: str, cfg: Config, cont: bool = False, preview: bool = False,
        san_pham: str | None = None, work_root: Path | None = None,
        transcript: Path | None = None) -> int:
    # Trùng gốc dự án thì dùng thẳng: tách riêng sẽ chép tệp đè lên chính nó (Windows báo WinError 32).
    if work_root is not None and Path(work_root).resolve() != Path(cfg.root).resolve():
        isolated = _isolated_config(cfg, style, Path(work_root), san_pham=san_pham)
        return run(raw, style, isolated, cont=cont, preview=preview, san_pham=san_pham,
                   transcript=transcript)
    prep = prep_run(Path(raw), style, cfg, san_pham=san_pham, transcript=transcript)
    (prep.work / "pipeline.json").write_text(json.dumps({
        "san_pham": san_pham, "raw_name": Path(raw).name, "raw_path": str(Path(raw).resolve()),
    }, ensure_ascii=False), encoding="utf-8")
    if not cont:
        print(f"Đã chuẩn bị xong: {prep.work}\nSửa work/edit_plan.draft.json → lưu work/edit_plan.json, rồi chạy python -m kvai run {raw} --style {style} --continue")
        return 0
    dna = dna_build.load_dna(style, cfg.root)
    plan_path = prep.work / "edit_plan.json"
    plan = EditPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
    cat = catalog.load(san_pham, cfg) if san_pham else None
    try:
        resolved = resolve(plan, prep.sentences, prep.words, dna, cfg.root / "assets" / "music", catalog=cat)
        tl = timeline_build.build_timeline(prep, resolved, dna, cfg, catalog=cat)
    except PlanError as exc:
        for error in exc.errors:
            print(error)
        return 2
    (prep.work / "timeline.json").write_text(tl.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (prep.work / "resolved_plan.json").write_text(resolved.model_dump_json(indent=2) + "\n", encoding="utf-8")
    slug = prep.work.parent.name
    suffix = "-preview" if preview else ""
    output = prep.work.parent / f"{slug}__{style}{suffix}.mp4"
    # Render modules resolve project relative paths against the process cwd. Keep
    # the portable relative path on disk, and use the concrete prep path in-process.
    tl.source = str(prep.source.resolve())
    voice_path = Path(tl.audio.voice_wav)
    if not voice_path.is_absolute():
        tl.audio.voice_wav = str((cfg.root / voice_path).resolve())
    if tl.audio.music is not None:
        music_path = Path(tl.audio.music.path)
        if not music_path.is_absolute():
            tl.audio.music.path = str((cfg.root / music_path).resolve())
    for hit in tl.audio.sfx:
        hit_path = Path(hit.path)
        if not hit_path.is_absolute():
            hit.path = str((cfg.root / hit_path).resolve())
    original_broll_files = [overlay.file for overlay in tl.broll]
    for overlay in tl.broll:
        broll_path = Path(overlay.file)
        if not broll_path.is_absolute():
            overlay.file = str((cfg.root / broll_path).resolve())
    render_final.render(tl, prep.work, output, preview=preview)
    for overlay, original in zip(tl.broll, original_broll_files):
        overlay.file = original
    results, _ = _qc(output, tl, prep, resolved, dna, cfg, cat)
    for result in results:
        print(f"{'ĐẠT' if result.ok else 'TRƯỢT'} {result.name}: {result.detail}")
    return 0 if all(item.ok for item in results) else 3


def qc(slug: str, style: str, cfg: Config) -> int:
    work = cfg.root / "thanh-pham" / slug / "work"
    source = work / "source.mp4"
    if not source.is_file():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu prep: {work}")
    words = [Word.model_validate(row) for row in json.loads((work / "transcript.json").read_text(encoding="utf-8"))]
    sentences = [Sentence.model_validate(row) for row in json.loads((work / "sentences.json").read_text(encoding="utf-8"))]
    faces = [FaceSample.model_validate(row) for row in json.loads((work / "faces.json").read_text(encoding="utf-8"))]
    from kvai.models import ColorStats
    color = ColorStats.model_validate_json((work / "raw_color.json").read_text(encoding="utf-8"))
    info = ffmpeg.probe(source)
    video = next(stream for stream in info["streams"] if stream.get("codec_type") == "video")
    from fractions import Fraction
    metadata_path = work / "pipeline.json"
    san_pham = json.loads(metadata_path.read_text(encoding="utf-8")).get("san_pham") if metadata_path.is_file() else None
    prep = PrepResult(work=work, source=source, voice_wav=work / "voice.wav", words=words, sentences=sentences,
                      faces=faces, raw_color=color,
                      fps=float(Fraction(video.get("avg_frame_rate", "30/1"))),
                      width=media.display_size(video)[0], height=media.display_size(video)[1],
                      duration=float(info.get("format", {}).get("duration", 0)), san_pham=san_pham)
    tl = Timeline.model_validate_json((work / "timeline.json").read_text(encoding="utf-8"))
    resolved = ResolvedPlan.model_validate_json((work / "resolved_plan.json").read_text(encoding="utf-8"))
    dna = dna_build.load_dna(style, cfg.root)
    output = work.parent / f"{slug}__{style}.mp4"
    cat = catalog.load(prep.san_pham, cfg) if prep.san_pham else None
    results, _ = _qc(output, tl, prep, resolved, dna, cfg, cat)
    return 0 if all(item.ok for item in results) else 3
