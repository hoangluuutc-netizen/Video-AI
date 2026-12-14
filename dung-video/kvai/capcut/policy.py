from dataclasses import dataclass, field


# Danh sách trắng các loại track Free/Pro chuẩn (không gọi tính năng tính AI Credits / trả phí thêm)
ALLOWED_TRACK_TYPES = frozenset({"video", "audio", "text"})

# Danh sách trắng các nhóm material được phép có dữ liệu
ALLOWED_NONEMPTY_MATERIAL_BUCKETS = frozenset({
    "videos",
    "audios",
    "texts",
    "speeds",
    "canvases",
    "sound_channel_mappings",
    "vocal_separations",
    "audio_fades",
    "material_animations",
})

# Các nhóm material phải luôn rỗng để khóa tuyệt đối AIGC / hiệu ứng đám mây / tính điểm tín dụng
FORBIDDEN_NONEMPTY_MATERIAL_BUCKETS = frozenset({
    "ai_translates",
    "digital_humans",
    "smart_crops",
    "video_effects",
    "effects",
    "stickers",
    "transitions",
    "audio_effects",
})

# Cờ trong draft_meta_info.json bắt buộc phải là False
FORBIDDEN_META_TRUE_FLAGS = (
    "cloud_draft_sync",
    "draft_has_unfinished_aigc_video_effect",
    "draft_is_ai_packaging_used",
    "draft_is_ai_shorts",
    "draft_is_ai_translate",
    "draft_is_ae_produce",
    "draft_is_pippit_draft",
    "draft_is_article_video_draft",
    "draft_is_web_article_video",
)

# Cờ trên từng material không được kích hoạt AI/Credits
FORBIDDEN_ITEM_TRUE_FLAGS = (
    "is_ai_generate_content",
    "is_aigc_filter",
    "is_ai_clone_tone",
    "is_ai_clone_tone_post",
    "is_from_intelligent_quality",
)


class ProPolicyViolationError(ValueError):
    """Ném lỗi khi bản nháp chứa trường hoặc hiệu ứng có nguy cơ tốn AI Credits / phí ngoài gói Pro."""


@dataclass
class ProPolicyReport:
    ok: bool
    violations: list[str] = field(default_factory=list)
    checked_tracks: int = 0
    checked_materials: int = 0
    credits_required: int = 0
    summary: str = "Đạt chuẩn CapCut Pro cục bộ — 0 tính năng AI Credits / trả phí thêm."

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "violations": list(self.violations),
            "checked_tracks": self.checked_tracks,
            "checked_materials": self.checked_materials,
            "credits_required": self.credits_required,
            "summary": self.summary,
        }


def _is_remote_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    low = value.strip().lower()
    return low.startswith("http://") or low.startswith("https://")


def audit_pro_only(draft_content: dict, draft_meta: dict) -> ProPolicyReport:
    """Kiểm duyệt toàn bộ JSON nháp CapCut để đảm bảo 100% chỉ dùng tính năng Free/Pro cục bộ (0 AI Credits)."""
    violations: list[str] = []

    for flag in FORBIDDEN_META_TRUE_FLAGS:
        if draft_meta.get(flag) is True:
            violations.append(f"draft_meta_info.{flag} phải là false (đang bật tính năng AI/Cloud)")

    for key in ("draft_cloud_purchase_info", "draft_cloud_capcut_purchase_info", "draft_cloud_videocut_purchase_info"):
        if str(draft_meta.get(key) or "").strip():
            violations.append(f"draft_meta_info.{key} không được chứa thông tin mua thêm")

    tracks = draft_content.get("tracks") or []
    for idx, track in enumerate(tracks):
        t_type = track.get("type")
        if t_type not in ALLOWED_TRACK_TYPES:
            violations.append(f"tracks[{idx}].type='{t_type}' không nằm trong danh sách trắng Pro cục bộ")
        for s_idx, seg in enumerate(track.get("segments") or []):
            if seg.get("enable_smart_color_adjust") is True:
                violations.append(f"tracks[{idx}].segments[{s_idx}] bật enable_smart_color_adjust (chặn AI)")
            if seg.get("enable_color_adjust_pro") is True:
                violations.append(f"tracks[{idx}].segments[{s_idx}] bật enable_color_adjust_pro")
            if str(seg.get("digital_human_template_group_id") or "").strip():
                violations.append(f"tracks[{idx}].segments[{s_idx}] gắn digital_human_template_group_id")

    materials = draft_content.get("materials") or {}
    checked_materials = 0
    for bucket, items in materials.items():
        if not isinstance(items, list):
            continue
        if items and bucket in FORBIDDEN_NONEMPTY_MATERIAL_BUCKETS:
            violations.append(f"materials.{bucket} có {len(items)} mục (nhóm bị khóa để tránh tính AI Credits)")
        elif items and bucket not in ALLOWED_NONEMPTY_MATERIAL_BUCKETS:
            violations.append(f"materials.{bucket} không nằm trong danh sách trắng được phép")

        for i, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            checked_materials += 1
            for flag in FORBIDDEN_ITEM_TRUE_FLAGS:
                if item.get(flag) is True:
                    violations.append(f"materials.{bucket}[{i}].{flag} = true (bị chặn)")
            aigc_audio = str(item.get("aigc_audio_type") or "none").strip().lower()
            if aigc_audio not in ("", "none"):
                violations.append(f"materials.{bucket}[{i}].aigc_audio_type='{aigc_audio}' (chặn giọng AI tính phí)")
            if str(item.get("aigc_history_id") or "").strip() or str(item.get("tts_task_id") or "").strip():
                violations.append(f"materials.{bucket}[{i}] chứa dấu vết tác vụ AIGC/TTS đám mây")
            if _is_remote_url(item.get("path")) or _is_remote_url(item.get("material_url")):
                violations.append(f"materials.{bucket}[{i}] dùng URL từ xa thay vì tệp cục bộ")

            algo = item.get("video_algorithm")
            if isinstance(algo, dict) and algo.get("algorithms"):
                violations.append(f"materials.{bucket}[{i}].video_algorithm.algorithms phải rỗng (chặn AI nâng cấp/tách nền)")

            matting = item.get("matting")
            if isinstance(matting, dict) and int(matting.get("flag") or 0) != 0:
                violations.append(f"materials.{bucket}[{i}].matting.flag != 0 (chặn AI tách nền tính phí)")

    ok = len(violations) == 0
    summary = (
        "Đạt chuẩn CapCut Pro cục bộ — 0 tính năng AI Credits / trả phí thêm."
        if ok
        else f"Vi phạm chính sách Pro-Only ({len(violations)} lỗi): " + "; ".join(violations[:3])
    )
    return ProPolicyReport(
        ok=ok,
        violations=violations,
        checked_tracks=len(tracks),
        checked_materials=checked_materials,
        credits_required=0,
        summary=summary,
    )


def assert_pro_only(draft_content: dict, draft_meta: dict) -> ProPolicyReport:
    report = audit_pro_only(draft_content, draft_meta)
    if not report.ok:
        raise ProPolicyViolationError(report.summary)
    return report
