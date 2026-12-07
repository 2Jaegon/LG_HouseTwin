"""네 명이 같이 작업할 때 쓰는 준비 스크립트와 push 훅 (docs/team.md).

- `.githooks/pre-push`: `jaegon`에는 직접 push하지 못한다 (머지하면 웹이 바로 배포되는 브랜치라 PR로만 바꾼다).
- `scripts/setup-pc.sh <내 브랜치>`: PC마다 한 번. 훅을 켜고 내 브랜치로 옮기고 설치한다.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".githooks" / "pre-push"
SETUP = ROOT / "scripts" / "setup-pc.sh"
SHA = "1" * 40


def _real_bash() -> str | None:
    """진짜 bash 경로. 윈도우의 bash.exe(WindowsApps)는 WSL 실행기라 Git Bash를 찾는다 (test_deploy.py와 같은 방법)."""
    found = shutil.which("bash")
    if found and "WindowsApps" not in found and "System32" not in found:
        return found
    git = shutil.which("git")
    if git:
        for root in (Path(git).parent.parent, Path(git).parent.parent.parent):
            bash = root / "bin" / "bash.exe"
            if bash.exists():
                return str(bash)
    return None


@pytest.fixture()
def bash():
    path = _real_bash()
    if path is None:
        pytest.skip("bash가 없는 PC (윈도우는 Git Bash 필요)")
    return path


def _push(bash, remote_ref: str, local_ref: str = "refs/heads/yumin"):
    """git이 pre-push 훅에 주는 것과 같은 한 줄을 넣어 훅을 돌린다"""
    return subprocess.run([bash, str(HOOK), "origin", "https://github.com/2Jaegon/LG_HouseTwin.git"],
                          input=f"{local_ref} {SHA} {remote_ref} {SHA}\n", capture_output=True, text=True,
                          encoding="utf-8", cwd=ROOT, timeout=30)


def test_direct_push_to_jaegon_is_refused(bash):
    r = _push(bash, "refs/heads/jaegon")
    assert r.returncode != 0
    assert "jaegon" in r.stderr and "PR" in r.stderr


def test_push_to_my_own_branch_goes_through(bash):
    for ref in ("refs/heads/yumin", "refs/heads/taeboshim", "refs/heads/jiyeonson-app", "refs/heads/claude/some-feature"):
        assert _push(bash, ref).returncode == 0, ref


def test_one_push_that_includes_jaegon_is_refused_as_a_whole(bash):
    lines = f"refs/heads/yumin {SHA} refs/heads/yumin {SHA}\nrefs/heads/yumin {SHA} refs/heads/jaegon {SHA}\n"
    r = subprocess.run([bash, str(HOOK), "origin", "url"], input=lines, capture_output=True, text=True,
                       encoding="utf-8", cwd=ROOT, timeout=30)
    assert r.returncode != 0


def test_branch_named_like_jaegon_is_not_blocked(bash):
    assert _push(bash, "refs/heads/jaegon-fix").returncode == 0


@pytest.mark.parametrize("args", [[], ["jaegon"], ["main"]])
def test_setup_refuses_to_start_without_my_own_branch(bash, args):
    # 브랜치 이름 없이, 또는 기준 브랜치 이름으로 부르면 아무것도 바꾸지 않고 쓰는 법을 알려 준다
    r = subprocess.run([bash, str(SETUP), *args], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=30)
    assert r.returncode != 0
    assert "setup-pc.sh" in (r.stdout + r.stderr)


def test_scripts_are_stored_with_unix_line_endings():
    # 윈도우에서 받아도 훅과 스크립트 줄 끝이 LF여야 git이 훅을 돌릴 수 있다 (.gitattributes)
    out = subprocess.run(["git", "ls-files", "--eol", ".githooks/pre-push", "scripts/setup-pc.sh"], capture_output=True,
                         text=True, cwd=ROOT, timeout=30).stdout.splitlines()
    assert len(out) == 2
    assert all("eol=lf" in line for line in out), out
