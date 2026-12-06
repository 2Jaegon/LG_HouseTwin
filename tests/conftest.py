import os

import pytest

# 테스트는 가상 카탈로그(demo_fixture.json)의 고정 SKU를 쓴다
os.environ["CATALOG_INCLUDE_DEMO"] = "1"
# 판정·추천 규칙 테스트는 카탈로그 전체로 본다. 내놓는 모델만 거르는 것은 test_lineup_only.py에서 따로 확인한다
os.environ["CATALOG_LINEUP"] = "all"
# 집을 바꾸는 API의 링크 확인(api/gate.py)은 test_share_gate.py에서 켜고 본다. 다른 테스트는 예전처럼 끈다
os.environ.setdefault("SHARE_GATE", "0")
os.environ.setdefault("PLAN_AI_PER_HOUR", "100000")  # 도면 올리기 횟수 제한도 test_share_gate.py에서만 본다


@pytest.fixture(autouse=True)
def _no_real_gemini(monkeypatch):
    """PC의 .env.ai에 Gemini 키가 있어도 테스트가 실제로 부르지 않게 한다. Gemini를 보는 테스트는 직접 넣는다."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
