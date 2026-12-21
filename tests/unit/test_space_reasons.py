"""하우니 공간 꾸미기 근거 (지예 12-22): 키큰 가전장이 줄 끝인지는 냉장고장 바깥의 틈막이판·키큰장을 건너 본다.
운영 샘플 스캔 일자형이 [틈막이판, 인덕션, 하부장, 싱크, 하부장, 키큰장, 냉장고장, 틈막이판 110]인데 '가운데'로 떴다."""
from types import SimpleNamespace

from core.service_space import space_reasons


def _row(kinds):
    pls, x = [], 0.0
    for i, k in enumerate(kinds):
        w = {"filler": 0.05, "fridge": 0.96}.get(k, 0.6)
        pls.append({"placement_id": f"c{i}", "center_xz": [x + w / 2, 0.3], "size_m": [w, 0.9, 0.6], "yaw_rad": 1.5708,
                    "cab": {"kind": k, "outer_mm": {"w": w * 1000, "h": 900}, "run": {"id": "r1", "tier": "base", "idx": i, "wall_ids": ["w1"]}}})
        x += w
    runs = [{"run_id": "r1", "rows": {"base": [{"id": p["placement_id"]} for p in pls]}}]
    return pls, runs


ROOM = SimpleNamespace(walls=[], openings=[])


def test_fridge_bay_past_fillers_and_pantry_is_at_the_end():
    pls, runs = _row(["filler", "cooktop_base", "base", "sink", "base", "tall", "fridge", "filler"])
    _, basis = space_reasons(ROOM, pls, runs)
    end = next(b for b in basis if b["id"] == "tall_end")
    assert end["ok"] and end["value"] == "끝"


def test_fridge_bay_between_counters_is_in_the_middle():
    pls, runs = _row(["filler", "sink", "fridge", "base", "cooktop_base", "filler"])
    _, basis = space_reasons(ROOM, pls, runs)
    end = next(b for b in basis if b["id"] == "tall_end")
    assert not end["ok"] and end["value"] == "가운데"


def test_filler_beside_the_fridge_bay_says_it_is_for_the_door():
    # 옆 벽 틈막이판 기본은 50 mm. 냉장고장 옆에서 그보다 넓으면 냉장고 문이 열리게 띄운 것이다
    pls, runs = _row(["filler", "sink", "base", "fridge", "filler"])
    pls[-1]["cab"]["outer_mm"]["w"] = 110
    why, _ = space_reasons(ROOM, pls, runs)
    assert why["c4"].startswith("냉장고 문이 열리게") and "110 mm" in why["c4"]
    assert "냉장고" not in why["c0"]
