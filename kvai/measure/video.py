import tempfile
import wave
from pathlib import Path

import numpy as np

from kvai import asr, media
from kvai.measure import audio, captions, color, faces, shots
from kvai.models import AudioStats, HookStats, VideoMetrics, Word
from kvai.text import norm, split_sentences, syllables

MEASURE_VERSION = "1"


def _wav_samples(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wav:
        rate, channels = wav.getframerate(), wav.getnchannels()
        data = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return data.reshape(-1, channels) if channels > 1 else data, rate


def _measure(src: Path, cfg, words: list[Word] | None, face_samples, work: Path,
             normalized: bool = False) -> VideoMetrics:
    work.mkdir(parents=True, exist_ok=True)
    normalized_src = Path(src) if normalized else media.normalize(src, work / "normalized.mp4", cfg.render.get("max_fps", 30))
    info = media.ffmpeg.probe(normalized_src)
    stream = next(s for s in info["streams"] if s.get("codec_type") == "video")
    duration = float(stream.get("duration", info["format"].get("duration", 0)))
    fps = float(stream.get("avg_frame_rate", "30/1").split("/")[0]) / max(1, float(stream.get("avg_frame_rate", "30/1").split("/")[1]))
    letterbox = media.cropdetect(normalized_src, duration)
    if words is None:
        model = cfg.asr.get("model")
        if not model:
            raise ValueError("Chưa cấu hình mô hình ASR trong kvai.toml [asr].model")
        wav = media.extract_audio(normalized_src, work / "speech.wav", sr=16000, mono=True)
        vocab_path = cfg.root / "assets" / "tu-dien.txt"
        vocab = asr.load_vocab(vocab_path) if vocab_path.is_file() else []
        words = asr.transcribe(wav, model, vocab, cfg)
    if face_samples is None:
        face_samples = faces.track(normalized_src, cfg)
    face_samples = faces.smooth(face_samples)
    shot_list = shots.detect(normalized_src, face_samples, duration, cfg)
    sentence_list = split_sentences(words, cfg.params.get("sentence_gap_s", 0.6))
    pauses = [max(0.0, b.start - a.end) for a, b in zip(sentence_list, sentence_list[1:])]
    spoken = sum(max(0.0, word.end - word.start) for word in words)
    rate = sum(syllables(word.text) for word in words) / spoken if spoken > 0 else None
    cuts = [shot.start for shot in shot_list[1:]]
    differences = []
    for cut, left, right in zip(cuts, shot_list, shot_list[1:]):
        if left.face_ratio is not None and right.face_ratio is not None:
            differences.append(abs(left.face_ratio - right.face_ratio) / max(left.face_ratio, 1e-9) >= cfg.params.get("face_jump_rel", 0.12))
    framing_ratio = sum(differences) / len(differences) if differences else None
    broll_ratio = sum(shot.end - shot.start for shot in shot_list if shot.face_ratio is None) / duration if duration else 0.0
    sample_frames = list(media.iter_frames(normalized_src, cfg.params.get("caption_sample_fps", 2), 720, crop=letterbox))
    detected = captions.detect_all(sample_frames)
    frame_h = letterbox.h if letterbox else int(stream["height"])
    cap, has_title = captions.analyze(sample_frames, words, frame_h, cfg.params.get("fixed_text_s", 3.0), detected=detected)
    graphic = captions.graphic_text(sample_frames, detected, frame_h,
                                    cfg.params.get("graphic_text_s", 1.0), cfg.params)
    wav = media.extract_audio(normalized_src, work / "measure_audio.wav", sr=48000)
    lufs, peak = audio.loudness(wav)
    samples, sr = _wav_samples(wav)
    offset = audio.music_offset_db(samples, sr, [(w.start, w.end) for w in words], cfg.params.get("music_floor_dbfs", -55))
    audio_stats = AudioStats(lufs=lufs, true_peak=peak, music_offset_db=offset)
    color_stats = color.signalstats(normalized_src, 0, duration, crop=letterbox)
    first_sentence = sentence_list[0].end - sentence_list[0].start if sentence_list else None
    caption_from_zero = bool(detected and detected[0][1])
    return VideoMetrics(duration=duration, fps=fps, width=media.display_size(stream)[0], height=media.display_size(stream)[1], shots=shot_list,
                        pauses=pauses, speech_rate=rate, cut_framing_change_ratio=framing_ratio, caption=cap,
                        color=color_stats, audio=audio_stats, broll_ratio=broll_ratio,
                        hook=HookStats(first_sentence_s=first_sentence, caption_from_zero=caption_from_zero, has_title=has_title),
                        text=graphic, letterbox=letterbox)


def measure_video(src: Path, cfg, words: list[Word] | None = None, faces: list | None = None,
                  work: Path | None = None, normalized: bool = False) -> VideoMetrics:
    if work is not None:
        return _measure(Path(src), cfg, words, faces, Path(work), normalized=normalized)
    with tempfile.TemporaryDirectory(prefix="kvai-measure-") as temp:
        return _measure(Path(src), cfg, words, faces, Path(temp), normalized=normalized)
