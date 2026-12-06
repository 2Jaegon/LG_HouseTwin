"""Phase 2 레드팀 보안·업로드·적합성·카탈로그 회귀 테스트 (TDD)."""
from __future__ import annotations

import base64
import io
import json
import math
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from core import photoreal
from core.models import Clearance, CmfOption, Dims, MeasuredDims, Opening, Product, Room, ScannedDims, StyleTags, Wall, Zone
from core.service import Invalid, Service
from recommender.cmf import score_option
from recommender.fit import FitConfig, Verdict, check_fit, required_space
from recommender.pose import Pose, check_pose


def test_pdir_blocks_path_traversal(tmp_path):
    svc = Service(tmp_path)
    assert svc.pdir("p_001") == (tmp_path / "projects" / "p_001").resolve()
    for bad in ("..", "../escape", "..\\escape", "a/b", "a:b"):
        with pytest.raises(Invalid):
            svc.pdir(bad)


def test_usdz_zip_validation_and_failure_cleanup(tmp_path):
    svc = Service(tmp_path)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../../evil.usda", "#usda 1.0\n")
    with pytest.raises(Invalid):
        svc.create_project_from_usdz(buf.getvalue(), "bad.usdz")
    projects_dir = tmp_path / "projects"
    if projects_dir.exists():
        assert list(projects_dir.iterdir()) == []


