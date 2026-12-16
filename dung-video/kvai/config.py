from dataclasses import dataclass, field
from pathlib import Path
import tomllib


@dataclass
class Config:
    root: Path
    asr: dict
    denoise: dict
    faces: dict
    render: dict
    params: dict
    nhip_noi: dict
    tu_dong: dict = field(default_factory=dict)
    goi_dang: dict = field(default_factory=dict)
    bien_the: dict = field(default_factory=dict)
    cat_dai: dict = field(default_factory=dict)


def load_config(root: Path | None = None) -> Config:
    project_root = Path(root) if root is not None else Path.cwd()
    project_root = project_root.resolve()
    config_path = project_root / "kvai.toml"
    if not config_path.exists():
        config_path = Path(__file__).resolve().parent.parent / "kvai.toml"
    with config_path.open("rb") as stream:
        data = tomllib.load(stream)
    return Config(root=project_root, asr=data["asr"], denoise=data["denoise"], faces=data["faces"],
                  render=data["render"], params=data["params"], nhip_noi=data.get("nhip_noi", {}),
                  tu_dong=data.get("tu_dong", {}), goi_dang=data.get("goi_dang", {}),
                  bien_the=data.get("bien_the", {}), cat_dai=data.get("cat_dai", {}))
