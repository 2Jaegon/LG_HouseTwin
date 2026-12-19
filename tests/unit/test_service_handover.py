"""함께 보는 기준본 서비스: 고정, 역할 링크, 확인 기록, 다시 확인, 잰 값 받아들이기."""
import json
import math

import pytest

from core.accounts import Conflict, Forbidden
from core.models import Room, ScannedDims, Wall
from core.service import Invalid, NotFound, Service
from core.service_handover import Gone


def W(wid, a, b):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=2.4))


NICHE = Room(walls=[W("a", (0, 0), (1, 0)), W("nl", (1, 0), (1, -0.7)), W("nb", (1, -0.7), (2, -0.7)),
                    W("nr", (2, -0.7), (2, 0)), W("b", (2, 0), (4, 0)), W("c", (4, 0), (4, 3)),
                    W("d", (4, 3), (0, 3)), W("e", (0, 3), (0, 0))],
             floor=[(0, 0), (1, 0), (1, -0.7), (2, -0.7), (2, 0), (4, 0), (4, 3), (0, 3)])


@pytest.fixture
def home(tmp_path, monkeypatch):
    svc = Service(storage=tmp_path / "st")
    monkeypatch.setattr(svc, "_rebuild", lambda pid, *a, **k: {"project_id": pid, "scene_state": svc.get_project(pid)["scene_state"]})
    from api import main
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    svc._save_room(pid, NICHE)
    p = svc.get_project(pid)
    p["scene_state"]["hidden_objects"] = []
    svc._save_project(p)
    return svc, pid


@pytest.fixture
def fridge(home):
    svc, pid = home
    svc.place_at(pid, "DEMO-RF-02", (1.5, -0.24), math.pi / 2, snap=False)
    plid = svc.get_project(pid)["scene_state"]["placements"][-1]["placement_id"]
    return svc, pid, plid


def link(svc, pid, role, **kw):
    return svc.create_handover_link(pid, role, **kw)


def view(svc, tok):
    return svc.handover_for_token(tok)


def mine(v, kind):
    return next(i for i in v["items"] if i["kind"] == kind)


def test_second_link_reuses_version(fridge):
    svc, pid, _ = fridge
    link(svc, pid, "installer"), link(svc, pid, "designer")
    v = svc.handover_view(pid)
    assert v["version"]["n"] == 1 and v["products"][0]["placement_id"] and v["products"][0]["name"]
    assert [f.name for f in (svc.pdir(pid) / "handover").iterdir()] == ["v1.json"]


def test_link_idempotent_until_revoked(fridge):
    svc, pid, _ = fridge
    a, b = link(svc, pid, "installer"), link(svc, pid, "installer")
    assert a["token"] == b["token"]
    svc.revoke_handover_link(pid, a["lid"])
    assert link(svc, pid, "installer")["token"] != a["token"]


def test_empty_home_can_share(home):
    svc, pid = home
    tok = link(svc, pid, "designer")["token"]
    assert {i["id"] for i in view(svc, tok)["items"]} == {"designer:house:schedule", "designer:house:access", "designer:house:cabinet"}
    assert svc.handover_view(pid)["version"]["n"] == 1


def test_role_sees_only_its_items_and_no_share_token(fridge):
    svc, pid, _ = fridge
    svc.set_handover_profile(pid, {"journey": "move_existing", "contact": {"name": "김고객", "phone": "010-1234-5678", "address": "서울"}})
    inst, des = link(svc, pid, "installer"), link(svc, pid, "designer")  # 연락처는 시공·설치에게만 처음부터 보인다
    v = view(svc, inst["token"])
    assert v["items"] and all(i["role"] == "installer" for i in v["items"])
    dumped = json.dumps(v, ensure_ascii=False)
    assert svc.get_project(pid)["share_token"] not in dumped and des["token"] not in dumped
    assert v["contact"]["phone"] == "010-1234-5678"
    assert view(svc, des["token"])["contact"] is None and "contact" not in view(svc, des["token"])["profile"]
    assert "010-1234-5678" not in json.dumps(svc.get_project(pid), ensure_ascii=False)


def test_other_roles_item_is_forbidden(fridge):
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    with pytest.raises(Forbidden):
        svc.answer_handover(tok, f"designer:{plid}:outlet_capacity", "ok", None, None)


