from core.service import Catalog
from core import config, service_photoreal


def test_families_expose_only_exact_sku_official_photo(monkeypatch):
    """같은 SKU의 사진만 쓴다: 저장소에 든 공식 사진이 먼저, 없으면 등록한 주소, 둘 다 없으면 None (색만 다른 형제의 사진을 빌리지 않는다)."""
    bundled = {f.stem for f in (config.ROOT / "apps/web/img/official-products").glob("*.webp")}
    assert "DUE6BGE" in bundled
    family = next(f for f in Catalog(config.catalog_paths()).families()
                  if sum(v["sku"] not in bundled for v in f["variants"]) >= 2)
    linked, sibling = [v["sku"] for v in family["variants"] if v["sku"] not in bundled][:2]
    monkeypatch.setattr(service_photoreal, "_photo_refs", lambda: {"DUE6BGE": "https://www.lge.co.kr/beige.jpg",
                                                                  linked: "https://www.lge.co.kr/linked.jpg"})
    variants = {v["sku"]: v for f in Catalog(config.catalog_paths()).families() for v in f["variants"]}
    assert variants["DUE6BGE"]["photo_url"] == "img/official-products/DUE6BGE.webp"
    assert variants[linked]["photo_url"] == "https://www.lge.co.kr/linked.jpg"
    assert variants[sibling]["photo_url"] is None
    assert variants["DUE6GLE"]["thumb"].endswith("DUE6GLE.webp")
