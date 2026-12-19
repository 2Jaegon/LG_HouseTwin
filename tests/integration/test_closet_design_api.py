"""붙박이장 디자인 저장: 하나·여러 개·되돌리기가 같은 길을 쓰고, 도면 붙박이장에만 된다."""
import pytest

from tests.integration.test_plan_builtin_lifecycle import apply, cabinet, home, house  # noqa: F401


@pytest.fixture
def closet(home):  # noqa: F811
    svc, c, pid, *_ = home
    apply(svc, pid, house([cabinet()]))
    return svc, c, pid, f"/api/projects/{pid}/closets"


def test_closets_list_has_design_and_parts_only_for_plan_closets(closet):
    _, c, _, url = closet
    got = c.get(url).json()["closets"]
    assert list(got) == ["fcl1"]
    assert got["fcl1"]["door"] == "flat" and not got["fcl1"]["custom"]
    assert any(p["key"] == "door_3" for p in got["fcl1"]["parts"])


def test_pick_then_undo_a_design(closet):
    svc, c, pid, url = closet
    r = c.put(url, json={"designs": {"fcl1": {"door": "shaker", "front": "sage_matte", "doors": 2}}})
    assert r.status_code == 200, r.text
    now = r.json()["closets"]["fcl1"]
    assert (now["door"], now["front"]["id"], now["doors"], now["custom"]) == ("shaker", "sage_matte", 2, True)
    assert svc.get_project(pid)["scene_state"]["object_designs"] == {"fcl1": {"door": "shaker", "front": "sage_matte", "doors": 2}}
    back = c.put(url, json={"designs": {"fcl1": None}}).json()["closets"]["fcl1"]
    assert back["door"] == "flat" and not back["custom"]
    assert svc.get_project(pid)["scene_state"]["object_designs"] == {}


@pytest.mark.parametrize("bad", [{"door": "gold"}, {"front": "nope"}, {"metal": "push"}, {"doors": 0}, {"size": 3}])
def test_unknown_choices_are_refused_and_nothing_is_saved(closet, bad):
    svc, c, pid, url = closet
    assert c.put(url, json={"designs": {"fcl1": bad}}).status_code in (400, 422)
    assert not svc.get_project(pid)["scene_state"].get("object_designs")


def test_only_plan_closets_take_a_design(closet):
    svc, c, pid, url = closet
    both = {"designs": {"fcl1": {"door": "rib"}, "scan-chair": {"door": "rib"}}}
    assert c.put(url, json=both).status_code in (400, 404, 422)
    assert not svc.get_project(pid)["scene_state"].get("object_designs")


def test_painting_after_a_design_shows_the_new_paint(closet):
    _, c, pid, url = closet
    c.put(url, json={"designs": {"fcl1": {"door": "rib", "front": "walnut"}}})
    assert c.put(f"/api/projects/{pid}/objects/fcl1/color", json={"hex": "#2F5D62"}).status_code == 200
    now = c.get(url).json()["closets"]["fcl1"]
    assert now["front"]["hex"] == "#2F5D62" and now["door"] == "rib"


def test_a_painted_colour_can_be_shared_with_other_closets(closet):
    _, c, pid, url = closet
    r = c.put(url, json={"designs": {"fcl1": {"door": "slim", "front": "hex_#2F5D62"}}})
    assert r.status_code == 200, r.text
    assert r.json()["closets"]["fcl1"]["front"]["hex"] == "#2F5D62"
    assert c.put(url, json={"designs": {"fcl1": {"front": "hex_#2F5D6Z"}}}).status_code in (400, 422)
