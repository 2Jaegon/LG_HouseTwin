"""올려 두는 가전을 끌어 장·가구 위로 옮기면 그 윗면에 올라간다 (화면에서 본 높이 = 저장 높이)."""
import importlib.util
import math
import re
from pathlib import Path

from core.service import Service

_spec = importlib.util.spec_from_file_location("drag_top_fixture", Path(__file__).with_name("test_catalog_strict.py"))
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
env = _module.env

ROOT = Path(__file__).resolve().parents[2]
SKU = "HEI1V9E"  # 포터블 인덕션: 탁자·하부장 위에 올려 두는 가전


def hosts(env):
    _, svc, pid = env
    p = svc.get_project(pid)
    p["scene_state"]["placements"] = [
        {"placement_id": "table", "sku": "decor:table", "center_xz": [3., 3.], "yaw_rad": math.pi / 2, "size_m": [2., .85, 1.], "base_m": 0},
        {"placement_id": "cab", "sku": "decor:cab_base", "center_xz": [4.8, 3.], "yaw_rad": math.pi / 2, "size_m": [1.2, .9, .6], "base_m": 0},
    ]
    svc._save_project(p)


def placed(c, pid, strict):
    body = {"sku": SKU, "center_xz": [3., 3.], "yaw_rad": math.pi / 2, "snap": False, "slot": False, "strict": strict, "base_m": .85,
            **({"installation_surface": {"kind": "countertop", "id": "table"}} if strict else {})}
    r = c.post(f"/api/projects/{pid}/placements", json=body)
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def moved(c, pid, plid, xz):
    r = c.patch(f"/api/projects/{pid}/placements/{plid}", json={"center_xz": xz, "yaw_rad": math.pi / 2, "check": "end", "snap": False, "slot": False})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def test_dragged_onto_custom_base_cabinet_sits_on_its_top(env):
    c, _, pid = env
    hosts(env)
    x = placed(c, pid, strict=False)
    y = moved(c, pid, x["placement_id"], [4.8, 3.])
    assert y["on"] == "cab" and y["base_m"] == .9


def test_strict_placement_dragged_to_another_top_reseats(env):
    """확정 배치(배치하기 미리보기)로 탁자 위에 둔 것도 끌어 장 위로 옮기면 장 윗면으로 올라간다."""
    c, _, pid = env
    hosts(env)
    x = placed(c, pid, strict=True)
    assert x["on"] == "table" and x["base_m"] == .85
    y = moved(c, pid, x["placement_id"], [4.8, 3.])
    assert y["on"] == "cab" and y["base_m"] == .9
    assert y["installation_surface"] == {"kind": "countertop", "id": "cab"}
    assert y["verdict"] != "no_fit", y["reasons"]


def _js_set(name):
    src = (ROOT / "apps/web/js/stacktops.js").read_text(encoding="utf-8")
    body = re.search(rf"export const {name} = new Set\(\[(.*?)\]\)", src, re.S).group(1)
    return set(re.findall(r'"([^"]+)"', body))


def test_screen_hosts_match_server():
    """화면이 끄는 동안 올려 보이는 받침과 서버가 올려 두는 받침이 같아야 놓은 뒤 튀지 않는다."""
    assert _js_set("PRODUCT_HOSTS") == set(Service.HOSTS)
    assert _js_set("SCANNED_TOPS") == set(Service.SURFACE_SCANNED)
