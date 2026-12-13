"""이중 커튼 저장 서비스: 창에만 달기, 교체, 창별 색·열림, 창이 바뀌면 다시 계산, 없어지면 다시 연결."""
import copy
from types import SimpleNamespace

import pytest
from core.models import Room
from core.service import Invalid, Service
from core.service_curtains import CurtainMixin
from core.service_lights import LightMixin

PTS = [(0, 0), (6, 0), (6, 5), (0, 5)]


def make_room(o1_width=2.0):
    walls = [{"wall_id": f"w{i + 1}", "start": PTS[i], "end": PTS[(i + 1) % 4], "thickness_m": 0.2,
              "scanned": {"length_m": 6 if i % 2 == 0 else 5, "height_m": 2.6}} for i in range(4)]
    openings = [
        {"opening_id": "o1", "type": "window", "wall_id": "w1", "offset_m": 2.0, "width_m": o1_width, "height_m": 1.8, "sill_m": 0.4},
        {"opening_id": "o2", "type": "window", "wall_id": "w3", "offset_m": 2.0, "width_m": 1.2, "height_m": 1.2, "sill_m": 0.9},
        {"opening_id": "d1", "type": "door", "wall_id": "w1", "offset_m": 4.6, "width_m": 0.9, "height_m": 2.1},
    ]
    return Room.model_validate({"walls": walls, "openings": openings, "floor": [list(p) for p in PTS], "objects": []})


class FakeService(CurtainMixin, LightMixin):
    _standing = staticmethod(Service._standing)

    def __init__(self):
        self.p = {"project_id": "p", "version": 1, "scan": {"room_json": "fixture"}, "scene_state": {"placements": []}}
        self.room = make_room()
        self.catalog = SimpleNamespace(get=lambda sku: (_ for _ in ()).throw(KeyError(sku)))

    def get_project(self, pid):
        return copy.deepcopy(self.p)

    def _load_room(self, pid):
        return self.room

    def _save_project(self, p):  # 실제 Service와 같이 저장할 때마다 다시 계산
        self._sync_curtains(p)
        self.p = copy.deepcopy(p)
        self.p["version"] += 1
        return copy.deepcopy(self.p)


USER_WINDOW = {"placement_id": "pl1", "sku": "decor:window", "center_xz": [1.0, 0.0], "yaw_rad": 1.5707963267948966,
               "size_m": [0.8, 1.0, 0.14], "base_m": 1.0, "wall_id": "w1"}


@pytest.fixture
def s():
    svc = FakeService()
    svc.set_ceiling("p", {"base_mm": 2600, "base_source": "measured", "base_confirmed": True})
    return svc


def place(s, target=("opening", "o1"), **kw):
    return s.place_curtain("p", {"model": "double_wave", "target": {"kind": target[0], "id": target[1]}, **kw})


def saved(s, cid):
    return next(c for c in s.p["scene_state"]["curtains"] if c["curtain_id"] == cid)


def test_place_on_scan_window_saves_record(s):
    r = place(s)
    C = r["curtain"]
    assert r["applied"] and C["curtain_id"].startswith("ct_") and len(C["curtain_id"]) == 13
    assert C["outer_color"] == "cream" and C["inner_open"] == 0 and C["outer_open"] == 0
    assert C["geometry_state"] == "ok" and C["installation_state"] == "unverified" and C["mount"] == "ceiling"
    assert C["rail"]["y_mm"] == 2600 and saved(s, C["curtain_id"])["target"] == {"kind": "opening", "id": "o1"}


def test_place_on_user_window(s):
    s.p["scene_state"]["placements"].append(copy.deepcopy(USER_WINDOW))
    r = place(s, ("placement", "pl1"))
    assert r["applied"] and r["curtain"]["geometry_state"] in ("ok", "limited")
    assert r["curtain"]["rail"]["normal_xz"] == pytest.approx([0, 1])


def test_door_and_wall_are_rejected(s):
    with pytest.raises(Invalid, match="창문을 골라 주세요"):
        place(s, ("opening", "d1"))
    s.p["scene_state"]["placements"].append({"placement_id": "pw", "sku": "decor:wall", "center_xz": [3, 2], "size_m": [2, 2.4, 0.1]})
    with pytest.raises(Invalid, match="창문을 골라 주세요"):
        place(s, ("placement", "pw"))
    assert not s.p["scene_state"].get("curtains")


