"""Release visibility hides new choices while preserving the catalog used by saved homes."""
from pathlib import Path

from fastapi.testclient import TestClient

from api import main
from core import config
from core.service import Service


def test_demo_publication_filters_all_new_choices_and_keeps_existing_media(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_VISIBILITY", "demo")
    service = Service(storage=tmp_path / "app")
    assert len(service.catalog.products) > 1200
    hidden = {"MLJ39EWO", "Q405MEE133", "W1213GG"}
    approved = config.catalog_public_skus()
    assert len(approved) == 54 and hidden.isdisjoint(approved)
    assert {p.sku for p in service.catalog.search()} == approved
    assert all(service.catalog.get(sku).withdrawn for sku in hidden)

    pid = "photos-and-visibility"
    room_src = Path(config.ROOT / "data/samples/apt_living_kitchen.room.json")
    scan_path = service.root / "test-room.json"
    scan_path.write_bytes(room_src.read_bytes())
    saved = service._new_project(pid, "기존 설계 복원", {"room_json": scan_path.name}, None)
    saved["scene_state"]["placements"] = [
        {"sku": sku, "placement_id": f"pl_{i}", "center_xz": [3.0 + i, 3.0], "size_m": [0.7, 1.0, 0.7],
         "yaw_rad": 0, "base_m": 0} for i, sku in enumerate(sorted(hidden))
    ]
    service.db.put("project", pid, saved)
    monkeypatch.setitem(main.app.dependency_overrides, main.get_service, lambda: service)
    with TestClient(main.app) as client:
        families = client.get("/api/catalog/families").json()
        assert {v["sku"] for f in families for v in f["variants"]} == approved
        assert all(v["photo_url"] == f"img/official-products/{v['sku']}.webp"
                   for f in families for v in f["variants"])
        assert client.get("/api/catalog", params={"q": "Q405MEE133"}).json() == []
        opened = client.get(f"/api/projects/{pid}").json()
        assert {x["sku"] for x in opened["scene_state"]["placements"]} == hidden
        assert {x["product"]["sku"] for x in opened["placed_catalog"]} == hidden
        assert all(v.get("photo_url") or v.get("thumb")
                   for x in opened["placed_catalog"] for v in x["family"]["variants"])
        wall_id = service.get_room(pid).walls[0].wall_id
        for sku in hidden:
            res = client.post(f"/api/projects/{pid}/assembly/plans",
                              json={"scope": "wall", "wall_id": wall_id, "skus": [sku]})
            assert res.status_code == 422 and "새로 고를 수 없는 모델" in res.json()["detail"]
