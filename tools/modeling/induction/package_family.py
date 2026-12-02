"""모델 전달 메타데이터를 만들고 웹 ZIP·원본 ZIP을 묶은 뒤, 새 폴더에 풀어 다시 검사한다.

사용: python tools/modeling/induction/package_family.py <FAMILY> [<ZIP 출력 폴더>]
출력(레포): models/lg/induction/<FAMILY>/metadata/{family.json,<SKU>.json}, integration/{housetwin-index-entry.json,package-manifest.json}
출력(로컬): 기본 _local/dist/ 에 build-config.json package.web_zip·source_zip 이름으로. 풀어 본 결과는 <출력 폴더>/verify/
비교 이미지(공식 사진 포함)는 _local/work/<FAMILY>/qa_compare (없으면 _local/work/qa_compare) 에서 웹 ZIP qa/compare/ 로만 들어간다.
"""
import hashlib
import json
import re
import shutil
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family  # noqa: E402

F = Family(sys.argv[1])
FAM, CFG, PK = F.dir, F.cfg, F.cfg["package"]
DIST = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "_local" / "dist"
CMP = next((d for d in (ROOT / "_local" / "work" / F.id / "qa_compare", ROOT / "_local" / "work" / "qa_compare") if d.exists()), None)
VERSION = PK["version"]
FAMILY = F.id
GLB = f"web/{FAMILY}.glb"
INV = F.inv
GLBJ = F.json("qa/glb-inspection.json")
APPEAR = F.json("qa/appearance-score.json")
SKUS = F.skus
PHOTO_SRGB = {s["sku"]: s["photo_srgb"] for s in CFG["skus"]}
RULE_IDS = CFG["installation"]["rule_ids"]
MOUNT = CFG["mount"]
PM = CFG["product_mm"]
TX = CFG["texts"]
VP = CFG["materials"]["variant_part"]
VS = CFG["materials"]["variant_suffix"]
IE = CFG["index_entry"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def metadata():
    variants = GLBJ["variants"]
    fam = {"family_id": FAMILY, "version": VERSION, "glb": GLB, "glb_sha256": GLBJ["sha256"],
           "shared_geometry": TX["shared_geometry"],
           "grouping_evidence": TX["grouping_evidence"],
           "product_mm": dict(PM, source=TX["product_source"]),
           "mount": MOUNT,
           "parts": {n["name"]: n["primitives"][0]["material"] for n in GLBJ["nodes"]},
           "variant_part": VP,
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
            "material_overrides": {VP: f"{full}{VS}"},
            "render_color_srgb": {VP: PHOTO_SRGB[sku], "basis": "공식 사진에서 뽑은 렌더용 값. 공식 색상값이 아니다"},
            "official_url": inv["url"], "checked_at": inv["checked_at"], "status": inv["status"],
            "product_dims_mm": dict(PM, order_original="사양표 W x H x D", source=TX["product_dims_source"]),
            "mount": MOUNT,
            "installation": {"file": f"metadata/installation/{sku}.json", "rule_ids": RULE_IDS,
                             "missing": CFG["installation"]["missing"],
                             "policy": "결과는 '적합 후보'가 최고. 설치 승인 아님"},
            "qa": {"appearance_total": APPEAR["skus"][sku]["total"], "appearance_file": "qa/appearance-score.json",
                   "dimension_file": "qa/dimension-check.json", "web_file": "qa/web-check.json"},
        })
    n_ko = {1: "한", 2: "두", 3: "세", 4: "네", 5: "다섯"}.get(len(SKUS), str(len(SKUS)))
    def replaces(sku):  # replaces_file: 파일 이름 하나, 또는 SKU마다 기존 파일이 다르면 {SKU: 파일 이름} (+ replaces_note {SKU: 설명})
        rep = IE.get("replaces_file")
        rep = rep.get(sku) if isinstance(rep, dict) else rep
        note = IE.get("replaces_note", {}).get(sku, "키·variant·layout·bbox_mm 는 그대로")
        return f"{rep} (기존 전달본) → {FAMILY}.glb. {note}" if rep else "새 항목"
    entry = {"models": {sku: {"file": f"{FAMILY}.glb", "variant": INV[sku]["full_code"], "layout": IE["layout"],
                              "bbox_mm": IE["bbox_mm"]} for sku in SKUS},
             "replaces": {sku: replaces(sku) for sku in SKUS},
             "target": f"apps/web/models/products/index.json 의 models 안 {n_ko} 항목만 바꾼다. index.json 전체를 바꾸지 않는다",
             "glb_copy_to": f"apps/web/models/products/{FAMILY}.glb"}
    write(FAM / "integration" / "housetwin-index-entry.json", entry)


