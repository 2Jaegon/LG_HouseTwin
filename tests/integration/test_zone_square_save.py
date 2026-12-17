"""영역을 저장할 때(웹·MCP 모두 Service.create_zone·update_zone) 조금 어긋난 모서리가 직각으로 펴진다."""
import importlib.util
import math
from pathlib import Path

import pytest
from core.service import Service

_spec = importlib.util.spec_from_file_location("zone_square_fixture", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


def angles(poly):
    out = []
    for i in range(len(poly)):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % len(poly)]
        u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        out.append(math.degrees(math.acos((u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v)))))
    return out


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = _mod.rect(8000, 4500, [{"type": "door", "wall": 3, "offset_mm": 600, "width_mm": 900}])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "z.png", reader=lambda *a: plan)["project_id"]
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    return svc, pid


def test_new_and_edited_zone_corners_are_squared(env):
    svc, pid = env
    z = svc.create_zone(pid, "living", [[1, 1], [4, 1], [4.04, 3], [1, 3]])
    assert all(abs(a - 90) < 1e-3 for a in angles(z["polygon_m"]))
    assert all(abs(a - 90) < 1e-3 for a in angles(svc.get_zone(pid, z["zone_id"])["polygon_m"]))
    # 꼭짓점을 끌어 조금 비켜도 직각
    z = svc.update_zone(pid, z["zone_id"], polygon_m=[[1, 1], [5, 1.05], [5, 3], [1, 3]])
    assert all(abs(a - 90) < 1e-3 for a in angles(z["polygon_m"]))
    # 일부러 기울인 변(사다리꼴)은 그대로
    trap = [[1, 1], [5, 1], [4.2, 3], [1, 3]]
    assert svc.update_zone(pid, z["zone_id"], polygon_m=trap)["polygon_m"] == [list(map(float, p)) for p in trap]
