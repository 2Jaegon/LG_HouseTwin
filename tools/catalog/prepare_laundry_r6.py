"""R6 ZIP을 데이터로만 읽는다. 제공된 실행 스크립트·HTML·중복 GLB는 추출하지 않는다."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
CHECKED = "2026-12-08"
LIVE = {("FX25GAR","RD20ENER"),("FX25EAR","RD20ENER"),("FX24KNTR","RD20KNT"),
        ("FG24EN","RG20GN"),("FX23GNGR","RD20ENER"),("FX25ESC","RD22ESE")}


def clean(value):
    return value if isinstance(value,str) and "\ufffd" not in value and value.strip() else None


def prepare(archive_path, source_dir=None):
    existing = {p["sku"]:p for p in json.loads((ROOT/"data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
    digest = hashlib.file_digest(open(archive_path,"rb"),"sha256").hexdigest()
    with ZipFile(archive_path) as archive:
        read = lambda name: json.loads(archive.read(name))
        manifest = read("docs/laundry/expansion-60/final/MODEL-CATALOG.json")
        registry = read("models/lg/laundry/shared/compatibility.json")
        rows = registry["pairs"]
        for row in rows:
            row["live_verified"]=(row["lower"],row["upper"]) in LIVE
            row["source"]["archive_checked_at"]=row["source"].get("checked_at")
            if row["live_verified"]:
                row["source"]["checked_at"]=CHECKED
            else:
                row["live_lookup_note"]="2026-12-08 공식 URL 재조회 불가. 전달본 근거만으로 설치 가능으로 올리지 않음"
            row.setdefault("mounting",{}).update(offset_m=None,installed_height_mm=None,front_alignment_mm=None,source=None)
            row["preview"]={"kit_thickness_m":.015,"physical_dimensions_verified":False}
        models = {}
        for row in manifest["models"]:
            sku=row["sku"]
            if not re.fullmatch(r"[A-Z0-9]+",sku):
                raise ValueError("허용하지 않는 SKU 경로")
            contract=read(f"models/lg/laundry/{sku}/metadata/contract.json")
            commerce=read(f"models/lg/laundry/shared/references/commerce-r6-2026-12-08/{sku}.json")
            if contract["sku"]!=sku or commerce["sku"]!=sku or commerce.get("identity_verified") is not True:
                raise ValueError(f"{sku}: 공식 판매 모델 식별이 불일치함")
            name=clean(existing.get(sku,{}).get("name")) or clean(commerce.get("model_info",{}).get("modelDisplayName"))
            if not name:
                raise ValueError(f"{sku}: 깨지지 않은 공식 제품명이 없음")
            asset=f"models/lg/laundry/{sku}/web/{sku}-interactive.glb"
            raw=archive.read(asset)
            raw_hash=hashlib.sha256(raw).hexdigest()
            if raw_hash!=row["asset_sha256"]["interactive"]:
                raise ValueError(f"{sku}: 원본 GLB 무결성 불일치")
            models[sku]={"sku":sku,"full_sales_code":contract["full_sales_code"],"category":contract["category"],"name":name,
                "dimensions_mm":contract["outer_dimensions_mm"],"geometry_group":contract["geometry_group"],
                "source":commerce["source"],"sale_status":commerce["modelStatus"]["code"],
                "purchase_eligible":commerce.get("personal_orderable") is True,"price_krw":commerce.get("display_selling_price_krw"),
                "finish":contract.get("finish"),"motion":contract.get("motion"),"components":contract.get("components"),
                "interactive_glb":asset,"raw_sha256":raw_hash,"archive_sha256":digest,
                "physical_installation_approved":False}
            if source_dir is not None:
                target=Path(source_dir)/asset
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(raw)
        out={"revision":"LG-Laundry-R6-56-Web","checked_at":CHECKED,"archive_sha256":digest,
             "pairs":rows,"exclusions":registry.get("exclusions",[]),"models":models}
    (ROOT/"data/catalog/laundry_r6.json").write_text(json.dumps(out,ensure_ascii=False,indent=1)+"\n",encoding="utf-8")
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--source-dir",type=Path)
    args=parser.parse_args()
    result=prepare(args.archive,args.source_dir)
    print(f"정규화 {len(result['models'])}개, exact 호환표 {len(result['pairs'])}행, 실행 스크립트 추출 없음")
