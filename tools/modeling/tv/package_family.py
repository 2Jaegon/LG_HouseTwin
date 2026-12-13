"""TV 가족 전달 메타데이터·안내 문서를 만들고 웹 ZIP·원본 ZIP 을 묶은 뒤, 새 폴더에 풀어 다시 검사한다.

사용: python tools/modeling/tv/package_family.py <FAMILY> [<ZIP 출력 폴더>]
출력(레포): models/lg/tv/<FAMILY>/
  metadata/{family.json,<SKU>.json}
  integration/{housetwin-index-entry.json,README.md,WEB-DEVELOPER-KO.md,package-manifest.json}
  references/sources.json, source/README-SOURCE.md, qa/package-verification.json
출력(로컬): 기본 _local/dist/ 에 build-config.json package.web_zip·source_zip 이름. 풀어 본 결과는 <출력 폴더>/verify/
비교 이미지(공식 사진 포함)는 _local/work/<FAMILY>/qa_compare 에서 웹 ZIP qa/compare/ 로만 들어간다 (레포에는 넣지 않음).
가족 하나가 GLB 여러 개(크기 × 스탠드형/벽걸이형)를 내므로 모든 값은 build-config outputs 를 따라 돈다.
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
from family import ROOT, TOOLS, Family, glb_frame  # noqa: E402

F = Family(sys.argv[1])
FAM, CFG, PK, FID = F.dir, F.cfg, F.cfg["package"], F.id
DIST = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "_local" / "dist"
CMP = ROOT / "_local" / "work" / FID / "qa_compare"
VERSION = PK["version"]
GLBJ = F.json("qa/glb-inspection.json")
APPEAR = F.json("qa/appearance-score.json")
DIM = F.json("qa/dimension-check.json")
WEB = F.json("qa/web-check.json")
TX, IE, MAT = CFG["texts"], CFG["index_entry"], CFG["materials"]
VP, VS = MAT["variant_part"], MAT["variant_suffix"]
TARGETS = json.loads((ROOT / "docs/modeling/tv/targets.json").read_text(encoding="utf-8"))
TG = {s["sku"]: s for g in TARGETS["groups"] if g["family_id"] == FID for s in g["skus"]}
INSTALL_KO = {"stand": "스탠드형", "wall": "벽걸이형"}
VIEWS = ("front", "side", "back", "oblique", "logo")


def g(v):
    return f"{round(v, 3):g}"


def outs_of(kind):
    return [o for o in F.outputs if o["install"] == kind]


def joined(vals):
    """크기마다 값이 같으면 하나, 다르면 '·' 로 잇는다 (순서 유지)"""
    seen = []
    for v in vals:
        if v not in seen:
            seen.append(v)
    return "·".join(seen)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_text(rel, text):
    p = FAM / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def glb(oid):
    return f"web/{oid}.glb"


def bbox_mm(o):
    P = F.size(o["size"])
    return glb_frame(P, o["install"])[2]


def max_dev():
    devs = [abs(r["dev_glb_mm"]) for rows in DIM["outputs"].values() for r in rows if r.get("dev_glb_mm") is not None]
    return max(devs) if devs else None


def inst(sku):
    return F.json(f"metadata/installation/{sku}.json")


# ---------- 메타데이터 ----------
def metadata():
    outs = []
    for o in F.outputs:
        g = GLBJ[o["id"]]
        outs.append({"id": o["id"], "size_in": int(o["size"]), "install": o["install"], "install_ko": INSTALL_KO[o["install"]],
                     "glb": glb(o["id"]), "glb_sha256": g["sha256"], "bytes": g["bytes"], "size_mm_glb": g["size_mm"],
                     "official_bbox_mm": bbox_mm(o),
                     "parts": {n["name"]: n["primitives"][0]["material"] for n in g["nodes"]},
                     "variants": [{"index": i, "name": v, "sku": v.split(".")[0], "metadata": f"metadata/{v.split('.')[0]}.json"}
                                  for i, v in enumerate(g["variants"])]})
    write_fam = {"family_id": FID, "category": "tv", "version": VERSION, "shared_geometry": TX["shared_geometry"],
                 "grouping_evidence": TX["grouping_evidence"], "product_source": TX["product_source"],
                 "outputs": outs, "variant_part": VP,
                 "origin": {"stand": "바닥(다리 밑면)의 가운데, 다리 앞뒤 끝 사이 가운데가 z=0", "wall": "본체 아래 끝의 가운데, 몸체 앞(턱)~뒤 가운데 판 사이 가운데가 z=0"},
                 "axes": "m, Y 위, 정면(화면) +Z, 배율 1",
                 "loader_note": "HouseTwin viewer.js loadVariant 가 index.json 의 variant(=전체 SKU) 이름으로 KHR_materials_variants 를 고른다 (qa/web-check.json 로더 검사)"}
    F.write("metadata/family.json", write_fam)
    for o in F.outputs:
        variants = GLBJ[o["id"]]["variants"]
        for sku in o["skus"]:
            sc, tg, ins = F.sku_cfg(sku), TG.get(sku, {}), inst(sku)
            full = sc["full"]
            F.write(f"metadata/{sku}.json", {
                "sku": sku, "full_code": full, "model_name": sc["model_name"], "family_id": FID, "output": o["id"],
                "install_type": INSTALL_KO[o["install"]], "size_in": int(o["size"]), "screen_cm": tg.get("screen_cm"),
                "display": tg.get("display"), "glb": glb(o["id"]), "variant_name": full, "variant_index": variants.index(full),
                "material_overrides": {VP: f"{full}{VS}"}, "logo": sc["logo"],
                "official_url": sc["url"], "checked_at": PK["created"],
                "product_dims_mm": ins["product_mm"], "glb_bbox_mm": bbox_mm(o),
                "included_part": tg.get("included_part"),
                "installation": {"file": f"metadata/installation/{sku}.json",
                                 "policy": "결과는 '적합 후보'가 최고. 설치 승인 아님"},
                "qa": {"appearance_total": APPEAR["skus"][sku]["total"], "appearance_file": "qa/appearance-score.json",
                       "dimension_file": "qa/dimension-check.json", "install_tests_file": "qa/installation-tests.json",
                       "web_file": "qa/web-check.json"},
                "notes": tg.get("notes", []),
            })
    models = {}
    for o in F.outputs:
        b = bbox_mm(o)
        for sku in o["skus"]:
            models[sku] = {"file": f"{o['id']}.glb", "variant": F.full(sku), "layout": IE["layout"],
                           "bbox_mm": {"w": b["w"], "h": b["h"], "d": b["d"]}}
    by_model = {}
    for s in CFG["skus"]:
        by_model.setdefault(s["model_name"], []).append(s["sku"])
    clash = {m: v for m, v in by_model.items() if len(v) > 1}
    F.write("integration/housetwin-index-entry.json", {
        "status": "제안 (웹개발자 결정 전). index.json 에 아직 반영하지 않음",
        "key_policy": IE["key_policy"],
        "models": models,
        "model_name_key_clash": {m: {"skus": v, "note": "같은 model_name 에 스탠드형·벽걸이형 GLB 가 둘 다 있어 model_name 키로는 하나만 둘 수 있다"}
                                 for m, v in clash.items()},
        "if_model_name_keys_kept": "지금처럼 model_name 키를 쓰면 키당 GLB 하나: 스탠드형(…S)을 기본으로 두고 벽걸이형은 별도 키가 필요하다. 결정은 웹개발자",
        "existing_untouched": IE["existing"],
        "target": "apps/web/models/products/index.json 의 models 에 위 키만 더한다. index.json 전체를 바꾸지 않는다",
        "glb_copy_to": [f"apps/web/models/products/{o['id']}.glb" for o in F.outputs],
    })


# ---------- 안내 문서 ----------
def sources():
    skus = []
    for sku in F.skus:
        sc, tg = F.sku_cfg(sku), TG.get(sku, {})
        man = tg.get("manual", {})
        skus.append({"sku": sku, "full_code": sc["full"], "model_name": sc["model_name"], "product_url": sc["url"],
                     "spec_checked_at": PK["created"], "user_manual_pdf": man.get("user_manual_pdf"),
                     "install_quick_guide_pdf": man.get("install_quick_guide_pdf"), "eguide_html": man.get("eguide_html"),
                     "gallery_dir": tg.get("gallery_dir"), "photos_used": {k: f"{sc['photo_model']}_large-{v}.jpg" for k, v in
                                                                          {"front": "m04", "side": "m05", "back": "m06", "oblique": "m07"}.items()},
                     **({"logo_photo": f"{F.logo_photo(sku, F.output_of(sku)['size'])[0]}_large-m04.jpg"} if "logo_photo_model" in sc else {}),
                     "photo_note": TX.get("sources_photo_note", "사진은 상세 페이지 갤러리(스탠드형 페이지 사진을 벽걸이형 SKU 에도 씀). 레포에는 넣지 않고 _local/lge/tv/gallery 에만")})
    F.write("references/sources.json", {"family_id": FID, "checked_at": PK["created"], "general": TARGETS["sources"],
                                        "manual_pages": CFG["installation"]["manual_pages"], "skus": skus,
                                        "local_only": "PDF·사진 원본은 _local/ (Git·ZIP 제외)"})


def estimated_list():
    """geometry-spec 에서 사진 추정 값 이름을 모은다"""
    names = []

    def walk(o, path):
        if isinstance(o, dict):
            if o.get("estimated") is True or str(o.get("status", "")).startswith("사진"):
                names.append(path)
                return
            for k, v in o.items():
                walk(v, f"{path}.{k}" if path else k)
    for size, P in F.spec["sizes"].items():
        walk(P, f"sizes.{size}")
    return names


def docs():
    rows_out = "\n".join(
        f"| `{glb(o['id'])}` | {o['size']}형 {INSTALL_KO[o['install']]} | {', '.join(F.full(s) for s in o['skus'])} | "
        f"{GLBJ[o['id']]['size_mm']['x_w']:g}×{GLBJ[o['id']]['size_mm']['y_h']:g}×{GLBJ[o['id']]['size_mm']['z_d']:g} mm | {GLBJ[o['id']]['bytes']:,} B |"
        for o in F.outputs)
    idx = F.json("integration/housetwin-index-entry.json")
    idx_lines = ",\n".join(f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in idx["models"].items())
    appear = ", ".join(f"{s} {APPEAR['skus'][s]['total']}" for s in F.skus)
    web = WEB["browser_check"]
    wd = [F.size(o["size"])["official"]["without_stand_mm"]["d"] for o in outs_of("wall")]
    wall_depth_note = (f"(벽걸이형 깊이 {joined([g(d + 0.05) for d in wd])} 는 로고 데칼 0.05 mm 포함, 몸체는 {joined([g(d) for d in wd])})" if wd else "")
    write_text("integration/README.md", f"""# {FID} 전달 묶음 (v{VERSION.lstrip('v')})

