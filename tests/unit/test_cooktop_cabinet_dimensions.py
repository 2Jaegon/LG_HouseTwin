"""Cooktop cutouts are not cavities for the full glass envelope."""
import pytest

import json
from pathlib import Path
from core.models import Product

ROOT = Path(__file__).resolve().parents[2]
CAT = {p["sku"]: Product.model_validate(p) for p in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf8"))["products"]}
from recommender.cabinet import normalize
from recommender.cabinet_fit import judge


def cabinet(*, width=800, depth=600, cutout_w=0, cutout_d=0, **parts):
    return normalize({"kind": "cooktop_base", "mode": "new",
                      "outer_mm": {"w": width, "h": 910, "d": depth},
                      "parts": {"cutout_w": cutout_w, "cutout_d": cutout_d, **parts}})


@pytest.mark.parametrize("cutout", [(0, 0), (560, 480), (561, 481)])
def test_glass_does_not_have_to_fit_inside_cutout(cutout):
    out = judge(CAT["BEI3HRBLE"], cabinet(cutout_w=cutout[0], cutout_d=cutout[1]), None)
    assert out["verdict"] == "unknown", out
    assert not any(x["fits"] is False for x in out["outline"].values())
    assert out["front"] is None  # cutout depth is not an appliance front alignment datum
    if cutout == (0, 0):
        assert all(x["status"] == "site" for x in out["checks"] if x["code"].startswith("cutout_"))


@pytest.mark.parametrize("axis,cutout", [("w", (559, 480)), ("d", (560, 479))])
def test_known_undersized_cutout_blocks_even_when_countertop_is_large(axis, cutout):
    out = judge(CAT["BEI3HRBLE"], cabinet(cutout_w=cutout[0], cutout_d=cutout[1]), None)
    assert out["verdict"] == "no_fit", out
    item = next(x for x in out["checks"] if x["code"] == f"cutout_{axis}")
    assert item["status"] == "blocked" and item["short_mm"] == 1


@pytest.mark.parametrize("dimensions", [{"width": 574}, {"depth": 514}])
def test_known_glass_overflow_is_not_hidden_by_unknown_cutout(dimensions):
    out = judge(CAT["BEI3HRBLE"], cabinet(**dimensions), None)
    assert out["verdict"] == "no_fit", out
    assert any(x["code"].startswith("countertop_") and x["status"] == "blocked" for x in out["checks"])


def test_official_embedded_body_cannot_intersect_side_panels():
    # 585 mm top supports 575 mm glass, but 18+18 mm panels leave only 549 for the 550 mm body.
    out = judge(CAT["BEI3HRBLE"], cabinet(width=585), None)
    assert out["verdict"] == "no_fit", out
    item = next(x for x in out["checks"] if x["code"] == "embedded_w")
    assert item["status"] == "blocked" and item["short_mm"] == 1


def test_missing_exact_model_cutout_rules_are_not_borrowed():
    product = CAT["BEI3HRBLE"].model_copy(update={"sku": "UNVERIFIEDCOOKTOP"})
    out = judge(product, cabinet(cutout_w=560, cutout_d=480), None)
    assert out["verdict"] == "unknown", out
    assert all(x["status"] == "site" for x in out["checks"] if x["code"].startswith("cutout_"))