def test_revoked_link_is_gone(fridge):
    svc, pid, _ = fridge
    lk = link(svc, pid, "installer")
    svc.revoke_handover_link(pid, lk["lid"])
    with pytest.raises(Gone):
        view(svc, lk["token"])


def test_answer_then_move_makes_recheck(fridge):
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    item = mine(view(svc, tok), "measure")
    assert svc.answer_handover(tok, item["id"], "ok", None, None)["state"] == "ok"
    svc.move_placement(pid, plid, center_xz=(2.6, 1.0), snap=False)
    assert svc.handover_view(pid)["drift"]
    assert svc.freeze_handover(pid)["n"] == 2
    v = view(svc, tok)
    assert v["version"]["n"] == 2 and any(c["kind"] == "product_moved" for c in v["changes"])
    assert mine(v, "measure")["state"] == "recheck"


def test_measure_waits_for_customer(fridge):
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    item = mine(view(svc, tok), "measure")
    before = svc.get_room(pid).model_dump()
    svc.answer_handover(tok, item["id"], "ok", {"w_mm": 940}, "벽감 실측")
    assert svc.get_room(pid).model_dump() == before
    aid = next(a for i in svc.handover_view(pid)["items"] for a in i["answers"])["aid"]
    svc.apply_handover_measure(pid, aid)
    sm = svc.get_project(pid)["scene_state"]["site_measures"][-1]
    assert sm["by"] == "installer" and sm["w_mm"] == 940
    assert next(a for i in svc.handover_view(pid)["items"] for a in i["answers"])["applied_at"]


def test_applied_measure_is_listed_as_change(fridge):
    """잰 값을 집에 넣으면 '바뀐 것'에 보이고 새 기준본을 보낼 수 있다 (다시 확인만 뜨고 까닭이 없으면 안 된다)"""
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    svc.answer_handover(tok, mine(view(svc, tok), "measure")["id"], "ok", {"w_mm": 940}, None)
    svc.apply_handover_measure(pid, next(a for i in svc.handover_view(pid)["items"] for a in i["answers"])["aid"])
    assert any("잰 값" in c["label"] for c in svc.handover_view(pid)["drift"])
    v2 = svc.freeze_handover(pid)
    assert v2["n"] == 2 and svc._ho(pid)["versions"][-1]["changes"]


def test_stale_token_does_not_open_another_roles_link(fridge):
    """링크 기록이 덮어써져 사라져도, 남은 옛 토큰이 다음에 만든 다른 역할 링크로 열리면 안 된다"""
    svc, pid, plid = fridge
    old = link(svc, pid, "installer")["token"]
    h = svc._ho(pid)
    h["links"] = []  # 동시에 쓴 저장이 링크를 덮어쓴 상황
    svc._ho_save(pid, h)
    link(svc, pid, "designer")
    with pytest.raises(NotFound):
        svc.handover_for_token(old)


def test_answer_sent_while_freezing_is_kept(fridge, monkeypatch):
    """고객이 새 기준본을 만드는 동안(집 계산이 느림) 업체가 보낸 확인이 지워지지 않는다"""
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    item = mine(view(svc, tok), "check")
    svc.move_placement(pid, plid, center_xz=(2.6, 1.0), snap=False)
    real = svc._ho_live

    def slow(*a, **k):
        out = real(*a, **k)
        monkeypatch.setattr(svc, "_ho_live", real)
        svc.answer_handover(tok, item["id"], "ok", None, None)  # 계산하는 사이 들어온 답
        return out
    monkeypatch.setattr(svc, "_ho_live", slow)
    assert svc.freeze_handover(pid)["n"] == 2
    assert any(a["item_id"] == item["id"] for a in svc._ho(pid)["answers"])


def test_apply_needs_measured_values(fridge):
    svc, pid, _ = fridge
    tok = link(svc, pid, "installer")["token"]
    svc.answer_handover(tok, mine(view(svc, tok), "measure")["id"], "issue", None, "자리가 좁아요")
    aid = next(a for i in svc.handover_view(pid)["items"] for a in i["answers"])["aid"]
    with pytest.raises(Invalid):
        svc.apply_handover_measure(pid, aid)


