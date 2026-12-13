"""공기청정기 가족 전달 메타데이터·안내 문서를 만들고 웹 ZIP·원본 ZIP 을 묶은 뒤, 새 폴더에 풀어 다시 검사한다.

사용: python tools/modeling/air-purifier/package_family.py <FAMILY> [<ZIP 출력 폴더>]
출력(레포): models/lg/air-purifier/<FAMILY>/
  metadata/{family.json,<SKU>.json}
  integration/{housetwin-index-entry.json,README.md,WEB-DEVELOPER-KO.md,package-manifest.json}
  references/sources.json, source/README-SOURCE.md, qa/package-verification.json
출력(로컬): 기본 _local/dist/HouseTwin-LG-AirPurifier-<FAMILY>-{web,source}-<버전>.zip. 풀어 본 결과는 <출력 폴더>/verify/
비교 이미지(공식 사진 포함)는 _local/work/<FAMILY>/qa_compare 에서 웹 ZIP qa/compare/ 로만 들어간다 (레포에는 넣지 않음).
빌트인은 본체 출력(install builtin_body) = index.json, 파우셋 출력(install builtin_faucet) = companions.json (offset_m = 본체 바닥 가운데 기준 [x, 위, 앞]).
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
from family import ROOT, TOOLS, Family, photo_file  # noqa: E402

F = Family(sys.argv[1])
FAM, CFG, FID = F.dir, F.cfg, F.id
PK = CFG["package"]
VERSION = PK["version"]
DIST = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "_local" / "dist"
WEB_ZIP, SRC_ZIP = f"HouseTwin-LG-AirPurifier-{FID}-web-{VERSION}.zip", f"HouseTwin-LG-AirPurifier-{FID}-source-{VERSION}.zip"
CMP = ROOT / "_local" / "work" / FID / "qa_compare"
GLBJ, APPEAR, DIM, WEB = (F.json(f"qa/{n}.json") for n in ("glb-inspection", "appearance-score", "dimension-check", "web-check"))
TX, IE = CFG["texts"], CFG.get("index_entry", {})
TARGETS = json.loads((ROOT / "docs/modeling/air-purifier/targets.json").read_text(encoding="utf-8"))
TGRP = next(g for g in TARGETS["groups"] if g["family_id"] == FID)
TG = {s["sku"]: s for s in TGRP["skus"]}
INSTALL_KO = {"floor": "바닥형(이동형)", "stand": "스탠드형(월핏, 바닥에 하단 스탠드)", "builtin_faucet": "-"}
SUFFIX = "." + F.full(F.skus[0]).split(".")[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_text(rel, text):
    p = FAM / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def glb(oid):
    return f"web/{oid}.glb"


def bb(o):
    b = F.geo(o["id"])["bbox_mm"]
    return {"w": b["w"], "h": b["h"], "d": b["d"]}


def views(sku):
    return list(F.sku_views(sku))


def max_dev():
    return DIM["max_abs_dev_mm"]


def main_out(sku):
    os_ = F.outputs_of(sku)
    return next((o for o in os_ if o["install"] != "builtin_faucet"), os_[0])


def faucet_out(sku):
    return next((o for o in F.outputs_of(sku) if o["install"] == "builtin_faucet"), None)


# ---------- 메타데이터 ----------
def metadata():
    outs = []
    for o in F.outputs:
        g = GLBJ[o["id"]]
        outs.append({"id": o["id"], "install": o["install"], "install_ko": INSTALL_KO[o["install"]], "glb": glb(o["id"]), "glb_sha256": g["sha256"],
                     "bytes": g["bytes"], "size_mm_glb": g["size_mm"], "bbox_mm": bb(o), "bbox_basis": F.geo(o["id"]).get("bbox_basis"),
                     "parts": {n["name"]: n["primitives"][0]["material"] for n in g["nodes"]},
                     "variants": [{"index": i, "name": v, "sku": v.split(".")[0], "metadata": f"metadata/{v.split('.')[0]}.json"} for i, v in enumerate(g["variants"])]})
    F.write("metadata/family.json", {"family_id": FID, "category": "air-purifier", "version": VERSION, "install": TGRP["install"],
                                     "shared_geometry": TX["shared_geometry"], "grouping_evidence": TX["grouping_evidence"], "outputs": outs,
                                     "color_roles": sorted(CFG["materials"].get("roles", {})),
                                     "origin": TX.get("origin", "출력 bbox 바닥 가운데 (x·z 는 bbox 가운데)"), "axes": "m, Y 위, 정면 +Z, 배율 1",
                                     "loader_note": "HouseTwin viewer.js loadVariant 가 index.json 의 variant(=전체 SKU) 이름으로 KHR_materials_variants 를 고른다 (qa/web-check.json)"})
    for sku in F.skus:
        sc, tg, o = F.sku_cfg(sku), TG[sku], main_out(sku)
        full = sc["full"]
        fo = faucet_out(sku)
        F.write(f"metadata/{sku}.json", {
            "sku": sku, "full_code": full, "name": tg["name"], "color": tg["color"], "category_sub": tg["category_sub"], "family_id": FID,
            "install": o["install"], "output": o["id"], "glb": glb(o["id"]), "variant_name": full, "variant_index": GLBJ[o["id"]]["variants"].index(full),
            **({"companion": {"output": fo["id"], "glb": glb(fo["id"]), "variant_name": full, "offset_m": CFG["companion_offset_m"]}} if fo else {}),
            "official_url": tg["product_url"], "checked_at": PK["created"], "official_spec": tg["official_spec"], "glb_bbox_mm": bb(o),
            "installation": {"file": f"metadata/installation/{sku}.json", "policy": "결과는 '적합 후보'가 최고. 설치 승인 아님"},
            "qa": {"appearance_total": APPEAR["skus"][sku]["total"], "appearance_file": "qa/appearance-score.json", "dimension_file": "qa/dimension-check.json",
                   "install_tests_file": "qa/installation-tests.json", "web_file": "qa/web-check.json"},
            "notes": tg.get("notes", []) + ([CFG["appearance"]["per_sku_note"][sku]] if CFG["appearance"].get("per_sku_note", {}).get(sku) else [])})
    models, comps = {}, {}
    for sku in F.skus:
        o = main_out(sku)
        models[sku] = {"file": f"{o['id']}.glb", "variant": F.full(sku), "layout": "handoff", "bbox_mm": bb(o)}
        fo = faucet_out(sku)
        if fo:
            comps[sku] = {"file": f"{fo['id']}.glb", "variant": F.full(sku), "offset_m": CFG["companion_offset_m"]}
    replaced = {s: {"existing_file": TG[s].get("existing_web_file"), "existing_bbox_mm": TG[s].get("existing_web_bbox_mm", TG[s].get("existing_web_bbox")),
                    **({"existing_companion": IE["existing_companions"][s]} if s in IE.get("existing_companions", {}) else {}),
                    **({"existing_file_used_by": TARGETS["web_existing"]["keys"][s]["file_used_by"],
                        "existing_file_shared_with_other_keys": [k for k in TARGETS["web_existing"]["keys"][s]["file_used_by"] if k not in F.skus]}
                       if s in TARGETS.get("web_existing", {}).get("keys", {}) else {})}
                for s in F.skus if TG[s].get("existing_web_key")}
    F.write("integration/housetwin-index-entry.json", {
        "status": "제안 (웹개발자 결정 전). index.json 에 아직 반영하지 않음",
        "key_policy": "키 = SKU 코드(전체 코드에서 접미 뺀 것) = data/catalog/products.json 의 sku 와 같음",
        "models": models, **({"companions": comps, "companions_target": "apps/web/models/products/companions.json 의 models 에 더한다"} if comps else {}),
        "replaces_existing_keys": replaced,
        "keep_existing": IE.get("keep_existing", {}),
        "target": "apps/web/models/products/index.json 의 models 에 위 키만 더하거나(새 키) 바꾼다(replaces_existing_keys). index.json 전체를 바꾸지 않는다",
        "glb_copy_to": [f"apps/web/models/products/{o['id']}.glb" for o in F.outputs]})


def sources():
    skus = []
    for sku in F.skus:
        sc, tg = F.sku_cfg(sku), TG[sku]
        skus.append({"sku": sku, "full_code": sc["full"], "product_url": tg["product_url"], "spec_checked_at": PK["created"],
                     "manuals": tg["manuals"], "gallery": [g["large"] for g in tg["gallery"]["items"]],
                     "photos_used": {v: photo_file(pm, m).name for v, (pm, m) in F.sku_views(sku).items()}})
    F.write("references/sources.json", {"family_id": FID, "checked_at": PK["created"], "general": TARGETS["sources"],
                                        "install_guide": TARGETS["install_guide"],
                                        "skus": skus, "local_only": "PDF·사진 원본은 _local/lge/air-purifier/ (Git 제외). 비교 이미지만 웹 ZIP qa/compare/ 에 들어감"})


def docs():
    rows_out = "\n".join(f"| `{glb(o['id'])}` | {INSTALL_KO[o['install']]} | {', '.join(F.full(s) for s in o['skus'])} | "
                         f"{GLBJ[o['id']]['size_mm']['x_w']:g}×{GLBJ[o['id']]['size_mm']['y_h']:g}×{GLBJ[o['id']]['size_mm']['z_d']:g} mm | {GLBJ[o['id']]['bytes']:,} B |"
                         for o in F.outputs)
    idx = F.json("integration/housetwin-index-entry.json")
    idx_lines = ",\n".join(f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in idx["models"].items())
    comp_lines = ",\n".join(f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in idx.get("companions", {}).items())
    appear = ", ".join(f"{s} {APPEAR['skus'][s]['total']}" for s in F.skus)
    web = WEB["browser_check"]
    write_text("integration/README.md", f"""# {FID} 전달 묶음 ({VERSION})

