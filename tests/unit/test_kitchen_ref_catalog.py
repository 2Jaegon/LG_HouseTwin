"""주방 레퍼런스 K1~K10 묶음: 레퍼런스·마감 조합·모듈·사진 매핑표가 서로 맞는지 (계획 작업 8).

사진 파일은 저장소에 넣지 않는다. 매핑표에는 파일 이름과 SHA-256만 있다.
"""
import importlib.util
import json
import re
import subprocess
from pathlib import Path

from recommender import kitchen_palette, style_ref

ROOT = Path(__file__).resolve().parents[2]
KR = ROOT / "tools/furniture/kitchen_ref"
PHOTO_MAP = KR / "photo_map.json"
_spec = importlib.util.spec_from_file_location("kitchen_ref_modules_cat", KR / "modules.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
MODULE_IDS = {m["module_id"] for m in mod.MODULES}
STATUSES = {"reuse", "modify", "new", "hold", "housetwin_supplement"}
SLOTS = {"front", "body", "top", "handle", "accent", "surface"}
KITCHEN_OF = {1: "K1", 2: "K1", 3: "K2", 4: "K3", 5: "K4", 6: "K4", 7: "K5", 8: "K6", 9: "K7", 10: "K8", 11: "K9", 12: "K10"}


def preset_target_ok(t: str) -> bool:
    """preset:<id> = 편집기 파라메트릭 장을 그대로 쓰고 모듈 GLB는 따로 만들지 않음 (Python 부재 규칙이 없는 코너장 등)."""
    from recommender.runs import presets
    return t.startswith("preset:") and t[7:] in presets()["by_id"]


def finish_target_ok(t: str) -> bool:
    m = re.fullmatch(r"finish:([a-z_]+)\.([a-z_]+)", t)
    return bool(m) and m[1] in kitchen_palette.PARTS + kitchen_palette.EXTRA_PARTS and m[2] in SLOTS


def _refs():
    return [r for r in style_ref.builtin() if r.referenceId.startswith("ref_k")]


def _pm():
    return json.loads(PHOTO_MAP.read_text(encoding="utf-8"))


def test_ten_kitchen_references_each_with_a_valid_palette():
    refs = _refs()
    assert len(refs) == 10 and all(r.paletteId and kitchen_palette.get(r.paletteId) for r in refs)
    order = sorted(refs, key=lambda r: (r.featured is None, r.featured or 0))
    assert [r.referenceId for r in order][:2] == ["ref_k01_marble_island", "ref_k07_warmwhite_l"]
    assert len({r.paletteId for r in refs}) == 10


def test_every_kitchen_reference_has_preset_rules_and_checks():
    for r in _refs():
        pr = r.presetRules
        assert pr and pr.wallSequences and pr.requiredModules and pr.checks, r.referenceId
        assert {x.kind for x in pr.relations} >= {"observed", "required"}, r.referenceId


def test_generated_render_reference_is_not_featured():
    k3 = next(r for r in _refs() if r.referenceId.startswith("ref_k03"))
    assert k3.featured is None
    assert "생성 렌더" in (k3.analyzed_by.get("note") or "")


def test_every_photo_is_mapped_once_and_every_crop_points_somewhere_real():
    pm = _pm()
    assert sorted(int(k) for k in pm) == list(range(1, 13))
    ids = []
    for k, v in pm.items():
        assert re.fullmatch(r"[0-9a-f]{64}", v["sha256"]) and v["file"]
        assert v["kitchen"] == KITCHEN_OF[int(k)]
        assert v["crops"], k
        for c in v["crops"]:
            ids.append(c["crop_id"])
            x0, y0, x1, y1 = c["box_px"]
            assert 0 <= x0 < x1 and 0 <= y0 < y1, c["crop_id"]
            assert c["status"] in STATUSES and c["evidence"] and c["name"] and c["shape"], c["crop_id"]
            assert c["target"] == "hold" or c["target"] in MODULE_IDS or finish_target_ok(c["target"]) or preset_target_ok(c["target"]), c["crop_id"]
            if preset_target_ok(c["target"]):
                assert c["status"] == "reuse", c["crop_id"]
    assert len(ids) == len(set(ids))


def test_every_module_comes_from_a_photo_crop():
    targets = {c["target"] for v in _pm().values() for c in v["crops"]}
    assert MODULE_IDS <= targets, MODULE_IDS - targets


def test_module_photo_ids_match_the_crops_that_point_to_it():
    seen: dict[str, set] = {}
    for k, v in _pm().items():
        for c in v["crops"]:
            seen.setdefault(c["target"], set()).add(int(k))
    for m in mod.MODULES:
        assert set(m["photo_ids"]) == seen[m["module_id"]], m["module_id"]


def test_palette_photos_belong_to_their_kitchen():
    for r in _refs():
        pal = kitchen_palette.get(r.paletteId)
        kitchens = {KITCHEN_OF[n] for n in pal["photo_ids"]}
        assert len(kitchens) == 1, r.paletteId
        assert set(pal["photo_ids"]) == set(r.analyzed_by["photo_ids"]), r.referenceId


def test_holds_match_design_doc():
    holds = {(int(k), c["name"]) for k, v in _pm().items() for c in v["crops"] if c["status"] == "hold"}
    assert any(k == 6 and "곡선" in n for k, n in holds)
    assert any(k == 7 and "창가" in n for k, n in holds)
    assert any(k == 8 and "검은 유리" in n for k, n in holds)
    hoods = [c for v in _pm().values() for c in v["crops"] if "후드" in c["name"] and "후드장" not in c["name"]]
    assert hoods and all(c["target"] == "hold" for c in hoods)  # 후드는 가전이라 모델링하지 않음 (후드장은 장)


def test_no_photo_files_are_tracked():
    """레퍼런스 사진(워터마크, 권리 미확인)은 이름을 바꿔도 저장소에 들어오지 않는다: 추적 중인 그림의 SHA-256과 대조."""
    import hashlib
    shas = {v["sha256"] for v in _pm().values()}
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=ROOT).stdout.splitlines()
    imgs = [f for f in out if re.search(r"(?i)\.(webp|jpe?g|png)$", f) and (ROOT / f).exists()]
    assert imgs
    tracked = {hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in imgs}
    assert not shas & tracked