def test_apply_after_move_is_refused(fridge):
    """잰 뒤에 제품을 옮기면 예전 자리의 잰 값을 새 자리에 넣지 않는다"""
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    svc.answer_handover(tok, mine(view(svc, tok), "measure")["id"], "ok", {"w_mm": 940}, None)
    aid = next(a for i in svc.handover_view(pid)["items"] for a in i["answers"])["aid"]
    svc.move_placement(pid, plid, center_xz=(2.6, 1.0), snap=False)
    with pytest.raises(Invalid):
        svc.apply_handover_measure(pid, aid)


def test_value_for_axis_the_spot_cannot_take_is_invalid(fridge, monkeypatch):
    """옆 벽 없는 자리(폭을 못 잼): 잰 값 칸은 높이·깊이만, 폭을 보내면 거절 (고객이 맞추기를 눌러도 실패하지 않게)"""
    svc, pid, plid = fridge
    real = svc.site_info
    monkeypatch.setattr(svc, "site_info", lambda *a, **k: {**(r := real(*a, **k)), "can": {**r["can"], "w_mm": False}})
    tok = link(svc, pid, "installer")["token"]
    item = next(i for i in view(svc, tok)["items"] if i["kind"] == "measure")
    assert item["axes"] == ["h_mm", "d_mm"]
    with pytest.raises(Invalid):
        svc.answer_handover(tok, item["id"], "ok", {"w_mm": 900}, None)
    svc.answer_handover(tok, item["id"], "ok", {"h_mm": 1800}, None)


def test_install_check_shows_who_confirmed(fridge):
    svc, pid, plid = fridge
    before = svc.install_check(pid)["items"][0]["feasibility"]
    tok = link(svc, pid, "installer")["token"]
    item = next(i for i in view(svc, tok)["items"] if i["kind"] == "check")
    svc.answer_handover(tok, item["id"], "ok", None, None)
    it = svc.install_check(pid)["items"][0]
    assert it["feasibility"] == before
    assert it["handover"] == [{"role": "installer", "role_name": "시공·설치", "check_type": item["check_type"], "kind": "check",
                               "label": item["label"], "status": "ok", "state": "ok", "n": 1}]


def test_removed_product_answers_are_orphaned_not_crash(fridge):
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    svc.answer_handover(tok, mine(view(svc, tok), "measure")["id"], "ok", None, None)
    svc.delete_placement(pid, plid)
    svc.freeze_handover(pid)
    states = [a["state"] for i in svc.handover_view(pid)["items"] for a in i["answers"]]
    assert states == ["gone"]
    assert view(svc, tok)["version"]["n"] == 2


def test_profile_validation(home):
    svc, pid = home
    for bad in ({"drain_h_mm": 20000}, {"pet": "cat"}, {"journey": "vacation"}, {"move_date": "내일"},
                {"access": {"elevator": "rocket"}}, {"contact": {"phone": "1" * 51}}):
        with pytest.raises(Invalid):
            svc.set_handover_profile(pid, bad)
    ok = svc.set_handover_profile(pid, {"journey": "remodel", "work_from": "2027-01-10", "drain_h_mm": 120,
                                        "access": {"elevator": "freight", "door_mm": 900}})
    assert ok["journey"] == "remodel"


def test_designer_shows_only_for_remodel(home):
    """가전만 들이거나 이사할 때는 설치기사가 재고 설치까지 한다. 설계는 공사가 먼저인 리모델링에서만"""
    svc, pid = home
    assert [r["role"] for r in svc.handover_view(pid)["roles"]] == ["installer"]
    for journey, roles in (("remodel", ["designer", "installer"]), ("move_new", ["installer"]),
                           ("move_existing", ["installer"]), (None, ["installer"])):
        assert [r["role"] for r in svc.set_handover_profile(pid, {"journey": journey})["roles"]] == roles, journey


def test_sent_role_stays_until_cut(home):
    """이미 보낸 역할은 여정을 바꿔도 남는다: 안 보이면 고객이 끊을 수 없다"""
    svc, pid = home
    svc.set_handover_profile(pid, {"journey": "remodel"})
    lk = link(svc, pid, "designer")
    moved = svc.set_handover_profile(pid, {"journey": "move_new"})
    assert [(r["role"], bool(r["link"])) for r in moved["roles"]] == [("installer", False), ("designer", True)]
    svc.revoke_handover_link(pid, lk["lid"])
    assert [r["role"] for r in svc.handover_view(pid)["roles"]] == ["installer"]