WEB_FILES = [GLB, "metadata/family.json", *[f"metadata/{s}.json" for s in SKUS], *[f"metadata/installation/{s}.json" for s in SKUS],
             "references/sources.json", "integration/housetwin-index-entry.json", "integration/README.md", "integration/WEB-DEVELOPER-KO.md",
             "qa/appearance-score.json", "qa/dimension-check.json", "qa/installation-tests.json", "qa/glb-inspection.json",
             "qa/web-check.json", "qa/fusion-reopen.json", *[f"qa/renders/{s}-{v}.png" for s in SKUS for v in ("top", "oblique", "side")]]
SRC_FILES = [f"source/{FAMILY}.f3d", f"source/{FAMILY}.step", f"source/{FAMILY}.blend", f"source/textures/{FAMILY}_print.png",
             "metadata/geometry-spec.json", "metadata/build-config.json", "source/README-SOURCE.md"]
TOOLS = ["family.py", "run_family.py", "fusion_mcp.py", "fusion_build.py", "fusion_reopen_check.py", "print_lib.py", "make_print.py",
         f"prints/{FAMILY}.py", "blender_build.py", "blender_render_qa.py", "inspect_glb.py", "install_check.py"]


def print_deps(name, seen):
    """prints/<name> 가 불러 쓰는 다른 인쇄 배치(prints 안 "X.py" 문자열, 예: BEI3AMB4-E → BEI3AMBL-OE)도 원본 ZIP 에 넣는다"""
    pdir = ROOT / "tools/modeling/induction/prints"
    for dep in re.findall(r'"([\w-]+\.py)"', (pdir / name).read_text(encoding="utf-8")):
        if dep not in seen and dep != name and (pdir / dep).exists():
            seen.append(dep)
            print_deps(dep, seen)
    return seen


TOOLS += [f"prints/{d}" for d in print_deps(f"{FAMILY}.py", [])]


def manifest(compare):
    files = []
    for rel in WEB_FILES:
        p = FAM / rel
        files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha(p)})
    for c in compare:
        files.append({"path": f"qa/compare/{c.name}", "bytes": c.stat().st_size, "sha256": sha(c), "note": "공식 사진 포함"})
    files.append({"path": "integration/install_check.py", "bytes": (ROOT / "tools/modeling/induction/install_check.py").stat().st_size,
                  "sha256": sha(ROOT / "tools/modeling/induction/install_check.py"), "note": "설치 판정 참고 구현 (Python)"})
    m = {"package": PK["web_zip"], "version": VERSION, "created": PK["created"],
         "sku_count": len(SKUS), "unique_shape_count": 1, "families": [FAMILY], "skus": [INV[s]["full_code"] for s in SKUS],
         "supported": ["SKU별 색상 variant (KHR_materials_variants, 이름=전체 SKU)", "HouseTwin index.json 항목 교체 (키 유지)",
                       "조리대 접촉면 원점·정면 +Z·m 단위", "공식 치수·설치 규칙 JSON (출처·위치 포함)"],
         "verified": {"appearance_90": {s: APPEAR["skus"][s]["total"] for s in SKUS}, "dimension_max_dev_mm": PK["dimension_max_dev_mm"],
                      "web": PK["web_verified"]},
         "not_verified": PK["not_verified"],
         "files": files,
         "source_package": PK["source_zip"] + " (편집 원본, 웹 등록에는 필요 없음)"}
    write(FAM / "integration" / "package-manifest.json", m)
    return m


def build_zips(compare):
    DIST.mkdir(parents=True, exist_ok=True)
    web = DIST / PK["web_zip"]
    src = DIST / PK["source_zip"]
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
    compare = sorted(c for c in CMP.glob("*-compare.jpg") if c.name.split("-")[0] in SKUS) if CMP else []
    m = manifest(compare)
    web, src = build_zips(compare)
    rep = verify(web, src, m)
    w = rep["web_checks"]
    print("package", {k: (v["files"], v["bytes"], len(v["absolute_path_hits"])) for k, v in rep.items() if k.endswith(".zip")},
          "sha_mismatch", len(w["manifest_sha256_mismatch"]), "ext_uris", len(w["glb_external_uris"]), "variants", w["variants"],
          "index_ok", w["index_entry_files_exist"])


if __name__ == "__main__":
    main()
