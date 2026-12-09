"""영역을 고르기 전의 모델 비교는 설치 판정·주방 영역 선택이 아니다.

TDD 근거: 부모의 가전 사전 선택 요청에서 도출했다.
동일 파일 -q -n0 실제 실행: RED 12 failed/5 passed(3e0c506),
최소 구현 GREEN 17 passed(33e7bad). 새 단계의 미정 상태·실제 모델·무저장,
모순/엄격 입력과 기존 선택 영역 계약을 API로 확인한다.
"""
import copy

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service


@pytest.fixture
def home(tmp_path, monkeypatch):
    svc = Service(storage=tmp_path / "storage")
    # 이 테스트는 3D 생성 대신 실제 저장소·카탈로그·추천 API를 검사한다.
    monkeypatch.setattr(svc, "_rebuild", lambda *args, **kwargs: None)
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    room = Room.model_validate({
        "walls": [{"wall_id": "w1", "start": [0, 0], "end": [8, 0],
                   "scanned": {"length_m": 8, "height_m": 2.4}}],
        "floor": [[0, 0], [8, 0], [8, 7], [0, 7]],
    })
    svc._save_room(pid, room)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as client:
        response = client.put(f"/api/projects/{pid}/home/profile", json={
            "people": "4인 이상", "area_m2": 84,
            "planned": [{"category": "refrigerator", "sku": "G646MEE021"}] * 2,
        })
        assert response.status_code == 200, response.text
        yield client, svc, pid, room
    main.app.dependency_overrides.clear()


def zones(client, pid, count, offset=0):
    result = []
    for i in range(count):
        x = (i + offset) * 4
        response = client.post(f"/api/projects/{pid}/zones", json={
            "purpose": "kitchen", "polygon_m": [[x, 0], [x+3, 0], [x+3, 2], [x, 2]],
        })
        assert response.status_code == 201, response.text
        result.append(response.json()["zone_id"])
    return result


def recommend(client, pid, **body):
    return client.post(f"/api/projects/{pid}/assembly/recommendations", json=body)


@pytest.mark.parametrize("zone_count", [0, 1, 2])
def test_before_area_never_selects_or_unites_zones_and_does_not_save(home, zone_count):
    client, svc, pid, room = home
    zones(client, pid, zone_count)
    before = copy.deepcopy(svc.get_project(pid))
    before_zones = copy.deepcopy(svc.list_zones(pid))
    response = recommend(client, pid, before_area=True)
    assert response.status_code == 200, response.text
    result = response.json()
    context = result["planning_context"]
    assert all(context["kitchen"][key] is None for key in
               ("area_m2", "pyeong", "width_mm", "depth_mm", "zone_id"))
    assert context["kitchen"]["confirmed"] is False
    assert context["kitchen"]["source"] == "unselected"
    assert "확인" in context["kitchen"]["note"] and context["warnings"]
    assert context["house"]["area_m2"] == 84 and context["house"]["confirmed"] is True
    assert context["household"]["minimum_people"] == 4
    assert context["household"]["confirmed_count"] is False
    assert result["recommendations"]
    assert svc.get_project(pid) == before and svc.list_zones(pid) == before_zones
    assert svc.get_room(pid) == room


def test_before_area_recommends_real_models_even_without_walls(home):
    client, svc, pid, room = home
    svc._save_room(pid, room.model_copy(update={"walls": [], "floor": [], "floors": []}))
    response = recommend(client, pid, before_area=True)
    assert response.status_code == 200, response.text
    rows = response.json()["recommendations"]
    assert rows
    for row in rows:
        product = svc.catalog.get(row["sku"])
        assert not product.demo_only and product.on_sale and product.source_url
        assert row["status"] == "check" and row["rank"] <= 6
        assert any("영역" in reason and "확인" in reason for reason in row["reasons"])
    assert any("600–900" in reason for row in rows for reason in row["reasons"])