LG TV 형상 그룹 `{FID}` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
{rows_out}

- 크기는 사양표 공식값입니다{wall_depth_note}.
- 치수 최대 편차 {max_dev():g} mm, 외관 점수 {appear} (90점 이상 기준).
- 웹 검수: {web['result']}. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`). 키 규칙은 웹개발자가 정합니다.
""")
    wall_outs, stand_outs = outs_of("wall"), outs_of("stand")
    rp = [(o["size"], g(glb_frame(F.size(o["size"]), "wall")[0] - F.size(o["size"])["rear_plate"]["d"])) for o in wall_outs]
    rp_z = (f"{rp[0][1]} mm" if len(rp) == 1 else " · ".join(f"{z} mm({sz}형)" for sz, z in rp)) if rp else "null"
    stand_d = joined([g(F.size(o["size"])["official"]["stand_wd_mm"]["d"]) for o in stand_outs])
    wparts = []
    for o in wall_outs:
        wp = F.size(o["size"])["official"]["wall_part"]
        # 사양에서 "(벽밀착 벽걸이" 로 확인된 거치대만 벽밀착 표시 (설명서 조건 문장만 인용한 것은 미확인)
        t = wp.split()[0] + (", 벽밀착" if "(벽밀착 벽걸이" in wp else ", 벽밀착 여부 미확인")
        if t not in wparts:
            wparts.append(t)
    vesa = joined([chr(183).join(f"{v['w']}×{v['h']}" for v in (F.size(o['size'])['official'].get('vesa_options_mm') or [F.size(o['size'])['official']['vesa_mm']])) for o in F.outputs])  # 규격 여럿이면 1000×700·1000×500
    ex_s = next((o["skus"][0] for o in stand_outs), None)
    ex_w = next((o["skus"][-1] for o in wall_outs), None)
    m3 = lambda b: "×".join(f"{b[k] / 1000:.3f}" for k in ("w", "h", "d"))  # noqa: E731
    # 벽걸이형 출력이 없거나(32LB650) model_name 이 겹치지 않는 그룹은 해당 줄을 뺀다 (그룹 1·2 글은 그대로)
    clash = idx["model_name_key_clash"]
    key_md = ("- 지금 index.json 키는 model_name(…NA/…EA)입니다. 그런데 이 그룹은 **같은 model_name 에 스탠드형·벽걸이형 GLB 가 둘** 있습니다\n"
              f"  ({', '.join(f'{m}: {chr(183).join(v[chr(115) + chr(107) + chr(117) + chr(115)])}' for m, v in clash.items())})." if clash else
              "- 지금 index.json 키는 model_name(…NA/…EA)입니다. 이 그룹은 model_name 하나에 GLB 하나라 겹치지 않지만, 다른 TV 그룹과 같게 SKU 코드 키를 제안합니다.")
    keep_md = "- model_name 키를 그대로 쓰려면 키당 하나만 둘 수 있으니 스탠드형을 기본으로 두고 벽걸이형은 따로 정해 주세요.\n" if clash else ""
    wall_name_md = ("- 앱은 카탈로그 이름에 \"벽걸이\"가 있으면 벽 부착(mount_kind wall)으로 놓습니다. 벽걸이형 SKU 를 카탈로그에 넣을 때 이름을 확인하세요.\n"
                    if wall_outs else "")
    wall_coord_md = (f"- 벽걸이형: 원점 = 본체 아래 끝 가운데, 뒤 가운데 판(벽에 닿는 면)이 z = {rp_z}. 앱 wallmount.js 가 물건 가운데를 벽 + d/2 에 두므로 뒷면이 벽에 붙습니다.\n"
                     f"- 벽걸이 거치대({'; '.join(wparts)}) 형상과 벽~뒷면 거리는 공식 자료에 없어 넣지 않았습니다(`wall_projection_depth_mm: null`).\n" if wall_outs else "")
    flush_all = all("(벽밀착 벽걸이" in F.size(o["size"])["official"]["wall_part"] for o in wall_outs)
    wall_rule_md = ((" 벽걸이형은 벽 재질 예시(콘크리트·자연석·조적 벽돌)와 벽밀착 거치대." if flush_all else
                     " 벽걸이형은 벽 재질 예시(콘크리트·자연석·조적 벽돌)와 설명서 문구 '벽밀착 벽걸이로 설치한 경우 벽에 밀착'(거치대가 벽밀착형인지는 확인 못 한 것 있음).")
                    if wall_outs else "")
    # 벽걸이형만인 그룹(OLED77C6-WALL)은 스탠드 줄·다리 재질을 뺀다 (그룹 1~4 글은 같음)
    stand_coord_md = (f"- 스탠드형: 원점 = 바닥(다리 밑면) 가운데. 다리만 y=0 에 닿습니다. 다리 발판 앞뒤 {stand_d} mm 의 가운데가 z=0 이라 몸체는 z 로 치우쳐 있습니다(사양표 깊이 {stand_d} = 다리 앞뒤 끝).\n" if stand_outs else "")
    stand_rule_md = " 스탠드형은 천장·옆벽 10 cm, 뒷벽 10 cm(“모델별로 상이할 수 있습니다”), 가구 가장자리에 걸치지 않기." if stand_outs else ""
    parts = MAT['parts'] if isinstance(MAT.get('parts'), dict) else {}
    body_mats = sorted({m for k, m in parts.items() if stand_outs or k != 'Stand'})
    # 나사 규격이 설명서에 있는 그룹(115QNED90 M8)은 '공식 자료에 없는 값' 목록에서 뺀다 (그룹 1~5 글은 같음)
    null_md = ("" if all(F.size(o['size'])['vesa_holes'].get('screw') for o in F.outputs) else "VESA 나사 규격, ") + "벽 돌출 깊이, 벽걸이 주변 간격 숫자"
    tests = []
    if stand_outs:
        tests.append(f"샘플 집 거실 가구 위에 스탠드형(예: {ex_s})을 놓고 크기 {m3(bbox_mm(F.output_of(ex_s)))} m, 다리만 가구 윗면에 닿는지, 화면이 방 쪽(+Z)인지 봅니다.")
    if wall_outs:
        tests.append(f"벽에 벽걸이형(예: {ex_w})을 붙이고 크기 {m3(bbox_mm(F.output_of(ex_w)))} m, 뒷면이 벽에 붙는지 봅니다.")
    tests.append(TX.get("logo_test_note", "SKU 를 바꿔 턱 오른쪽 로고(LG 마크 / LG QNED)가 바뀌는지, 새로고침 뒤 SKU 가 유지되는지 봅니다."))
    tests.append(TX.get("web_test_note", "로더 검사는 통과했지만 편집기 배치는 하지 못했습니다(로컬에 usd-core 없음). 위 1~3을 등록 뒤 확인해 주세요."))
    tests_md = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(tests))
    wall_left_md = "- 벽걸이 거치대 치수·벽 돌출 깊이 (공식 자료 없음).\n" if wall_outs else ""
    write_text("integration/WEB-DEVELOPER-KO.md", f"""# LG TV {FID} — 웹개발자 적용 안내 (v{VERSION.lstrip('v')})

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | {', '.join(F.full(s) for s in F.skus)} ({len(F.skus)}개) |
| GLB | {', '.join(f'`{glb(o["id"])}`' for o in F.outputs)} (텍스처 내장, 카메라·조명 없음) |
| 공통 형상 | {TX['shared_geometry']} |
| 묶은 근거 | {TX['grouping_evidence']} |
| 브라우저 검수 | {web['result']} (`qa/web-check.json`) |

## 1. 복사할 파일
1. {', '.join(f'`{glb(o["id"])}`' for o in F.outputs)} → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 항목을 **더합니다**. 파일 전체를 바꾸지 마세요.

### 키 규칙 (결정 필요)
{key_md}
- 제안: 키 = SKU 코드(전체 코드에서 `.AKRG` 뺀 것). 아래가 `housetwin-index-entry.json` 의 `models` 입니다.

```json
{idx_lines}
```

{keep_md}{IE.get("existing_note_md", "")}
{wall_name_md}
## 2. 좌표·단위
- GLB: m, Y 위, 정면(화면) +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
{stand_coord_md}{wall_coord_md}
## 3. 색·로고 연결
- GLB 마다 `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 바뀌는 것은 턱 위 로고 데칼(`{VP}`) 재질 `<전체 SKU>{VS}` 하나입니다({TX.get("logo_note", "NU850 = LG 마크, QNED8M·QNED65 = LG QNED 글자")}). 몸체 재질({', '.join(body_mats)})은 공통입니다.
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게·VESA {vesa}, 설명서(쪽 번호 포함) 문구.{stand_rule_md}{wall_rule_md}
- 공식 자료에 없는 값은 `value: null` + `reason` ({null_md}). 추정값으로 채우지 마세요. VESA 구멍 높이는 사진 추정으로 표시했습니다.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site, config)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 테스트 방법
{tests_md}

