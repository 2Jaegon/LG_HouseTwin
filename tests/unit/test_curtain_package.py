"""이중 커튼 전달 ZIP 두 개(웹·원본) 묶기: 들어갈 파일, 사진·비교 시트 차단."""
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/furniture"))

from curtain_ref import package  # noqa: E402


def fake_out(tmp_path):
    out = tmp_path / "out"
    for rel in ("double_wave.glb", "double_wave.blend", "renders/thumb.png", "renders/A_front.png",
                "textures/inner_weave.png", "textures/outer_weave.png", "fusion/STATUS.txt", "fusion/job.json",
                "sheets/sheet.jpg", "sheets/row_A.jpg"):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
    (out / "qa-glb.json").write_text(json.dumps({"ok": True, "checks": [{"name": "고정 노드", "ok": True, "detail": "17개"}]}), encoding="utf-8")
    return out


def names(z):
    with zipfile.ZipFile(z) as f:
        return sorted(f.namelist())


def test_web_and_source_zips_hold_exactly_the_planned_files(tmp_path):
    web, src = package.build(fake_out(tmp_path), tmp_path / "zip", "20261209")
    assert web.name == "HouseTwin_Curtain_DoubleWave_web_20261209.zip"
    assert src.name == "HouseTwin_Curtain_DoubleWave_source_20261209.zip"
    assert names(web) == ["QA.md", "README.md", "catalog-entry.json", "colors.json", "double_wave.glb", "double_wave.png", "mount-spec.json"]
    assert names(src) == ["REBUILD.md", "double_wave.blend", "fusion/STATUS.txt", "fusion/job.json",
                          "textures/inner_weave.png", "textures/outer_weave.png"]


def test_comparison_sheets_and_other_renders_stay_out(tmp_path):
    web, src = package.build(fake_out(tmp_path), tmp_path / "zip", "20261209")
    assert not any("sheet" in n or "row_" in n or "A_front" in n for n in names(web) + names(src))


def test_a_stray_sheet_or_photo_in_a_packaged_folder_stops_the_build(tmp_path):
    out = fake_out(tmp_path)
    (out / "textures" / "sheet.png").write_bytes(b"x")
    with pytest.raises(SystemExit):
        package.build(out, tmp_path / "zip", "20261209")
    out = fake_out(tmp_path / "b")
    (out / "fusion" / "refs_1.png").write_bytes(b"x")
    with pytest.raises(SystemExit):
        package.build(out, tmp_path / "zip2", "20261209")


def test_missing_glb_stops_the_build(tmp_path):
    out = fake_out(tmp_path)
    (out / "double_wave.glb").unlink()
    with pytest.raises(SystemExit):
        package.build(out, tmp_path / "zip", "20261209")


def test_json_members_come_from_the_spec_file(tmp_path):
    web, _ = package.build(fake_out(tmp_path), tmp_path / "zip", "20261209")
    spec = json.loads((ROOT / "data/curtains/double_wave.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(web) as f:
        entry = json.loads(f.read("catalog-entry.json"))
        colors = json.loads(f.read("colors.json"))
        mount = json.loads(f.read("mount-spec.json"))
        qa = f.read("QA.md").decode("utf-8")
    assert entry == spec
    assert colors == {"default": "cream", "colors": spec["colors"]}
    assert mount["rail"]["inner_z_mm"] == 80 and mount["rail"]["outer_z_mm"] == 220
    assert mount["morph_order"] == ["stack", "drop"]
    assert mount["nodes"]["panel_module"] == "{prefix}_{side}_M{nn:02d}"
    assert mount["nodes"]["prefix"] == {"inner": "Inner", "outer": "Outer"}
    assert "Rail_Bracket_08" in mount["nodes"]["fixed"]
    assert "고정 노드" in qa and "편집기 검수" in qa


def test_a_reference_photo_under_another_name_stops_the_build(tmp_path):
    refs = tmp_path / "refs"
    refs.mkdir()
    (refs / "1.png").write_bytes(b"photo-bytes")
    out = fake_out(tmp_path)
    (out / "textures" / "weave_extra.png").write_bytes(b"photo-bytes")
    with pytest.raises(SystemExit):
        package.build(out, tmp_path / "zip", "20261209", refs=refs)


def test_qa_uses_fusion_result_when_fusion_ran(tmp_path):
    out = fake_out(tmp_path)
    (out / "fusion/STATUS.txt").write_text("Fusion 미검수(애드인 꺼짐)", encoding="utf-8")  # 앞선 실행이 남긴 것
    (out / "fusion/result-summary.json").write_text(json.dumps({"fusion_version": "2706.1.17", "issues": []}), encoding="utf-8")
    section = package.qa_md(out).split("## Fusion 레일 간격", 1)[1].split("\n## ", 1)[0]
    assert "2706.1.17" in section and "애드인 꺼짐" not in section
