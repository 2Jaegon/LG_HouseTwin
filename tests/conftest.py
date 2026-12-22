import os

import pytest

# 테스트는 가상 카탈로그(demo_fixture.json)의 고정 SKU를 쓴다
os.environ["CATALOG_INCLUDE_DEMO"] = "1"
# 판정·추천 규칙 테스트는 카탈로그 전체로 본다. 내놓는 모델만 거르는 것은 test_lineup_only.py에서 따로 확인한다
os.environ["CATALOG_LINEUP"] = "all"
os.environ["CATALOG_VISIBILITY"] = "all"
# 집을 바꾸는 API의 링크 확인(api/gate.py)은 test_share_gate.py에서 켜고 본다. 다른 테스트는 예전처럼 끈다
os.environ.setdefault("SHARE_GATE", "0")
os.environ.setdefault("UTILITY_PIN_BLOCK", "0")  # 핀 없는 시험 집에서 공간 판정을 보려고 끈다. 켜고 보는 건 test_home_utility.py (pin_block)
# 테스트는 운영 DB(Supabase)를 절대 쓰지 않는다. .env보다 먼저 비워 둔다 (config는 setdefault로 읽음)
os.environ["DATABASE_URL"] = ""
os.environ["DATABASE_PASSWORD"] = ""
os.environ["DB_BACKEND"] = ""
os.environ["DB_SCHEMA"] = ""
os.environ.setdefault("PLAN_AI_PER_HOUR", "100000")  # 도면 올리기 횟수 제한도 test_share_gate.py에서만 본다


def pytest_addoption(parser):
    parser.addoption("--all", action="store_true", default=False,
                     help="느린 테스트(@pytest.mark.slow)까지 전부 돌린다. 커밋·PR 전에 한 번")


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    """그냥 `pytest`로 돌리면 느린 테스트는 뺀다.

    --all, -m을 직접 주거나 테스트 파일을 골라 돌리면 그대로 둔다 (고른 파일의 느린 테스트도 돈다).
    """
    if config.getoption("--all") or config.option.markexpr:
        return
    if getattr(config, "args_source", None) != pytest.Config.ArgsSource.TESTPATHS:
        return
    config.option.markexpr = "not slow"


@pytest.fixture(autouse=True)
def _no_real_gemini(monkeypatch):
    """PC의 .env.ai에 Gemini 키가 있어도 테스트가 실제로 부르지 않게 한다. Gemini를 보는 테스트는 직접 넣는다."""
    import os
    import re
    # OpenAI·Claude 키도 지운다. 하우니가 고객 문장을 LLM으로 읽기 때문에(core/ai_design.py) 남겨 두면 테스트가 실제로 부른다.
    for k in [k for k in os.environ if re.fullmatch(r"(GEMINI_API_KEYS?(_\d+)?|OPENAI_API_KEY|ANTHROPIC_API_KEY)", k)]:
        monkeypatch.delenv(k, raising=False)
