"""BEI3AN-E 전달 메타데이터를 만들고 웹 ZIP·원본 ZIP을 묶은 뒤, 새 폴더에 풀어 다시 검사한다.

사용: python tools/modeling/induction/package_bei3an_e.py
출력(레포): models/lg/induction/BEI3AN-E/metadata/{family.json,<SKU>.json}, integration/{housetwin-index-entry.json,package-manifest.json}
출력(로컬): _local/dist/HouseTwin-LG-Induction-web-v01.zip, _local/dist/HouseTwin-LG-Induction-source-v01.zip, _local/dist/verify/
비교 이미지(공식 사진 포함)는 _local/work/qa_compare 에서 웹 ZIP qa/compare/ 로만 들어간다.
"""
import hashlib
import json
import re
import shutil
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FAM = ROOT / "models" / "lg" / "induction" / "BEI3AN-E"
DIST = ROOT / "_local" / "dist"
CMP = ROOT / "_local" / "work" / "qa_compare"
VERSION = "v01"
FAMILY = "BEI3AN-E"
GLB = f"web/{FAMILY}.glb"
INV = json.loads((ROOT / "docs" / "modeling" / "induction" / "inventory.json").read_text(encoding="utf-8"))
INV = {r["sku"]: r for r in INV["skus"] if "sku" in r}
GLBJ = json.loads((FAM / "qa" / "glb-inspection.json").read_text(encoding="utf-8"))
APPEAR = json.loads((FAM / "qa" / "appearance-score.json").read_text(encoding="utf-8"))
SKUS = ["BEI3ANHLE", "BEI3ANBLE", "BEI3ANPLE"]
PHOTO_SRGB = {"BEI3ANHLE": [236, 237, 234], "BEI3ANBLE": [235, 231, 228], "BEI3ANPLE": [244, 226, 226]}
RULE_IDS = ["product_envelope.width", "product_envelope.depth", "product_envelope.height", "product_envelope.embedded_body",
            "countertop_cutout.width", "countertop_cutout.depth", "countertop_cutout.required_depth_below_top",
            "countertop_cutout.countertop_thickness_min", "under_space.product_bottom_to_support_min",
            "under_space.support_board_thickness_min", "under_space.with_oven_below", "under_space.with_dishwasher_below",
            "clearances.front_side_back_from_wall_min", "clearances.hood_above_min", "power.rated_voltage", "power.max_power_w",
            "case_configs.freestanding_case", "case_configs.built_in_case"]
