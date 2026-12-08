"""jaegon에 머지하면 API 서버도 자동으로 갱신된다 (.github/workflows/deploy-api.yml, docs/team.md 6장).

웹은 Cloudflare Pages가 jaegon을 보고 올린다. API 서버는 GitHub Actions가 접속해 deploy/update-server.sh를 돌린다.
PyYAML이 없어서 글자로 확인한다.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "deploy-api.yml"


def _text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def test_runs_when_server_code_lands_on_jaegon_and_not_on_other_branches():
    text = _text()
    push = text.split("push:", 1)[1].split("workflow_dispatch", 1)[0]
    assert re.search(r"branches:\s*\[\s*jaegon\s*\]", push)
    assert "pull_request" not in text  # PR을 올리기만 해서는 배포되지 않는다. 머지돼야 한다


# 웹 폴더에 있지만 서버도 읽는 파일 (v2 가구 판정, core/furniture2.py)
SERVER_READS_FROM_WEB = "apps/web/models/furniture2/catalog.json"


def test_only_changes_that_reach_the_server_start_a_deploy():
    push = _text().split("push:", 1)[1].split("workflow_dispatch", 1)[0]
    for path in ("services/**", "data/**", "deploy/**", "pyproject.toml", "uv.lock", SERVER_READS_FROM_WEB):
        assert f'"{path}"' in push, path
    rest = push.replace(SERVER_READS_FROM_WEB, "")
    assert "apps/web" not in rest and "docs" not in rest  # 웹은 Pages가 올리고, 문서는 서버와 상관없다


def test_can_also_be_started_by_hand():
    assert "workflow_dispatch" in _text()


def test_server_address_and_key_come_from_secrets_not_from_the_file():
    text = _text()
    for name in ("DEPLOY_SSH_KEY", "DEPLOY_KNOWN_HOSTS", "DEPLOY_HOST", "DEPLOY_USER"):
        assert f"secrets.{name}" in text, name
    assert not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", text), "서버 IP를 파일에 적지 않는다"
    assert "BEGIN" not in text and "ssh-ed25519" not in text
    assert "StrictHostKeyChecking=no" not in text  # 서버 지문은 비밀값으로 받아 확인한다


def test_runs_the_same_update_script_people_run_by_hand():
    assert "deploy/update-server.sh" in _text()
    assert (ROOT / "deploy" / "update-server.sh").exists()


def test_two_merges_in_a_row_do_not_update_the_server_at_the_same_time():
    text = _text()
    assert re.search(r"concurrency:\s*\n\s+group:", text)
    assert "cancel-in-progress: false" in text  # 돌던 갱신을 끊지 않고 줄을 세운다
