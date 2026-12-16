import argparse
from pathlib import Path

from kvai import asr, bench, ffmpeg, fonts, media
from kvai.broll import catalog as broll_catalog
from kvai.dna import build as dna_build
from kvai.config import load_config
from kvai.measure.video import measure_video
from kvai.prep.run import PrepResult, run as prep_run
from kvai.models import ColorStats, EditPlan, FaceSample, Sentence, Word
from kvai.models import Timeline
from kvai.render import final as render_final
from kvai.plan import resolve as plan_resolve
from kvai.timeline import build as timeline_build
from kvai.dna.build import load_dna
from kvai import pipeline as pipeline_module
from kvai import golden as golden_module

REQUIRED_FILTERS = ["ass", "lut3d", "eq", "colortemperature", "colorbalance", "crop", "scale", "ebur128", "loudnorm", "sidechaincompress", "afade", "atrim", "amix", "alimiter", "arnndn", "silencedetect", "blackdetect", "freezedetect", "signalstats", "zscale", "tonemap", "fps", "concat"]
DEFAULT_MODELS = ["assets/models/asr/phowhisper-large-ct2", "assets/models/asr/erax-wow-turbo-v1.1-ct2", "assets/models/asr/large-v3-turbo"]


def _doctor() -> int:
    cfg = load_config()
    issues = []
    missing = ffmpeg.missing_filters(REQUIRED_FILTERS)
    if missing:
        issues.append("Thiếu filter FFmpeg: " + ", ".join(missing))
    try:
        encoder = ffmpeg.pick_encoder(cfg.render.get("encoder", "auto"))
        print(f"Bộ mã hóa: {encoder}")
    except ffmpeg.FfmpegError as exc:
        issues.append(str(exc))
    for label, rel in [("mô hình dò mặt", cfg.faces.get("model", "")), ("mô hình RNNoise", cfg.denoise.get("arnndn_model", "")), ("DeepFilterNet", cfg.denoise.get("deepfilter_exe", ""))]:
        if not (cfg.root / rel).is_file():
            issues.append(f"Thiếu {label}: {rel}")
    if not fonts.candidates(cfg.root / "assets/fonts"):
        issues.append("Không tìm thấy font hỗ trợ tiếng Việt trong assets/fonts")
    for model in DEFAULT_MODELS:
        if not (cfg.root / model).is_dir():
            issues.append(f"Thiếu mô hình ASR: {model}")
    if cfg.asr.get("model"):
        model = Path(cfg.asr["model"])
        if not model.is_absolute():
            model = cfg.root / model
        if not model.exists():
            issues.append(f"Thiếu mô hình ASR đã chọn: {cfg.asr['model']}")
    else:
        print("Cảnh báo: chưa chọn mô hình nhận dạng giọng")
    print("Kiểm tra hệ thống:")
    if issues:
        for issue in issues:
            print(f"- {issue}")
        return 1
    print("Đủ filter, công cụ, mô hình và font tiếng Việt.")
    return 0


def _asr_bench(args) -> int:
    cfg = load_config()
    ref_path = Path(args.ref)
    ref_text = ref_path.read_text(encoding="utf-8-sig") if ref_path.is_file() else args.ref
    models = [item.strip() for item in args.models.split(",") if item.strip()] if args.models else [str(cfg.root / model) for model in DEFAULT_MODELS]
    rows = bench.run_bench(Path(args.audio), ref_text, models, cfg)
    print(f"{'Mô hình':52} {'WER':>8} {'RTF':>8}")
    for row in rows:
        print(f"{row['model']:52} {row['wer']:8.3f} {row['rtf']:8.3f}")
    return 0


def _measure(args) -> int:
    cfg = load_config()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    metrics = measure_video(Path(args.video), cfg)
    output.write_text(metrics.model_dump_json(indent=2), encoding="utf-8")
    return 0


def _prep(args) -> int:
    cfg = load_config()
    result = prep_run(Path(args.video), args.style, cfg, san_pham=args.san_pham)
    print(f"Đã chuẩn bị xong: {result.work}")
    return 0