def _kitchen_targets(ref_id: str) -> list[str]:
    ref = next(r for r in _refs() if r.referenceId == ref_id)
    pm = _pm()
    return [c["target"] for p in ref.analyzed_by["photo_ids"] for c in pm[str(p)]["crops"]]


def test_lineup_uses_only_this_kitchens_modules_with_its_palette():
    """갤러리 썸네일 줄 세우기: 그 주방 사진 크롭이 가리킨 모듈만, 그 주방 마감 조합을 입혀서."""
    for ref in _refs():
        lu = mod.lineup(ref.referenceId)
        pal = kitchen_palette.get(ref.paletteId)
        ids = [r["module_id"] for r in lu["modules"]]
        assert lu["palette_id"] == ref.paletteId and ids, ref.referenceId
        assert len(ids) == len(set(ids))
        assert set(ids) <= set(_kitchen_targets(ref.referenceId)), ref.referenceId
        for r in lu["modules"]:
            g = pal["groups"][r["palette_group"]]
            assert r["finish"]["front"] == g["front"] and r["finish"]["body"] == g["body"], (ref.referenceId, r["module_id"])
            if r["palette_group"] == "island" and "island_counter" in pal["groups"]:
                assert r["finish"]["top"] == pal["groups"]["island_counter"]["top"]
            if r["palette_group"] == "lower" and "counter" in pal["groups"]:
                assert r["finish"]["top"] == pal["groups"]["counter"]["top"]
            assert ("accent" in r["finish"]) == ("accent" in g)


def test_lineup_rows_do_not_overlap_and_wall_units_hang_above_counter():
    for ref in _refs():
        lu = mod.lineup(ref.referenceId)
        rows = {}
        for r in lu["modules"]:
            rows.setdefault(r["row"], []).append(r)
        for row, rs in rows.items():
            spans = sorted((r["place_mm"]["x"], r["place_mm"]["x"] + r["outer_mm"]["w"]) for r in rs)
            assert all(a[1] <= b[0] + 0.5 for a, b in zip(spans, spans[1:])), (ref.referenceId, row)
        for r in rows.get("wall", []):
            assert r["place_mm"]["y"] >= 1400
        assert set(rows) <= {"back", "wall", "island"}