def test_second_set_on_same_window_asks_replace(s):
    a = place(s)
    b = place(s, outer_color="charcoal")
    assert b["applied"] is False and b["conflict"]["curtain_id"] == a["curtain"]["curtain_id"]
    assert len(s.p["scene_state"]["curtains"]) == 1 and s.p["scene_state"]["curtains"][0]["outer_color"] == "cream"
    c = place(s, replace=True, outer_color="charcoal")
    assert c["applied"] and len(s.p["scene_state"]["curtains"]) == 1
    assert s.p["scene_state"]["curtains"][0]["outer_color"] == "charcoal"


def test_open_state_and_colour_are_saved_per_curtain(s):
    a = place(s)["curtain"]["curtain_id"]
    b = place(s, ("opening", "o2"))["curtain"]["curtain_id"]
    s.update_curtain("p", a, {"outer_color": "charcoal", "inner_open": 1})
    A, B = saved(s, a), saved(s, b)
    assert A["outer_color"] == "charcoal" and B["outer_color"] == "cream"
    assert A["inner_open"] == 1 and A["outer_open"] == 0 and B["inner_open"] == 0


def test_bad_inputs_are_refused(s):
    cid = place(s)["curtain"]["curtain_id"]
    with pytest.raises(Invalid, match="열림 정도는 0~1 사이 숫자예요"):
        s.update_curtain("p", cid, {"inner_open": 2})
    with pytest.raises(Invalid, match="열림 정도는 0~1 사이 숫자예요"):
        s.update_curtain("p", cid, {"outer_open": True})
    with pytest.raises(Invalid, match="이 커튼에 없는 색이에요"):
        s.update_curtain("p", cid, {"outer_color": "pink"})
    with pytest.raises(Invalid, match="모르는 커튼 입력 항목이에요"):
        s.update_curtain("p", cid, {"scale": 2})


def test_twenty_curtain_limit(s):
    s.p["scene_state"]["curtains"] = [{"curtain_id": f"ct_{i:010d}", "target": {"kind": "opening", "id": f"x{i}"}} for i in range(20)]
    with pytest.raises(Invalid, match="커튼은 20개까지 달 수 있어요"):
        place(s)


def test_resize_window_recomputes_rail(s):
    cid = place(s)["curtain"]["curtain_id"]
    before = saved(s, cid)["rail"]["length_mm"]
    s.room = make_room(o1_width=1.0)
    s._save_project(s.get_project("p"))
    after = saved(s, cid)
    assert after["rail"]["length_mm"] < before
    assert after["panels"]["outer"]["L"]["count"] < 12


def test_moving_user_window_recomputes_on_new_wall(s):
    s.p["scene_state"]["placements"].append(copy.deepcopy(USER_WINDOW))
    cid = place(s, ("placement", "pl1"))["curtain"]["curtain_id"]
    p = s.get_project("p")
    p["scene_state"]["placements"][0].update(wall_id="w2", center_xz=[6.0, 2.5], yaw_rad=3.141592653589793)
    s._save_project(p)
    assert saved(s, cid)["rail"]["normal_xz"] == pytest.approx([-1, 0])


def test_deleted_user_window_needs_relink(s):
    s.p["scene_state"]["placements"].append(copy.deepcopy(USER_WINDOW))
    cid = place(s, ("placement", "pl1"))["curtain"]["curtain_id"]
    p = s.get_project("p")
    p["scene_state"]["placements"] = []
    s._save_project(p)
    C = saved(s, cid)
    assert C["geometry_state"] == "relink" and C["rail"] is None and C["panels"] is None
    assert C["issues"][0]["code"] == "window_missing" and C["issues"][0]["level"] == "no"


def test_window_on_removed_wall_needs_relink(s):
    cid = place(s)["curtain"]["curtain_id"]
    p = s.get_project("p")
    p["scene_state"]["hidden_walls"] = ["w1"]
    s._save_project(p)
    assert saved(s, cid)["geometry_state"] == "relink"


def test_hidden_window_needs_relink(s):
    cid = place(s)["curtain"]["curtain_id"]
    p = s.get_project("p")
    p["scene_state"]["hidden_openings"] = ["o1"]
    s._save_project(p)
    assert saved(s, cid)["geometry_state"] == "relink"


def test_relink_to_other_window(s):
    cid = place(s)["curtain"]["curtain_id"]
    p = s.get_project("p")
    p["scene_state"]["hidden_openings"] = ["o1"]
    s._save_project(p)
    r = s.update_curtain("p", cid, {"target": {"kind": "opening", "id": "o2"}})
    assert r["applied"] and saved(s, cid)["geometry_state"] == "ok" and saved(s, cid)["target"]["id"] == "o2"
    assert saved(s, cid)["rail"]["normal_xz"] == pytest.approx([0, -1])


