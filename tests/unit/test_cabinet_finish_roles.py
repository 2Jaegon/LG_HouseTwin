"""웹 cabinetfinish.js finishRole과 worker glb.finish_role이 같은 마감을 고르는지 (집 GLB와 웹 3D 색이 같아야 한다)."""
import json
import subprocess
from pathlib import Path

import pytest

from worker.glb import finish_role

ROOT = Path(__file__).resolve().parents[2]
ROLES = ["front", "body", "top", "handle", "frame", "glass", "kick", "gap", "bowl"]
CABS = [
    {"kind": "base", "finish": {"front": "marble_white_panel", "body": "warmwhite_matte", "top": "steel_brushed",
                                "handle": "groove_oak", "accent": "oak_medium"}},
    {"kind": "base", "finish": {"front": "cream_matte", "body": "cream_matte", "top": "stone_white", "handle": "push"}},
    {"kind": "glass_tall", "glass": "bronze", "finish": {"front": "smoked_oak", "body": "smoked_oak", "top": "stone_white", "handle": "black"}},
]


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    script = tmp_path_factory.mktemp("roles") / "oracle.mjs"
    script.write_text("import {finishRole} from " + json.dumps((ROOT / "apps/web/js/cabinetfinish.js").as_uri()) +
                      "; const [cabs, roles] = JSON.parse(process.argv[2]);"
                      " console.log(JSON.stringify(cabs.map(c => roles.map(r => finishRole(c, r)))));", encoding="utf-8")
    out = subprocess.run(["node", str(script), json.dumps([CABS, ROLES])], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.parametrize("ci", range(len(CABS)))
def test_web_and_worker_pick_the_same_finish(web, ci):
    for ri, role in enumerate(ROLES):
        assert (web[ci][ri]["group"], web[ci][ri]["id"]) == finish_role(CABS[ci], role), role