def test_empty_profile_group_is_dropped(home):
    """칸을 다 비운 묶음은 없는 것: 업체 화면에 빈 집 정보 탭을 만들지 않는다"""
    svc, pid = home
    p = svc.set_handover_profile(pid, {"access": {"elevator": None, "door_mm": None}, "contact": {"name": " "}})["profile"]
    assert p.get("access") is None and p.get("contact") is None


def test_links_of_dropped_roles_close_quietly(fridge):
    """역할을 줄이기 전에 보낸 링크·답(전기, 관리사무소…): 링크는 닫히고 화면에서 빠지지만, 기록은 지우지 않는다"""
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    f = svc.pdir(pid) / "handover" / "v1.json"
    v1 = json.loads(f.read_text(encoding="utf-8"))
    old = {**mine({"items": v1["items"]}, "check"), "id": f"electric:{plid}:outlet_capacity", "role": "electric"}
    f.write_text(json.dumps({**v1, "items": [*v1["items"], old]}, ensure_ascii=False), encoding="utf-8")
    h = svc._ho(pid)
    h["links"].append({**h["links"][0], "lid": "hl_old", "role": "electric", "token": "old-token"})
    h["answers"].append({"aid": "ha_old", "lid": "hl_old", "role": "electric", "item_id": old["id"], "kind": "check", "label": old["label"],
                         "placement_id": plid, "check_type": old["check_type"], "n": 1, "sig": old["sig"], "status": "ok",
                         "values": None, "note": None, "at": "2026-12-19T00:00:00+00:00", "applied_at": None})
    svc._ho_save(pid, h)
    svc.db.put("handover_link", "old-token", {"pid": pid, "lid": "hl_old"}, parent=pid)
    with pytest.raises(Gone):
        svc.handover_for_token("old-token")
    v = svc.handover_view(pid)
    assert {i["role"] for i in v["items"]} == {"designer", "installer"} and not any(i["answers"] for i in v["items"])
    assert next(i for i in svc.install_check(pid)["items"] if i["placement_id"] == plid)["handover"] == []
    svc.answer_handover(tok, mine(view(svc, tok), "measure")["id"], "ok", None, None)
    assert [a["aid"] for a in svc._ho(pid)["answers"]][0] == "ha_old" and len(svc._ho(pid)["links"]) == 2


@pytest.mark.parametrize("role", ["office", "mover", "store", "electric", "plumbing", "furniture"])
def test_dropped_role_cannot_be_linked(home, role):
    svc, pid = home
    with pytest.raises(Invalid):
        link(svc, pid, role)


def test_unknown_role_is_invalid(home):
    svc, pid = home
    with pytest.raises(Invalid):
        link(svc, pid, "boss")


def test_deleting_home_drops_links(fridge):
    svc, pid, _ = fridge
    tok = link(svc, pid, "installer")["token"]
    p = svc.get_project(pid)
    svc.delete_project(pid, None, share_token=p["share_token"])
    assert svc.db.get("handover_link", tok) is None and svc.db.get("handover", pid) is None


# ---------- 계정으로 보내기: 받는 사람 코드와 받은 집 ----------
def pro(svc, role="designer", email="d@example.com", name="김설계"):
    extra = {"phone": "010-1", "center": "강남", "employee_no": "7"} if role == "technician" else {}
    return svc.accounts.signup(email, "pw-123456", name, role, **extra)[1]


def inbox(svc, u):
    return svc.my_handovers(u)


def test_designer_account_has_no_home_rights(home):
    from core.accounts import is_approved_tech
    svc, _ = home
    u = pro(svc)
    assert u["role"] == "designer" and u["status"] == "active" and not is_approved_tech(u)


def test_code_is_stable_and_only_for_designer_and_technician(home):
    svc, _ = home
    u, t = pro(svc), pro(svc, "technician", "t@example.com", "박시공")
    code = inbox(svc, u)["code"]
    assert len(code) == 6 and inbox(svc, u)["code"] == code and inbox(svc, t)["code"] != code  # 승인 전 기사도 받는다
    cust = svc.accounts.signup("c@example.com", "pw-123456", "고객", "customer")[1]
    with pytest.raises(Forbidden):
        inbox(svc, cust)
    assert "ho_code" not in svc.accounts.user_for_token(svc.accounts.login("d@example.com", "pw-123456")[0])


