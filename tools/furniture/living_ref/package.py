"""빌드·검수 결과로 v2 카탈로그 추가분과 웹 ZIP·소스 ZIP을 만든다 (기존 catalog.json은 덮어쓰지 않는다).

    python package.py --out <출력> --v2 <기존 v2 패키지 폴더> --scores <scores.json> --dest <ZIP 둘 폴더> [--date 20261208]

웹 ZIP : models/<id>/<id>.glb + metadata.json, previews/<변형>.png, catalog-additions.json, merge_catalog.py,
         APPLY.md, REVIEW.md, review.json, qa.json, review/<키>.jpg(렌더만), manifest.json(sha256)
소스 ZIP: blend/, textures/, tools/(스크립트), reference-map.json(사진 → 가구, 사진 파일은 미포함), REBUILD.md
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from designs import BUILTIN, DESIGNS, EXCLUDED, HOLD, KNOWN, REF_OFFSET, REFERENCE_BATCH, REUSE  # noqa: E402

HERE = Path(__file__).resolve().parent
SCRIPTS = ["make_textures.py", "bl_common.py", "designs_parts.py", "bl_build.py", "bl_render.py", "bl_verify.py",
           "designs.py", "review.py", "package.py", "merge_catalog.py", "README.md"]
PHOTO_NOTE = "사진 기반 추정 (실측 아님)"


def variant(key):
    return key[len(DESIGNS[key]["category"]) + 1:]


def capacity_fields(v2_assets, cat, size, seats):
    """같은 범주·크기(좌석 가구는 같은 좌석 수)의 기존 v2 항목에서 인원 문구를 그대로 가져온다."""
    pool = [a for a in v2_assets if a["category"] == cat]
    if seats is None:
        src = next(a for a in pool if a["size"] == size and a["seatingCapacity"] is None)
    elif cat == "sofa":
        src = next(a for a in v2_assets if a["category"] == "sofa" and a["seatingCapacity"] == seats)
    else:
        src = next(a for a in v2_assets if a["category"] == "armchair")
    keys = ["seatingCapacity", "seatLabel", "capacitySource", "capacityEstimated", "recommendedHousehold",
            "householdLabel", "householdNote", "householdHint", "quantityRule"]
    out = {k: copy.deepcopy(src[k]) for k in keys}
    out["capacityEstimated"] = True
    if seats is not None:
        out["capacitySource"] = f"{src['capacitySource']} ({PHOTO_NOTE})"
    return out


def patch_glb_extras(path: Path, extras: dict):
    b = path.read_bytes()
    clen, _ = struct.unpack("<II", b[12:20])
    j = json.loads(b[20:20 + clen])
    rest = b[20 + clen:]
    for nd in j["nodes"]:
        if nd.get("name") == "FurnitureRoot":
            nd["extras"] = extras
    js = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)


def entry(key, size, r, v2_assets):
    d = DESIGNS[key]
    seats = d["seats"][size] if d["seats"] else None
    e = {
        "id": r["id"], "category": d["category"], "label": d["label"], "variant": variant(key), "size": size,
        "referenceImages": [p + REF_OFFSET for p in d["photos"]],
        "dimensionsMm": r["dimensionsMm"], "designDimensionsMm": r["designDimensionsMm"],
        "dimensionSource": f"{PHOTO_NOTE}: 사진 속 크기를 아는 물건과 비율 비교 + 기획 추정",
        "dimensionSourceDetail": d["dims"],
        "seats": seats, "glb": r["glb"], "thumbnail": f"previews/{variant(key)}.png",
        "materialSlots": r["materialSlots"], "motionNodes": r["motionNodes"], "motions": r["motions"],
        "mounting": d["mounting"], "defaultMountHeightMm": 0, "clearanceGuideMm": {"front": d["clearanceFront"]},
        "meshCount": r["meshCount"], "triangles": r["triangles"], "generic": True,
    }
    e.update(capacity_fields(v2_assets, d["category"], size, seats))
    e["referenceBatch"] = REFERENCE_BATCH
    if d.get("subcategory"):
        e["subcategory"] = d["subcategory"]
    e["finishPresets"] = d["finishPresets"]
    e["materialNotes"] = [{"part": p, "type": t, "tone": c} for p, t, c in d["materials"]]
    e["designParams"] = r["params"]
    return e


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_zip(src: Path, zpath: Path):
    if zpath.exists():
        zpath.unlink()
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(src).as_posix())
    return zpath


def review_md(scores, entries, qa):
    L = ["# 리뷰 시트 · 거실 레퍼런스 가구 (2026-12-08)", "",
         "외형·재질을 따로 100점으로 매겼다. 목표 각 80 이상, 최소 각 70. 70~79는 수정 후보, 70 미만은 재작업.",
         "평균으로 한쪽 점수를 가리지 않는다. 사진으로 확인할 수 없는 항목은 '확인 불가'로 빼고 그 배점을 적었다.",
         "비교 이미지는 최종 GLB를 다시 열어 렌더한 것이다 (사진 비슷한 각도 1 + 중립 조명 정면·사선). 사진은 패키지에 넣지 않았다.", "",
         "배점 · 외형: 실루엣·전체 비율 45 / 주요 구조·부품 위치 35 / 보이는 디테일 20",
         "· 재질: 부위별 재질 종류 30 / 색조 25 / 표면 결·텍스처 크기 25 / 광택·반사·투명도 20", "",
         "| ID | 가구 | 사진 | 외형 | 재질 | 판정 | GLB 검수 | 편집기 |", "|---|---|---|---|---|---|---|---|"]
    for key, s in scores.items():
        d = DESIGNS[key]
        ids = [e["id"] for e in entries if e["variant"] == variant(key)]
        qa_ok = all(qa[i]["pass"] for i in ids)
        L.append(f"| {d['fid']} | {d['label']} | {', '.join(str(p) for p in d['photos'])} | {s['appearance']['total']} | "
                 f"{s['material']['total']} | {s['verdict']} | {'통과' if qa_ok else '실패'} | 미검수 |")
    L += ["", "편집기 열: HouseTwin 편집기는 아직 v2 카탈로그를 읽지 않아 'GLB 검수 완료 / HouseTwin 편집기 미검수'다 "
          "(v2 뷰어에서 선택·문 열기는 확인, 아래 APPLY.md).", ""]
    for key, s in scores.items():
        d = DESIGNS[key]
        L += [f"## {d['fid']} {d['label']} (`{key}`)", "",
              f"- 사진: {', '.join(str(p) for p in d['photos'])} (카탈로그 referenceImages {[p + REF_OFFSET for p in d['photos']]})",
              f"- 치수 근거: 폭 — {d['dims']['width']} / 깊이 — {d['dims']['depth']} / 높이 — {d['dims']['height']}",
              f"- 부품: {d['parts']}", "",
              f"**외형 {s['appearance']['total']}/100**", ""]
        for item in s["appearance"]["items"]:
            L.append(f"- {item['name']} {item['score']}/{item['max']}: {item['note']}")
        L += ["", f"**재질 {s['material']['total']}/100**", ""]
        for item in s["material"]["items"]:
            L.append(f"- {item['name']} {item['score']}/{item['max']}: {item['note']}")
        if s.get("excluded"):
            L += ["", "확인 불가로 뺀 항목:"] + [f"- {x}" for x in s["excluded"]]
        L += ["", f"남은 차이: {s['remaining']}", f"판정: {s['verdict']}", "",
              f"![{d['fid']}](review/{key}.jpg)", ""]
    return "\n".join(L)


def apply_md(n_assets, keys):
    return f"""# 적용 방법 · 거실 레퍼런스 가구 추가분

