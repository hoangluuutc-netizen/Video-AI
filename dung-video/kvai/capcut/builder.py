from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import time
import uuid

from kvai.capcut.policy import ProPolicyReport, assert_pro_only
from kvai.capcut.spec import AudioClipSpec, CapCutSpec, RectSpec, TextClipSpec, VideoClipSpec

CAPCUT_SCHEMA_VERSION = 360000
CAPCUT_NEW_VERSION = "197.0.0"
CAPCUT_APP_VERSION = "10.0.0"
CAPCUT_APP_ID = 359289


@dataclass
class ExportResult:
    draft_id: str
    draft_name: str
    draft_dir: Path
    registered: bool
    duration_s: float
    policy_report: ProPolicyReport

    def to_dict(self) -> dict:
        return {
            "draft_id": self.draft_id,
            "draft_name": self.draft_name,
            "draft_dir": str(self.draft_dir),
            "registered": self.registered,
            "duration_s": round(self.duration_s, 3),
            "policy": self.policy_report.to_dict(),
        }


def _us(seconds: float) -> int:
    return max(0, int(round(float(seconds) * 1_000_000)))


def _posix_path(path: str | Path) -> str:
    return str(Path(path).resolve()).replace("\\", "/")


def _new_uuid() -> str:
    return str(uuid.uuid4()).upper()


