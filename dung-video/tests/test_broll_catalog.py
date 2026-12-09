import shutil

import pytest
from PIL import Image

from kvai import ffmpeg
from kvai.broll import catalog
from kvai.broll.catalog import CatalogError
from kvai.models import BrollCatalog, BrollScene


def _fill(path):
    cat = BrollCatalog.model_validate_json(path.read_text(encoding="utf-8"))
    for scene in cat.scenes:
        scene.mo_ta = "cận cảnh bánh xe xoay"
        scene.the = ["banh-xe"]
    path.write_text(cat.model_dump_json(indent=2), encoding="utf-8")


def test_scan_only_new_clips(tmp_path, make_video, cfg_with_root):
    cfg = cfg_with_root(tmp_path)
    d = catalog.folder("vali-a", cfg)
    d.mkdir(parents=True)
    shutil.copy(make_video(seconds=3.0), d / "banh-xe.mp4")
    draft = catalog.scan("vali-a", cfg)
    _fill(draft)
    catalog.merge("vali-a", cfg)
    shutil.copy(make_video(seconds=3.0, size="1920x1080"), d / "khoa.mp4")
    new = BrollCatalog.model_validate_json(catalog.scan("vali-a", cfg).read_text(encoding="utf-8"))
    assert new.scenes and all(s.id.startswith("khoa-") for s in new.scenes)
    assert all(s.mo_ta for s in catalog.load("vali-a", cfg).scenes)


def test_long_scene_split(tmp_path, make_video, cfg_with_root):
    cfg = cfg_with_root(tmp_path)
    d = catalog.folder("vali-a", cfg)
    d.mkdir(parents=True)
    shutil.copy(make_video(seconds=14.0), d / "dai.mp4")
    scenes = BrollCatalog.model_validate_json(catalog.scan("vali-a", cfg).read_text(encoding="utf-8")).scenes
    assert len(scenes) == 3 and max(s.ket_thuc - s.bat_dau for s in scenes) <= 6.0 + 1e-6


def test_merge_rejects_bad_entries(tmp_path, cfg_with_root):
    cfg = cfg_with_root(tmp_path)
    d = catalog.folder("vali-a", cfg)
    d.mkdir(parents=True)
    bad = [BrollScene(id="banh-xe-01", file="x", bat_dau=0, ket_thuc=2, fingerprint="f", mo_ta="", the=["banh-xe"]),
           BrollScene(id="banh-xe-02", file="x", bat_dau=2, ket_thuc=4, fingerprint="f", mo_ta="bánh xe", the=["Bánh Xe"]),
           BrollScene(id="banh-xe-03", file="x", bat_dau=4, ket_thuc=6, fingerprint="f", mo_ta="bánh xe", the=["banh-xe"], chu_the_x=1.4)]
    (d / "danh-muc.draft.json").write_text(BrollCatalog(san_pham="vali-a", scenes=bad).model_dump_json(), encoding="utf-8")
    with pytest.raises(CatalogError) as exc:
        catalog.merge("vali-a", cfg)
    assert len(exc.value.errors) == 3 and "banh-xe-01" in exc.value.errors[0]


def test_brief_and_missing(tmp_path, cfg_with_root):
    cat = BrollCatalog(san_pham="v", scenes=[BrollScene(id="b-01", file="x", bat_dau=0, ket_thuc=2.4, fingerprint="f",
                                                        mo_ta="cận cảnh bánh xe xoay", the=["banh-xe"])])
    assert catalog.brief(cat) == "b-01 [2.4s] cận cảnh bánh xe xoay #banh-xe (tot)"
    assert catalog.load("missing", cfg_with_root(tmp_path)) is None


def test_scan_image_becomes_4s_scene(tmp_path, cfg_with_root):
    cfg = cfg_with_root(tmp_path)
    d = catalog.folder("vi-a", cfg)
    d.mkdir(parents=True)
    Image.new("RGB", (300, 400), (20, 20, 20)).save(d / "Ví da, hoa hồng.png")
    scenes = BrollCatalog.model_validate_json(catalog.scan("vi-a", cfg).read_text(encoding="utf-8")).scenes
    (scene,) = scenes
    assert scene.kind == "anh" and scene.id == "vi-da-hoa-hong-anh" and scene.ket_thuc - scene.bat_dau == 4.0
    stream = next(x for x in ffmpeg.probe(cfg.root / scene.file)["streams"] if x["codec_type"] == "video")
    assert float(stream["duration"]) == pytest.approx(4.0, abs=0.1)


def test_scan_image_respects_exif_rotation(tmp_path, cfg_with_root):
    cfg = cfg_with_root(tmp_path)
    d = catalog.folder("vi-a", cfg)
    d.mkdir(parents=True)
    img = Image.new("RGB", (400, 300), (20, 20, 20))
    exif = img.getexif()
    exif[0x0112] = 6
    img.save(d / "xoay.jpg", exif=exif)
    (scene,) = BrollCatalog.model_validate_json(catalog.scan("vi-a", cfg).read_text(encoding="utf-8")).scenes
    stream = next(x for x in ffmpeg.probe(cfg.root / scene.file)["streams"] if x["codec_type"] == "video")
    assert int(stream["height"]) > int(stream["width"])


def test_merge_keeps_all_scenes_of_one_clip(tmp_path, cfg_with_root):
    # 7 cảnh cắt từ CÙNG một clip có chung fingerprint (của tệp nguồn) — gộp không được làm mất cảnh nào.
    cfg = cfg_with_root(tmp_path); d = catalog.folder("vi-a", cfg); d.mkdir(parents=True)
    scenes = [BrollScene(id=f"clip-{i:02d}", file="x.mp4", bat_dau=i * 5.0, ket_thuc=i * 5.0 + 5, fingerprint="cung-mot-clip",
                         mo_ta="cận khóa kéo", the=["khoa-keo"]) for i in range(1, 4)]
    (d / "danh-muc.draft.json").write_text(BrollCatalog(san_pham="vi-a", scenes=scenes).model_dump_json(), encoding="utf-8")
    merged = catalog.merge("vi-a", cfg)
    assert [s.id for s in merged.scenes] == ["clip-01", "clip-02", "clip-03"]