이 묶음은 기존 `HouseTwin-furniture-v2-web` 패키지에 **더하는** 파일이다. 기존 catalog.json을 덮어쓰지 않는다.

## 들어 있는 것
- `models/<id>/<id>.glb`, `models/<id>/metadata.json` — 새 가구 {len(keys)}종 × S·M·L = {n_assets}개
- `previews/<변형>.png` — 썸네일 1000×760 (v2와 같은 배경색)
- `catalog-additions.json` — 새 항목만 담은 카탈로그 조각 (v2 스키마 3과 같은 필드 + 아래 추가 필드)
- `merge_catalog.py` — 기존 catalog.json에 새 항목을 더해 **새 파일**로 쓰는 스크립트
- `REVIEW.md`, `review.json`, `review/*.jpg` — 외형·재질 점수와 비교 렌더 · `qa.json` — GLB 재검수 결과

## 적용 순서
1. v2 패키지 폴더를 복사해 둔다 (원본 보존).
2. 이 ZIP의 `models/`, `previews/`를 복사본에 그대로 풀어 넣는다 (같은 이름 파일 없음, 기존 파일을 덮지 않는다).
3. `python merge_catalog.py <복사본>/catalog.json catalog-additions.json <복사본>/catalog.merged.json`
   - 같은 id가 이미 있으면 멈추고 아무것도 쓰지 않는다. `referenceSets`에 batch 3(사진 15~23)을 더한다.