def _hex_to_rgb01(hex_color: str | None, default: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> list[float]:
    if not hex_color:
        return list(default)
    s = hex_color.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return list(default)
    try:
        return [round(int(s[0:2], 16) / 255.0, 6), round(int(s[2:4], 16) / 255.0, 6), round(int(s[4:6], 16) / 255.0, 6)]
    except ValueError:
        return list(default)


def _safe_folder_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned[:80] or "KVAI-CapCut-Draft"


def default_capcut_drafts_dir() -> Path:
    override = os.environ.get("CAPCUT_DRAFTS_DIR", "").strip()
    if override:
        return Path(override)
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        return Path(local_app) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    return Path.home() / "AppData" / "Local" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"


def detect_capcut_status(drafts_dir: Path | None = None) -> dict:
    drafts = Path(drafts_dir) if drafts_dir is not None else default_capcut_drafts_dir()
    local_app = os.environ.get("LOCALAPPDATA", "")
    apps_dir = Path(local_app) / "CapCut" / "Apps" if local_app else None
    versions: list[str] = []
    if apps_dir and apps_dir.is_dir():
        for entry in apps_dir.iterdir():
            if entry.is_dir() and re.match(r"^\d+\.\d+", entry.name):
                versions.append(entry.name)
    versions.sort(key=lambda v: [int(p) if p.isdigit() else 0 for p in v.split(".")], reverse=True)
    draft_count = 0
    drafts_exists = False
    root_meta_exists = False
    try:
        drafts_exists = drafts.is_dir()
        if drafts_exists:
            draft_count = sum(1 for p in drafts.iterdir() if p.is_dir() and (p / "draft_content.json").is_file())
            root_meta_exists = (drafts / "root_meta_info.json").is_file()
    except OSError:
        drafts_exists = False
    return {
        "installed": bool(versions) or drafts_exists,
        "version": versions[0] if versions else None,
        "versions": versions,
        "drafts_dir": str(drafts),
        "drafts_exists": drafts_exists,
        "root_meta_exists": root_meta_exists,
        "draft_count": draft_count,
        "pro_only_policy": "Chỉ dùng tính năng Free/Pro cục bộ (0 AI Credits / không gọi tính năng trả phí thêm).",
    }


def compute_crop_transform(
    crop: RectSpec,
    src_w: int,
    src_h: int,
    canvas_w: int,
    canvas_h: int,
) -> tuple[float, float, float]:
    """Đổi hình chữ nhật crop (pixel nguồn) sang (scale, transform_x, transform_y) chuẩn tọa độ CapCut."""
    sw = max(1, int(src_w))
    sh = max(1, int(src_h))
    cw = max(1, int(canvas_w))
    ch = max(1, int(canvas_h))
    fit_scale = min(cw / sw, ch / sh)
    rect_w = max(1, crop.w)
    rect_h = max(1, crop.h)
    scale = max(cw / (rect_w * fit_scale), ch / (rect_h * fit_scale))
    rcx = crop.x + rect_w / 2.0
    rcy = crop.y + rect_h / 2.0
    dx = rcx - sw / 2.0
    dy = rcy - sh / 2.0
    shift_x_px = -dx * fit_scale * scale
    shift_y_px = dy * fit_scale * scale
    tx = shift_x_px / (cw / 2.0)
    ty = shift_y_px / (ch / 2.0)
    return round(scale, 6), round(tx, 6), round(ty, 6)


def _kf_point(time_offset_us: int, value: float) -> dict:
    return {
        "curveType": "Line",
        "graphID": "",
        "id": _new_uuid(),
        "left_control": {"x": 0.0, "y": 0.0},
        "right_control": {"x": 0.0, "y": 0.0},
        "string_value": "",
        "time_offset": int(time_offset_us),
        "values": [round(float(value), 6)],
    }


def _build_keyframes(
    start_vals: tuple[float, float, float],
    end_vals: tuple[float, float, float],
    duration_us: int,
) -> list[dict]:
    s0, tx0, ty0 = start_vals
    s1, tx1, ty1 = end_vals
    if abs(s1 - s0) < 1e-4 and abs(tx1 - tx0) < 1e-4 and abs(ty1 - ty0) < 1e-4:
        return []
    specs = [
        ("KFTypeScaleX", s0, s1),
        ("KFTypeScaleY", s0, s1),
        ("KFTypePositionX", tx0, tx1),
        ("KFTypePositionY", ty0, ty1),
    ]
    result = []
    for prop, v0, v1 in specs:
        if abs(v1 - v0) < 1e-4 and prop.startswith("KFTypePosition"):
            continue
        result.append({
            "id": _new_uuid(),
            "keyframe_list": [_kf_point(0, v0), _kf_point(duration_us, v1)],
            "material_id": "",
            "property_type": prop,
        })
    return result


def _empty_materials() -> dict:
    return {
        "ai_translates": [],
        "audio_balances": [],
        "audio_effects": [],
        "audio_fades": [],
        "audio_track_indexes": [],
        "audios": [],
        "beats": [],
        "canvases": [],
        "chromas": [],
        "color_curves": [],
        "digital_humans": [],
        "drafts": [],
        "effects": [],
        "flowers": [],
        "green_screens": [],
        "handwrites": [],
        "hsl": [],
        "images": [],
        "log_color_wheels": [],
        "loudnesses": [],
        "manual_deformations": [],
        "masks": [],
        "material_animations": [],
        "material_colors": [],
        "multi_language_refs": [],
        "placeholders": [],
        "plugin_effects": [],
        "primary_color_wheels": [],
        "realtime_denoises": [],
        "shapes": [],
        "smart_crops": [],
        "smart_relights": [],
        "sound_channel_mappings": [],
        "speeds": [],
        "stickers": [],
        "tail_leaders": [],
        "text_templates": [],
        "texts": [],
        "time_marks": [],
        "transitions": [],
        "video_effects": [],
        "video_trackings": [],
        "videos": [],
        "vocal_beautifys": [],
        "vocal_separations": [],
    }


def _video_material(clip: VideoClipSpec, mat_id: str, duration_us: int) -> dict:
    abs_path = _posix_path(clip.path)
    mat_name = clip.name or Path(clip.path).name
    return {
        "id": mat_id,
        "local_material_id": mat_id.lower(),
        "material_id": "",
        "material_name": mat_name,
        "material_url": "",
        "media_path": "",
        "path": abs_path,
        "type": clip.kind,
        "category_id": "",
        "category_name": "local",
        "check_flag": 62978047,
        "crop": {
            "lower_left_x": 0.0,
            "lower_left_y": 1.0,
            "lower_right_x": 1.0,
            "lower_right_y": 1.0,
            "upper_left_x": 0.0,
            "upper_left_y": 0.0,
            "upper_right_x": 1.0,
            "upper_right_y": 0.0,
        },
        "crop_ratio": "free",
        "crop_scale": 1.0,
        "duration": duration_us,
        "extra_type_option": 0,
        "formula_id": "",
        "has_audio": clip.kind == "video",
        "height": int(clip.src_height),
        "width": int(clip.src_width),
        "intensifies_audio_path": "",
        "intensifies_path": "",
        "is_ai_generate_content": False,
        "is_copyright": False,
        "is_text_edit_overdub": False,
        "is_unified_beauty_mode": False,
        "matting": {
            "custom_matting_id": "",
            "enable_matting_stroke": False,
            "expansion": 0,
            "feather": 0,
            "flag": 0,
            "has_use_quick_brush": False,
            "has_use_quick_eraser": False,
            "interactiveTime": [],
            "is_clould": False,
            "mask_video_path": "",
            "path": "",
            "reverse": False,
            "strokes": [],
            "usage": "",
        },
        "reverse_intensifies_path": "",
        "reverse_path": "",
        "source": 0,
        "source_platform": 0,
        "stable": {"matrix_path": "", "stable_level": 0, "time_range": {"duration": 0, "start": 0}},
        "video_algorithm": {
            "algorithms": [],
            "gameplay_configs": [],
            "path": "",
            "time_range": None,
        },
    }


def _audio_material(clip: AudioClipSpec, mat_id: str, duration_us: int) -> dict:
    abs_path = _posix_path(clip.path)
    mat_name = clip.name or Path(clip.path).name
    return {
        "id": mat_id,
        "local_material_id": mat_id.lower(),
        "name": mat_name,
        "path": abs_path,
        "type": "extract_music",
        "category_id": "",
        "category_name": "local",
        "check_flag": 1,
        "duration": duration_us,
        "effect_id": "",
        "formula_id": "",
        "intensifies_path": "",
        "is_ai_clone_tone": False,
        "is_ai_clone_tone_post": False,
        "is_ai_generate_content": False,
        "is_text_edit_overdub": False,
        "is_ugc": False,
        "aigc_audio_type": "none",
        "aigc_audio_generate_info": None,
        "aigc_history_id": "",
        "aigc_item_id": "",
        "music_id": "",
        "resource_id": "",
        "source_platform": 0,
        "text_id": "",
        "tone_type": "",
        "tts_task_id": "",
        "wave_points": [],
    }


def _text_material(clip: TextClipSpec, mat_id: str) -> dict:
    full_text = clip.text
    default_rgb = _hex_to_rgb01(clip.color, (1.0, 1.0, 1.0))
    stroke_list = []
    if clip.stroke_color and clip.stroke_width > 0:
        stroke_list = [{
            "content": {"solid": {"alpha": 1.0, "color": _hex_to_rgb01(clip.stroke_color, (0.0, 0.0, 0.0))}},
            "width": round(float(clip.stroke_width), 4),
        }]
    shadow_list = []
    if clip.shadow:
        shadow_list = [{
            "alpha": 0.65,
            "angle": -45.0,
            "content": {"solid": {"color": [0.0, 0.0, 0.0]}},
            "diffuse": 0.15,
            "distance": 4.0,
            "feather": 0.15,
        }]

    styles: list[dict] = []
    if clip.spans:
        cursor = 0
        rebuilt_parts: list[str] = []
        for span in clip.spans:
            if not span.text:
                continue
            start = cursor
            end = cursor + len(span.text)
            cursor = end
            rebuilt_parts.append(span.text)
            style_obj = {
                "bold": bool(span.bold),
                "fill": {
                    "alpha": 1.0,
                    "content": {
                        "render_type": "solid",
                        "solid": {"alpha": 1.0, "color": _hex_to_rgb01(span.color, tuple(default_rgb))},
                    },
                },
                "font": {"id": "", "path": ""},
                "range": [start, end],
                "size": round(float(clip.font_size), 2),
            }
            if stroke_list:
                style_obj["strokes"] = stroke_list
            if shadow_list:
                style_obj["shadows"] = shadow_list
            styles.append(style_obj)
        if rebuilt_parts:
            full_text = "".join(rebuilt_parts)

    if not styles:
        style_obj = {
            "bold": True,
            "fill": {
                "alpha": 1.0,
                "content": {"render_type": "solid", "solid": {"alpha": 1.0, "color": default_rgb}},
            },
            "font": {"id": "", "path": ""},
            "range": [0, len(full_text)],
            "size": round(float(clip.font_size), 2),
        }
        if stroke_list:
            style_obj["strokes"] = stroke_list
        if shadow_list:
            style_obj["shadows"] = shadow_list
        styles = [style_obj]

    content_json = json.dumps({"styles": styles, "text": full_text}, ensure_ascii=False)
    has_box = bool(clip.box_color)
    return {
        "id": mat_id,
        "type": clip.kind,
        "add_type": 2 if clip.kind == "subtitle" else 0,
        "alignment": 1,
        "background_alpha": round(float(clip.box_alpha), 3) if has_box else 1.0,
        "background_color": clip.box_color or "",
        "background_height": 0.14,
        "background_horizontal_offset": 0.0,
        "background_round_radius": 0.12 if has_box else 0.0,
        "background_style": 1 if has_box else 0,
        "background_vertical_offset": 0.0,
        "background_width": 0.14,
        "bold_width": 0.0,
        "border_alpha": 1.0,
        "border_color": clip.stroke_color or "",
        "border_width": round(float(clip.stroke_width), 4) if clip.stroke_color else 0.0,
        "check_flag": 7,
        "content": content_json,
        "font_category_id": "",
        "font_category_name": "",
        "font_id": "",
        "font_name": "",
        "font_path": "",
        "font_resource_id": "",
        "font_size": round(float(clip.font_size), 2),
        "font_source_platform": 0,
        "font_title": "none",
        "global_alpha": 1.0,
        "has_shadow": bool(clip.shadow),
        "is_ai_generate_content": False,
        "is_rich_text": False,
        "italic_degree": 0,
        "layer_weight": 1,
        "letter_spacing": 0.0,
        "line_feed": 1,
        "line_max_width": 0.86,
        "line_spacing": 0.02,
        "name": "",
        "shadow_alpha": 0.65 if clip.shadow else 0.0,
        "shadow_angle": -45.0,
        "shadow_distance": 4.0,
        "shadow_point": {"x": 0.6363961, "y": -0.6363961},
        "shadow_smoothing": 0.15,
        "text_alpha": 1.0,
        "text_color": clip.color,
        "text_size": 30,
        "underline": False,
    }


def _common_refs(materials: dict, with_canvas: bool = False, fade_in_ms: int = 0, fade_out_ms: int = 0) -> list[str]:
    refs: list[str] = []
    speed_id = _new_uuid()
    materials["speeds"].append({"curve_speed": None, "id": speed_id, "mode": 0, "speed": 1.0, "type": "speed"})
    refs.append(speed_id)
    if with_canvas:
        canvas_id = _new_uuid()
        materials["canvases"].append({
            "album_image": "",
            "blur": 0.0,
            "color": "",
            "id": canvas_id,
            "image": "",
            "image_id": "",
            "image_name": "",
            "source_platform": 0,
            "team_id": "",
            "type": "canvas_color",
        })
        refs.append(canvas_id)
    scm_id = _new_uuid()
    materials["sound_channel_mappings"].append({
        "audio_channel_mapping": 0,
        "id": scm_id,
        "is_config_open": False,
        "type": "",
    })
    refs.append(scm_id)
    vs_id = _new_uuid()
    materials["vocal_separations"].append({
        "choice": 0,
        "id": vs_id,
        "production_path": "",
        "removed_sounds": [],
        "time_range": None,
        "type": "vocal_separation",
    })
    refs.append(vs_id)
    if fade_in_ms > 0 or fade_out_ms > 0:
        fade_id = _new_uuid()
        materials["audio_fades"].append({
            "fade_in_duration": int(fade_in_ms) * 1000,
            "fade_out_duration": int(fade_out_ms) * 1000,
            "fade_type": 0,
            "id": fade_id,
            "type": "audio_fade",
        })
        refs.append(fade_id)
    return refs


def build_draft_payloads(
    spec: CapCutSpec,
    draft_folder: Path,
    draft_root: Path,
    draft_id: str | None = None,
) -> tuple[dict, dict, dict, ProPolicyReport]:
    """Dựng toàn bộ JSON nháp CapCut 10.0 và chạy kiểm duyệt bắt buộc Pro-Only."""
    did = (draft_id or _new_uuid()).upper()
    now_us = int(time.time() * 1_000_000)
    materials = _empty_materials()
    tracks: list[dict] = []
    meta_video_entries: list[dict] = []
    meta_audio_entries: list[dict] = []
    total_size_bytes = 0
    max_end_us = 0

    # --- Video & Overlay tracks ---
    video_tracks_map: dict[int, list[VideoClipSpec]] = {}
    for clip in spec.videos:
        video_tracks_map.setdefault(clip.track, []).append(clip)

    for track_idx in sorted(video_tracks_map.keys()):
        clips = sorted(video_tracks_map[track_idx], key=lambda c: c.out_start)
        segments: list[dict] = []
        for clip in clips:
            out_start_us = _us(clip.out_start)
            out_end_us = _us(clip.out_end)
            dur_us = max(1, out_end_us - out_start_us)
            src_start_us = _us(clip.src_start) if clip.kind == "video" else 0
            src_dur_us = _us(clip.src_duration) if clip.src_duration else max(dur_us + src_start_us, dur_us)
            max_end_us = max(max_end_us, out_end_us)

            mat_id = _new_uuid()
            materials["videos"].append(_video_material(clip, mat_id, src_dur_us))
            try:
                file_size = Path(clip.path).stat().st_size if Path(clip.path).is_file() else 0
            except OSError:
                file_size = 0
            total_size_bytes += file_size
            meta_video_entries.append({
                "create_time": int(time.time()),
                "duration": src_dur_us,
                "extra_info": clip.name or Path(clip.path).name,
                "file_Path": _posix_path(clip.path),
                "height": int(clip.src_height),
                "id": mat_id.lower(),
                "import_time": int(time.time()),
                "import_time_ms": int(time.time() * 1000),
                "metetype": "photo" if clip.kind == "photo" else "video",
                "roughcut_time_range": {"duration": src_dur_us, "start": 0},
                "sub_time_range": {"duration": -1, "start": -1},
                "type": 0,
                "width": int(clip.src_width),
            })

            keyframes: list[dict] = []
            if clip.scale_x is not None or clip.pos_x is not None or clip.pos_y is not None:
                sx = float(clip.scale_x if clip.scale_x is not None else 1.0)
                sy = float(clip.scale_y if clip.scale_y is not None else sx)
                tx = float(clip.pos_x if clip.pos_x is not None else 0.0)
                ty = float(clip.pos_y if clip.pos_y is not None else 0.0)
            elif clip.crop is not None:
                s0, tx, ty = compute_crop_transform(clip.crop, clip.src_width, clip.src_height, spec.width, spec.height)
                sx = sy = s0
                if clip.crop_end is not None:
                    s1, tx1, ty1 = compute_crop_transform(
                        clip.crop_end, clip.src_width, clip.src_height, spec.width, spec.height
                    )
                    keyframes = _build_keyframes((s0, tx, ty), (s1, tx1, ty1), dur_us)
            else:
                sx = sy = 1.0
                tx = ty = 0.0

            refs = _common_refs(materials, with_canvas=True)
            vol = max(0.0, min(2.0, float(clip.volume)))
            segments.append({
                "caption_info": None,
                "cartoon": False,
                "clip": {
                    "alpha": max(0.0, min(1.0, float(clip.alpha))),
                    "flip": {"horizontal": False, "vertical": False},
                    "rotation": 0.0,
                    "rotation3d": [],
                    "scale": {"x": round(sx, 6), "y": round(sy, 6)},
                    "transform": {"x": round(tx, 6), "y": round(ty, 6)},
                },
                "color_correct_alg_result": "",
                "common_keyframes": keyframes,
                "desc": "",
                "digital_human_template_group_id": "",
                "enable_adjust": True,
                "enable_adjust_mask": False,
                "enable_color_adjust_pro": False,
                "enable_color_correct_adjust": False,
                "enable_color_curves": True,
                "enable_color_match_adjust": False,
                "enable_color_wheels": True,
                "enable_hsl": False,
                "enable_hsl_curves": True,
                "enable_lut": True,
                "enable_mask_shadow": False,
                "enable_mask_stroke": False,
                "enable_smart_color_adjust": False,
                "enable_video_mask": True,
                "extra_material_refs": refs,
                "group_id": "",
                "hdr_settings": {"intensity": 1.0, "mode": 1, "nits": 1000},
                "hdr_vivid_settings": None,
                "id": _new_uuid(),
                "intensifies_audio": False,
                "is_loop": False,
                "is_placeholder": False,
                "is_tone_modify": False,
                "keyframe_refs": [],
                "last_nonzero_volume": vol if vol > 0 else 1.0,
                "material_id": mat_id,
                "raw_segment_id": "",
                "render_index": track_idx,
                "render_timerange": {"duration": 0, "start": 0},
                "responsive_layout": {
                    "enable": False,
                    "horizontal_pos_layout": 0,
                    "size_layout": 0,
                    "target_follow": "",
                    "vertical_pos_layout": 0,
                },
                "reverse": False,
                "segment_color_tag": "",
                "source": "segmentsourcenormal",
                "source_timerange": {"duration": dur_us, "start": src_start_us},
                "speed": 1.0,
                "state": 0,
                "target_timerange": {"duration": dur_us, "start": out_start_us},
                "template_id": "",
                "template_scene": "default",
                "track_attribute": 0,
                "track_render_index": track_idx,
                "uniform_scale": {"on": True, "value": 1.0},
                "visible": True,
                "volume": vol,
            })

        tracks.append({
            "attribute": 0,
            "flag": 0,
            "id": _new_uuid(),
            "is_default_name": True,
            "name": "",
            "segments": segments,
            "type": "video",
        })

    # --- Text tracks (phụ đề, tiêu đề, nhãn, giá/CTA) ---
    text_tracks_map: dict[int, list[TextClipSpec]] = {}
    for tclip in spec.texts:
        if tclip.text.strip():
            text_tracks_map.setdefault(tclip.track, []).append(tclip)

    for track_idx in sorted(text_tracks_map.keys()):
        tclips = sorted(text_tracks_map[track_idx], key=lambda c: c.out_start)
        segments = []
        for tclip in tclips:
            out_start_us = _us(tclip.out_start)
            out_end_us = _us(tclip.out_end)
            dur_us = max(1, out_end_us - out_start_us)
            max_end_us = max(max_end_us, out_end_us)

            mat_id = _new_uuid()
            materials["texts"].append(_text_material(tclip, mat_id))
            anim_id = _new_uuid()
            materials["material_animations"].append({"animations": [], "id": anim_id, "type": "sticker_animation"})

            cx = tclip.x_center_px if tclip.x_center_px is not None else spec.width / 2.0
            tx = (cx - spec.width / 2.0) / (spec.width / 2.0)
            ty = (spec.height / 2.0 - tclip.y_center_px) / (spec.height / 2.0)

            segments.append({
                "caption_info": None,
                "cartoon": False,
                "clip": {
                    "alpha": 1.0,
                    "flip": {"horizontal": False, "vertical": False},
                    "rotation": 0.0,
                    "rotation3d": [],
                    "scale": {"x": 1.0, "y": 1.0},
                    "transform": {"x": round(tx, 6), "y": round(ty, 6)},
                },
                "common_keyframes": [],
                "desc": "",
                "digital_human_template_group_id": "",
                "enable_adjust": False,
                "enable_color_adjust_pro": False,
                "enable_smart_color_adjust": False,
                "extra_material_refs": [anim_id],
                "group_id": "",
                "id": _new_uuid(),
                "intensifies_audio": False,
                "is_placeholder": False,
                "keyframe_refs": [],
                "last_nonzero_volume": 1.0,
                "material_id": mat_id,
                "render_index": 14000 + track_idx,
                "render_timerange": {"duration": 0, "start": 0},
                "reverse": False,
                "source": "segmentsourcenormal",
                "source_timerange": None,
                "speed": 1.0,
                "state": 0,
                "target_timerange": {"duration": dur_us, "start": out_start_us},
                "template_id": "",
                "template_scene": "default",
                "track_attribute": 0,
                "track_render_index": track_idx,
                "uniform_scale": {"on": True, "value": 1.0},
                "visible": True,
                "volume": 1.0,
            })

        tracks.append({
            "attribute": 0,
            "flag": 1,
            "id": _new_uuid(),
            "is_default_name": True,
            "name": "",
            "segments": segments,
            "type": "text",
        })

    # --- Audio tracks (giọng nói riêng, nhạc nền riêng, SFX cục bộ) ---
    audio_tracks_map: dict[int, list[AudioClipSpec]] = {}
    for aclip in spec.audios:
        audio_tracks_map.setdefault(aclip.track, []).append(aclip)

    for track_idx in sorted(audio_tracks_map.keys()):
        aclips = sorted(audio_tracks_map[track_idx], key=lambda c: c.out_start)
        segments = []
        for aclip in aclips:
            out_start_us = _us(aclip.out_start)
            out_end_us = _us(aclip.out_end)
            dur_us = max(1, out_end_us - out_start_us)
            src_start_us = _us(aclip.src_start)
            src_dur_us = _us(aclip.src_duration) if aclip.src_duration else max(dur_us + src_start_us, dur_us)
            max_end_us = max(max_end_us, out_end_us)

            mat_id = _new_uuid()
            materials["audios"].append(_audio_material(aclip, mat_id, src_dur_us))
            try:
                file_size = Path(aclip.path).stat().st_size if Path(aclip.path).is_file() else 0
            except OSError:
                file_size = 0
            total_size_bytes += file_size
            meta_audio_entries.append({
                "create_time": int(time.time()),
                "duration": src_dur_us,
                "extra_info": aclip.name or Path(aclip.path).name,
                "file_Path": _posix_path(aclip.path),
                "height": 0,
                "id": mat_id.lower(),
                "import_time": int(time.time()),
                "import_time_ms": int(time.time() * 1000),
                "metetype": "music",
                "roughcut_time_range": {"duration": src_dur_us, "start": 0},
                "sub_time_range": {"duration": -1, "start": -1},
                "type": 0,
                "width": 0,
            })

            refs = _common_refs(
                materials,
                with_canvas=False,
                fade_in_ms=aclip.fade_in_ms,
                fade_out_ms=aclip.fade_out_ms,
            )
            vol = max(0.0, min(2.0, float(aclip.volume)))
            segments.append({
                "caption_info": None,
                "cartoon": False,
                "clip": None,
                "common_keyframes": [],
                "desc": "",
                "digital_human_template_group_id": "",
                "enable_adjust": False,
                "enable_color_adjust_pro": False,
                "enable_smart_color_adjust": False,
                "extra_material_refs": refs,
                "group_id": "",
                "id": _new_uuid(),
                "intensifies_audio": False,
                "is_loop": False,
                "is_placeholder": False,
                "is_tone_modify": False,
                "keyframe_refs": [],
                "last_nonzero_volume": vol if vol > 0 else 1.0,
                "material_id": mat_id,
                "render_index": 0,
                "render_timerange": {"duration": 0, "start": 0},
                "reverse": False,
                "source": "segmentsourcenormal",
                "source_timerange": {"duration": dur_us, "start": src_start_us},
                "speed": 1.0,
                "state": 0,
                "target_timerange": {"duration": dur_us, "start": out_start_us},
                "template_id": "",
                "template_scene": "default",
                "track_attribute": 0,
                "track_render_index": track_idx,
                "visible": True,
                "volume": vol,
            })

        tracks.append({
            "attribute": 0,
            "flag": 0,
            "id": _new_uuid(),
            "is_default_name": True,
            "name": "",
            "segments": segments,
            "type": "audio",
        })

    platform = {
        "app_id": CAPCUT_APP_ID,
        "app_source": "cc",
        "app_version": CAPCUT_APP_VERSION,
        "device_id": "",
        "hard_disk_id": "",
        "mac_address": "",
        "os": "windows",
        "os_version": "10.0.26300",
    }

    draft_content = {
        "canvas_config": {
            "background": None,
            "height": int(spec.height),
            "ratio": "original",
            "width": int(spec.width),
        },
        "color_space": 0,
        "config": {
            "adjust_max_index": 1,
            "attachment_info": [],
            "combination_max_index": 1,
            "export_range": None,
            "extract_audio_last_index": 1,
            "lyrics_recognition_id": "",
            "lyrics_sync": True,
            "lyrics_taskinfo": [],
            "maintrack_adsorb": True,
            "material_save_mode": 0,
            "multi_language_current": "none",
            "multi_language_list": [],
            "multi_language_main": "none",
            "multi_language_mode": "none",
            "original_sound_last_index": 1,
            "record_audio_last_index": 1,
            "sticker_max_index": 1,
            "subtitle_keywords_config": None,
            "subtitle_recognition_id": "",
            "subtitle_sync": True,
            "subtitle_taskinfo": [],
            "system_font_list": [],
            "video_mute": False,
            "voice_change_sync": False,
            "zoom_info_params": None,
        },
        "cover": None,
        "create_time": 0,
        "draft_type": "video",
        "duration": max_end_us,
        "extra_info": None,
        "fps": float(spec.fps),
        "free_render_index_mode_on": False,
        "function_assistant_info": {
            "audio_noise_segid_list": [],
            "auto_adjust": False,
            "auto_adjust_fixed": False,
            "auto_caption": False,
            "color_correction": False,
            "enhance_quality": False,
            "smart_rec_applied": False,
        },
        "group_container": None,
        "id": did,
        "is_drop_frame_timecode": False,
        "keyframe_graph_list": [],
        "keyframes": {
            "adjusts": [],
            "audios": [],
            "effects": [],
            "filters": [],
            "handwrites": [],
            "stickers": [],
            "texts": [],
            "videos": [],
        },
        "last_modified_platform": platform,
        "lyrics_effects": [],
        "materials": materials,
        "mixed_track_mode_on": False,
        "mutable_config": None,
        "name": spec.name,
        "new_version": CAPCUT_NEW_VERSION,
        "path": "",
        "platform": platform,
        "relationships": [],
        "render_index_track_mode_on": True,
        "retouch_cover": None,
        "smart_ads_info": {"draft_url": "", "page_from": "", "routine": ""},
        "source": "default",
        "static_cover_image_path": "",
        "time_marks": None,
        "tracks": tracks,
        "uneven_animation_template_info": {
            "composition": "",
            "content": "",
            "order": "",
            "sub_template_info_list": [],
        },
        "update_time": 0,
        "version": CAPCUT_SCHEMA_VERSION,
    }

    fold_posix = _posix_path(draft_folder)
    root_posix = _posix_path(draft_root)
    json_file_posix = f"{fold_posix}/draft_content.json"
    cover_posix = f"{fold_posix}/draft_cover.jpg"

    draft_meta = {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "cloud_package_completed_time": "",
        "draft_cloud_capcut_purchase_info": "",
        "draft_cloud_last_action_download": False,
        "draft_cloud_package_type": "",
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": "draft_cover.jpg",
        "draft_deeplink_url": "",
        "draft_enterprise_info": {"draft_enterprise_extra": "", "draft_enterprise_id": "", "draft_enterprise_name": ""},
        "draft_fold_path": fold_posix,
        "draft_has_unfinished_aigc_video_effect": False,
        "draft_id": did,
        "draft_is_ae_produce": False,
        "draft_is_ai_packaging_used": False,
        "draft_is_ai_shorts": False,
        "draft_is_ai_translate": False,
        "draft_is_article_video_draft": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_from_deeplink": "false",
        "draft_is_infinite_canvas_draft": False,
        "draft_is_invisible": False,
        "draft_is_pippit_draft": False,
        "draft_is_web_article_video": False,
        "draft_materials": [
            {"type": 0, "value": meta_video_entries},
            {"type": 1, "value": []},
            {"type": 2, "value": []},
            {"type": 3, "value": []},
            {"type": 6, "value": []},
            {"type": 7, "value": []},
            {"type": 8, "value": meta_audio_entries},
        ],
        "draft_materials_copied_info": [],
        "draft_name": spec.name,
        "draft_need_rename_folder": False,
        "draft_new_version": "",
        "draft_removable_storage_device": "",
        "draft_root_path": root_posix,
        "draft_segment_extra_info": [],
        "draft_timeline_materials_size_": total_size_bytes,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "",
        "pippit_extra_info": "",
        "pippit_id": "",
        "pippit_user_name": "",
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": max_end_us,
    }

    root_entry = {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": cover_posix,
        "draft_fold_path": fold_posix,
        "draft_id": did,
        "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_infinite_canvas_draft": False,
        "draft_is_invisible": False,
        "draft_is_pippit_draft": False,
        "draft_is_web_article_video": False,
        "draft_json_file": json_file_posix,
        "draft_name": spec.name,
        "draft_new_version": "",
        "draft_root_path": root_posix,
        "draft_timeline_materials_size": total_size_bytes,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "",
        "pippit_extra_info": "",
        "pippit_id": "",
        "pippit_user_name": "",
        "streaming_edit_draft_ready": True,
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": max_end_us,
    }

    report = assert_pro_only(draft_content, draft_meta)
    return draft_content, draft_meta, root_entry, report


def _write_json_atomic(path: Path, payload: dict) -> None:
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def _register_in_root_meta(drafts_root: Path, entry: dict) -> bool:
    rmi_path = drafts_root / "root_meta_info.json"
    if rmi_path.is_file():
        shutil.copy2(rmi_path, drafts_root / "root_meta_info.json.bak")
        data = json.loads(rmi_path.read_text(encoding="utf-8"))
    else:
        data = {"all_draft_store": [], "draft_ids": 0, "root_path": _posix_path(drafts_root)}

    store = list(data.get("all_draft_store") or [])
    fold_key = entry["draft_fold_path"].lower()
    store = [item for item in store if str(item.get("draft_fold_path", "")).lower() != fold_key]
    store.insert(0, entry)
    data["all_draft_store"] = store
    if isinstance(data.get("draft_ids"), int):
        data["draft_ids"] = max(data["draft_ids"] + 1, len(store))
    else:
        data["draft_ids"] = len(store)
    if not data.get("root_path"):
        data["root_path"] = _posix_path(drafts_root)
    _write_json_atomic(rmi_path, data)
    return True


def export_draft(
    spec: CapCutSpec,
    drafts_root: Path | None = None,
    register: bool = True,
    overwrite: bool = False,
) -> ExportResult:
    """Xuất bản nháp CapCut 10.0 hợp lệ (đã qua kiểm duyệt Pro-Only 0 AI Credits)."""
    root = Path(drafts_root) if drafts_root is not None else default_capcut_drafts_dir()
    root.mkdir(parents=True, exist_ok=True)

    base_name = _safe_folder_name(spec.name)
    draft_dir = root / base_name
    if draft_dir.exists() and not overwrite:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        draft_dir = root / f"{base_name}-{stamp}"
        counter = 1
        while draft_dir.exists():
            draft_dir = root / f"{base_name}-{stamp}-{counter}"
            counter += 1

    draft_content, draft_meta, root_entry, report = build_draft_payloads(spec, draft_dir, root)

    draft_dir.mkdir(parents=True, exist_ok=True)
    (draft_dir / "Resources").mkdir(exist_ok=True)
    (draft_dir / "Timelines").mkdir(exist_ok=True)

    _write_json_atomic(draft_dir / "draft_content.json", draft_content)
    _write_json_atomic(draft_dir / "draft_meta_info.json", draft_meta)
    _write_json_atomic(
        draft_dir / "draft_agency_config.json",
        {
            "is_auto_agency_enabled": False,
            "is_auto_agency_popup": False,
            "is_single_agency_mode": False,
            "marterials": None,
            "use_converter": False,
            "video_resolution": 720,
        },
    )
    _write_json_atomic(
        draft_dir / "draft_virtual_store.json",
        {
            "draft_materials": [],
            "draft_virtual_store": [
                {"type": 0, "value": []},
                {"type": 1, "value": []},
                {"type": 2, "value": []},
            ],
        },
    )
    _write_json_atomic(draft_dir / "key_value.json", {})
    _write_json_atomic(draft_dir / "timeline_layout.json", {"dockItems": [], "layoutState": 0})
    (draft_dir / "draft_settings").write_text(
        f"[General]\ndraft_create_time={int(time.time())}\ndraft_last_edit_time={int(time.time())}\n",
        encoding="utf-8",
    )

    registered = _register_in_root_meta(root, root_entry) if register else False
    return ExportResult(
        draft_id=draft_content["id"],
        draft_name=spec.name,
        draft_dir=draft_dir,
        registered=registered,
        duration_s=draft_content["duration"] / 1_000_000.0,
        policy_report=report,
    )
