from __future__ import annotations

import json
import statistics
import copy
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
    scored = score.conformance(metrics, dna, float(cfg.params.get("score_tolerance_frac", .15)))
    info = ffmpeg.probe(out)
    duration = float(info.get("format", {}).get("duration", metrics.duration))
    cuts_out = []
    cursor = 0.0
    for segment in tl.segments[:-1]:
        cursor += segment.src_end - segment.src_start
        cuts_out.append(max(0.0, cursor - 1 / max(1, tl.fps)))
    base_times = cuts_out or [duration / 2]
    times = [min(max(0.0, base_times[i % len(base_times)]), max(0.0, duration - 1 / max(1, tl.fps)))
             for i in range(12)]
    frames = media.frames_at(out, times, 480)
    sheet = contact_sheet(frames, [f"{t:.2f}s" for t in times], cols=4, thumb=(270, 480))
    sheet_path = prep.work / "qc_sheet.png"
    sheet.save(sheet_path, format="PNG")
    report.write(prep.work, results, scored, resolved, sheet_path)
    return results, scored


def run(raw: Path, style: str, cfg: Config, cont: bool = False, preview: bool = False,
        san_pham: str | None = None) -> int:
    prep = prep_run(Path(raw), style, cfg, san_pham=san_pham)
    (prep.work / "pipeline.json").write_text(json.dumps({"san_pham": san_pham}, ensure_ascii=False), encoding="utf-8")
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
