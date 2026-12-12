"""기존 맞춤장에 추가 부품·검사 공간 붙이기 (recommender/cab_addons.py, 팀원 키트 1단계).

- 부품 12종은 팀원 키트의 표본 치수(데모)다. 장에 맞춰 늘이지 않고, 설치 가능이라고 판정하지 않는다.
- 키트 좌표(mm, X 오른쪽, Y 뒤·앞면 0, Z 위) → 장 좌표(mm, x 가운데 0, y 바닥 0 위로, z 앞면 +D/2)는 여기서 한 번만 바꾼다.
- 검사 공간은 가구도 구매 품목도 아니다.
"""
import pytest

from recommender import cab_addons as ca
from recommender.cabinet import KINDS, normalize


def base(kind="base", w=600, d=600, **parts):
    return normalize({"kind": kind, "outer_mm": {"w": w, "h": 870, "d": d}, "parts": parts})


def with_addon(cab, addon, **kw):
    return normalize({**cab, "addons": [ca.attach(cab, addon, host_id="pl_1", **kw)]})


def part(cab, name):
    return next(p for p in cab["addon_parts"] if p["name"].endswith(name))


def test_catalog_is_the_twelve_demo_parts_on_existing_kinds():
    cat = ca.catalog()
    assert len(cat) == 12 and len({a["id"] for a in cat}) == 12
    assert all(a["dimension_status"] == "demo" and a["hosts"] and set(a["hosts"]) <= set(KINDS) for a in cat)
    assert ca.for_kind("drawer") == ["04_drawer_box"] and "02_sink_service" in ca.for_kind("sink")


def test_attach_checks_the_host_and_writes_a_stable_record():
    cab = base("drawer")
    rec = ca.attach(cab, "04_drawer_box", host_id="pl_1")
    assert rec["addon"] == "04_drawer_box" and rec["host_id"] == "pl_1" and rec["id"].startswith("ad_")
    assert rec["source"] == {"profile": "hauni-module-kit/04_drawer_box", "revision": "0.1"}
    assert rec["role"] == "mechanism" and rec["dimension_status"] == "demo" and rec["mirror"] is False
    assert len(rec["origin_mm"]) == 3
    with pytest.raises(ValueError, match="붙일 수 없"):
        ca.attach(base("wall"), "04_drawer_box", host_id="pl_2")
    with pytest.raises(ValueError, match="없는 추가 부품"):
        ca.attach(cab, "99_nope", host_id="pl_1")
    with pytest.raises(ValueError, match="이미"):
        ca.attach({**cab, "addons": [rec]}, "04_drawer_box", host_id="pl_1")


def test_kit_coordinates_become_cabinet_coordinates_once():
    cab = with_addon(base("drawer"), "04_drawer_box")
    toe = cab["parts"]["toe_kick"]
    rail = part(cab, "outer_rail_left")  # 키트: X 18~31, Y 20~520, Z 36~76
    assert rail["box"] == [-282, toe + 36, 300 - 520, -269, toe + 76, 300 - 20]
    hand = next(v for v in cab["reserved_volumes"] if v["name"] == "hand_access")  # 키트: X 0~600, Y -750~0
    assert hand["box"][3] - hand["box"][0] == 600  # 600 mm 데모 서랍 자리는 장 좌표에서도 600 mm
    assert hand["box"][2] == 300 and hand["box"][5] == 1050  # 앞면(z=+D/2)에서 앞으로 750 mm
    assert all(p["role"] == "addon" and p["addon_id"] == cab["addons"][0]["id"] for p in cab["addon_parts"])


def test_drawer_moves_450mm_straight_to_the_front_with_the_existing_front():
    cab = with_addon(base("drawer"), "04_drawer_box")
    (m,) = cab["addon_motions"]
    assert m["group"] == "drawer" and m["type"] == "translation" and m["axis"] == [0, 0, 1] and m["travel_mm"] == 450
    assert m["with"] == ["drawer1", "drawer1_handle"]  # 기존 앞판·손잡이를 같이 움직인다 (앞판을 새로 만들지 않는다)
    assert not any("front" in p["name"] and "inside" not in p["name"] for p in cab["addon_parts"])
    assert {p["group"] for p in cab["addon_parts"]} == {"fixed", "drawer"}


def test_parts_are_never_stretched_to_the_host():
    wide = with_addon(base("base", w=900), "04_drawer_box")
    rail_l, rail_r = part(wide, "outer_rail_left"), part(wide, "outer_rail_right")
    assert rail_r["box"][3] - rail_l["box"][0] == 564  # 표본 폭 그대로, 가운데에 둔다
    assert rail_l["box"][0] == -282 and not wide["addon_notes"]
    narrow = with_addon(base("base", w=450), "04_drawer_box")
    assert part(narrow, "outer_rail_left")["box"][0] == -282  # 줄이지도 않는다
    assert any("장보다 커요" in n for n in narrow["addon_notes"])


