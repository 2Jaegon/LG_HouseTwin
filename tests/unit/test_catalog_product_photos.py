from core.service import Catalog
from core import config, service_photoreal


def test_families_expose_only_exact_sku_official_photo(monkeypatch, tmp_path):
    monkeypatch.setattr(service_photoreal, "_photo_refs", lambda: {"DUE6BGE": "https://www.lge.co.kr/beige.jpg"})
    catalog = Catalog(config.catalog_paths())
    monkeypatch.setattr(config, "ROOT", tmp_path)
    assert catalog.product_media("DUE6BGE")["photo_url"] == "https://www.lge.co.kr/beige.jpg"
    for image in ("img/official-products/DUE6BGE.webp", "img/products/DUE6GLE.webp"):
        local = tmp_path / "apps/web" / image
        local.parent.mkdir(parents=True, exist_ok=True)
        local.touch()
    variants = {v["sku"]: v for f in catalog.families() for v in f["variants"]}
    assert variants["DUE6BGE"]["photo_url"] == "img/official-products/DUE6BGE.webp"
    assert variants["DUE6GLE"]["photo_url"] is None
    assert variants["DUE6GLE"]["thumb"].endswith("DUE6GLE.webp")
