import logging
from pathlib import Path
import subprocess
import tempfile

from kvai import ffmpeg
from kvai.ffmpeg import CREATE_NO_WINDOW
from kvai.config import Config

log = logging.getLogger("kvai")


def denoise(wav_in: Path, wav_out: Path, cfg: Config) -> Path:
    wav_in, wav_out = Path(wav_in), Path(wav_out)
    wav_out.parent.mkdir(parents=True, exist_ok=True)
    engine = cfg.denoise.get("engine", "deepfilter")
    exe = Path(cfg.denoise.get("deepfilter_exe", ""))
    if not exe.is_absolute():
        exe = cfg.root / exe
    if engine == "deepfilter" and exe.is_file():
        # Thư mục tạm cùng ổ với tệp ra: Path.replace không chuyển được tệp sang ổ khác trên Windows.
        with tempfile.TemporaryDirectory(prefix="kvai-denoise-", dir=wav_out.parent) as temp_dir:
            out_dir = Path(temp_dir)
            try:
                result = subprocess.run([str(exe), "-D", "-a", str(cfg.denoise.get("atten_lim_db", 40)), "-o", str(out_dir), str(wav_in)], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
                generated = out_dir / wav_in.name
                if result.returncode == 0 and generated.is_file() and generated.stat().st_size:
                    generated.replace(wav_out)
                    return wav_out
                log.warning("DeepFilterNet lỗi (mã %s), chuyển sang arnndn: %s", result.returncode, result.stderr.strip()[-300:])
            except OSError as exc:
                log.warning("DeepFilterNet không chạy được, chuyển sang arnndn: %s", exc)
    model = Path(cfg.denoise.get("arnndn_model", ""))
    if not model.is_absolute():
        model = cfg.root / model
    if not model.is_file():
        raise FileNotFoundError(f"Không tìm thấy mô hình lọc ồn RNNoise: {model}")
    ffmpeg.run(["-i", str(wav_in), "-af", f"arnndn=m={ffmpeg.filter_path(model)}", "-ar", "48000", "-c:a", "pcm_s16le", str(wav_out)])
    return wav_out