def test_send_by_code_lands_in_inbox(fridge):
    svc, pid, _ = fridge
    u = pro(svc)
    code = inbox(svc, u)["code"]
    lk = link(svc, pid, "designer", code=f" {code[:3].lower()}-{code[3:]} ")  # 띄어 쓰거나 소문자로 적어도 된다
    assert lk["to"] == "김설계"
    it, = inbox(svc, u)["items"]
    assert it["url_hash"] == lk["url_hash"] and it["role_name"] == "설계" and it["n"] == 1
    assert it["counts"]["open"] == sum(i["role"] == "designer" for i in svc.handover_view(pid)["items"])
    assert next(r for r in svc.handover_view(pid)["roles"] if r["role"] == "designer")["link"]["to"] == "김설계"


def test_inbox_follows_new_version_and_recheck(fridge):
    svc, pid, plid = fridge
    u = pro(svc, "technician", "t@example.com", "박시공")
    tok = link(svc, pid, "installer", code=inbox(svc, u)["code"])["token"]
    svc.answer_handover(tok, mine(view(svc, tok), "measure")["id"], "ok")
    svc.move_placement(pid, plid, center_xz=(2.6, 1.0), snap=False)
    svc.freeze_handover(pid)
    it, = inbox(svc, u)["items"]
    assert it["n"] == 2 and it["counts"]["recheck"] == 1


def test_code_must_match_role_and_exist(home):
    svc, pid = home
    u = pro(svc)
    code = inbox(svc, u)["code"]
    with pytest.raises(Invalid, match="설계 계정"):
        link(svc, pid, "installer", code=code)
    with pytest.raises(Invalid, match="코드"):
        link(svc, pid, "designer", code="ZZZZZZ")
    assert not svc.handover_view(pid)["version"], "틀린 코드로는 기준본도 안 만든다"


def test_existing_link_can_be_sent_once(home):
    svc, pid = home
    a, b = pro(svc), pro(svc, email="e@example.com", name="이설계")
    first = link(svc, pid, "designer")
    assert first["to"] is None
    assert link(svc, pid, "designer", code=inbox(svc, a)["code"])["token"] == first["token"]
    with pytest.raises(Invalid, match="먼저 끊"):
        link(svc, pid, "designer", code=inbox(svc, b)["code"])
    assert inbox(svc, b)["items"] == []


def test_cut_or_deleted_home_leaves_inbox(home):
    svc, pid = home
    u = pro(svc)
    code = inbox(svc, u)["code"]
    svc.revoke_handover_link(pid, link(svc, pid, "designer", code=code)["lid"])
    assert inbox(svc, u)["items"] == []
    link(svc, pid, "designer", code=code)
    svc.delete_project(pid, None, svc.get_project(pid)["share_token"])
    assert inbox(svc, u)["items"] == [] and svc.db.list("handover_inbox") == []


def test_rev_changes_on_answer_apply_and_freeze(fridge):
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    seen = [svc.handover_rev(pid)]
    assert view(svc, tok)["rev"] == svc.handover_view(pid)["rev"] == svc.handover_rev_for_token(tok) == seen[0]
    m = mine(view(svc, tok), "measure")
    svc.answer_handover(tok, m["id"], "ok", {"w_mm": 940})
    seen.append(svc.handover_rev(pid))
    svc.apply_handover_measure(pid, svc.handover_view(pid)["items"] and next(a["aid"] for i in svc.handover_view(pid)["items"] for a in i["answers"]))
    seen.append(svc.handover_rev(pid))
    svc.freeze_handover(pid)
    seen.append(svc.handover_rev(pid))
    assert len(set(seen)) == 4


def test_answer_to_numbers_already_replaced_is_refused(fridge):
    """업체가 v1을 보며 쓰는 사이 고객이 v2를 보냈으면, 못 본 숫자에 확인이 달리지 않는다"""
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    m, house = mine(view(svc, tok), "measure"), mine(view(svc, tok), "schedule")
    svc.move_placement(pid, plid, center_xz=(2.6, 1.0), snap=False)
    svc.freeze_handover(pid)
    with pytest.raises(Conflict, match="새 기준본"):
        svc.answer_handover(tok, m["id"], "ok", sig=m["sig"])
    assert svc.answer_handover(tok, house["id"], "ok", sig=house["sig"])["state"] == "ok"  # 안 바뀐 항목은 그대로 된다


