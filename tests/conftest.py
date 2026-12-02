from pathlib import Path
import json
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


@pytest.fixture
def vali_words():
    from kvai.models import Word
    path = Path(__file__).parent / "fixtures" / "vali.json"
    return [Word.model_validate(row) for row in json.loads(path.read_text(encoding="utf-8"))]


@pytest.fixture
def vali_sentences(vali_words):
    from kvai import text
    from kvai.config import load_config
    return text.flag_sentences(text.split_sentences(vali_words, 0.6), vali_words, load_config().params)
