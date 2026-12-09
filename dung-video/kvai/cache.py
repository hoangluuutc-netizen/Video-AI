import hashlib
import json
from pathlib import Path


def fingerprint(paths: list[Path], params: dict) -> str:
    items = []
    for path in paths:
        p = Path(path)
        stat = p.stat()
        items.append((str(p), stat.st_size, stat.st_mtime_ns))
    payload = json.dumps({"files": items, "params": params}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _path(work: Path, stage: str) -> Path:
    return Path(work) / ".kvai-cache" / f"{stage}.json"


def is_fresh(work: Path, stage: str, fp: str) -> bool:
    path = _path(work, stage)
    if not path.exists():
        return False
    try:
        return json.loads(path.read_text(encoding="utf-8"))["fingerprint"] == fp
    except (ValueError, KeyError, OSError):
        return False


def mark(work: Path, stage: str, fp: str) -> None:
    path = _path(work, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fingerprint": fp}, ensure_ascii=False), encoding="utf-8")
