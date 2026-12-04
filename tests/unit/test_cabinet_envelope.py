"""맞춤장 본체 밖으로 나온 부재(손잡이·천장 마감판·수전)의 크기. 화면(cabinet.js layout)과 서버가 같은 값을 내는지 (PROGRESS.md ⑥).

겹침·통로·문 앞 검사는 이 부재까지 넣은 외곽으로 본다 (지예 2026-12-04 Q1). 장 칸 크기 같은 설치 규격은 본체(outer_mm) 그대로.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from recommender.cabinet import KINDS, envelope_mm

ROOT = Path(__file__).resolve().parents[2]
JS = """
import { cabExtras } from "%s";
const cabs = JSON.parse(process.argv[2]);
console.log(JSON.stringify(cabs.map((c) => {
  const out = { front: 0, top: 0 };
  for (const e of cabExtras(c)) out[e.side] = Math.max(out[e.side], e.mm);
  return out;
})));
"""


def cabs() -> list[dict]:
    out = []
    for kind, spec in KINDS.items():
        w, h, d = spec["outer"]
        base = {"kind": kind, "outer_mm": {"w": w, "h": h, "d": d}, "parts": dict(spec["parts"]), "finish": {"handle": "steel"}}
        out += [base, {**base, "finish": {"handle": "push"}}, {**base, "top_fill_mm": 131}]
    sink = KINDS["sink"]
    out.append({"kind": "sink", "outer_mm": dict(zip("whd", sink["outer"])), "parts": {**sink["parts"], "bowl": False}, "finish": {"handle": "steel"}})
    out.append({"kind": "sink", "outer_mm": dict(zip("whd", sink["outer"])), "parts": {**sink["parts"], "counter": 0}, "finish": {"handle": "steel"}})
    return out


def test_known_values():
    one = lambda kind, **kw: envelope_mm({"kind": kind, "outer_mm": dict(zip("whd", KINDS[kind]["outer"])), "parts": dict(KINDS[kind]["parts"]),
                                          "finish": {"handle": "steel"}, **kw})
    assert one("wall") == {"front": 30, "top": 0}         # 상부장: 문 앞면에서 손잡이 30 mm
    assert one("base") == {"front": 10, "top": 0}         # 하부장: 문이 상판 끝에서 20 mm 들어가 있어 10 mm
    assert one("sink") == {"front": 10, "top": 300}       # 수전 300 mm
    assert one("fridge", top_fill_mm=131) == {"front": 30, "top": 131}
    assert one("dishwasher") == {"front": 0, "top": 0}
    assert one("wall", finish={"handle": "push"}) == {"front": 0, "top": 0}


@pytest.mark.skipif(shutil.which("node") is None, reason="node가 없어요")
def test_server_and_screen_agree(tmp_path):
    js = tmp_path / "e.mjs"
    js.write_text(JS % (ROOT / "apps/web/js/dimsbasis.js").as_uri(), encoding="utf-8")
    cs = cabs()
    got = json.loads(subprocess.run(["node", str(js), json.dumps(cs)], capture_output=True, text=True, check=True).stdout)
    for c, g in zip(cs, got):
        assert envelope_mm(c) == g, (c["kind"], c.get("finish"), c.get("top_fill_mm"), c["parts"].get("bowl"), c["parts"].get("counter"))
