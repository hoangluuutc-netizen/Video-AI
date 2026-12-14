import json
from pathlib import Path
import pytest

from kvai import cli
from kvai.capcut import (
    CapCutSpec,
    ProPolicyViolationError,
    RectSpec,
    assert_pro_only,
    audit_pro_only,
    build_draft_payloads,
    export_draft,
    timeline_to_capcut_spec,
)
from kvai.capcut.builder import CAPCUT_NEW_VERSION, CAPCUT_SCHEMA_VERSION, compute_crop_transform
from kvai.models import (
    AudioPlan,
    Band,
    BrollOverlay,
    CaptionEvent,
    CaptionStyle,
    ColorParams,
    LabelEvent,
    MusicPlan,
    Rect,
    Segment,
    TextStyle,
    Timeline,
    TitleEvent,
    Token,
)


def _sample_timeline(work: Path) -> Timeline:
    src = work / "source.mp4"
    voice = work / "voice.wav"
    broll_vid = work / "broll-sp.mp4"
    broll_img = work / "anh-sp.png"
    music = work / "bgm.mp3"
    for p in (src, voice, broll_vid, broll_img, music):
        p.write_bytes(b"fake-media-bytes")

    band = Band(p25=0.5, median=0.6, p75=0.7)
    return Timeline(
        fps=30,
        width=1080,
        height=1920,
        source=str(src),
        segments=[
            Segment(
                src_start=0.5,
                src_end=3.5,
                crop=Rect(x=0, y=0, w=1080, h=1920),
                crop_end=Rect(x=54, y=96, w=972, h=1728),
            ),
            Segment(
                src_start=4.0,
                src_end=7.0,
                crop=Rect(x=40, y=80, w=1000, h=1778),
            ),
        ],
        captions=[
            CaptionEvent(
                start=0.0,
                end=2.0,
                lines=[[Token(text="Vòi sen"), Token(text="tăng áp", highlight=True)]],
                y_center=1480,
            ),
            CaptionEvent(
                start=2.0,
                end=4.0,
                lines=[[Token(text="giá chỉ"), Token(text="299.000đ", highlight=True), Token(text="ẩn")]],
                y_center=1480,
                visible_count=2,
            ),
        ],
        title=TitleEvent(text="REVIEW THẬT 100%", start=0.0, end=2.5),
        color=ColorParams(brightness=0.02, contrast=1.05, saturation=1.08),
        audio=AudioPlan(
            voice_wav=str(voice),
            fade_ms=25,
            lufs=-14.0,
            true_peak=-1.0,
            music=MusicPlan(path=str(music), gain_db=-18.0),
        ),
        caption_style=CaptionStyle(
            y_center=band,
            height=band,
            words_per_chunk=band,
            lines=2,
            mode="cum",
            main_color="#FFFFFF",
            highlight_color="#FFD400",
            uppercase=True,
            font_file="BeVietnamPro-ExtraBold.ttf",
            font_size=64,
            outline_px=4,
            outline_color="#000000",
            shadow_px=2,
        ),
        broll=[
            BrollOverlay(
                out_start=1.0,
                out_end=3.0,
                file=str(broll_vid),
                src_start=0.2,
                crop=Rect(x=0, y=0, w=1080, h=1920),
            ),
            BrollOverlay(
                out_start=3.5,
                out_end=5.5,
                file=str(broll_img),
                src_start=0.0,
                crop=Rect(x=0, y=0, w=1080, h=1920),
            ),
        ],
        labels=[
            LabelEvent(text="Inox 304 chống gỉ", start=1.2, end=2.8, y_center=420),
        ],
        text_style=TextStyle(
            y_center=band,
            height=band,
            color="#FFFFFF",
            box=True,
            box_color="#0E7081",
            font_size=52,
        ),
    )


def test_compute_crop_transform_exact_geometry():
    # 16:9 nguồn (1920x1080) cắt 9:16 sát trái lên khung 1080x1920
    scale, tx, ty = compute_crop_transform(RectSpec(x=0, y=0, w=608, h=1080), 1920, 1080, 1080, 1920)
    assert scale > 3.1
    assert tx > 2.0
    assert abs(ty) < 1e-4

    # 9:16 nguồn phóng đều giữa khung 1.111x
    s2, tx2, ty2 = compute_crop_transform(RectSpec(x=54, y=96, w=972, h=1728), 1080, 1920, 1080, 1920)
    assert pytest.approx(s2, rel=1e-3) == 1080 / 972
    assert abs(tx2) < 1e-4
    assert abs(ty2) < 1e-4