def test_before_area_does_not_filter_by_unselected_real_wall_width(home):
    client, svc, pid, room = home
    initial = recommend(client, pid, before_area=True)
    assert initial.status_code == 200, initial.text
    narrow = room.model_copy(deep=True)
    narrow.walls[0].end = (0.15, 0)
    narrow.walls[0].scanned.length_m = 0.15
    svc._save_room(pid, narrow)
    after = recommend(client, pid, before_area=True)
    assert after.status_code == 200, after.text
    assert after.json()["recommendations"] == initial.json()["recommendations"]


def test_unknown_profile_remains_unknown_and_recommendations_remain_unconfirmed(home):
    client, svc, pid, room = home
    # Partial profile updates preserve unrelated fields. Clear household explicitly.
    client.put(f"/api/projects/{pid}/home/profile", json={"area_m2": None,"people":"unknown","people_count":None})
    svc._save_room(pid, room.model_copy(update={"floor": [], "floors": []}))
    response = recommend(client, pid, before_area=True)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["planning_context"]["house"]["area_m2"] is None
    assert result["planning_context"]["house"]["confirmed"] is False
    assert result["planning_context"]["household"]["minimum_people"] is None
    assert result["recommendations"]
    assert all(row["status"] == "check" and row["label"] != "공간 기준 추천"
               for row in result["recommendations"])


def test_before_area_revision_is_deterministic_and_tracks_household_without_claiming_design_revision(home):
    client, svc, pid, room = home
    zones(client, pid, 2)
    first = recommend(client, pid, before_area=True)
    assert first.status_code == 200, first.text
    assert first.json() == recommend(client, pid, before_area=True).json()
    client.put(f"/api/projects/{pid}/home/profile", json={"people": "1인", "area_m2": 84})
    after = recommend(client, pid, before_area=True)
    assert after.status_code == 200, after.text
    assert after.json()["revision"] != first.json()["revision"]
    assert any("300–500" in reason for row in after.json()["recommendations"] for reason in row["reasons"])


@pytest.mark.parametrize("selection", [
    {"zone_id": "chosen"}, {"wall_id": "w1"}, {"wall_range_mm": [0, 100]}, {"scope": "wall"},
])
def test_before_area_rejects_contradictory_spatial_selection(home, selection):
    client, svc, pid, room = home
    response = recommend(client, pid, before_area=True, **selection)
    assert response.status_code == 422, response.text
    assert "가전 먼저" in response.text


@pytest.mark.parametrize("value", ["true", 1, None, [], {}])
def test_before_area_is_a_strict_optional_boolean(home, value):
    client, svc, pid, room = home
    assert recommend(client, pid, before_area=value).status_code == 422


def test_default_recommendations_keep_existing_selected_zone_contract(home):
    client, svc, pid, room = home
    first = zones(client, pid, 1)[0]
    implicit = recommend(client, pid)
    assert implicit.status_code == 200, implicit.text
    assert implicit.json() == recommend(client, pid, before_area=False).json()
    assert implicit.json()["planning_context"]["kitchen"]["zone_id"] == first
    assert implicit.json()["planning_context"]["kitchen"]["area_m2"] == 6
    zones(client, pid, 1, offset=1)
    assert recommend(client, pid).status_code == 422
    explicit = recommend(client, pid, zone_id=first)
    assert explicit.status_code == 200, explicit.text
    assert explicit.json()["planning_context"]["kitchen"]["area_m2"] == 6


def test_default_wall_recommendations_keep_explicit_wall_and_range_validation(home):
    client, svc, pid, room = home
    assert recommend(client, pid, scope="wall").status_code == 422
    for span in ([500, 100], [0, 8001]):
        assert recommend(client, pid, scope="wall", wall_id="w1", wall_range_mm=span).status_code == 422
    response = recommend(client, pid, scope="wall", wall_id="w1", wall_range_mm=[0, 8000])
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendations"]
    assert result["planning_context"]["kitchen"]["area_m2"] is None
    assert "source" not in result["planning_context"]["kitchen"]