def test_mirror_flips_left_and_right_without_negative_sizes():
    plain = with_addon(base("drawer"), "04_drawer_box")
    flip = with_addon(base("drawer"), "04_drawer_box", mirror=True)
    a, b = part(plain, "outer_rail_left")["box"], part(flip, "outer_rail_left")["box"]
    assert (b[0], b[3]) == (-a[3], -a[0]) and b[1:3] == a[1:3]
    assert all(p["box"][i + 3] > p["box"][i] for p in flip["addon_parts"] for i in range(3))
    fridge = normalize({"kind": "fridge"})
    turn = with_addon(fridge, "05_panel_ready")["addon_motions"][0]
    back = with_addon(fridge, "05_panel_ready", mirror=True)["addon_motions"][0]
    assert turn["type"] == "rotation" and turn["axis"] == [0, 1, 0] and back["angle_deg"] == -turn["angle_deg"]
    assert back["pivot_mm"][0] == -turn["pivot_mm"][0]


def test_reserved_volumes_are_spaces_not_furniture():
    cab = with_addon(normalize({"kind": "fridge"}), "01_vent_grille")
    vols = cab["reserved_volumes"]
    assert {v["kind"] for v in vols} == {"airflow"} and {v["role"] for v in vols} == {"requiredInstallationVoid"}
    assert all(v["purchasable"] is False and v["addon_id"] == cab["addons"][0]["id"] for v in vols)
    assert not any(p["name"].endswith(v["name"]) for p in cab["addon_parts"] for v in vols)  # 통풍 경로는 판재가 아니다
    roles = {v["role"] for a in ca.catalog() for v in with_addon(normalize({"kind": a["hosts"][0]}), a["id"])["reserved_volumes"]}
    assert roles <= {"bodyEnvelope", "requiredInstallationVoid", "operationEnvelope", "utilityEnvelope", "serviceEnvelope", "cabinetSolidParts"}


def test_pipes_keep_their_round_shape():
    cab = with_addon(normalize({"kind": "sink"}), "02_sink_service")
    pipe = part(cab, "drain_vertical")
    assert pipe["cyl"]["r"] == 20 and pipe["cyl"]["a"][0] == pipe["cyl"]["b"][0]  # 세로 관
    assert pipe["box"][3] - pipe["box"][0] == 40 and pipe["box"][4] - pipe["box"][1] == 220


def test_every_part_fits_its_first_host_as_boxes_with_positive_size():
    for a in ca.catalog():
        cab = with_addon(normalize({"kind": a["hosts"][0]}), a["id"])
        assert cab["addon_parts"], a["id"]
        assert all(p["box"][i + 3] > p["box"][i] for p in cab["addon_parts"] + cab["reserved_volumes"] for i in range(3)), a["id"]


def test_cabinets_without_addons_are_unchanged_and_resizing_rebuilds():
    plain = base("drawer")
    assert not {"addons", "addon_parts", "reserved_volumes", "addon_motions", "addon_notes"} & set(plain)
    cab = with_addon(plain, "04_drawer_box")
    deeper = normalize({**cab, "outer_mm": {**cab["outer_mm"], "d": 700}})
    assert deeper["addons"] == cab["addons"]
    assert part(deeper, "outer_rail_left")["box"][5] == 350 - 20  # 앞면이 옮겨 가면 부품도 따라간다
    assert normalize({**cab, "addons": []}).get("addon_parts") is None
    with pytest.raises(ValueError):
        normalize({**plain, "addons": [{"addon": "04_drawer_box"}]})  # 기록이 깨졌으면 받지 않는다
    with pytest.raises(ValueError):
        normalize({**base("wall"), "addons": cab["addons"]})  # 붙일 수 없는 장으로 바뀌면 받지 않는다


def test_demo_parts_never_say_installable():
    cab = with_addon(base("drawer"), "04_drawer_box")
    r = ca.review(cab)
    assert r["status"] == "check" and any("데모" in c["reason"] for c in r["checks"])
    assert ca.review(base("drawer")) == {"status": None, "checks": []}


def test_resizing_a_cabinet_for_its_appliance_keeps_the_addons():
    from recommender.cabinet import suggest
    cab = with_addon(normalize({"kind": "fridge", "mode": "new"}), "05_panel_ready")
    rule = {"axes": {a: {"recommend": v} for a, v in zip("whd", (640, 1900, 700))}}
    out = suggest("fridge", rule, cab)
    assert out["outer_mm"] != cab["outer_mm"]
    assert out["addons"] == cab["addons"] and out["addon_parts"] and out["reserved_volumes"]
    assert len(out["addon_parts"]) == len(cab["addon_parts"])  # 다시 만들 때 겹쳐 쌓이지 않는다