4. 확인한 뒤 `catalog.merged.json`을 `catalog.json` 이름으로 바꿔 쓴다. `python serve.py`로 뷰어를 열어 확인한다.

## GLB 약속 (v2와 같음)
m 단위, Y-up, 정면 +Z, 원점 = 바닥 외곽 중심. 메타데이터는 mm. GLB 안에 배경·벽·바닥·카메라·조명 없음. 가구 하나에 GLB 하나.
문은 `Door_XX` 노드 + `<노드>_open` 애니메이션. 웹 `setDoorOpen`이 `rotation.y`를 바꾸는 방식 그대로 열린다.
- 경첩 문: 정면에서 볼 때 왼쪽 경첩 open = -π/2, 오른쪽 경첩 open = +π/2
- F01 플랩 문(아래 경첩, 앞으로 젖힘): `axis "Y"`, `worldAxis "X"`, `pivot "bottom_flap"`. 부모 `Door_XX_axis`를 돌려 두어
  노드 로컬 Y가 가구 X축과 같다 → 기존 `rotation.y` 코드를 바꾸지 않아도 열린다.

## 추가 필드 (기존 뷰어는 모르는 필드를 무시한다)
- `subcategory` — side_table · pouf · lounge_module · sideboard · modular_cabinet (기존 범주 안에서 세분)
- `dimensionSourceDetail` — 폭·깊이·높이 각각의 근거
- `finishPresets` — 같은 형태의 색 프리셋 (예: F04 white)
- `materialNotes`, `designParams` — 재질 메모, 형상 값

## 인원 정보
소파·의자는 `seatingCapacity`(동시 착석 좌석 수)와 `recommendedHousehold`(가구원 추천 범위)를 따로 둔다. 문구는 v2 같은 범주 항목에서
그대로 가져왔고, 사진 기반 좌석 수라 `capacityEstimated: true`, `capacitySource`에 '사진 기반 추정'을 붙였다. 테이블·수납은 좌석 null.

## 검수 상태
GLB 검수 완료 / HouseTwin 편집기 미검수 — HouseTwin 편집기(apps/web)는 아직 v2 카탈로그를 읽지 않는다.
v2 뷰어(`index.html`)에서 대표 가구 선택·문 열기를 확인했다. 운영 배포는 하지 않았다.

## 뷰어에서 알아 둘 점 (뷰어 코드는 바꾸지 않았다)

- '신규 레퍼런스만' 체크는 batch 2(사진 8~14)만 거른다. 이번 추가분(batch 3)은 체크를 끄고 '전체'에서 보인다.
- 사진 번호 표시는 8 이상을 '신규 NN'으로 바꿔 보여 준다. 그래서 referenceImages 15~23이 '신규 08~16'으로 보인다
  (이번 사진 1~9 = 카탈로그 15~23).