def test_answer_to_item_gone_from_new_version_says_new_version(fridge):
    """보던 제품이 새 기준본에서 빠졌으면 '없는 항목'이 아니라 새 기준본이 왔다고 알려 화면이 다시 읽게 한다"""
    svc, pid, plid = fridge
    tok = link(svc, pid, "installer")["token"]
    m = mine(view(svc, tok), "measure")
    svc.delete_placement(pid, plid)
    svc.freeze_handover(pid)
    with pytest.raises(Conflict, match="새 기준본"):
        svc.answer_handover(tok, m["id"], "ok", {"w_mm": 900}, sig=m["sig"])


def test_rev_changes_on_profile_send_and_cut(home):
    """집 정보를 고치거나 보내거나 끊어도 열어 둔 화면이 다시 읽는다"""
    svc, pid = home
    u = pro(svc, "technician", "t@example.com", "박시공")
    lk = link(svc, pid, "installer")
    seen = [svc.handover_rev(pid)]
    svc.set_handover_profile(pid, {"move_date": "2027-01-10"})
    seen.append(svc.handover_rev(pid))
    link(svc, pid, "installer", code=inbox(svc, u)["code"])
    seen.append(svc.handover_rev(pid))
    svc.revoke_handover_link(pid, lk["lid"])
    seen.append(svc.handover_rev(pid))
    assert len(set(seen)) == 4


def second_home(svc):
    from api import main
    return svc.create_project_from_usdz((main.config.ROOT / "data/samples/synthetic_room.usdz").read_bytes(), "둘째 집.usdz")["project_id"]


def test_one_broken_home_does_not_hide_the_others(home, monkeypatch):
    svc, pid = home
    u = pro(svc)
    code, other = inbox(svc, u)["code"], second_home(svc)
    link(svc, other, "designer", code=code)
    lk = link(svc, pid, "designer", code=code)
    svc._ho_file(pid, 1).unlink()  # 기준본 파일이 없는 집
    assert [i["n"] for i in inbox(svc, u)["items"]] == [1]
    delete = svc.db.delete
    monkeypatch.setattr(svc.db, "delete", lambda kind, key: None if kind == "handover_inbox" else delete(kind, key))
    svc.revoke_handover_link(pid, lk["lid"])  # 끊는 사이 서버가 꺼져 목록 줄만 남은 집
    assert len(svc.db.list("handover_inbox")) == 2 and len(inbox(svc, u)["items"]) == 1


def test_deleting_home_while_sending_leaves_nothing(home, monkeypatch):
    import threading
    svc, pid = home
    u = pro(svc)
    code, tok, freeze = inbox(svc, u)["code"], svc.get_project(pid)["share_token"], svc.freeze_handover
    t = threading.Thread(target=svc.delete_project, args=(pid, None, tok))

    def slow(p):
        out = freeze(p)
        t.start()
        t.join(0.5)  # 보내는 사이 고객이 집을 지운다
        return out
    monkeypatch.setattr(svc, "freeze_handover", slow)
    link(svc, pid, "designer", code=code)
    t.join()
    assert [svc.db.list(k) for k in ("handover", "handover_link", "handover_inbox")] == [[], [], []]
    with pytest.raises(NotFound):
        link(svc, pid, "designer", code=code)


def test_first_code_does_not_undo_a_suspension(home, monkeypatch):
    """코드를 처음 만드는 사이 관리자가 이용을 중지하면 그대로 중지다 (계정 문서를 통째로 다시 쓰지 않는다)"""
    svc, _ = home
    t = pro(svc, "technician", "t@example.com", "박시공")
    put = svc.db.put_if_absent

    def race(kind, *a, **k):
        if kind == "ho_code":
            svc.accounts.set_technician_status(t["user_id"], "suspended")
        return put(kind, *a, **k)
    monkeypatch.setattr(svc.db, "put_if_absent", race)
    code = svc.accounts.handover_code(t["user_id"])
    assert svc.accounts.get(t["user_id"])["status"] == "suspended" and svc.accounts.handover_code(t["user_id"]) == code


def test_code_of_account_that_became_admin_is_unknown(home):
    svc, pid = home
    u = pro(svc)
    code = inbox(svc, u)["code"]
    svc.db.put("user", u["user_id"], {**svc.accounts.get(u["user_id"]), "role": "admin"})
    with pytest.raises(Invalid, match="없는 코드"):
        link(svc, pid, "designer", code=code)