## 6. 되돌리기
- index.json 에 더한 키를 지우고 GLB 파일을 지우면 끝입니다(기존 항목은 바꾸지 않았음).

## 7. 확인하지 못한 것
- 앱 편집기에서의 배치·새로고침 유지 (`qa/web-check.json` editor_placement).
- 화면 반사·뒷면 광택이 웹 조명에서 사진처럼 보이는지: Blender Cycles 렌더로만 비교했습니다.
{wall_left_md}""")
    est = estimated_list()
    rows_src = "\n".join(
        f"| `source/{o['id']}.f3d` · `.step` · `.blend` | {o['size']}형 {INSTALL_KO[o['install']]}. F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·로고 데칼·SKU variant ({len(o['skus'])}개) | Fusion / Blender 5.3 |"
        for o in F.outputs)
    write_text("source/README-SOURCE.md", f"""# {FID} 편집 원본 (v{VERSION.lstrip('v')})

형상 그룹 하나가 GLB 여러 개를 냅니다(크기 × 스탠드형/벽걸이형). 몸체는 모든 SKU 가 같고 로고 데칼 재질만 SKU variant 입니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
{rows_src}
| `source/textures/*.png` | 로고 데칼 (투명 PNG, {CFG['logos'].get('px_per_mm', 20)} px/mm) | `tools/make_logo.py` |
| `metadata/geometry-spec.json` | 크기별(`sizes.<인치>`) 모든 치수와 근거. 공식값은 그대로, 사진 추정은 `estimated: true`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질·로고·사진 구도·설치 시험·패키지 설정 | — |

