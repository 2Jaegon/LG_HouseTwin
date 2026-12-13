"""이중 커튼 REST 경계: 모델 목록, 배치, 엄격한 열림 값, 삭제."""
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
        for i in range(4)], 'openings': [
        {'opening_id': 'o1', 'type': 'window', 'wall_id': 'w0', 'offset_m': 3.0, 'width_m': 2.0, 'height_m': 1.5, 'sill_m': 0.6}]}))
    main.app.dependency_overrides[main.get_service] = lambda: s
    with TestClient(main.app) as client:
        yield client, s, pid
    main.app.dependency_overrides.clear()


def test_models_list_has_one_double_set(home):
    client, _, _ = home
    r = client.get('/api/curtains/models')
    assert r.status_code == 200, r.text
    rows = r.json()['models']
    assert [m['key'] for m in rows] == ['double_wave'] and len(rows[0]['colors']) == 6


def test_place_patch_and_delete(home):
    client, s, pid = home
    w = client.get(f'/api/projects/{pid}/curtains/windows')
    assert w.status_code == 200 and [x['id'] for x in w.json()['windows']] == ['o1']
    r = client.post(f'/api/projects/{pid}/curtains', json={'model': 'double_wave', 'target': {'kind': 'opening', 'id': 'o1'}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body['applied'] is True and body['curtain']['rail']['y_mm'] == 2400
    cid = body['curtain']['curtain_id']
    bad = client.patch(f'/api/projects/{pid}/curtains/{cid}', json={'inner_open': 2})
    assert bad.status_code == 422
    extra = client.patch(f'/api/projects/{pid}/curtains/{cid}', json={'scale': 2})
    assert extra.status_code == 422
    ok = client.patch(f'/api/projects/{pid}/curtains/{cid}', json={'outer_open': 0.5, 'outer_color': 'greige'})
    assert ok.status_code == 200 and ok.json()['curtain']['outer_open'] == 0.5
    assert s.get_project(pid)['scene_state']['curtains'][0]['outer_color'] == 'greige'
    gone = client.delete(f'/api/projects/{pid}/curtains/{cid}')
    assert gone.status_code == 200 and gone.json()['scene_state']['curtains'] == []


def test_missing_window_is_refused_with_label(home):
    client, _, pid = home
    r = client.post(f'/api/projects/{pid}/curtains', json={'model': 'double_wave', 'target': {'kind': 'opening', 'id': 'nope'}})
    assert r.status_code in (400, 422) and '창' in r.text