MOUNT = {"point": "조리대와 닿는 면(유리 아랫면 = 조리대 윗면)의 가운데. GLB 원점 (0,0,0)",
         "glb_axes": "m 단위, Y 위, 정면(조작부 쪽) +Z. 배율 1. 추가 단위 변환·축 회전 금지",
         "above_counter_mm": 4.05, "below_counter_mm": 55,
         "configs": {"built_in": "원점을 조리대 윗면 높이(앱 base_m)에 둔다. 본체는 조리대 아래로 55 mm 들어간다",
                     "freestanding_case": "케이스(HZ6085AD 85 mm / HZ6150AD 150 mm) 윗면이 접촉면이다. 케이스 형상은 이 GLB에 없다 (화면 배치용 높이는 케이스 높이만큼 올리는 추정)"},
         "basis": "높이 59·매립 깊이 55 는 공식, 위 4.05 는 공식 4 + 인쇄 면 0.05"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def metadata():
    variants = GLBJ["variants"]
    fam = {"family_id": FAMILY, "version": VERSION, "glb": GLB, "glb_sha256": GLBJ["sha256"],
           "shared_geometry": "조리부 세라믹 유리·조작부 유리·경계선·하부 본체·인쇄를 세 SKU가 같이 쓴다. 조작부 유리 재질만 SKU별로 다르다",
           "grouping_evidence": "같은 상세 페이지 색상 옵션, 같은 사양표 크기·타공, 같은 사용설명서 MFL71922909, 공식 사진 15장 대조",
           "product_mm": {"w": 580, "h": 59, "d": 520, "source": "M1 #topic_34, PDP 사양표"},
           "mount": MOUNT,
           "parts": {n["name"]: n["primitives"][0]["material"] for n in GLBJ["nodes"]},
           "variant_part": "ControlGlass",
           "variants": [{"index": i, "name": v, "sku": v.split(".")[0], "metadata": f"metadata/{v.split('.')[0]}.json"} for i, v in enumerate(variants)],
           "loader_note": "HouseTwin viewer.js loadVariant 가 index.json 의 variant(=전체 SKU) 이름으로 KHR_materials_variants 를 고른다 (qa/web-check.json 에서 확인)"}
    write(FAM / "metadata" / "family.json", fam)
    for sku in SKUS:
        inv = INV[sku]
        full = inv["full_code"]
        write(FAM / "metadata" / f"{sku}.json", {
            "sku": sku, "full_code": full, "family_id": FAMILY, "glb": GLB,
            "variant_name": full, "variant_index": variants.index(full),
            "color_label": inv["color_label_official"],
            "official_material_label": inv["glass_spec"],
            "material_overrides": {"ControlGlass": f"{full}__control_finish"},
            "render_color_srgb": {"ControlGlass": PHOTO_SRGB[sku], "basis": "공식 사진에서 뽑은 렌더용 값. 공식 색상값이 아니다"},
            "official_url": inv["url"], "checked_at": inv["checked_at"], "status": inv["status"],
            "product_dims_mm": {"w": 580, "h": 59, "d": 520, "order_original": "사양표 W x H x D", "source": "PDP 사양표 + M1 #topic_34"},
            "mount": MOUNT,
            "installation": {"file": f"metadata/installation/{sku}.json", "rule_ids": RULE_IDS,
                             "missing": ["countertop_cutout.tolerance", "countertop_cutout.corner_radius"],
                             "policy": "결과는 '적합 후보'가 최고. 설치 승인 아님"},
            "qa": {"appearance_total": APPEAR["skus"][sku]["total"], "appearance_file": "qa/appearance-score.json",
                   "dimension_file": "qa/dimension-check.json", "web_file": "qa/web-check.json"},
        })
    entry = {"models": {sku: {"file": f"{FAMILY}.glb", "variant": INV[sku]["full_code"], "layout": "handoff",
                              "bbox_mm": {"w": 580, "h": 59, "d": 520}} for sku in SKUS},
             "replaces": {sku: "BEI3AN-10bcf3.glb (기존 전달본) → BEI3AN-E.glb. 키·variant·layout·bbox_mm 는 그대로" for sku in SKUS},
             "target": "apps/web/models/products/index.json 의 models 안 세 항목만 바꾼다. index.json 전체를 바꾸지 않는다",
             "glb_copy_to": "apps/web/models/products/BEI3AN-E.glb"}
    write(FAM / "integration" / "housetwin-index-entry.json", entry)


WEB_FILES = [GLB, "metadata/family.json", *[f"metadata/{s}.json" for s in SKUS], *[f"metadata/installation/{s}.json" for s in SKUS],
             "references/sources.json", "integration/housetwin-index-entry.json", "integration/README.md", "integration/WEB-DEVELOPER-KO.md",
             "qa/appearance-score.json", "qa/dimension-check.json", "qa/installation-tests.json", "qa/glb-inspection.json",
             "qa/web-check.json", "qa/fusion-reopen.json", *[f"qa/renders/{s}-{v}.png" for s in SKUS for v in ("top", "oblique", "side")]]
SRC_FILES = ["source/BEI3AN-E.f3d", "source/BEI3AN-E.step", "source/BEI3AN-E.blend", "source/textures/BEI3AN-E_print.png",
             "metadata/geometry-spec.json", "source/README-SOURCE.md"]
TOOLS = ["fusion_mcp.py", "fusion_build_bei3an_e.py", "fusion_reopen_check.py", "make_print_bei3an_e.py", "blender_build_bei3an_e.py",
         "blender_render_qa.py", "inspect_glb.py", "install_check.py"]


def manifest(compare):
    files = []
    for rel in WEB_FILES:
        p = FAM / rel
        files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha(p)})
    for c in compare:
        files.append({"path": f"qa/compare/{c.name}", "bytes": c.stat().st_size, "sha256": sha(c), "note": "공식 사진 포함"})
    files.append({"path": "integration/install_check.py", "bytes": (ROOT / "tools/modeling/induction/install_check.py").stat().st_size,
                  "sha256": sha(ROOT / "tools/modeling/induction/install_check.py"), "note": "설치 판정 참고 구현 (Python)"})
    m = {"package": f"HouseTwin-LG-Induction-web-{VERSION}.zip", "version": VERSION, "created": "2026-11-30",
         "sku_count": len(SKUS), "unique_shape_count": 1, "families": [FAMILY], "skus": [INV[s]["full_code"] for s in SKUS],
         "supported": ["SKU별 색상 variant (KHR_materials_variants, 이름=전체 SKU)", "HouseTwin index.json 항목 교체 (키 유지)",
                       "조리대 접촉면 원점·정면 +Z·m 단위", "공식 치수·설치 규칙 JSON (출처·위치 포함)"],
         "verified": {"appearance_90": {s: APPEAR["skus"][s]["total"] for s in SKUS}, "dimension_max_dev_mm": 0.05,
                      "web": "로딩·크기·정면·장착 높이·SKU 색상·두 색 동시 배치·새로고침 유지 (qa/web-check.json)"},
         "not_verified": ["저장본(saves) 저장·복원 (로그인 필요)", "앱 안에서 설치 규칙 JSON 조회 (앱에 연결 코드 없음)",
                          "타공 허용 범위·코너 반경 (공식 자료에 없음)", "빌트인 케이스 HZ6020AD·HZ6060AD 조건 (문서 간 단위·적용 범위 확인 필요)",
                          "운영 배포 (하지 않음)"],
         "files": files,
         "source_package": f"HouseTwin-LG-Induction-source-{VERSION}.zip (편집 원본, 웹 등록에는 필요 없음)"}
    write(FAM / "integration" / "package-manifest.json", m)
    return m


