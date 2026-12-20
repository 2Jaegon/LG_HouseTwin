"""하우니 가구 제안 점검용 서버: 시험용 집 하나(거실·주방 영역)를 만들고, 사진 해석은 고정 관찰값으로 대신한다.
실제 AI를 부르지 않는다. 시연에는 쓰지 않는다.

    STORAGE_DIR=<빈 폴더> uv run python tests/e2e/furniture_style_server.py [포트]   (다른 창, 시작하면 고객 주소를 찍는다)
    node tests/e2e/hauni_furniture_style.js <고객 주소> [스크린샷 폴더]

집: data/samples/apt_living_kitchen.usdz (거실 소파·소파 테이블·TV장, 주방 하부장·식탁·의자).
사진 약속: 푸른 그림 = 거실 사진(곡선 부클레 크림 소파 + 원형 오크 테이블), 붉은 그림 = 주방 사진(오크 손잡이 없는 아일랜드 + 오크 키큰장 + 펜던트).
"""
from __future__ import annotations

import copy
import io
import json
import os
import sys
from pathlib import Path

if not os.getenv("STORAGE_DIR"):
    raise SystemExit("STORAGE_DIR에 빈 폴더를 주세요 (팀 저장소의 집을 건드리지 않게)")

import core.ai_furniture as ai_furniture  # noqa: E402
from core import config  # noqa: E402
from core.service import Service  # noqa: E402

LIVING = {"room": "living",
          "objects": [{"kind": "sofa", "forms": ["curved"], "materials": ["boucle"], "tone": "light", "color": "cream"},
                      {"kind": "coffee_table", "forms": ["round"], "materials": ["oak"], "tone": "mid"}],
          "relations": {"sofa_faces": "tv", "table_in_front_of_sofa": True}, "unknowns": ["정확한 치수"]}
KITCHEN = {"room": "kitchen",
           "objects": [{"kind": "island", "forms": ["handleless", "drawers"], "materials": ["oak"], "tone": "mid"},
                       {"kind": "storage", "forms": ["doors"], "materials": ["oak"], "tone": "mid", "proportion": "tall"},
                       {"kind": "pendant"}],
           "relations": {"island": True, "pendant_over_island": True}, "unknowns": ["급배수 위치"]}


def observe(data: bytes, mime: str, *, request: str | None = None) -> dict:
    from PIL import Image
    r, _g, b = Image.open(io.BytesIO(data)).convert("RGB").resize((1, 1)).getpixel((0, 0))
    seen = KITCHEN if r > b else LIVING
    print(f"[점검] 사진 관찰값: {seen['room']}", file=sys.stderr, flush=True)
    return copy.deepcopy(seen)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8031
    os.environ["PUBLIC_BASE_URL"] = f"http://127.0.0.1:{port}"
    ai_furniture.observe = observe
    svc = Service()
    state = Path(os.environ["STORAGE_DIR"]) / "furniture_style_qa.json"
    if not state.exists():
        data = (config.ROOT / "data/samples/apt_living_kitchen.usdz").read_bytes()
        pid = svc.create_project_from_usdz(data, "apt_living_kitchen.usdz", name="가구 제안 점검")["project_id"]
        svc.create_zone(pid, "living", [[4.3, .05], [7.75, .05], [7.75, 4.55], [4.3, 4.55]])
        svc.create_zone(pid, "kitchen", [[.05, .05], [4.3, .05], [4.3, 4.55], [.05, 4.55]])
        state.write_text(json.dumps({"pid": pid}), encoding="utf-8")
    pid = json.loads(state.read_text(encoding="utf-8"))["pid"]
    token = svc.db.get("project", pid)["share_token"]
    print(f"[점검] 고객 주소 http://127.0.0.1:{port}/#/c/{pid}?t={token}", file=sys.stderr, flush=True)
    import uvicorn
    from api.main import app
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
