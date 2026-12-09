"""영역·설비 되돌리기 점검용 서버: area_zones_server의 도면 왼쪽 위에 욕실(2.2 × 1.8 m)을 더한 집. 시연에는 쓰지 않는다.

    STORAGE_DIR=<빈 폴더> CATALOG_INCLUDE_DEMO=1 SHARE_GATE=0 uv run python tests/e2e/home_undo_server.py [포트]   (다른 창)
    node tests/e2e/home_undo.js http://127.0.0.1:포트 [스크린샷 폴더]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from area_zones_server import W, draw, plan_read  # noqa: E402

from worker.plan_room import PlanOpening, PlanSpace  # noqa: E402


def bath_read():
    read = plan_read()
    walls = [*read.walls, W(2200, 0, 2200, 1800, False), W(0, 1800, 2200, 1800, False)]
    ops = [*read.openings, PlanOpening(type="door", wall=len(walls) - 2, offset_mm=900, width_mm=800)]
    return read.model_copy(update={"walls": walls, "openings": ops, "spaces": [*read.spaces, PlanSpace(names=["욕실"], x_mm=1100, y_mm=900)]})


if __name__ == "__main__":
    read = bath_read()
    draw(read)
    from core.service import Service
    Service.plan_reader = staticmethod(lambda data, content_type, name: read)
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("API_PORT", 8000)))
