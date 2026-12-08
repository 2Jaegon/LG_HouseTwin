"""주방 레퍼런스 편집기 점검용 서버: 도면 AI 대신 파일 이름으로 정해 둔 집 도면을 돌려준다. 시연에는 쓰지 않는다.

    uv run python tests/e2e/kitchen_refs_server.py [포트] [저장 폴더]      (다른 창, 기본 8023 · tests/e2e/out/kitchen_refs_storage)
    node tests/e2e/kitchen_refs_flow.js http://localhost:8023 [스크린샷 폴더]

집 크기는 tests/integration/test_spaces_builtin.py의 SPACES 그대로다 (mid 3.8×3.0 · wide 6.0×4.5 창 있음 · tiny 2.8×1.8).
"mid.png"처럼 올린 파일 이름의 앞부분으로 고른다. 저장 폴더는 따로 써서 개발 서버(8010)의 집과 섞이지 않는다.
카탈로그·문지기 설정은 켠 서버와 같다 (테스트 conftest의 가상 카탈로그를 쓰지 않는다).
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8023
STORE = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / "out" / "kitchen_refs_storage"


def spaces() -> dict:
    spec = importlib.util.spec_from_file_location("spaces_builtin", ROOT / "tests/integration/test_spaces_builtin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SPACES


if __name__ == "__main__":
    shutil.rmtree(STORE, ignore_errors=True)  # 매번 빈 저장소에서 시작 (이 점검 전용 폴더)
    STORE.mkdir(parents=True)
    os.environ["STORAGE_DIR"] = str(STORE)
    plans = spaces()
    from core.service import Service
    Service.plan_reader = staticmethod(lambda data, content_type, name: plans[Path(name).stem.split("_")[0]])
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=PORT)