LG 공기청정기 형상 그룹 `{FID}` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
{rows_out}

- 크기 근거: {'; '.join(F.geo(o['id']).get('bbox_basis', '') for o in F.outputs)}.
- 치수 최대 편차 {max_dev():g} mm, 외관 점수 {appear} (90점 이상 기준).
- 웹 검수: {web['result']}. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
""")
    rep = idx["replaces_existing_keys"]
    def _bb(b):
        return "x".join(f"{b[k]:g}" for k in ("w", "h", "d")) if isinstance(b, dict) else str(b)

    def _sh(v):
        o = v.get("existing_file_shared_with_other_keys")
        if o is None:
            return ""
        return f" 기존 파일을 같이 쓰는 다른 키: {', '.join(o)} → 기존 파일은 지우지 마세요." if o else " 기존 파일을 다른 키가 쓰지 않습니다."
    rep_md = ("\n".join(f"- `{k}`: 지금 `{v['existing_file']}` (bbox {_bb(v['existing_bbox_mm'])} mm) → 이 묶음 파일로 **바꿉니다**.{_sh(v)}" for k, v in rep.items())
              if rep else "- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.")
    keep_md = "".join(f"- `{k}`: {v}\n" for k, v in idx.get("keep_existing", {}).items())
    comp_md = (f"""
