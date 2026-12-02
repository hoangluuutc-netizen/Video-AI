from pathlib import Path

from kvai.config import load_config


def test_config_defaults(tmp_path):
    cfg = load_config(Path.cwd())
    assert cfg.params["sentence_gap_s"] == 0.6 and cfg.params["max_upscale"] == 1.35
