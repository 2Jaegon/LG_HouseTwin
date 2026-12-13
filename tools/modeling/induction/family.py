"""공용 스크립트가 같이 쓰는 모델(형상 그룹) 경로·설정 읽기.

모델 폴더: models/lg/induction/<FAMILY>/
  metadata/geometry-spec.json  치수와 근거
  metadata/build-config.json   SKU·색·재질·인쇄·문구·검수 설정
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOLS = Path(__file__).resolve().parent


class Family:
    def __init__(self, fid):
        self.id = fid
        self.dir = ROOT / "models" / "lg" / "induction" / fid
        self.cfg = self.json("metadata/build-config.json")
        self.spec = self.json("metadata/geometry-spec.json")
        ip = ROOT / "docs" / "modeling" / "induction" / "inventory.json"  # 원본 ZIP만 받은 경우 없을 수 있다
        inv = json.loads(ip.read_text(encoding="utf-8")) if ip.exists() else {"skus": []}
        self.inv = {r["sku"]: r for r in inv["skus"] if "sku" in r}
        self.skus = [s["sku"] for s in self.cfg["skus"]]

    def json(self, rel):
        return json.loads((self.dir / rel).read_text(encoding="utf-8"))

    def write(self, rel, obj):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    def full(self, sku):
        return self.sku_cfg(sku).get("full") or self.inv[sku]["full_code"]

    def sku_cfg(self, sku):
        return next(s for s in self.cfg["skus"] if s["sku"] == sku)