- HouseTwin 편집기(apps/web)는 아직 이 v2 카탈로그를 읽지 않는다. 그래서 편집기 검수는 하지 못했다
  ('GLB 검수 완료 / HouseTwin 편집기 미검수').
"""


def rebuild_md():
    return """# 다시 만들기 (소스 묶음)

필요: Blender 5.x (테스트 5.3), Python 3.11+ (numpy, Pillow).

```
python tools/make_textures.py out/textures
blender --background --factory-startup --python tools/bl_build.py -- --out out          # GLB·blend·build/*.json
python tools/review.py jobs --out out
blender --background --factory-startup --python tools/bl_render.py -- --jobs out/jobs.json
python tools/review.py compose --out out --refs <사진 1~9.png 폴더>                    # 비교 시트 (사진은 각자 준비)
blender --background --factory-startup --python tools/bl_verify.py -- --out out         # qa-glb.json
python tools/package.py --out out --v2 <v2 패키지> --scores tools/scores.json --dest <ZIP 폴더>
```

- 가구 하나만: `bl_build.py -- --out out --only sofa_cognac_headrest`
- `blend/<키>.blend`에 S·M·L 컬렉션이 함께 있다 (M만 보이고 S·L은 숨김). 텍스처는 `textures/`를 상대 경로로 찾는다.
  blend에서 바로 내보낼 때: 해당 크기 컬렉션을 활성화 → glTF 2.0(GLB), Include ▸ Active Collection, +Y Up, Apply Modifiers,
  Animation ▸ Actions. 내보낸 뒤 FurnitureRoot extras는 `bl_common.patch_glb`로 다시 쓴다 (스크립트 경로가 기준).