def _broll(args) -> int:
    cfg = load_config()
    if args.broll_action == "quet":
        path = broll_catalog.scan(args.san_pham, cfg)
        print(f"Đã quét xong, bản nháp: {path}")
        return 0
    if args.broll_action == "duyet":
        cat = broll_catalog.merge(args.san_pham, cfg)
        print(f"Đã gộp {len(cat.scenes)} cảnh vào danh mục {args.san_pham}.")
        return 0
    cat = broll_catalog.load(args.san_pham, cfg)
    if cat is None:
        print(f"Chưa có danh mục cảnh cho {args.san_pham}.")
        return 1
    print(broll_catalog.brief(cat))
    return 0



def _timeline(args) -> int:
    cfg = load_config()
    work = cfg.root / "thanh-pham" / args.slug / "work"
    source = work / "source.mp4"
    if not source.is_file():
        raise FileNotFoundError(f"Kh\u00f4ng t\u00ecm th\u1ea5y d\u1eef li\u1ec7u prep: {work}")
    words = [Word.model_validate(row) for row in __import__("json").loads((work / "transcript.json").read_text(encoding="utf-8"))]
    sentences = [Sentence.model_validate(row) for row in __import__("json").loads((work / "sentences.json").read_text(encoding="utf-8"))]
    faces = [FaceSample.model_validate(row) for row in __import__("json").loads((work / "faces.json").read_text(encoding="utf-8"))]
    raw_color = ColorStats.model_validate_json((work / "raw_color.json").read_text(encoding="utf-8"))
    info = ffmpeg.probe(source)
    video = next(stream for stream in info["streams"] if stream.get("codec_type") == "video")
    from fractions import Fraction
    prep = PrepResult(work=work, source=source, voice_wav=work / "voice.wav", words=words, sentences=sentences,
                      faces=faces, raw_color=raw_color, fps=float(Fraction(video.get("avg_frame_rate", "30/1"))),
                      width=media.display_size(video)[0], height=media.display_size(video)[1],
                      duration=float(info.get("format", {}).get("duration", 0)), san_pham=args.san_pham)
    dna = load_dna(args.style, cfg.root)
    plan_path = work / "edit_plan.json"
    if not plan_path.is_file():
        plan_path = work / "edit_plan.draft.json"
    plan = EditPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
    cat = broll_catalog.load(args.san_pham, cfg) if args.san_pham else None
    resolved = plan_resolve.resolve(plan, sentences, words, dna, cfg.root / "assets" / "music", catalog=cat)
    timeline = timeline_build.build_timeline(prep, resolved, dna, cfg, catalog=cat)
    output = work / "timeline.json"
    output.write_text(timeline.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"\u0110\u00e3 t\u1ea1o timeline: {output}")
    return 0