def test_export_from_timeline_creates_valid_capcut_10_draft(tmp_path: Path):
    work = tmp_path / "work"
    work.mkdir()
    drafts_root = tmp_path / "capcut_drafts"
    drafts_root.mkdir()

    # Giả lập root_meta_info.json đã có 1 dự án cũ của người dùng
    existing_entry = {"draft_id": "OLD-1", "draft_name": "Du an cu", "draft_fold_path": "C:/old/du-an-cu"}
    (drafts_root / "root_meta_info.json").write_text(
        json.dumps({"all_draft_store": [existing_entry], "draft_ids": 1, "root_path": "C:/old"}),
        encoding="utf-8",
    )

    tl = _sample_timeline(work)
    spec = timeline_to_capcut_spec(tl, work, name="Vòi sen tăng áp")
    result = export_draft(spec, drafts_root=drafts_root, register=True)

    assert result.registered is True
    assert result.policy_report.ok is True
    assert result.policy_report.credits_required == 0
    assert pytest.approx(result.duration_s, abs=0.01) == 6.0

    # Đủ tệp chuẩn CapCut 10.0
    for req_file in (
        "draft_content.json",
        "draft_meta_info.json",
        "draft_agency_config.json",
        "draft_virtual_store.json",
        "key_value.json",
        "draft_settings",
    ):
        assert (result.draft_dir / req_file).is_file()

    dc = json.loads((result.draft_dir / "draft_content.json").read_text(encoding="utf-8"))
    dm = json.loads((result.draft_dir / "draft_meta_info.json").read_text(encoding="utf-8"))
    assert dc["version"] == CAPCUT_SCHEMA_VERSION
    assert dc["new_version"] == CAPCUT_NEW_VERSION
    assert dc["canvas_config"]["width"] == 1080
    assert dc["canvas_config"]["height"] == 1920
    assert dc["duration"] == 6_000_000

    # Kiểm tra các track: 2 track video (chính + B-roll), 2 track chữ (phụ đề + tiêu đề/nhãn), 2 track âm thanh (giọng + nhạc)
    track_types = [t["type"] for t in dc["tracks"]]
    assert track_types.count("video") == 2
    assert track_types.count("text") == 2
    assert track_types.count("audio") == 2

    # Đoạn 1 có keyframe push-in gốc của CapCut
    main_vtrack = next(t for t in dc["tracks"] if t["type"] == "video")
    seg0 = main_vtrack["segments"][0]
    kf_props = {kf["property_type"] for kf in seg0["common_keyframes"]}
    assert "KFTypeScaleX" in kf_props
    assert "KFTypeScaleY" in kf_props
    assert seg0["volume"] == 0.0  # tắt tiếng video gốc vì đã có track giọng riêng

    # B-roll nhận đúng video vs photo
    broll_mats = {Path(m["path"]).name: m["type"] for m in dc["materials"]["videos"]}
    assert broll_mats["broll-sp.mp4"] == "video"
    assert broll_mats["anh-sp.png"] == "photo"

    # Phụ đề giữ tiếng Việt + màu nhấn highlight + cắt đúng visible_count=2
    text_contents = [json.loads(m["content"]) for m in dc["materials"]["texts"]]
    texts_joined = [c["text"] for c in text_contents]
    assert "VÒI SEN TĂNG ÁP" in texts_joined
    assert "GIÁ CHỈ 299.000Đ" in texts_joined
    assert all("ẨN" not in t for t in texts_joined)

    # Highlight span có màu vàng #FFD400
    hl_content = next(c for c in text_contents if c["text"] == "VÒI SEN TĂNG ÁP")
    assert len(hl_content["styles"]) == 2
    assert hl_content["styles"][1]["fill"]["content"]["solid"]["color"][0] == pytest.approx(1.0, abs=0.01)

    # root_meta_info.json giữ nguyên dự án cũ + có bản sao lưu .bak
    assert (drafts_root / "root_meta_info.json.bak").is_file()
    rmi = json.loads((drafts_root / "root_meta_info.json").read_text(encoding="utf-8"))
    assert len(rmi["all_draft_store"]) == 2
    assert rmi["all_draft_store"][0]["draft_id"] == result.draft_id
    assert rmi["all_draft_store"][1]["draft_id"] == "OLD-1"

    # Đạt tuyệt đối kiểm duyệt Pro-Only
    assert audit_pro_only(dc, dm).ok is True


