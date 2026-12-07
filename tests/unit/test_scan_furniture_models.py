"""스캔(RoomPlan)이 잡는 물건 16종이 웹에서 회색 상자가 아니라 모양으로 보이는지.

웹(room3d.js furnish)은 room.json 물건 종류 이름으로 apps/web/models/furniture/index.json 모델을 찾는다.
종류 이름은 converter가 RoomPlan 이름을 snake_case로 바꾼 것이다 (WasherDryer0 → washer_dryer).
"""
import json

import pytest

from core import config
from worker.converter import classify

# Apple RoomPlan CapturedRoom.Object.Category
ROOMPLAN = ["Storage", "Refrigerator", "Stove", "Bed", "Sink", "WasherDryer", "Toilet", "Bathtub", "Oven", "Dishwasher",
            "Table", "Sofa", "Chair", "Fireplace", "Television", "Stairs"]
FURN = config.ROOT / "apps" / "web" / "models" / "furniture"


@pytest.mark.parametrize("name", ROOMPLAN)
def test_every_roomplan_object_has_a_model(name):
    kind, cat = classify(f"{name}0")
    assert kind == "object"
    models = json.loads((FURN / "index.json").read_text(encoding="utf-8"))["models"]
    assert cat in models, f"{name} → {cat} 모델 없음"
    assert (FURN / models[cat]["file"]).exists()