def build_zips(compare):
    DIST.mkdir(parents=True, exist_ok=True)
    web = DIST / f"HouseTwin-LG-Induction-web-{VERSION}.zip"
    src = DIST / f"HouseTwin-LG-Induction-source-{VERSION}.zip"
    with zipfile.ZipFile(web, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in WEB_FILES + ["integration/package-manifest.json"]:
            z.write(FAM / rel, rel)
        for c in compare:
            z.write(c, f"qa/compare/{c.name}")
        z.write(ROOT / "tools/modeling/induction/install_check.py", "integration/install_check.py")
    with zipfile.ZipFile(src, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in SRC_FILES:
            z.write(FAM / rel, f"{FAMILY}/{rel}")
        for t in TOOLS:
            z.write(ROOT / "tools/modeling/induction" / t, f"{FAMILY}/tools/{t}")
    return web, src


def verify(web, src, m):
    out = DIST / "verify"
    if out.exists():
        shutil.rmtree(out)
    rep = {}
    for zp in (web, src):
        d = out / zp.stem
        with zipfile.ZipFile(zp) as z:
            z.extractall(d)
            names = z.namelist()
        abs_hits = []
        for p in d.rglob("*"):
            if p.suffix.lower() in (".json", ".md", ".py", ".txt"):
                t = p.read_text(encoding="utf-8", errors="ignore")
                if re.search(r"[A-Za-z]:[\\/]+Users|scratchpad|AppData", t):
                    abs_hits.append(str(p.relative_to(d)))
        rep[zp.name] = {"files": len(names), "bytes": zp.stat().st_size, "absolute_path_hits": abs_hits}
    d = out / web.stem
    bad = [f["path"] for f in m["files"] if sha(d / f["path"]) != f["sha256"]]
    b = (d / GLB).read_bytes()
    j = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
    rep["web_checks"] = {"manifest_sha256_mismatch": bad, "glb_external_uris": [x.get("uri") for x in j.get("buffers", []) + j.get("images", []) if x.get("uri")],
                         "variants": [v["name"] for v in j["extensions"]["KHR_materials_variants"]["variants"]],
                         "index_entry_files_exist": all((d / "web" / e["file"]).exists() for e in json.loads((d / "integration/housetwin-index-entry.json").read_text(encoding="utf-8"))["models"].values())}
    write(FAM / "qa" / "package-verification.json", rep)
    return rep


def main():
    metadata()
    compare = sorted(CMP.glob("*-compare.jpg"))
    m = manifest(compare)
    web, src = build_zips(compare)
    print(json.dumps(verify(web, src, m), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