def test_pro_only_policy_blocks_all_credit_and_aigc_features(tmp_path: Path):
    work = tmp_path / "work"
    work.mkdir()
    tl = _sample_timeline(work)
    spec = timeline_to_capcut_spec(tl, work, name="Check Policy")
    dc, dm, _, report = build_draft_payloads(spec, tmp_path / "d1", tmp_path)
    assert report.ok is True

    # 1. Bật cờ AIGC trong meta
    dm_bad = json.loads(json.dumps(dm))
    dm_bad["draft_has_unfinished_aigc_video_effect"] = True
    with pytest.raises(ProPolicyViolationError):
        assert_pro_only(dc, dm_bad)

    # 2. Chèn thuật toán AI QualityEnhance vào video
    dc_bad_algo = json.loads(json.dumps(dc))
    dc_bad_algo["materials"]["videos"][0]["video_algorithm"]["algorithms"] = [{"type": "QualityEnhance"}]
    with pytest.raises(ProPolicyViolationError):
        assert_pro_only(dc_bad_algo, dm)

    # 3. Bật AI Smart Cutout (matting.flag != 0)
    dc_bad_mat = json.loads(json.dumps(dc))
    dc_bad_mat["materials"]["videos"][0]["matting"]["flag"] = 3
    with pytest.raises(ProPolicyViolationError):
        assert_pro_only(dc_bad_mat, dm)

    # 4. Bật giọng AI tính phí / AIGC audio
    dc_bad_audio = json.loads(json.dumps(dc))
    dc_bad_audio["materials"]["audios"][0]["aigc_audio_type"] = "ai_voice_clone"
    with pytest.raises(ProPolicyViolationError):
        assert_pro_only(dc_bad_audio, dm)

    # 5. Nhồi hiệu ứng ngoài danh sách trắng (video_effects)
    dc_bad_fx = json.loads(json.dumps(dc))
    dc_bad_fx["materials"]["video_effects"].append({"id": "FX1", "type": "video_effect"})
    with pytest.raises(ProPolicyViolationError):
        assert_pro_only(dc_bad_fx, dm)

    # 6. Dùng đường dẫn tài nguyên cloud/stock trả phí
    dc_bad_url = json.loads(json.dumps(dc))
    dc_bad_url["materials"]["videos"][0]["path"] = "https://cdn.example.com/stock.mp4"
    with pytest.raises(ProPolicyViolationError):
        assert_pro_only(dc_bad_url, dm)


def test_cli_capcut_and_capcut_tu_spec(tmp_path: Path, capsys):
    work_root = tmp_path / "thanh-pham"
    work = work_root / "demo-slug" / "work"
    work.mkdir(parents=True)
    tl = _sample_timeline(work)
    (work / "timeline.json").write_text(tl.model_dump_json(indent=2), encoding="utf-8")

    drafts_root = tmp_path / "drafts"
    rc = cli.main([
        "capcut",
        "demo-slug",
        "--work-root",
        str(work_root),
        "--thu-muc-nhap",
        str(drafts_root),
        "--json",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["policy"]["ok"] is True
    assert Path(payload["draft_dir"]).is_dir()

    # Kiểm tra cổng capcut-tu-spec (cổng dùng chung cho Dashboard/Node)
    spec_file = tmp_path / "spec.json"
    spec = CapCutSpec(name="Chiến dịch từ Node", width=1080, height=1920, fps=30.0, source_origin="campaign")
    spec_file.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    rc2 = cli.main([
        "capcut-tu-spec",
        str(spec_file),
        "--thu-muc-nhap",
        str(drafts_root),
        "--json",
    ])
    assert rc2 == 0
    payload2 = json.loads(capsys.readouterr().out)
    assert payload2["draft_name"] == "Chiến dịch từ Node"
    assert payload2["policy"]["credits_required"] == 0
