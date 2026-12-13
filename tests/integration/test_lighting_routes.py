"""업로드 조명의 실제 REST 입력·판정·저장 경계."""
import copy

import pytest
from fastapi.testclient import TestClient
from api import main
from core.models import Room
from core.service import Service


@pytest.fixture
def home(tmp_path, monkeypatch):
    s = Service(storage=tmp_path / 'storage')
    monkeypatch.setattr(s, '_rebuild', lambda pid, *a, **kw: {'project_id': pid, 'scene_state': s.get_project(pid)['scene_state']})
    pid = s.create_project_from_usdz((main.config.ROOT / 'data/samples/synthetic_room.usdz').read_bytes(), 'sample.usdz')['project_id']
    points = [[0, 0], [8, 0], [8, 7], [0, 7]]
    s._save_room(pid, Room.model_validate({'floor': points, 'walls': [
        {'wall_id': f'w{i}', 'start': points[i], 'end': points[(i+1) % 4], 'scanned': {'length_m': 8 if i % 2 == 0 else 7, 'height_m': 2.4}}
        for i in range(4)]}))
    main.app.dependency_overrides[main.get_service] = lambda: s
    with TestClient(main.app) as client:
        yield client, s, pid
    main.app.dependency_overrides.clear()


def test_light_catalog_contains_all_uploaded_mount_types(home):
    client, _, _ = home
    response = client.get('/api/ceiling-lights/models')
    assert response.status_code == 200, response.text
    rows = response.json()['models']
    assert len(rows) == 15
    assert len({row['key'] for row in rows}) == 15
    assert {'floor1', 'sconce1', 'table1', 'downlight1', 'undercab1', 'dome1'} <= {row['key'] for row in rows}


def test_unknown_ceiling_cannot_save_a_pendant(home):
    client, s, pid = home
    cleared = client.put(f'/api/projects/{pid}/ceiling', json={'base_mm': None})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json().get('applied') is True
    before = copy.deepcopy(s.get_project(pid)['scene_state'])
    response = client.post(f'/api/projects/{pid}/ceiling-lights', json={'model': 'dome1', 'center_xz': [3, 3], 'dry_run': False})
    assert response.status_code == 200, response.text
    assert response.json()['applied'] is False
    assert not s.get_project(pid)['scene_state'].get('ceiling_lights')
    assert s.get_project(pid)['scene_state']['placements'] == before['placements']


def test_lighting_routes_reject_unknown_fields_and_non_finite_values(home):
    client, s, pid = home
    before = copy.deepcopy(s.get_project(pid)['scene_state'])
    for payload in ({'model': 'dome1', 'center_xz': [3, 3], 'force_install': True}, {'model': 'dome1', 'center_xz': [3, 3], 'gap_mm': 'NaN'}):
        response = client.post(f'/api/projects/{pid}/ceiling-lights', json=payload)
        assert response.status_code == 422, response.text
    assert s.get_project(pid)['scene_state'] == before


def test_stack_route_requires_exactly_one_explicit_upper_and_never_adds_defaults(home):
    client, s, pid = home
    before = copy.deepcopy(s.get_project(pid)['scene_state'])
    for payload in ({'lower_id': 'pl_lower'}, {'lower_id': 'pl_lower', 'upper_id': 'pl_upper', 'upper_sku': 'RD20ENER'}, {'lower_id': 'pl_lower', 'upper_sku': 'RD20ENER', 'force_install': True}):
        response = client.post(f'/api/projects/{pid}/laundry-stacks', json=payload)
        assert response.status_code == 422, response.text
    assert s.get_project(pid)['scene_state'] == before


def test_known_unavailable_power_blocks_light_plan_through_rest(home):
    client, s, pid = home
    before = copy.deepcopy(s.get_project(pid)['scene_state'])
    response = client.post(f'/api/projects/{pid}/ceiling-lights', json={'model': 'floor1', 'center_xz': [3, 3], 'site_checks': {'power': False}, 'dry_run': False})
    assert response.status_code == 200, response.text
    assert response.json()['applied'] is False
    assert any(issue['code'] == 'power_unavailable' for issue in response.json()['check']['issues'])
    assert s.get_project(pid)['scene_state'] == before


def test_actual_ui_on_payload_previews_then_saves_one_light(home):
    client, s, pid = home
    body = {'model': 'floor1', 'center_xz': [3, 3], 'on': True, 'dry_run': True}
    preview = client.post(f'/api/projects/{pid}/ceiling-lights', json=body)
    assert preview.status_code == 200, preview.text
    assert preview.json()['applied'] is False
    assert preview.json()['check']['can_place'] is True
    assert not s.get_project(pid)['scene_state'].get('ceiling_lights')
    applied = client.post(f'/api/projects/{pid}/ceiling-lights', json={**body, 'dry_run': False})
    assert applied.status_code == 200, applied.text
    assert applied.json()['applied'] is True
    lights = s.get_project(pid)['scene_state']['ceiling_lights']
    assert len(lights) == 1 and lights[0]['on'] is True
    assert lights[0]['installation_verified'] is False
