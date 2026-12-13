"""TV 공용 스크립트가 같이 쓰는 가족(형상 그룹) 경로·설정 읽기.

가족 폴더: models/lg/tv/<FAMILY>/
  metadata/geometry-spec.json  크기(인치)별 형상 값과 근거 (sizes.<size>)
  metadata/build-config.json   출력(GLB)·SKU·재질·로고·사진 구도·설치 시험·패키지 설정
가족 하나가 GLB 여러 개를 낸다 (크기 × 스탠드형/벽걸이형). 출력 하나 = build-config outputs 의 한 줄.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOLS = Path(__file__).resolve().parent


class Family:
    def __init__(self, fid):
        self.id = fid
        self.dir = ROOT / "models" / "lg" / "tv" / fid
        self.cfg = self.json("metadata/build-config.json")
        self.spec = self.json("metadata/geometry-spec.json")
        self.outputs = self.cfg["outputs"]
        self.skus = [s for o in self.outputs for s in o["skus"]]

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

    def output(self, oid):
        return next(o for o in self.outputs if o["id"] == oid)

    def output_of(self, sku):
        return next(o for o in self.outputs if sku in o["skus"])

    def size(self, size):
        return self.spec["sizes"][str(size)]

    def photo_view(self, size):
        """크기별 사진 구도: build-config photos.by_size.<size> 의 frame·oblique_cam, 없으면 photos.frame·oblique_cam (그룹 1 형식)"""
        ph = self.cfg["photos"]
        bs = ph.get("by_size", {}).get(str(size), {})
        return bs.get("frame", ph.get("frame")), bs.get("oblique_cam", ph.get("oblique_cam"))

    def logo_photo(self, sku, size):
        """로고 비교 사진: skus[].logo_photo_model·logo_photo_size 가 있으면 그것(다른 SKU·크기의 같은 로고 사진), 없으면 photo_model·출력 크기"""
        sc = self.sku_cfg(sku)
        return sc.get("logo_photo_model", sc["photo_model"]), str(sc.get("logo_photo_size", size))


def glb_frame(P, install):
    """출력 좌표: GLB z = c - z_s, GLB y = h_b + lift. (c, lift, bbox) 를 돌려준다. bbox 는 사양표 값(mm)"""
    off = P["official"]
    chin = P["front"]["chin_protrusion"]
    if install == "stand":
        st = P["stand"]
        c = (st["toe_front_z"] + st["toe_back_z"]) / 2
        return c, st["body_lift"], dict(off["with_stand_mm"])
    back = P["rear_plate"]["d"]
    return (-chin + back) / 2, 0.0, dict(off["without_stand_mm"])