def test_lower_kitchen_ceiling_zone_is_used(s):
    s.set_ceiling("p", {"zones": [{"id": "k", "kind": "ceiling", "polygon_m": [[1, 0], [5, 0], [5, 1.5], [1, 1.5]],
                                   "height_mm": 2400, "confirmed": True}]})
    assert place(s)["curtain"]["rail"]["y_mm"] == 2400
    assert place(s, ("opening", "o2"))["curtain"]["rail"]["y_mm"] == 2600


def test_unknown_ceiling_is_saved_but_not_drawn(s):
    s.set_ceiling("p", {"base_mm": None})
    C = place(s)["curtain"]
    assert C["geometry_state"] == "need_ceiling" and C["rail"] is None


def test_windows_list_marks_existing_curtain(s):
    s.p["scene_state"]["placements"].append(copy.deepcopy(USER_WINDOW))
    cid = place(s)["curtain"]["curtain_id"]
    rows = {w["id"]: w for w in s.curtain_windows("p")["windows"]}
    assert set(rows) == {"o1", "o2", "pl1"}
    assert rows["o1"]["curtain_id"] == cid and rows["o2"]["curtain_id"] is None
    assert rows["o1"]["label"] == "창 2.0 m" and rows["pl1"]["label"] == "직접 넣은 창 0.8 m"
    assert rows["o1"]["width_mm"] == 2000 and rows["pl1"]["kind"] == "placement"


def test_delete_curtain(s):
    cid = place(s)["curtain"]["curtain_id"]
    assert s.delete_curtain("p", cid)["scene_state"]["curtains"] == []
    with pytest.raises(Invalid):
        s.delete_curtain("p", cid)


YAW_W1 = 1.5707963267948966  # w1(아래 벽)에 붙은 배치의 yaw


def test_door_swing_beside_window_is_checked(s):
    # 오른쪽 옆 벽(w2) 모서리 가까이 문: 문 열림 공간이 모인 천·닫힌 천 자리와 겹친다
    walls = make_room().model_dump()["walls"]
    s.room = Room.model_validate({"walls": walls, "floor": [list(p) for p in PTS], "objects": [], "openings": [
        {"opening_id": "o1", "type": "window", "wall_id": "w1", "offset_m": 4.3, "width_m": 1.2, "height_m": 1.8, "sill_m": 0.4},
        {"opening_id": "d2", "type": "door", "wall_id": "w2", "offset_m": 0.05, "width_m": 0.8, "height_m": 2.1}]})
    c = place(s)["curtain"]
    assert any(i["code"] in ("closed_hit", "open_hit") and "문 열림" in i["label"] for i in c["issues"]), c["issues"]


def test_wall_built_over_curtained_window_needs_relink(s):
    cid = place(s)["curtain"]["curtain_id"]
    p = s.get_project("p")
    p["scene_state"]["placements"].append({"placement_id": "pw", "sku": "decor:wall", "center_xz": [3.0, 0.0], "yaw_rad": YAW_W1,
                                           "size_m": [2.2, 2.6, 0.1], "base_m": 0.0})
    s._save_project(p)
    assert saved(s, cid)["geometry_state"] == "relink"
    assert "o1" not in [w["id"] for w in s.curtain_windows("p")["windows"]]


def test_user_window_over_scan_window_is_listed_once(s):
    p = s.get_project("p")
    p["scene_state"]["placements"].append({**USER_WINDOW, "placement_id": "pl9", "center_xz": [3.0, 0.0], "size_m": [2.0, 1.8, 0.14], "base_m": 0.4})
    s._save_project(p)
    ids = [w["id"] for w in s.curtain_windows("p")["windows"]]
    assert "pl9" in ids and "o1" not in ids


def test_user_door_beside_window_stops_the_rail(s):
    # 직접 단 문(1.2~1.9 m)이 창(2.0~4.0 m) 왼쪽에 붙어 있으면 레일이 문 앞으로 넘어가지 않는다
    p = s.get_project("p")
    p["scene_state"]["placements"].append({"placement_id": "pd", "sku": "decor:door", "center_xz": [1.55, 0.0], "yaw_rad": YAW_W1,
                                           "size_m": [0.7, 2.1, 0.14], "base_m": 0.0, "wall_id": "w1"})
    s._save_project(p)
    c = place(s)["curtain"]
    assert c["rail"]["extend_left_mm"] <= 100 and c["open_limited"], c["rail"]
