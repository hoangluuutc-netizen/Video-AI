from pathlib import Path

from kvai.config import load_config


def test_config_defaults(tmp_path):
    cfg = load_config(Path.cwd())
    assert cfg.params["sentence_gap_s"] == 0.6 and cfg.params["max_upscale"] == 1.35


def test_config_has_nhip_noi():
    assert load_config().nhip_noi["pause"] == [0.15, 0.25, 0.40]