- 텍스처는 `make_textures.py`가 수학적 잡음으로 새로 만든 것이라 사진 픽셀이 들어 있지 않다 (배포 가능).
- 레퍼런스 사진은 저작권 때문에 넣지 않았다. `reference-map.json`이 사진 번호 ↔ 가구 ↔ 잘라 쓴 영역을 적어 둔다.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--v2", type=Path, required=True)
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--date", default="20261208")
    a = ap.parse_args()
    out = a.out
    v2 = json.loads((a.v2 / "catalog.json").read_text(encoding="utf-8"))
    v2_ids = {x["id"] for x in v2["assets"]}
    scores = json.loads(a.scores.read_text(encoding="utf-8"))
    qa = json.loads((out / "qa-glb.json").read_text(encoding="utf-8"))
    keys = [k for k in DESIGNS if k in scores]

    web = out / "pkg_web"
    src = out / "pkg_src"
    for p in (web, src):
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)

    entries = []
    for key in keys:
        rec = json.loads((out / "build" / f"{key}.json").read_text(encoding="utf-8"))
        for size in ("s", "m", "l"):
            r = rec["sizes"][size]
            assert r["id"] not in v2_ids, f"id 겹침: {r['id']}"
            assert qa[r["id"]]["pass"], f"GLB 검수 실패: {r['id']} {qa[r['id']]['issues']}"
            e = entry(key, size, r, v2["assets"])
            entries.append(e)
            mdir = web / "models" / r["id"]
            mdir.mkdir(parents=True)
            glb = mdir / f"{r['id']}.glb"
            shutil.copy2(out / r["glb"], glb)
            patch_glb_extras(glb, {"assetId": r["id"], "units": "m", "front": "+Z",
                                   "seatingCapacity": e["seatingCapacity"],
                                   "recommendedHousehold": e["recommendedHousehold"],
                                   "capacityEstimated": True, "referenceBatch": REFERENCE_BATCH})
            (mdir / "metadata.json").write_text(json.dumps(e, ensure_ascii=False, indent=2), encoding="utf-8")
        (web / "previews").mkdir(exist_ok=True)
        shutil.copy2(out / "previews" / f"{variant(key)}.png", web / "previews" / f"{variant(key)}.png")
        (web / "review").mkdir(exist_ok=True)
        shutil.copy2(out / "review" / key / "sheet_render.jpg", web / "review" / f"{key}.jpg")

    additions = {
        "schemaVersion": v2["schemaVersion"], "collection": "HouseTwin Furniture Web v2 · living reference add-on",
        "units": "mm", "assetUnits": "m", "upAxis": "Y", "frontAxis": "+Z", "origin": "floor footprint center",
        "generic": True, "dimensionsVerifiedAgainstManufacturer": False,
        "referenceSets": [{"batch": REFERENCE_BATCH, "photoIds": [i + REF_OFFSET for i in range(1, 10)],
                           "note": "거실 레퍼런스 사진 9장 (2026-12-08), 사진 파일은 미포함"}],
        "assets": entries,
    }
    (web / "catalog-additions.json").write_text(json.dumps(additions, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy2(HERE / "merge_catalog.py", web / "merge_catalog.py")
    (web / "APPLY.md").write_text(apply_md(len(entries), keys), encoding="utf-8")
    (web / "REVIEW.md").write_text(review_md(scores, entries, qa), encoding="utf-8")
    (web / "review.json").write_text(json.dumps(scores, ensure_ascii=False, indent=1), encoding="utf-8")
    qa_out = {"passed": all(qa[e["id"]]["pass"] for e in entries), "assetCount": len(entries),
              "checks": ["GLB reimport in empty scene", "measured dimensions within 1 mm of catalog",
                         "floor at 0 and footprint center at origin", "front +Z (FurnitureRoot extras, doors on front)",
                         "embedded textures non-empty", "material slots agree", "door animation names = <node>_open",
                         "doors move forward when opened", "no cameras or lights"],
              "assets": {e["id"]: qa[e["id"]] for e in entries},
              "editorCheck": "GLB 검수 완료 / HouseTwin 편집기 미검수"}
    (web / "qa.json").write_text(json.dumps(qa_out, ensure_ascii=False, indent=1), encoding="utf-8")
    manifest = {f.relative_to(web).as_posix(): sha(f) for f in sorted(web.rglob("*")) if f.is_file()}
    (web / "manifest.json").write_text(json.dumps(manifest, indent=0), encoding="utf-8")

    # 소스 묶음
    shutil.copytree(out / "blend", src / "blend", ignore=shutil.ignore_patterns("*.blend1"))
    shutil.copytree(out / "textures", src / "textures")
    (src / "tools").mkdir()
    for s in SCRIPTS:
        if (HERE / s).exists():
            shutil.copy2(HERE / s, src / "tools" / s)
    shutil.copy2(a.scores, src / "tools" / "scores.json")
    refmap = {"photos": {str(i): {"catalogReferenceImage": i + REF_OFFSET} for i in range(1, 10)},
              "designs": {k: {"fid": DESIGNS[k]["fid"], "label": DESIGNS[k]["label"], "photos": DESIGNS[k]["photos"],
                              "crops": [{"photo": p, "box": list(b)} for p, b in DESIGNS[k]["crops"]]} for k in keys},
              "reuse": REUSE, "hold": HOLD, "builtinCandidates": BUILTIN, "excluded": EXCLUDED,
              "knownSizeObjects": KNOWN}
    (src / "reference-map.json").write_text(json.dumps(refmap, ensure_ascii=False, indent=1), encoding="utf-8")
    (src / "REBUILD.md").write_text(rebuild_md(), encoding="utf-8")
    (src / "review").mkdir()
    for key in keys:
        shutil.copy2(out / "review" / key / "sheet_render.jpg", src / "review" / f"{key}.jpg")

    a.dest.mkdir(parents=True, exist_ok=True)
    zw = write_zip(web, a.dest / f"HouseTwin-furniture-living-ref-web-{a.date}.zip")
    zs = write_zip(src, a.dest / f"HouseTwin-furniture-living-ref-source-{a.date}.zip")
    print("WEB", zw, round(zw.stat().st_size / 1e6, 2), "MB", len(entries), "assets")
    print("SRC", zs, round(zs.stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
