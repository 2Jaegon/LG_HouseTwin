"""영역 점검용 서버: AI 대신 정해 둔 도면(거실·주방·발코니 세 칸)을 돌려준다. 시연에는 쓰지 않는다.

    STORAGE_DIR=<빈 폴더> CATALOG_INCLUDE_DEMO=1 uv run python tests/e2e/area_zones_server.py [포트]   (다른 창)
    node tests/e2e/area_zones.js http://localhost:포트 [스크린샷 폴더]

8 × 6 m: 왼쪽 5 m 거실, 오른쪽 위 주방, 오른쪽 아래 발코니. 도면 그림은 tests/e2e/out/area_zones_plan.png
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall

OUT = Path(__file__).parent / "out"
W = lambda a, b, c, d, e=True: PlanWall(x1=a, y1=b, x2=c, y2=d, exterior=e)


def plan_read() -> PlanRead:
    walls = [W(0, 0, 8000, 0), W(8000, 0, 8000, 6000), W(8000, 6000, 0, 6000), W(0, 6000, 0, 0),
             W(5000, 0, 5000, 6000, False), W(5000, 3000, 8000, 3000, False)]
    ops = [PlanOpening(type="door", wall=4, offset_mm=1000, width_mm=900),
           PlanOpening(type="door", wall=4, offset_mm=4200, width_mm=900),
           PlanOpening(type="window", wall=0, offset_mm=1500, width_mm=2000),
           PlanOpening(type="door", wall=3, offset_mm=2000, width_mm=900)]
    spaces = [PlanSpace(names=["거실"], x_mm=2500, y_mm=3000), PlanSpace(names=["주방"], x_mm=6500, y_mm=1500),
              PlanSpace(names=["발코니"], x_mm=6500, y_mm=4500)]
    return PlanRead(readable=True, scale_from="dimensions", walls=walls, openings=ops, spaces=spaces)


def draw(read: PlanRead) -> Path:
    k, pad = 0.06, 60
    im = Image.new("RGB", (int(8000 * k) + 2 * pad, int(6000 * k) + 2 * pad), "white")
    d = ImageDraw.Draw(im)
    for w in read.walls:
        d.line([(pad + w.x1 * k, pad + w.y1 * k), (pad + w.x2 * k, pad + w.y2 * k)], fill=(30, 30, 30), width=8 if w.exterior else 5)
    OUT.mkdir(exist_ok=True)
    path = OUT / "area_zones_plan.png"
    im.save(path)
    return path


if __name__ == "__main__":
    read = plan_read()
    draw(read)
    from core.service import Service
    Service.plan_reader = staticmethod(lambda data, content_type, name: read)
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("API_PORT", 8000)))
