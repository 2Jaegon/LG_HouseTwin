"""레퍼런스는 영역·최신 조건을 우회할 수 없다."""
from .test_kitchen_design_contract import kitchen, zone


def test_reference_requires_one_region_before_automatic_generation(kitchen,monkeypatch):
    c,service,pid=kitchen
    zone(c,pid,[[0,0],[1,0],[1,2],[0,2]])
    zone(c,pid,[[3,0],[6,0],[6,3],[3,3]])
    def forbidden(*args):
        raise AssertionError("주방 영역 선택 전에 자동 생성에 진입했어요")
    monkeypatch.setattr(service,"_all_candidates",forbidden)
    out=c.post(f"/api/projects/{pid}/assembly/reference/preview",json={"reference_id":"ref_1"}).json()
    assert out["ok"] is False and out["requires_zone_selection"]


def test_reference_cannot_generate_outside_a_small_selected_region(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[1,0],[1,1.5],[0,1.5]])
    out=c.post(f"/api/projects/{pid}/assembly/reference/preview",json={"reference_id":"ref_1","zone_id":zid})
    assert out.status_code==200,out.text
    assert out.json()["ok"] is False


def test_reference_apply_rejects_changed_site_after_preview(kitchen):
    c,_service,pid=kitchen
    preview=c.post(f"/api/projects/{pid}/assembly/reference/preview",json={"reference_id":"ref_1"}).json()
    assert preview["ok"],preview
    c.patch(f"/api/projects/{pid}/assembly/context",json={"site_checks":{"cooktop_power":{"state":"bad","origin":"reported"}}})
    out=c.post(f"/api/projects/{pid}/assembly/reference",json={"reference_id":"ref_1","conditions_revision":preview["conditions_revision"]})
    assert out.status_code==200,out.text
    assert out.json()["ok"] is False and out.json()["issues"][0]["code"]=="planning_stale"
