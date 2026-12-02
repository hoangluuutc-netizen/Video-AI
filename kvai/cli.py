import argparse
from pathlib import Path

from kvai import asr, bench, ffmpeg, fonts
from kvai.broll import catalog as broll_catalog
from kvai.dna import build as dna_build
from kvai.config import load_config
from kvai.measure.video import measure_video
from kvai.prep.run import run as prep_run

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
    dna_parser = commands.add_parser("build-dna", help="Học và quản lý DNA phong cách")
    dna_parser.add_argument("mau_dir", nargs="?", help="Thư mục chứa video mẫu")
    dna_parser.add_argument("--style", required=True, help="Tên phong cách")
    dna_parser.add_argument("--finalize", action="store_true", help="Hoàn tất bản nháp đã được Claude hiệu chỉnh")
    dna_parser.add_argument("--approve", action="store_true", help="Duyệt một phiên bản DNA đã hoàn tất")
    dna_parser.add_argument("--version", type=int, help="Số phiên bản cần hoàn tất hoặc duyệt")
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
    return 2
