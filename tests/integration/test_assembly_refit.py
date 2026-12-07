"""저장된 설계안을 새 규칙으로 다시 맞추기: 미리보기는 저장하지 않고, 적용은 되돌릴 수 있다. 잠근 장이 있는 벽은 그대로 둔다."""
from tests.integration.test_assembly_api import APPS3, c, fill_ok, pid, svc  # noqa: F401 (픽스처)


def _dw(ss):
    """설계안의 식기세척기 장 (run, cabinet)."""
    for r in ss["kitchen_assembly"]["runs"]:
        for cab in r["cabinets"]:
            if cab["kind"] == "dishwasher":
                return r, cab
    raise AssertionError("식기세척기 장이 없어요")


def _make_old(svc, pid):
    """예전 규칙(식기세척기 장 850)으로 저장된 설계안처럼 바꿔 둔다."""
    p = svc.db.get("project", pid)
    _, cab = _dw(p["scene_state"])
    cab["h"] = 850
    pl = next(x for x in p["scene_state"]["placements"] if x["placement_id"] == cab["placement_id"])
    pl["cab"]["outer_mm"]["h"] = 850
    svc.db.put("project", pid, p)


def _saved(svc, pid):
    return svc.db.get("project", pid)["scene_state"]


def test_refit_preview_reports_change_and_saves_nothing(c, svc, pid):
    w, _ = fill_ok(c, pid, path="/assembly/autofill", apps=APPS3)
    _make_old(svc, pid)
    before = _saved(svc, pid)
    r = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["ok"] is True and out["preview"] is True and out["kept"] == []
    ch = next(x for x in out["changed"] if x["wall_id"] == w["wall_id"])
    assert any("850→910" in n for n in ch["what"]), ch
    assert _dw(out["scene_state"])[1]["h"] == 910
    assert _saved(svc, pid) == before  # 미리보기는 아무것도 저장하지 않는다


def test_refit_apply_changes_design_and_undo_restores_it(c, svc, pid):
    fill_ok(c, pid, path="/assembly/autofill", apps=APPS3)
    _make_old(svc, pid)
    r = c.post(f"/api/projects/{pid}/assembly/refit/apply")
    assert r.status_code == 200, r.text
    assert r.json()["changed"]
    assert _dw(_saved(svc, pid))[1]["h"] == 910
    u = c.post(f"/api/projects/{pid}/assembly/undo")
    assert u.status_code == 200, u.text
    assert _dw(_saved(svc, pid))[1]["h"] == 850  # 다시 맞추기 전 설계안으로 돌아온다
    assert u.json()["history"]["redo"] == 1


def test_undo_after_autofill_restores_empty_design(c, svc, pid):
    fill_ok(c, pid, path="/assembly/autofill", apps=APPS3)
    assert _saved(svc, pid).get("kitchen_assembly")
    u = c.post(f"/api/projects/{pid}/assembly/undo")
    assert u.status_code == 200, u.text
    assert not _saved(svc, pid).get("kitchen_assembly")
    assert c.post(f"/api/projects/{pid}/assembly/undo").status_code == 422  # 더 되돌릴 것이 없다


def test_refit_keeps_run_with_locked_cabinet(c, svc, pid):
    w, _ = fill_ok(c, pid, path="/assembly/autofill", apps=APPS3)
    run, cab = _dw(_saved(svc, pid))
    lk = c.post(f"/api/projects/{pid}/assembly/module",
                json={"run_id": run["run_id"], "placement_id": cab["placement_id"], "action": "lock"})
    assert lk.status_code == 200, lk.text
    _make_old(svc, pid)
    out = c.post(f"/api/projects/{pid}/assembly/refit/preview").json()
    assert out["changed"] == []
    assert out["kept"] == [{"wall_id": w["wall_id"], "run_id": run["run_id"], "reason": "고정한 장이 있어 그대로 뒀어요"}]
    assert _dw(out["scene_state"])[1]["h"] == 850  # 손대지 않는다


def test_refit_without_design_is_422(c, pid):
    for path in ("preview", "apply"):
        r = c.post(f"/api/projects/{pid}/assembly/refit/{path}")
        assert r.status_code == 422
        assert "저장된 설계안이 없어요" in r.text
