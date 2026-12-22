"""Release visibility hides new choices while preserving the catalog used by saved homes."""
from pathlib import Path

from fastapi.testclient import TestClient

from api import main
from core import config
from core.models import Room
from core.service import Service


def test_demo_publication_filters_all_new_choices_and_keeps_existing_media(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_VISIBILITY", "demo")
    monkeypatch.setenv("CATALOG_INCLUDE_DEMO", "0")
    service = Service(storage=tmp_path / "app")
    assert len(service.catalog.products) > 1200
    hidden = {"MLJ39EWO", "Q405MEE133", "W1213GG"}
    approved = config.catalog_public_skus()
    showcase = "DEMO-WM-01"
    island_appliances = {"S836MDS002", "ML39BW", "BEI3HRBLE", "DUB61TBE"}
    living = {"OLED77C6QW", "65QNED65BBA", "55NU850BENA", "86MRGB83BEA", "32LX6BPGA"}
    air_clean = {"AS305DWWL", "AS356NSMA", "AS186HWWL", "AS206NSHA", "AS076MWHC"}
    assert len(approved) == 65 and hidden.isdisjoint(approved)
    assert living | air_clean <= approved
    assert {"OLED55B6ENA", "AS186HWWA", "AS520WA", "AS720WA", "DQ235MWGA"}.isdisjoint(approved)
    assert island_appliances <= approved
    assert showcase not in approved
    assert {p.sku for p in service.catalog.search()} == approved | {showcase}
    prop = service.catalog.get(showcase)
    assert prop.demo_only and not prop.withdrawn and prop.listed
    assert prop.source_url is None and prop.price_krw is None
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
        variants = {v["sku"]: v for f in families for v in f["variants"]}
        assert set(variants) == approved | {showcase}
        assert variants[showcase]["thumb"] == f"img/demo/{showcase}.webp"
        assert variants[showcase]["photo_url"] is None
        restored = living | air_clean
        assert all(variants[sku]["photo_url"] == f"img/official-products/{sku}.webp"
                   for sku in approved - restored)
        for sku in restored:
            thumb = f"img/products/{sku}.webp"
            assert variants[sku]["thumb"] == thumb
            assert (config.ROOT / "apps/web" / thumb).is_file()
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
        placed = client.post(f"/api/projects/{pid}/placements", json={
            "sku": showcase, "center_xz": [2.0, 2.0], "snap": False,
        })
        placed.raise_for_status()
        assert placed.json()["placement"]["sku"] == showcase


def test_guided_three_person_recommendation_accepts_official_bay_rule(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_VISIBILITY", "demo")
    service = Service(storage=tmp_path / "app")
    pid = "qa-3-person-recommendation"
    corners = [[0, 0], [4.907, 0], [4.907, 5.981], [0, 5.981]]
    walls = [{"wall_id": f"w{i}", "start": a, "end": corners[(i + 1) % 4], "thickness_m": .1,
              "scanned": {"height_m": 2.65, "length_m": 4.907 if i % 2 == 0 else 5.981}}
             for i, a in enumerate(corners)]
    room = Room.model_validate({"walls": walls, "floor": corners})
    (service.root / "room.json").write_text(room.model_dump_json(), encoding="utf-8")
    project = service._new_project(pid, "3인 주방 추천 검수", {"room_json": "room.json"}, None)
    project["scene_state"]["home"]["profile"]["people_count"] = 3
    service.db.put("project", pid, project)
    zone = service.create_zone(pid, "kitchen", corners)
    monkeypatch.setitem(main.app.dependency_overrides, main.get_service, lambda: service)
    with TestClient(main.app) as client:
        result = client.post(f"/api/projects/{pid}/assembly/recommendations", json={
            "scope": "kitchen", "zone_id": zone["zone_id"], "prefer_install_docs": True, "modeled_only": True,
            "needs": {"wanted": ["refrigerator", "cooktop", "dishwasher"]},
        })
    result.raise_for_status()
    rows = {row["category"]: row for row in result.json()["recommendations"] if row["rank"] == 1}
    assert rows["refrigerator"]["sku"] == "G646GBB341"
    assert rows["refrigerator"]["capacity_l"] == 650
    assert rows["refrigerator"]["install"] == "check"
    assert "장 도면" in " ".join(rows["refrigerator"]["reasons"])
    assert all(rows[cat]["photo_url"].startswith("img/official-products/") for cat in ("refrigerator", "cooktop", "dishwasher"))
