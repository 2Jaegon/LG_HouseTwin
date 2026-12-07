"""서버 배포(Lightsail 백엔드 + Cloudflare Pages 웹) 설정이 맞는지.

웹과 API가 다른 주소에 있어도 동작해야 한다:
- 웹은 config.js의 LGB_API로 API 주소를 받는다 (비우면 같은 서버, 팀 PC 시연 그대로)
- API는 CORS_ORIGINS에 적힌 웹 주소만 허용한다
"""
import importlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps" / "web"


def _app_with(monkeypatch, origins: str | None):
    if origins is None:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("CORS_ORIGINS", origins)
    from api import main
    return TestClient(importlib.reload(main).app)


def _preflight(c, origin):
    return c.options("/api/catalog", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})


def test_cors_allows_only_listed_web_origin(monkeypatch):
    c = _app_with(monkeypatch, "https://lgbuiltin.axworks.site, https://lgbuiltin.pages.dev")
    ok = _preflight(c, "https://lgbuiltin.axworks.site")
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == "https://lgbuiltin.axworks.site"
    assert _preflight(c, "https://lgbuiltin.pages.dev").headers["access-control-allow-origin"] == "https://lgbuiltin.pages.dev"
    bad = _preflight(c, "https://evil.example.com")
    assert "access-control-allow-origin" not in bad.headers
    # 실제 GET 응답(3D 파일 등)에도 허용 헤더가 붙어야 three.js가 읽을 수 있다
    r = c.get("/api/health", headers={"Origin": "https://lgbuiltin.axworks.site"})
    assert r.headers["access-control-allow-origin"] == "https://lgbuiltin.axworks.site"


def test_no_cors_header_when_unset(monkeypatch):
    c = _app_with(monkeypatch, None)
    r = c.get("/api/health", headers={"Origin": "https://lgbuiltin.axworks.site"})
    assert "access-control-allow-origin" not in r.headers
    importlib.reload(importlib.import_module("api.main"))


def test_server_error_keeps_cors_header_and_says_why(monkeypatch):
    """서버 안에서 예상 못 한 오류가 나도 허용 헤더가 붙은 500으로 답한다.
    헤더가 빠지면 다른 주소의 웹(Pages)은 응답을 못 읽어 까닭 없이 'Failed to fetch'만 뜬다."""
    origin = "https://lgbuiltin.pages.dev"
    monkeypatch.setenv("CORS_ORIGINS", origin)
    from api import main
    main = importlib.reload(main)

    @main.app.get("/api/_boom")
    def _boom():
        raise RuntimeError("secret detail")

    routes = main.app.router.routes
    routes.insert(0, routes.pop())  # 웹 정적 파일 mount보다 앞에
    r = TestClient(main.app, raise_server_exceptions=False).get("/api/_boom", headers={"Origin": origin})
    importlib.reload(main)
    assert r.status_code == 500
    assert r.headers["access-control-allow-origin"] == origin
    assert r.headers["x-request-id"]
    assert r.json()["detail"] == "서버에서 문제가 생겼어요. 잠시 뒤 다시 시도해 주세요"
    assert "secret detail" not in r.text  # 안쪽 오류 내용은 밖으로 내보내지 않는다


def test_index_loads_config_before_app():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert '<script src="config.js"></script>' in html
    assert html.index("config.js") < html.index('src="app.js"')
    cfg = (WEB / "config.js").read_text(encoding="utf-8")
    assert "LGB_API" in cfg and '""' in cfg  # 기본은 같은 서버


def test_all_api_urls_go_through_api_base():
    """'/api/...' 주소는 core.js의 api()/post()/put()/apiUrl()로만 만든다. 다른 서버에 API가 있어도 끊기지 않게."""
    core = (WEB / "js" / "core.js").read_text(encoding="utf-8")
    assert "window.LGB_API" in core and "export const apiUrl" in core
    bad = []
    for f in sorted((WEB / "js").glob("*.js")) + [WEB / "app.js"]:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in re.finditer(r"[\"`]/api/", line):
                before = line[: m.start()].rstrip()
                if not re.search(r"(api|post|put|apiUrl)\($", before) and not (f.name == "core.js"):
                    bad.append(f"{f.name}:{n}: {line.strip()[:90]}")
    assert not bad, "API 주소를 apiUrl()로 감싸지 않은 곳:\n" + "\n".join(bad)


def test_service_worker_never_caches_api_even_cross_origin():
    sw = (WEB / "sw.js").read_text(encoding="utf-8")
    assert 'url.pathname.startsWith("/api/")) return' in sw
    assert "url.origin === location.origin && url.pathname.startsWith(\"/api/\")" not in sw
    assert '"./config.js"' in sw


def _real_bash() -> str | None:
    """진짜 bash 경로. 윈도우의 bash.exe(WindowsApps)는 WSL 실행기라 WSL이 없으면 멈췄다가 실패하므로 Git Bash를 쓴다."""
    if os.name != "nt":
        return shutil.which("bash")
    found = shutil.which("bash")
    if found and "windowsapps" not in found.lower():
        return found
    git = shutil.which("git")
    if git:
        # git.exe는 <Git>/cmd·<Git>/bin 또는 <Git>/mingw64/bin 아래에 있고, bash는 <Git>/bin/bash.exe
        here = Path(git).resolve()
        for root in here.parents[1:3]:
            bash = root / "bin" / "bash.exe"
            if bash.exists():
                return str(bash)
    return None


def test_pages_build_writes_api_base(tmp_path):
    bash = _real_bash()
    if bash is None:
        pytest.skip("bash가 없는 PC (윈도우는 Git Bash 필요)")
    out = tmp_path / "config.js"
    env = {**os.environ, "API_BASE": "https://api-lgbuiltin.axworks.site/", "CONFIG_OUT": str(out)}
    subprocess.run([bash, str(ROOT / "deploy" / "pages-build.sh")], check=True, env=env, cwd=ROOT, timeout=30)
    assert out.read_text(encoding="utf-8").strip() == 'window.LGB_API = "https://api-lgbuiltin.axworks.site";'


def test_deploy_files_have_no_hardcoded_secrets():
    for name in ["lgb-api.service", "Caddyfile", "setup-server.sh", "update-server.sh"]:
        text = (ROOT / "deploy" / name).read_text(encoding="utf-8")
        assert "MCP_HTTP_TOKEN=" not in text.replace("MCP_HTTP_TOKEN=\n", "")
    svc = (ROOT / "deploy" / "lgb-api.service").read_text(encoding="utf-8")
    assert "127.0.0.1" in svc  # API는 Caddy 뒤에서만 열린다


def test_deploy_scripts_pull_team_repo_jaegon():
    setup = (ROOT / "deploy" / "setup-server.sh").read_text(encoding="utf-8")
    update = (ROOT / "deploy" / "update-server.sh").read_text(encoding="utf-8")
    # 팀 저장소는 비공개라 서버는 deploy key(SSH)로 받는다
    assert 'REPO="${REPO:-git@github.com:2Jaegon/LG_HouseTwin.git}"' in setup
    for text in (setup, update):
        assert "jiye-1111" not in text
        assert 'BRANCH="${BRANCH:-jaegon}"' in text
    # jiye에 있던 서버도 jaegon으로 갈아탄다 (2026-12-06부터 배포 브랜치는 jaegon)
    assert 'git checkout -B "$BRANCH" "origin/$BRANCH"' in update