def test_photoreal_read_image_rejects_huge_dimensions():
    big = Image.new("RGB", (5000, 100), color=(255, 255, 255))
    buf = io.BytesIO()
    big.save(buf, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    with pytest.raises(ValueError, match="해상도"):
        photoreal.read_image(data_url, "화면")


def test_project_view_redacts_share_token_for_owned_project(tmp_path):
    svc = Service(tmp_path)
    _, owner = svc.accounts.signup("owner@example.com", "password123", "오너", "customer")
    _, other = svc.accounts.signup("other@example.com", "password123", "타인", "customer")
    pid = "p_001"
    p = svc._new_project(pid, "내 집", {"source": "synthetic", "room_json": f"projects/{pid}/scan/room.json"}, owner)
    svc.db.put("project", pid, p)
    (svc.pdir(pid) / "scan").mkdir(parents=True, exist_ok=True)
    room_json = Room(walls=[Wall(wall_id="w1", start=(0, 0), end=(4, 0), scanned=ScannedDims(length_m=4.0, height_m=2.4))]).model_dump_json()
    (svc.pdir(pid) / "scan" / "room.json").write_text(room_json, encoding="utf-8")

    anon_view = svc.project_view(pid)
    assert "share_token" not in anon_view
    assert "customer_url" not in anon_view

    other_view = svc.project_view(pid, user=other)
    assert "share_token" not in other_view

    owner_view = svc.project_view(pid, user=owner)
    assert owner_view["share_token"] == p["share_token"]

    tok_view = svc.project_view(pid, share_token=p["share_token"])
    assert tok_view["share_token"] == p["share_token"]


def test_security_headers_and_pdf_floorplan_attachment(tmp_path, monkeypatch):
    from api import main

    svc = Service(tmp_path)
    # 라우트는 원래 get_service를 Depends로 잡고 있으니, 그 함수를 키로 먼저 덮어쓴 뒤에 바꾼다
    main.app.dependency_overrides[main.get_service] = lambda: svc
    monkeypatch.setattr(main, "get_service", lambda: svc)
    main.reset_login_limits()
    client = TestClient(main.app)
    try:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert isinstance(r_health.json()["blender"], bool)
        assert r_health.headers.get("x-content-type-options") == "nosniff"
        assert r_health.headers.get("x-frame-options") == "DENY"

        pid = "p_pdf"
        p = svc._new_project(pid, "도면집", None, None)
        svc.db.put("project", pid, p)
        svc.set_floorplan(pid, b"%PDF-1.4\n%test\n", "plan.pdf")

        r_pdf = client.get(f"/api/projects/{pid}/files/floorplan")
        assert r_pdf.status_code == 200
        assert "attachment" in (r_pdf.headers.get("content-disposition") or "")
        assert r_pdf.headers.get("content-security-policy") == "sandbox"

        # Login failures lock (ip, email) after 5 attempts without locking out a different user on the same IP
        svc.accounts.signup("victim@example.com", "password123", "피해자", "customer")
        svc.accounts.signup("other_user@example.com", "password123", "다른고객", "customer")
        for _ in range(6):
            client.post("/api/auth/login", json={"email": "victim@example.com", "password": "wrong"})
        blocked = client.post("/api/auth/login", json={"email": "victim@example.com", "password": "password123"})
        assert blocked.status_code == 429
        other_ok = client.post("/api/auth/login", json={"email": "other_user@example.com", "password": "password123"})
        assert other_ok.status_code == 200
    finally:
        main.app.dependency_overrides.clear()
        main.reset_login_limits()


def test_fit_required_space_takes_max_with_product_dims_and_floorplan_margin():
    prod = Product(
        sku="G646TEST",
        name="핏앤맥스 냉장고",
        category="refrigerator",
        zone_fit=["kitchen"],
        install_type="built_in_look",
        product_dims_mm=Dims(w=912, h=1860, d=709),
        required_space_mm=Dims(w=920, h=1875, d=700),
        clearance_mm=Clearance(side=4, top=15, back=0),
        source_url=None,
        source_checked_at=None,
        demo_only=True,
    )
    req, _ = required_space(prod)
    assert req["depth"] == 709

    # floorplan depth_m only gives 15mm slack over 709 (need >=30mm scanned margin -> CONDITIONAL)
    room = Room(
        walls=[
            Wall(wall_id="w1", start=(0, 0), end=(4, 0), scanned=ScannedDims(length_m=4.0, height_m=2.4),
                 measured=MeasuredDims(length_m=4.0, height_m=2.4, depth_m=0.724, by="floorplan")),
            Wall(wall_id="w2", start=(4, 0), end=(4, 3), scanned=ScannedDims(length_m=3.0, height_m=2.4)),
            Wall(wall_id="w3", start=(4, 3), end=(0, 3), scanned=ScannedDims(length_m=4.0, height_m=2.4)),
            Wall(wall_id="w4", start=(0, 3), end=(0, 0), scanned=ScannedDims(length_m=3.0, height_m=2.4)),
        ]
    )
    zone = Zone(zone_id="z1", purpose="kitchen", polygon_m=[(0, 0), (4, 0), (4, 1.5), (0, 1.5)], wall_ids=["w1"])
    res = check_fit(room, zone, prod, FitConfig(margin_scanned_mm=30, margin_measured_mm=5))
    assert res.dims["depth"].verdict == Verdict.CONDITIONAL


def test_pose_checks_top_clearance_under_upper_cabinet_and_entry_height():
    walls = [
        Wall(wall_id="w1", start=(0, 0), end=(4, 0), thickness_m=0.1, scanned=ScannedDims(length_m=4.0, height_m=2.4)),
        Wall(wall_id="w2", start=(4, 0), end=(4, 3), thickness_m=0.1, scanned=ScannedDims(length_m=3.0, height_m=2.4)),
        Wall(wall_id="w3", start=(4, 3), end=(0, 3), thickness_m=0.1, scanned=ScannedDims(length_m=4.0, height_m=2.4)),
        Wall(wall_id="w4", start=(0, 3), end=(0, 0), thickness_m=0.1, scanned=ScannedDims(length_m=3.0, height_m=2.4)),
    ]
    room = Room(
        walls=walls,
        openings=[Opening(opening_id="d1", type="door", wall_id="w3", offset_m=0.5, width_m=1.0, height_m=1.7)],
    )
    oven = Product(
        sku="MLJ32ERS",
        name="광파오븐",
        category="oven",
        zone_fit=["kitchen"],
        install_type="freestanding",
        product_dims_mm=Dims(w=527, h=400, d=480),
        clearance_mm=Clearance(side=100, top=200, back=100),
        source_url=None,
        source_checked_at=None,
        demo_only=True,
    )
    # Counter host at 0.85m + upper cabinet at base_m=1.4m (0.85 + 0.4 = 1.25m, only 150mm < 200mm top clearance!)
    base_cab = {
        "placement_id": "pl_base",
        "sku": "decor:basecab",
        "center_xz": [2.0, 0.35],
        "yaw_rad": math.pi / 2,
        "size_m": [1.0, 0.85, 0.6],
        "base_m": 0.0,
    }
    upper_cab = {
        "placement_id": "pl_up",
        "sku": "decor:wallcab",
        "center_xz": [2.0, 0.35],
        "yaw_rad": math.pi / 2,
        "size_m": [1.0, 0.6, 0.4],
        "base_m": 1.4,
    }
    res_cab = check_pose(
        room,
        oven,
        Pose((2.0, 0.35), math.pi / 2),
        FitConfig(margin_scanned_mm=30, margin_measured_mm=5),
        others=[base_cab, upper_cab],
    )
    assert res_cab.verdict == Verdict.NO_FIT
    assert any(r["code"] == "clearance_blocked" for r in res_cab.reasons)

    # Tall appliance 2.1m x 0.9m x 1.8m (second smallest = 1.8m > door height 1.7m -> entry_narrow)
    tall_prod = Product(
        sku="TALL-1",
        name="초대형 가전",
        category="air_purifier",
        zone_fit=["living"],
        install_type="freestanding",
        product_dims_mm=Dims(w=900, h=2100, d=1800),
        clearance_mm=Clearance(side=0, top=0, back=0),
        source_url=None,
        source_checked_at=None,
        demo_only=True,
    )
    res_entry = check_pose(room, tall_prod, Pose((2.0, 1.5), 0.0), FitConfig(margin_scanned_mm=30, margin_measured_mm=5))
    assert any(r["code"] == "entry_narrow" for r in res_entry.reasons)


def test_cmf_handles_malformed_hex_and_oven_clearances_populated():
    opt = CmfOption(color="베이지", hex_approx="#FFF")
    style = StyleTags(palette=["beige", "#E6DFD5"], materials=[])
    res = score_option(opt, style)
    assert res.score >= 0.0

    data = json.loads(Path("data/catalog/products.json").read_text(encoding="utf-8"))
    items = {x["sku"]: x for x in data["products"]}
    for sku in ("MLJ32ERS", "MLJ39ER", "MW23FDI"):
        assert items[sku]["clearance_mm"] == {"side": 100, "top": 200, "back": 100}, sku
