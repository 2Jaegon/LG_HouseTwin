"""주방 레퍼런스 점수표·패키지 약속 (tools/furniture/kitchen_ref).

- 점수는 마감 조합마다 외형(appearance)·재질(material)을 따로 매긴다. 평균·합계를 두지 않는다.
- 패키지 파일 목록에는 사진(레퍼런스 원본·크롭이 든 비교 시트)이 들어가지 않는다.
"""
import hashlib
import json
import sys
from pathlib import Path

from recommender import kitchen_palette

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "furniture" / "kitchen_ref"
SCORES = TOOL / "scores.json"
TARGET, FLOOR = 80, 70


def _package():
    sys.path.insert(0, str(TOOL))
    import package
    return package


def test_scores_are_separate_and_never_averaged():
    s = json.loads(SCORES.read_text(encoding="utf-8"))
    assert {x["palette_id"] for x in s} == {p["palette_id"] for p in kitchen_palette.palettes()}
    for x in s:
        assert set(x) >= {"appearance", "material", "compared", "not_judgeable"} and "average" not in x and "total" not in x
        for k in ("appearance", "material"):
            assert set(x[k]) >= {"score", "why"} and "average" not in x[k]
            assert 0 <= x[k]["score"] <= 100
            assert x[k]["why"].strip()
        assert x["compared"], x["palette_id"]
        assert all(isinstance(c, str) and c for c in x["compared"] + x["not_judgeable"])


def test_every_score_reaches_the_floor_on_its_own():
    """한쪽이 높아도 다른 쪽 70 미만을 가리지 않는다: 둘 다 각각 70 이상이어야 한다."""
    for x in json.loads(SCORES.read_text(encoding="utf-8")):
        assert x["appearance"]["score"] >= FLOOR, (x["palette_id"], "appearance")
        assert x["material"]["score"] >= FLOOR, (x["palette_id"], "material")


def test_package_lists_contain_no_photos(tmp_path):
    pkg = _package()
    out = tmp_path / "out"
    photo = b"photo-bytes-from-a-reference"
    for rel, data in {
        "glb/km_a.glb": b"glTF", "thumbs/km_a.png": b"png", "build/modules.json": b"[]", "build/lineups.json": b"[]",
        "qa-glb.json": b"{}", "qa-editor.json": b"{}", "e2e/01.png": b"png", "lineups/ref_k01.png": b"png",
        "blend/km_a.blend": b"blend", "textures/marble_white.png": b"png", "textures/textures.json": b"{}",
        "review/ref_k01_marble_island.jpg": b"sheet-with-photo-crops", "review/renders/ref_k01/km_a_photo.png": b"png",
        "refs/1.webp": photo, "thumbs/sneaky.png": photo, "viewer.html": b"<html>", "vendor/three.module.js": b"js",
    }.items():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_bytes(data)
    shas = {hashlib.sha256(photo).hexdigest()}
    web, src = pkg.web_files(out, photo_shas=shas), pkg.source_files(out, photo_shas=shas)
    for files in (web, src):
        names = [arc for arc, _ in files]
        assert names, "빈 목록"
        assert not [n for n in names if n.startswith(("refs/", "review/")) or "/refs/" in n or n.endswith(".webp")], names
        assert not [n for n in names if hashlib.sha256(Path(dict(files)[n]).read_bytes()).hexdigest() in shas], names
        assert "viewer.html" not in names and not [n for n in names if n.startswith("vendor/")]
    web_names = [a for a, _ in web]
    assert "glb/km_a.glb" in web_names and "thumbs/km_a.png" in web_names and "qa-glb.json" in web_names and "qa-editor.json" in web_names
    assert any(n.startswith("catalog/") for n in web_names) and "README.md" in web_names
    src_names = [a for a, _ in src]
    assert "blend/km_a.blend" in src_names and "textures/marble_white.png" in src_names
    assert "tools/kitchen_ref/photo_map.json" in src_names and "tools/kitchen_ref/modules.py" in src_names


def test_real_photo_hashes_come_from_the_photo_map():
    pkg = _package()
    pm = json.loads((TOOL / "photo_map.json").read_text(encoding="utf-8"))
    assert pkg.photo_hashes() == {v["sha256"] for v in pm.values()}


def test_write_zip_refuses_a_photo_and_leaves_no_zip(tmp_path):
    """사진과 같은 파일이 목록에 섞이면 ZIP을 남기지 않고 멈춘다 (python -O에서도: assert에 기대지 않는다)."""
    import pytest
    pkg = _package()
    photo = tmp_path / "x.png"
    photo.write_bytes(b"photo-bytes")
    z = tmp_path / "o.zip"
    with pytest.raises(ValueError):
        pkg.write_zip(z, [("thumbs/x.png", photo)], {hashlib.sha256(b"photo-bytes").hexdigest()})
    assert not z.exists()
    with pytest.raises(ValueError):
        pkg.write_zip(z, [("refs/1.png", tmp_path / "x.png")], set())
    assert not z.exists()
