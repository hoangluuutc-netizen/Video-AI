from __future__ import annotations

from pathlib import Path

from kvai.models import AudioPlan, MusicPlan, SfxHit, StyleDNA

_AUDIO_EXTENSIONS = {".wav", ".mp3"}


def _files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted((path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in _AUDIO_EXTENSIONS),
                  key=lambda path: path.name.casefold())


def plan(voice_wav: Path, dna: StyleDNA, music: str | None, music_dir: Path, fade_ms: int,
         sfx_cfg: dict, sfx_dir: Path, emphasis_out: list[float]) -> AudioPlan:
    music_plan = None
    music_files = _files(Path(music_dir))
    if dna.audio.has_music and music_files:
        chosen = Path(music) if music is not None else music_files[0]
        if not chosen.is_absolute():
            chosen = Path(music_dir) / chosen
        try:
            chosen.resolve().relative_to(Path(music_dir).resolve())
        except ValueError:
            chosen = music_files[0]
        if chosen.is_file() and chosen.suffix.lower() in _AUDIO_EXTENSIONS:
            gain = dna.audio.music_offset_db if dna.audio.music_offset_db is not None else 0.0
            music_plan = MusicPlan(path=str(chosen), gain_db=gain)
    effects = _files(Path(sfx_dir)) if sfx_cfg.get("sfx", False) else []
    hits = [SfxHit(t=float(t), path=str(effects[index % len(effects)]),
                   gain_db=float(sfx_cfg.get("sfx_gain_db", -10)))
             for index, t in enumerate(emphasis_out) if effects]
    return AudioPlan(voice_wav=str(voice_wav), fade_ms=int(fade_ms), lufs=dna.audio.lufs,
                     true_peak=-2.0, music=music_plan, sfx=hits)
