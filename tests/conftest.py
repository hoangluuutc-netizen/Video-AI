from pathlib import Path
import subprocess

import pytest


@pytest.fixture
def make_video(tmp_path):
    def _make_video(seconds=3.0, size="1080x1920", fps=30, audio="sine"):
        path = tmp_path / "synthetic.mp4"
        args = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}"]
        if audio:
            args += ["-f", "lavfi", "-i", f"{audio}=frequency=440:sample_rate=48000"]
        args += ["-t", str(seconds), "-pix_fmt", "yuv420p", str(path)]
        subprocess.run(args, check=True, capture_output=True)
        return path
    return _make_video


@pytest.fixture
def cfg_with_root(tmp_path):
    from kvai.config import load_config
    def _cfg(root):
        cfg = load_config()
        cfg.root = Path(root)
        return cfg
    return _cfg
