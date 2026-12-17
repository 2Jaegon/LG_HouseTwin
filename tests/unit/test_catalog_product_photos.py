from core.service import Catalog
from core import config, service_photoreal


def test_families_expose_only_exact_sku_official_photo(monkeypatch):
    monkeypatch.setattr(service_photoreal, "_photo_refs", lambda: {"DUE6BGE": "https://www.lge.co.kr/beige.jpg"})
    catalog = Catalog(config.catalog_paths())
    variants = {v["sku"]: v for f in catalog.families() for v in f["variants"]}
    assert variants["DUE6BGE"]["photo_url"] == "https://www.lge.co.kr/beige.jpg"
    assert variants["DUE6GLE"]["photo_url"] is None
    assert variants["DUE6GLE"]["thumb"].endswith("DUE6GLE.webp")
