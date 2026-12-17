"""Missing installation rules cannot override a known body/cavity collision."""
import json
from pathlib import Path

import pytest

from core.models import Product
from recommender.cabinet import normalize
from recommender.cabinet_fit import judge,load_rules

ROOT=Path(__file__).resolve().parents[2]
CAT={p["sku"]:Product.model_validate(p) for p in json.loads((ROOT/"data/catalog/products.json").read_text(encoding="utf8"))["products"]}


def cabinet(**measured):
    return normalize({"kind":"fridge","mode":"existing","outer_mm":{"w":1000,"h":2300,"d":800},
                      "measured_mm":{"w":914,"h":1860,"d":709,**measured}})


@pytest.mark.parametrize("axis,value",[("w",900),("h",1859),("d",708)])
def test_ruleless_builtin_look_body_overflow_is_blocked(axis,value):
    p=CAT["D646GBB021"]
    assert p.install_type=="built_in_look" and load_rules().get(p.sku) is None
    out=judge(p,cabinet(**{axis:value}),None)
    assert out["outline"][axis]["fits"] is False
    assert out["verdict"]=="no_fit",out
    assert out["rule_id"] is None and "공식" in out["scope"]
    assert any(a["axis"]==axis and a["short_mm"]==getattr(p.product_dims_mm,axis)-value for a in out["axes"])


@pytest.mark.parametrize("offset",[0,1])
def test_body_boundary_fit_does_not_approve_missing_installation_rules(offset):
    out=judge(CAT["D646GBB021"],cabinet(w=914+offset,h=1860+offset,d=709+offset),None)
    assert all(x["fits"] is True for x in out["outline"].values())
    assert out["verdict"]=="unknown" and out["rule_id"] is None


@pytest.mark.parametrize("unknown",["body","cavity"])
def test_other_missing_dimension_does_not_hide_known_width_overflow(unknown):
    p=CAT["D646GBB021"]
    cab=cabinet(w=900)
    if unknown=="body":
        p=p.model_copy(update={"product_dims_mm":p.product_dims_mm.model_copy(update={"h":None})})
    else:
        cab=cabinet(w=900,h=None)
    out=judge(p,cab,None)
    assert out["outline"]["h"]["fits"] is None
    assert out["verdict"]=="no_fit",out


def test_unknown_body_without_known_collision_is_not_fit():
    p=CAT["D646GBB021"]
    p=p.model_copy(update={"product_dims_mm":p.product_dims_mm.model_copy(update={"w":None,"h":None,"d":None})})
    out=judge(p,cabinet(),None)
    assert all(x["fits"] is None for x in out["outline"].values())
    assert out["verdict"]=="unknown"


def test_official_dishwasher_front_protrusion_exception_stays_conditional():
    p=CAT["DUE6BGE"]
    cab=normalize({"kind":"dishwasher","mode":"existing","measured_mm":{"w":600,"h":820,"d":550}})
    out=judge(p,cab,load_rules().get(p.sku))
    assert out["outline"]["d"]["fits"] is False
    assert out["verdict"]=="conditional"
    assert next(x for x in out["axes"] if x["axis"]=="d")["verdict"]=="conditional"