사진 추정 값: {', '.join(f'`{e}`' for e in est) if est else '없음'}.

## 좌표
- Fusion: mm, Z 위, 정면(화면) -Y. X = 가로, Y = (화면 앞면에서 뒤로 깊이) − c, Z = 본체 아래 기준 높이 + lift.
- 스탠드형: c = 다리 앞뒤 끝 가운데, lift = 다리 높이(본체가 뜬 높이). 벽걸이형: c = 턱 앞~뒤 가운데 판 가운데, lift = 0.
- Blender: m (OBJ 불러올 때 0.001 한 번만), Z 위, 정면 -Y. glTF 내보내기에서 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/tv/{FID}/...`, `tools/modeling/tv/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/tv/run_family.py {FID}` (단계: logo, fusion, reopen, blender, inspect, render, compare, qa, package). 일부만: `run_family.py {FID} blender,inspect --only <출력 id>`.
3. 로그는 `_local/work/{FID}/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. 렌더 비교(render, compare)는 `_local/lge/tv/gallery/` 의 공식 사진이 있어야 한다.
""")


# ---------- 묶기·검사 ----------
WEB_FILES = [*(glb(o["id"]) for o in F.outputs), "metadata/family.json", *[f"metadata/{s}.json" for s in F.skus],
             *[f"metadata/installation/{s}.json" for s in F.skus], "references/sources.json",
             "integration/housetwin-index-entry.json", "integration/README.md", "integration/WEB-DEVELOPER-KO.md",
             "qa/appearance-score.json", "qa/dimension-check.json", "qa/installation-tests.json", "qa/glb-inspection.json",
             "qa/web-check.json", "qa/fusion-reopen.json", *[f"qa/renders/{s}-{v}.png" for s in F.skus for v in VIEWS]]
SRC_FILES = [*(f"source/{o['id']}.{e}" for o in F.outputs for e in ("f3d", "step", "blend")),
             *(f"source/textures/{p.name}" for p in sorted((FAM / "source/textures").glob("*.png"))),
             "metadata/geometry-spec.json", "metadata/build-config.json", "source/README-SOURCE.md"]
TOOL_FILES = ["family.py", "run_family.py", "fusion_mcp.py", "fusion_build.py", "fusion_reopen_check.py", "make_logo.py",
              "blender_build.py", "blender_render_qa.py", "inspect_glb.py", "install_rules.py", "install_check.py",
              "qa_family.py", "make_compare.py", "package_family.py"]


def manifest(compare):
    files = [{"path": r, "bytes": (FAM / r).stat().st_size, "sha256": sha(FAM / r)} for r in WEB_FILES]
    files += [{"path": f"qa/compare/{c.name}", "bytes": c.stat().st_size, "sha256": sha(c), "note": "공식 사진 포함"} for c in compare]
    ic = TOOLS / "install_check.py"
    files.append({"path": "integration/install_check.py", "bytes": ic.stat().st_size, "sha256": sha(ic), "note": "설치 판정 참고 구현 (Python)"})
    m = {"package": PK["web_zip"], "version": VERSION, "created": PK["created"], "family_id": FID,
         "sku_count": len(F.skus), "glb_count": len(F.outputs), "skus": [F.full(s) for s in F.skus],
         "outputs": {o["id"]: [F.full(s) for s in o["skus"]] for o in F.outputs},
         "supported": ["SKU별 로고 variant (KHR_materials_variants, 이름=전체 SKU)", "스탠드형: 바닥(다리 밑면) 원점, 벽걸이형: 본체 아래 원점·뒷면 = 벽",
                       "m 단위·Y 위·정면 +Z", "공식 치수·설치 규칙 JSON (출처·쪽 번호 포함)"],
         "verified": {"appearance_90": {s: APPEAR["skus"][s]["total"] for s in F.skus}, "dimension_max_dev_mm": max_dev(),
                      "install_tests": "qa/installation-tests.json", "web": WEB["browser_check"]["result"]},
         "not_verified": [WEB["browser_check"]["editor_placement"]["reason"], "벽걸이 거치대 형상·벽 돌출 깊이 (공식 자료 없음)",
                          "index.json 키 규칙 (웹개발자 결정)"],
         "files": files, "source_package": PK["source_zip"] + " (편집 원본, 웹 등록에는 필요 없음)"}
    F.write("integration/package-manifest.json", m)
    return m


def build_zips(compare):
    DIST.mkdir(parents=True, exist_ok=True)
    web, src = DIST / PK["web_zip"], DIST / PK["source_zip"]
    with zipfile.ZipFile(web, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in WEB_FILES + ["integration/package-manifest.json"]:
            z.write(FAM / rel, rel)
        for c in compare:
            z.write(c, f"qa/compare/{c.name}")
        z.write(TOOLS / "install_check.py", "integration/install_check.py")
    with zipfile.ZipFile(src, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in SRC_FILES:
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
    rep["web_checks"] = {"manifest_sha256_mismatch": bad, "glbs": glbs,
                         "index_entry_files_exist": all((d / "web" / e["file"]).exists() for e in idx["models"].values()),
                         "index_variants_in_glb": all(e["variant"] in glbs[e["file"][:-4]]["variants"] for e in idx["models"].values())}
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