def _render(args) -> int:
    cfg = load_config()
    work = cfg.root / "thanh-pham" / args.slug / "work"
    timeline_path = work / "timeline.json"
    if not timeline_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy timeline: {timeline_path}")
    timeline = Timeline.model_validate_json(timeline_path.read_text(encoding="utf-8"))
    suffix = "-preview" if args.preview else ""
    output = work.parent / f"{args.slug}{suffix}.mp4"
    render_final.render(timeline, work, output, preview=args.preview)
    print(f"Đã dựng xong: {output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m kvai", description="Công cụ xử lý video Kho Video AI")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Kiểm tra công cụ, mô hình và font")
    bench_parser = commands.add_parser("asr-bench", help="So sánh độ chính xác và tốc độ các mô hình ASR")
    bench_parser.add_argument("audio", help="Tệp âm thanh đầu vào")
    bench_parser.add_argument("--ref", required=True, help="Tệp hoặc nội dung bản chữ chuẩn")
    bench_parser.add_argument("--models", help="Danh sách đường dẫn/mã mô hình, phân cách bằng dấu phẩy")
    measure_parser = commands.add_parser("measure", help="Đo chỉ số hình ảnh, phụ đề, màu và âm thanh của video")
    measure_parser.add_argument("video", help="Video đầu vào")
    measure_parser.add_argument("-o", "--output", required=True, help="Tệp JSON đầu ra")
    prep_parser = commands.add_parser("prep", help="Chuẩn bị video, bản chép lời và kế hoạch nháp")
    prep_parser.add_argument("video", help="Video đầu vào")
    prep_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    prep_parser.add_argument("--san-pham", help="Mã sản phẩm để dùng kho cảnh phụ")
    broll_parser = commands.add_parser("kho-canh", help="Quét, duyệt hoặc xem kho cảnh phụ")
    broll_commands = broll_parser.add_subparsers(dest="broll_action", required=True)
    for action, help_text in (("quet", "Quét video và ảnh tạo bản nháp danh mục"),
                              ("duyet", "Kiểm tra và gộp bản nháp vào danh mục"),
                              ("xem", "Đọc tóm tắt danh mục cảnh")):
        action_parser = broll_commands.add_parser(action, help=help_text)
        action_parser.add_argument("san_pham", help="Mã sản phẩm")
    timeline_parser = commands.add_parser("timeline", help="Lắp timeline dựng video")
    timeline_parser.add_argument("slug", help="Tên video đã prep")
    timeline_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    timeline_parser.add_argument("--san-pham", help="Mã sản phẩm để dùng kho cảnh phụ")
    render_parser = commands.add_parser("render", help="Dựng video từ timeline bằng FFmpeg")
    render_parser.add_argument("slug", help="Tên video đã prep")
    render_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    render_parser.add_argument("--preview", action="store_true", help="Xuất bản xem nhanh 540×960")
    run_parser = commands.add_parser("run", help="Chạy quy trình prep, chờ duyệt, dựng và tự kiểm")
    run_parser.add_argument("video", help="Video đầu vào")
    run_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    run_parser.add_argument("--continue", dest="cont", action="store_true", help="Tiếp tục sau khi edit_plan.json đã được duyệt")
    run_parser.add_argument("--preview", action="store_true", help="Xuất bản xem nhanh")
    run_parser.add_argument("--san-pham", help="Mã sản phẩm để dùng kho cảnh phụ")
    qc_parser = commands.add_parser("qc", help="Chạy lại tự kiểm video đã dựng")
    qc_parser.add_argument("slug", help="Tên video đã prep")
    qc_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    dna_parser = commands.add_parser("build-dna", help="Học và quản lý DNA phong cách")
    dna_parser.add_argument("mau_dir", nargs="?", help="Thư mục chứa video mẫu")
    dna_parser.add_argument("--style", required=True, help="Tên phong cách")
    dna_parser.add_argument("--finalize", action="store_true", help="Hoàn tất bản nháp đã được Claude hiệu chỉnh")
    dna_parser.add_argument("--approve", action="store_true", help="Duyệt một phiên bản DNA đã hoàn tất")
    dna_parser.add_argument("--version", type=int, help="Số phiên bản cần hoàn tất hoặc duyệt")
    golden_parser = commands.add_parser("golden", help="Lưu hoặc kiểm tra mẫu chuẩn hồi quy")
    golden_commands = golden_parser.add_subparsers(dest="golden_action", required=True)
    golden_save_parser = golden_commands.add_parser("save", help="Lưu mẫu chuẩn từ video đã dựng")
    golden_save_parser.add_argument("slug", help="Tên video trong thanh-pham")
    golden_save_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    golden_check_parser = golden_commands.add_parser("check", help="Dựng lại và so với mẫu chuẩn")
    golden_check_parser.add_argument("--style", required=True, help="Tên phong cách DNA")
    auto_parser = commands.add_parser("tu-dong", help="Theo dõi thư mục đầu vào và dựng video tự động")
    auto_parser.add_argument("--mot-lan", action="store_true", help="Quét và xử lý một lượt rồi thoát")
    auto_parser.add_argument("--den-het", action="store_true", help="Giữ khóa, xử lý tới khi hàng chờ trống rồi thoát")
    auto_parser.add_argument("--thu-muc", type=Path, help="Thư mục đầu vào")
    auto_parser.add_argument("--work-root", type=Path, help="Gốc đầu ra biệt lập")
    auto_parser.add_argument("--style", help="Phong cách DNA")
    post_parser = commands.add_parser("goi-dang", help="Tạo gói đăng bài cho video đã dựng")
    post_parser.add_argument("slug", help="Mã video đã dựng")
    post_parser.add_argument("--style", help="Phong cách DNA (bỏ trống để suy từ video đã dựng)")
    post_parser.add_argument("--san-pham", help="Mã sản phẩm trong kho cảnh")
    post_parser.add_argument("--work-root", type=Path, help="Gốc đầu ra biệt lập")
    post_parser.add_argument("--ti-le", help="Danh sách tỉ lệ bổ sung, phân cách bằng dấu phẩy; 'khong' chỉ xuất 9:16")
    variant_parser = commands.add_parser("bien-the", help="Tạo biến thể quảng cáo Facebook từ video đã dựng")
    variant_parser.add_argument("slug", help="Mã video trong thanh-pham")
    variant_parser.add_argument("--style", help="Phong cách DNA (bỏ trống để suy từ video đã dựng)")
    variant_parser.add_argument("--san-pham", help="Mã sản phẩm trong kho cảnh")
    variant_parser.add_argument("--work-root", type=Path, help="Gốc đầu ra biệt lập")
    variant_parser.add_argument("--ti-le", help="9x16,4x5 hoặc 9x16")
    capcut_parser = commands.add_parser("capcut", help="Xuất timeline đã dựng sang bản nháp CapCut Pro (0 AI Credits)")
    capcut_parser.add_argument("slug", help="Mã video trong thanh-pham")
    capcut_parser.add_argument("--ten", help="Tên dự án hiển thị trong CapCut")
    capcut_parser.add_argument("--thu-muc-nhap", type=Path, help="Thư mục chứa bản nháp CapCut")
    capcut_parser.add_argument("--work-root", type=Path, help="Gốc đầu ra biệt lập")
    capcut_parser.add_argument("--khong-dang-ky", action="store_true", help="Chỉ ghi thư mục nháp, không cập nhật root_meta_info.json")
    capcut_parser.add_argument("--json", dest="as_json", action="store_true", help="In kết quả dạng JSON")
    capcut_spec_parser = commands.add_parser("capcut-tu-spec", help="Xuất bản nháp CapCut Pro từ tệp CapCutSpec JSON")
    capcut_spec_parser.add_argument("spec_file", type=Path, help="Đường dẫn tệp CapCutSpec JSON")
    capcut_spec_parser.add_argument("--thu-muc-nhap", type=Path, help="Thư mục chứa bản nháp CapCut")
    capcut_spec_parser.add_argument("--khong-dang-ky", action="store_true", help="Chỉ ghi thư mục nháp, không cập nhật root_meta_info.json")
    capcut_spec_parser.add_argument("--json", dest="as_json", action="store_true", help="In kết quả dạng JSON")
    capcut_status_parser = commands.add_parser("capcut-status", help="Kiểm tra trạng thái CapCut Desktop trên máy")
    capcut_status_parser.add_argument("--thu-muc-nhap", type=Path, help="Thư mục chứa bản nháp CapCut")
    capcut_status_parser.add_argument("--json", dest="as_json", action="store_true", help="In kết quả dạng JSON")
    cat_parser = commands.add_parser("cat-dai", help="Quét nhanh video dài, chọn đoạn và dựng clip")
    cat_commands = cat_parser.add_subparsers(dest="cat_dai_action", required=True)
    for action in ("quet", "tu-dong"):
        item = cat_commands.add_parser(action, help="Quét video và chọn các đoạn tiềm năng")
        item.add_argument("video", help="Video dài đầu vào")
        item.add_argument("--san-pham", help="Mã sản phẩm")
        item.add_argument("--work-root", type=Path, help="Gốc dữ liệu và kết quả")
        item.add_argument("--so-clip", type=int, help="Số clip cần chọn (1–20)")
        if action == "tu-dong":
            item.add_argument("--style", help="Phong cách DNA")
    cut_parser = cat_commands.add_parser("dung", help="Cắt theo clip.toml rồi dựng và tạo gói đăng")
    cut_parser.add_argument("slug", help="Slug trong thanh-pham/_video-dai")
    cut_parser.add_argument("--work-root", type=Path, help="Gốc dữ liệu và kết quả")
    cut_parser.add_argument("--style", help="Phong cách DNA")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return _doctor()
    if args.command == "asr-bench":
        return _asr_bench(args)
    if args.command == "measure":
        return _measure(args)
    if args.command == "prep":
        return _prep(args)
    if args.command == "kho-canh":
        return _broll(args)
    if args.command == "timeline":
        return _timeline(args)
    if args.command == "render":
        return _render(args)
    if args.command == "run":
        return pipeline_module.run(Path(args.video), args.style, load_config(), cont=args.cont,
                                  preview=args.preview, san_pham=args.san_pham)
    if args.command == "qc":
        return pipeline_module.qc(args.slug, args.style, load_config())
    if args.command == "build-dna":
        cfg = load_config()
        if args.approve:
            if args.version is None:
                parser.error("build-dna --approve cần --version")
            dna_build.approve(args.style, args.version, cfg.root)
            return 0
        if args.finalize:
            dna_build.finalize(args.style, cfg, args.version)
            return 0
        if not args.mau_dir:
            parser.error("build-dna cần thư mục video mẫu")
        version_dir = dna_build.draft(Path(args.mau_dir), args.style, cfg)
        consistency_text = (version_dir / "draft" / "consistency.md").read_text(encoding="utf-8")
        needs_decision = "ngoại lai" in consistency_text or "Hai nhóm phong cách" in consistency_text
        print(version_dir)
        return 4 if needs_decision else 0
    if args.command == "golden":
        cfg = load_config()
        if args.golden_action == "save":
            path = golden_module.save(args.slug, args.style, cfg)
            print(f"Đã lưu mẫu chuẩn: {path}")
            return 0
        result = golden_module.check(args.style, cfg)
        for detail in result.diffs:
            print(detail)
        if result.ok:
            print("Mẫu chuẩn đạt.")
            return 0
        return 5
    if args.command == "tu-dong":
        from kvai.tu_dong import watch
        return watch(load_config(), args.mot_lan, args.thu_muc, args.work_root, args.style, args.den_het)
    if args.command == "cat-dai":
        from kvai.cat_dai import dung as cat_dung
        from kvai.cat_dai import quet as cat_quet
        from kvai.prep.run import slug as make_slug
        cfg = load_config()
        root = Path(getattr(args, "work_root", None) or cfg.root).resolve()
        try:
            if args.cat_dai_action in {"quet", "tu-dong"}:
                source = Path(args.video).resolve()
                settings = dict(cfg.cat_dai)
                if args.so_clip is not None:
                    settings["so_clip"] = args.so_clip
                elif args.cat_dai_action == "tu-dong":
                    settings["so_clip"] = 4
                if not 1 <= int(settings.get("so_clip", 8)) <= 20:
                    print("--so-clip phải trong khoảng 1–20.")
                    return 2
                cfg.cat_dai = settings
                work = root / "thanh-pham" / "_video-dai" / make_slug(source.stem)[:40].rstrip("-")
                result = cat_quet.scan(source, work, cfg, getattr(args, "san_pham", None))
                print(f"Đã quét xong: {result['work']} · {len(result['segments'])} câu thô · {len(result['candidates'])} ứng viên")
                if args.cat_dai_action == "quet":
                    return 0
            else:
                if not cat_dung.valid_slug(args.slug):
                    print("Slug video không hợp lệ; chỉ dùng chữ thường a-z, số và dấu gạch ngang đơn.")
                    return 2
                work = root / "thanh-pham" / "_video-dai" / args.slug
                if not work.is_dir():
                    print(f"Chưa quét video này: {args.slug}. Chạy `cat-dai quet` trước.")
                    return 2
            code, _rows = cat_dung.cut(work, root, cfg, getattr(args, "style", None), process=True)
            return code
        except (OSError, ValueError, RuntimeError) as exc:
            for line in str(exc).splitlines():
                print(line)
            return 2
    if args.command == "goi-dang":
        from kvai.chu_dang import ChuDangError
        from kvai.goi_dang import create
        cfg = load_config()
        root = Path(args.work_root) if args.work_root else Path(cfg.root)
        style = args.style
        if not style:
            folder = root / "thanh-pham" / args.slug
            candidates = sorted(path for path in folder.glob(f"{args.slug}__*.mp4")
                                if not path.stem.endswith("-preview"))
            if len(candidates) != 1:
                detail = "Không tìm thấy video đã dựng để suy ra --style." if not candidates else "Có nhiều video đã dựng; hãy chỉ rõ --style."
                print(detail)
                return 2
            style = candidates[0].stem[len(args.slug) + 2:]
        try:
            ratios = None
            if args.ti_le is not None:
                if args.ti_le.strip().lower() == "khong":
                    ratios = []
                else:
                    ratios = [item.strip() for item in args.ti_le.split(",")]
                    if not ratios or any(item not in {"4x5", "1x1", "web"} for item in ratios):
                        print("Tỉ lệ không hợp lệ. Chọn 4x5, 1x1, web hoặc khong.")
                        return 2
            print(create(args.slug, style, args.san_pham, args.work_root, cfg, ti_le=ratios))
        except ChuDangError as exc:
            for error in exc.errors:
                print(error)
            return 2
        except ValueError as exc:
            print(str(exc))
            return 2
        return 0
    if args.command == "bien-the":
        from kvai.bien_the import BienTheError, create
        import re as _re
        cfg = load_config()
        root = Path(args.work_root) if args.work_root else Path(cfg.root)
        if not _re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.slug):
            print("slug không hợp lệ.")
            return 2
        if not (root / "thanh-pham" / args.slug / "work" / "bien_the.toml").is_file():
            print('Thiếu work/bien_the.toml — nhờ Claude viết biến thể quảng cáo trước.')
            return 2
        style = args.style
        if not style:
            folder = root / "thanh-pham" / args.slug
            candidates = sorted(path for path in folder.glob(f"{args.slug}__*.mp4")
                                if not path.stem.endswith("-preview"))
            if len(candidates) != 1:
                print("Không tìm thấy video đã dựng để suy ra --style." if not candidates else
                      "Có nhiều video đã dựng; hãy chỉ rõ --style.")
                return 2
            style = candidates[0].stem[len(args.slug) + 2:]
        ratios = None
        if args.ti_le is not None:
            ratios = [item.strip() for item in args.ti_le.split(",")]
            if not ratios or any(item not in {"9x16", "4x5"} for item in ratios):
                print("Tỉ lệ không hợp lệ. Chọn 9x16, 4x5 hoặc cả hai.")
                return 2
        try:
            print(create(args.slug, args.work_root, ratios, cfg=cfg, style=style))
        except BienTheError as exc:
            for error in exc.errors:
                print(error)
            return 2
        return 0
    if args.command == "capcut":
        import json as _json
        from kvai.capcut import export_draft, timeline_to_capcut_spec
        cfg = load_config()
        base = Path(args.work_root) if args.work_root else (cfg.root / "thanh-pham")
        work = base / args.slug / "work"
        timeline_path = work / "timeline.json"
        if not timeline_path.is_file():
            raise FileNotFoundError(f"Không tìm thấy timeline: {timeline_path}")
        tl = Timeline.model_validate_json(timeline_path.read_text(encoding="utf-8"))
        spec = timeline_to_capcut_spec(tl, work, name=args.ten or f"KVAI - {args.slug}")
        res = export_draft(spec, drafts_root=args.thu_muc_nhap, register=not args.khong_dang_ky)
        if args.as_json:
            print(_json.dumps(res.to_dict(), ensure_ascii=False))
        else:
            print(f"Đã xuất bản nháp CapCut Pro: {res.draft_dir}")
            print(res.policy_report.summary)
        return 0
    if args.command == "capcut-tu-spec":
        import json as _json
        from kvai.capcut import CapCutSpec, export_draft
        spec = CapCutSpec.model_validate_json(Path(args.spec_file).read_text(encoding="utf-8"))
        res = export_draft(spec, drafts_root=args.thu_muc_nhap, register=not args.khong_dang_ky)
        if args.as_json:
            print(_json.dumps(res.to_dict(), ensure_ascii=False))
        else:
            print(f"Đã xuất bản nháp CapCut Pro: {res.draft_dir}")
            print(res.policy_report.summary)
        return 0
    if args.command == "capcut-status":
        import json as _json
        from kvai.capcut import detect_capcut_status
        status = detect_capcut_status(args.thu_muc_nhap)
        if args.as_json:
            print(_json.dumps(status, ensure_ascii=False))
        else:
            print(f"CapCut: {'Sẵn sàng' if status['installed'] else 'Chưa tìm thấy'} | Phiên bản: {status['version'] or 'không rõ'} | Thư mục nháp: {status['drafts_dir']}")
        return 0
    return 2
