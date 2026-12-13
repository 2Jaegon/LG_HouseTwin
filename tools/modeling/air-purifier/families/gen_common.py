"""공기청정기 가족 설정 생성기 공용 도우미. families/<가족>.py 가 geometry-spec.json·build-config.json 을 쓴다.

- round_profile(corners): 회전체 윤곽 [(r, y, 둥글기 mm), ...] → 둥근 모서리를 점으로 펼친 [[r, y], ...]
- rev(name, corners, comp=None, **kw): rev 부품 사전
- write(fam, spec, cfg): models/lg/air-purifier/<fam>/metadata/ 에 쓴다
- RUBRIC·RENDER·TEST_BASE·PACKAGE: 그룹 공통 기본값
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TARGETS = json.loads((ROOT / "docs/modeling/air-purifier/targets.json").read_text(encoding="utf-8"))
DATE = "2026-12-07"


def tg(fam):
    return next(g for g in TARGETS["groups"] if g["family_id"] == fam)


def round_profile(corners, n=6):
    """corners: [(r, y, f)] 닫힌 다각형 꼭짓점과 그 꼭짓점 둥글기 f(mm, 0 = 각). 각 둥근 모서리를 n 칸 호로"""
    out = []
    m = len(corners)
    for i in range(m):
        r, y, f = (list(corners[i]) + [0])[:3]
        if not f:
            out.append([round(r, 4), round(y, 4)])
            continue
        p0, p2 = corners[i - 1][:2], corners[(i + 1) % m][:2]
        v1 = (p0[0] - r, p0[1] - y)
        v2 = (p2[0] - r, p2[1] - y)
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        u1, u2 = (v1[0] / l1, v1[1] / l1), (v2[0] / l2, v2[1] / l2)
        ang = math.acos(max(-1, min(1, u1[0] * u2[0] + u1[1] * u2[1])))
        t = f / math.tan(ang / 2)
        a = (r + u1[0] * t, y + u1[1] * t)
        b = (r + u2[0] * t, y + u2[1] * t)
        bis = (u1[0] + u2[0], u1[1] + u2[1])
        bl = math.hypot(*bis)
        d = f / math.sin(ang / 2)
        c = (r + bis[0] / bl * d, y + bis[1] / bl * d)
        a0 = math.atan2(a[1] - c[1], a[0] - c[0])
        a1 = math.atan2(b[1] - c[1], b[0] - c[0])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            aa = a0 + da * k / n
            out.append([round(c[0] + f * math.cos(aa), 4), round(c[1] + f * math.sin(aa), 4)])
    return out


def rev(name, corners, comp=None, c=None, **kw):
    p = {"name": name, "comp": comp or name, "type": "rev", "pts": round_profile(corners)}
    if c:
        p["c"] = c
    p.update(kw)
    return p


def write(fam, spec, cfg):
    d = ROOT / "models/lg/air-purifier" / fam / "metadata"
    d.mkdir(parents=True, exist_ok=True)
    (d / "geometry-spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "build-config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", d)


def sku_rows(fam, views):
    """views: {sku: {view: m}} → build-config skus"""
    out = []
    for s in tg(fam)["skus"]:
        out.append({"sku": s["sku"], "full": s["full_code"], "color": s["color"], "photo_model": s["sku"],
                    "photo_views": views[s["sku"]], "url": s["product_url"]})
    return out


def weights(fam):
    return {s["sku"]: s["official_spec"]["weight_kg"] for s in tg(fam)["skus"]}


RUBRIC = {"silhouette": 25, "parts": 20, "color": 20, "print": 15, "details": 10, "shading": 10}
RUBRIC_MEANING = {"silhouette": "같은 카메라 실루엣·비율 (XOR)", "parts": "주요 부품(몸체·흡입부·토출부·조작부·받침) 형상과 위치",
                  "color": "SKU 색·재질", "print": "조작부·로고 인쇄, 흡입 그릴 무늬", "details": "이음선·링·받침 모서리", "shading": "흰 배경 촬영과 같은 조명·음영"}
RENDER = {"world": 0.86, "key": 22, "fill": 15, "back": 12, "basis": "정수기 DESK-168 값에서 시작(흰 배경 촬영 사진 밝기에 맞춤)"}
TEST_BASE = {"floor": {"space_w": 1000, "space_d": 1000, "wall_gap": 1200, "top_height": 2300},
             "stand": {"on_floor": True, "space_w": 1500, "space_d": 500, "side_gap": 1200, "top_height": 2300, "back_gap": 100},
             "note": "시험용으로 만든 값 (공식값·실측값 아님)"}
PACKAGE = {"version": "v01", "created": DATE}
