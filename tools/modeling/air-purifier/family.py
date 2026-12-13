"""공기청정기 공용 스크립트가 같이 쓰는 가족(형상 그룹) 경로·설정 읽기.

가족 폴더: models/lg/air-purifier/<FAMILY>/
  metadata/geometry-spec.json  출력(GLB)별 부품 목록(parts)과 공식값·근거. 좌표는 최종 GLB 좌표(mm): x 오른쪽, y 위(바닥 0), z 앞(+).
                               원점 = 출력 bbox 바닥 가운데(x·z 는 bbox 가운데). 그래서 Fusion·Blender·QA 가 같은 숫자를 쓴다.
  metadata/build-config.json   출력·SKU·재질(색 역할 role → SKU별 색)·인쇄 데칼·사진 구도·설치 시험·패키지 설정
가족 하나가 GLB 여러 개를 낼 수 있다(월핏 소형: 앞 패널 모양이 다른 2개 등). 출력 하나 = build-config outputs 의 한 줄.
사진 파일: photo_file(사진 모델, m) — m 이 "m01" 같은 짧은 번호면 GAL/<모델>_large-<m>.jpg, 아니면 GAL/<모델>_<m>.jpg (예: AS185LGAA_f01_2g).
부품 type 에 rev(세로축 회전체) 추가: pts [[r, y], ...] (r ≥ 0), c [x, z] (기본 [0, 0]).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOLS = Path(__file__).resolve().parent
CATEGORY = "air-purifier"
GAL = ROOT / "_local" / "lge" / CATEGORY / "gallery"


class Family:
    def __init__(self, fid):
        self.id = fid
        self.dir = ROOT / "models" / "lg" / CATEGORY / fid
        self.cfg = self.json("metadata/build-config.json")
        self.spec = self.json("metadata/geometry-spec.json")
        self.outputs = self.cfg["outputs"]
        self.skus = list(dict.fromkeys(s for o in self.outputs for s in o["skus"]))

    def json(self, rel):
        return json.loads((self.dir / rel).read_text(encoding="utf-8"))

    def write(self, rel, obj):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    def sku_cfg(self, sku):
        return next(s for s in self.cfg["skus"] if s["sku"] == sku)

    def full(self, sku):
        return self.sku_cfg(sku)["full"]

    def views(self, oid, sku):
        """출력·SKU 의 사진 구도 {view: (사진 모델, m번호)}. 사진 파일 = GAL/<사진 모델>_large-<m>.jpg
        출력에 photo_views({view: [사진 모델, m]})가 있으면 모든 SKU 가 그것을 쓴다(예: 빌트인 본체 = 설치 안내 그림을 자른 사진).
        없으면 SKU 의 photo_views 와 photo_model. view 이름은 한 SKU 의 출력들 사이에서 겹치지 않게 짓는다(렌더 파일 <SKU>-<view>.png)"""
        O = self.output(oid)
        if "photo_views" in O:
            return {v: tuple(pm) for v, pm in O["photo_views"].items()}
        sc = self.sku_cfg(sku)
        return {v: (sc["photo_model"], m) for v, m in sc.get("photo_views", self.cfg["photos"].get("views", {})).items()}

    def sku_views(self, sku):
        """SKU 의 모든 출력 사진 구도를 합친 것"""
        out = {}
        for O in self.outputs_of(sku):
            out.update(self.views(O["id"], sku))
        return out

    def output(self, oid):
        return next(o for o in self.outputs if o["id"] == oid)

    def outputs_of(self, sku):
        return [o for o in self.outputs if sku in o["skus"]]

    def geo(self, oid):
        """출력 하나의 형상: spec outputs.<id> (parts·official·bbox_mm)"""
        return self.spec["outputs"][oid]

    def parts(self, oid):
        g = self.geo(oid)
        base = self.spec.get("part_sets", {}).get(g.get("part_set", ""), [])  # 선택: 여러 출력이 같은 부품 묶음을 쓸 때
        return base + g.get("parts", [])


def photo_file(pm, m):
    """사진 모델·번호 → 갤러리 파일 경로"""
    return GAL / (f"{pm}_large-{m}.jpg" if len(m) <= 3 and m.startswith("m") else f"{pm}_{m}.jpg")


def part_bbox(p):
    """부품 하나의 축 정렬 상자 [x0,x1,y0,y1,z0,z1] (mm). 사진 구도 맞추기·검사용 근사"""
    t = p["type"]
    if t == "box":
        return [*p["x"], *p["y"], *p["z"]]
    if t == "plan":  # [x, z] 다각형을 y 범위로
        xs, zs = [q[0] for q in p["pts"]], [q[1] for q in p["pts"]]
        return [min(xs), max(xs), *p["y"], min(zs), max(zs)]
    if t == "side":  # [z, y] 다각형을 x 범위로
        zs, ys = [q[0] for q in p["pts"]], [q[1] for q in p["pts"]]
        return [*p["x"], min(ys), max(ys), min(zs), max(zs)]
    if t == "front":  # [x, y] 다각형을 z 범위로
        xs, ys = [q[0] for q in p["pts"]], [q[1] for q in p["pts"]]
        return [min(xs), max(xs), min(ys), max(ys), *p["z"]]
    if t == "rev" and "axis_yz" in p:  # 기울어진 축: 점 (r, h) 이 그리는 원의 상자 합
        (oy, oz), (ay, az) = p["o"], p["axis_yz"]
        n = (ay * ay + az * az) ** 0.5
        ay, az = ay / n, az / n
        bx = [(r, oy + h * ay, abs(az) * r, oz + h * az, abs(ay) * r) for r, h in p["pts"]]
        return [-max(b[0] for b in bx), max(b[0] for b in bx), min(b[1] - b[2] for b in bx), max(b[1] + b[2] for b in bx),
                min(b[3] - b[4] for b in bx), max(b[3] + b[4] for b in bx)]
    if t == "rev":
        cx, cz = p.get("c", [0, 0])
        r = max(q[0] for q in p["pts"])
        ys = [q[1] for q in p["pts"]]
        return [cx - r, cx + r, min(ys), max(ys), cz - r, cz + r]
    if t == "pipe":  # [z, y] 경로 + 관 반지름
        r = p["d"] / 2
        zs, ys = [q[0] for q in p["pts"]], [q[1] for q in p["pts"]]
        return [p["x"] - r, p["x"] + r, min(ys) - r, max(ys) + r, min(zs) - r, max(zs) + r]
    if t == "cyl":
        a, (u, v), r, (s0, s1) = p["axis"], p["c"], p["r"], p["range"]
        if a == "y":
            return [u - r, u + r, s0, s1, v - r, v + r]
        if a == "z":
            return [u - r, u + r, v - r, v + r, s0, s1]
        return [s0, s1, u - r, u + r, v - r, v + r]
    raise ValueError(t)