3. 파우셋은 `apps/web/models/products/companions.json` 의 `models` 에 더합니다 (본체 바닥 가운데 기준 offset_m [x, 위, 앞]).

```json
{comp_lines}
```
""" if comp_lines else "")
    write_text("integration/WEB-DEVELOPER-KO.md", f"""# LG 공기청정기 {FID} — 웹개발자 적용 안내 ({VERSION})

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | {', '.join(F.full(s) for s in F.skus)} ({len(F.skus)}개) |
| GLB | {', '.join(f'`{glb(o["id"])}`' for o in F.outputs)} (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | {TX['shared_geometry']} |
| 묶은 근거 | {TX['grouping_evidence']} |
| 브라우저 검수 | {web['result']} (`qa/web-check.json`) |

## 1. 복사할 파일
1. {', '.join(f'`{glb(o["id"])}`' for o in F.outputs)} → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
{idx_lines}
```
{comp_md}
{rep_md}
{keep_md}
## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- {TX.get('origin', '원점 = bbox 바닥 가운데')}.
{TX.get('coord_note_md', '')}
## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- {TX['color_note']}
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. {TX['install_note']}
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
{TX['decide_md']}
## 6. 테스트 방법
{TX['test_md']}
## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
{TX['not_verified_md']}
""")
    est = [e["item"] for o in F.outputs for e in F.geo(o["id"]).get("estimates", [])]
    rows_src = "\n".join(f"| `source/{o['id']}.f3d` · `.step` · `.blend` | {INSTALL_KO[o['install']]}. F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), "
                         f"BLEND 는 재질·인쇄 데칼·SKU variant ({len(o['skus'])}개) | Fusion / Blender 5.3 |" for o in F.outputs)
    write_text("source/README-SOURCE.md", f"""# {FID} 편집 원본 ({VERSION})

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
{rows_src}
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 ({len(est)}개): {'; '.join(est) if est else '없음'}.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/{FID}/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py {FID}` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/{FID}/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
""")


# ---------- 묶기·검사 ----------
def web_files():
    return [*(glb(o["id"]) for o in F.outputs), "metadata/family.json", *[f"metadata/{s}.json" for s in F.skus],
            *[f"metadata/installation/{s}.json" for s in F.skus], "references/sources.json",
            "integration/housetwin-index-entry.json", "integration/README.md", "integration/WEB-DEVELOPER-KO.md",
            "qa/appearance-score.json", "qa/dimension-check.json", "qa/installation-tests.json", "qa/glb-inspection.json",
            "qa/web-check.json", "qa/fusion-reopen.json", *[f"qa/renders/{s}-{v}.png" for s in F.skus for v in views(s)]]


def src_files():
    return [*(f"source/{o['id']}.{e}" for o in F.outputs for e in ("f3d", "step", "blend")),
            *(f"source/textures/{p.name}" for p in sorted((FAM / "source/textures").glob("*.png"))),
            "metadata/geometry-spec.json", "metadata/build-config.json", "metadata/photo-cameras.json", "source/README-SOURCE.md"]


TOOL_FILES = ["family.py", "run_family.py", "fusion_mcp.py", "fusion_build.py", "fusion_reopen_check.py", "make_decal.py", "blender_build.py",
              "blender_render_qa.py", "inspect_glb.py", "fit_camera.py", "make_compare.py", "install_rules.py", "install_check.py", "qa_family.py", "package_family.py", "web_check_glb.py"]


def manifest(compare):
    files = [{"path": r, "bytes": (FAM / r).stat().st_size, "sha256": sha(FAM / r)} for r in web_files()]
    files += [{"path": f"qa/compare/{c.name}", "bytes": c.stat().st_size, "sha256": sha(c), "note": "공식 사진 포함"} for c in compare]
    ic = TOOLS / "install_check.py"
    files.append({"path": "integration/install_check.py", "bytes": ic.stat().st_size, "sha256": sha(ic), "note": "설치 판정 참고 구현 (Python)"})
    m = {"package": WEB_ZIP, "version": VERSION, "created": PK["created"], "family_id": FID, "sku_count": len(F.skus), "glb_count": len(F.outputs),
         "skus": [F.full(s) for s in F.skus], "outputs": {o["id"]: [F.full(s) for s in o["skus"]] for o in F.outputs},
         "supported": ["SKU별 색·인쇄 variant (KHR_materials_variants, 이름=전체 SKU)", "원점 = bbox 바닥 가운데, m 단위·Y 위·정면 +Z",
                       "공식 치수·설치 규칙 JSON (출처 포함)"],
         "verified": {"appearance_90": {s: APPEAR["skus"][s]["total"] for s in F.skus}, "dimension_max_dev_mm": max_dev(),
                      "install_tests": "qa/installation-tests.json", "web": WEB["browser_check"]["result"]},
         "not_verified": WEB["browser_check"].get("not_verified", []), "files": files, "source_package": SRC_ZIP + " (편집 원본, 웹 등록에는 필요 없음)"}
    F.write("integration/package-manifest.json", m)
    return m


def build_zips(compare):
    DIST.mkdir(parents=True, exist_ok=True)
    web, src = DIST / WEB_ZIP, DIST / SRC_ZIP
    with zipfile.ZipFile(web, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in web_files() + ["integration/package-manifest.json"]:
            z.write(FAM / rel, rel)
        for c in compare:
            z.write(c, f"qa/compare/{c.name}")
        z.write(TOOLS / "install_check.py", "integration/install_check.py")
    with zipfile.ZipFile(src, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in src_files():
            z.write(FAM / rel, f"{FID}/{rel}")
        for t in TOOL_FILES:
            z.write(TOOLS / t, f"{FID}/tools/{t}")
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
        hits = [str(p.relative_to(d)) for p in d.rglob("*") if p.suffix.lower() in (".json", ".md", ".py", ".txt")
                and re.search(r"[A-Za-z]:[\\/]+Users|scratch" + "pad|App" + "Data", p.read_text(encoding="utf-8", errors="ignore"))]
        rep[zp.name] = {"files": len(names), "bytes": zp.stat().st_size, "absolute_path_hits": hits}
    d = out / web.stem
    bad = [f["path"] for f in m["files"] if sha(d / f["path"]) != f["sha256"]]
    glbs = {}
    for o in F.outputs:
        b = (d / glb(o["id"])).read_bytes()
        j = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
        glbs[o["id"]] = {"external_uris": [x.get("uri") for x in j.get("buffers", []) + j.get("images", []) if x.get("uri")],
                         "variants": [v["name"] for v in j["extensions"]["KHR_materials_variants"]["variants"]]}
    idx = json.loads((d / "integration/housetwin-index-entry.json").read_text(encoding="utf-8"))
    ents = list(idx["models"].values()) + list(idx.get("companions", {}).values())
    rep["web_checks"] = {"manifest_sha256_mismatch": bad, "glbs": glbs,
                         "index_entry_files_exist": all((d / "web" / e["file"]).exists() for e in ents),
                         "index_variants_in_glb": all(e["variant"] in glbs[e["file"][:-4]]["variants"] for e in ents)}
    F.write("qa/package-verification.json", rep)
    return rep


def main():
    metadata()
    sources()
    docs()
    compare = sorted(c for c in CMP.glob("*-compare.jpg") if c.name.split("-")[0] in F.skus) if CMP.exists() else []
    m = manifest(compare)
    web, src = build_zips(compare)
    rep = verify(web, src, m)
    w = rep["web_checks"]
    print("package", {k: (v["files"], v["bytes"], len(v["absolute_path_hits"])) for k, v in rep.items() if k.endswith(".zip")},
          "sha_mismatch", len(w["manifest_sha256_mismatch"]), "ext_uris", sum(len(g["external_uris"]) for g in w["glbs"].values()),
          "index_ok", w["index_entry_files_exist"], w["index_variants_in_glb"])


if __name__ == "__main__":
    main()
