"""Actual CabinetMixin rule dispatch and scene front geometry, no stored house changes."""
from types import SimpleNamespace
import json
from pathlib import Path

import pytest
from core.models import Product
from core.service_cabinet import CabinetMixin
from recommender.cabinet import normalize
from recommender.cabinet_fit import load_rules

ROOT=Path(__file__).resolve().parents[2]
ROWS={x["sku"]:x for x in json.loads((ROOT/"data/catalog/products.json").read_text(encoding="utf-8"))["products"]}


class Harness(CabinetMixin):
    def __init__(self):
        self.catalog=SimpleNamespace(get=lambda sku:Product.model_validate(ROWS[sku]))
        CabinetMixin._rules=load_rules()


def scene(sku,gap):
    c=normalize({"kind":"dishwasher","mode":"existing","outer_mm":{"w":636,"h":850,"d":600},"measured_mm":{"w":600,"h":820,"d":600},"parts":{"toe_kick":100}})
    host={"placement_id":"host","sku":"decor:cab_dishwasher","center_xz":[2,2],"yaw_rad":0,"size_m":[.636,.85,.6],"base_m":0,"cab":c}
    app={"placement_id":"dw","sku":sku,"center_xz":[2,2],"yaw_rad":0,"size_m":[.598,.815,.567],"base_m":0,"in_cab":"host"}
    ob={"placement_id":"obstacle","sku":"decor:table","center_xz":[2+.567/2+gap+.3,2],"yaw_rad":0,"size_m":[.6,.8,.6],"base_m":0}
    return {"scene_state":{"placements":[host,app,ob]}},host


@pytest.mark.parametrize("sku",["DEE6BGE","DEE6EWE"])
def test_low_toe_model_service_uses_exact_rule_and_blocks_front_obstacle(sku):
    project,host=scene(sku,.589)
    before=project["scene_state"]["placements"][1]["size_m"][:]
    result=Harness()._cab_judge(project,host)
    assert result["rule_id"]=="dw-builtin-de"
    item=next(x for x in result["checks"] if x["code"]=="door_front")
    assert item["need_mm"]==590 and item["status"]=="blocked"
    assert result["verdict"]=="no_fit"
    assert project["scene_state"]["placements"][1]["size_m"]==before


def test_low_toe_model_service_keeps_unknown_scene_geometry_unknown():
    project,host=scene("DEE6BGE",1)
    result=Harness()._cab_judge(project,host)
    item=next(x for x in result["checks"] if x["code"]=="door_front")
    assert item["status"]=="check"
    assert result["verdict"]=="conditional"
