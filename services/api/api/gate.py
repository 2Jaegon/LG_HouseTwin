"""집을 바꾸는 요청 문지기 (지예 결정, 2026-12-04).

집 번호가 p_001, p_002…로 이어져서, 로그인 없이 열어 둔 API로는 남의 집도 바꿀 수 있었다.
- 집을 바꾸는 요청(POST·PUT·PATCH·DELETE /api/projects/{pid}/…)은 그 집 고객 링크 토큰이 맞거나
  (`?t=` 또는 `X-Share-Token`), 주인·맡은 기사·승인된 기사·관리자로 로그인해 있어야 한다.
- 보기(GET), 새 집 만들기, 집 가져오기(claim)·저장본(로그인 따로 확인)·집 지우기(토큰 따로 확인)는 그대로 둔다.
- 도면 읽기는 AI를 부르니 같은 곳(IP)에서 한 시간에 PLAN_AI_PER_HOUR번까지만.
SHARE_GATE=0이면 문지기를 끈다 (예전 테스트·로컬 실험용).
"""
from __future__ import annotations

import os
import re
import secrets
import time
from collections import defaultdict, deque

from fastapi.responses import JSONResponse

WRITE = {"POST", "PUT", "PATCH", "DELETE"}
PROJECT = re.compile(r"^/api/projects/([^/]+)(/.*)?$")
OWN_CHECK = re.compile(r"^/(claim|saves)(/.*)?$")  # 서비스가 로그인·토큰을 따로 본다
PLAN_UPLOAD = re.compile(r"^/api/projects/(from-plan|[^/]+/floorplan)$")
_plan_hits: dict[str, deque] = defaultdict(deque)


def enabled() -> bool:
    return os.getenv("SHARE_GATE", "1") != "0"


def reset_plan_limits() -> None:
    _plan_hits.clear()


def _plan_limited(ip: str) -> bool:
    limit = int(os.getenv("PLAN_AI_PER_HOUR", "20"))
    q, cut = _plan_hits[ip], time.monotonic() - 3600
    while q and q[0] < cut:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(time.monotonic())
    return False


def allowed(svc, pid: str, token: str | None, auth: str | None) -> bool:
    from core.accounts import is_approved_tech

    p = svc.db.get("project", pid)
    if p is None:
        return True  # 없는 집은 그 API가 404로 답한다
    if token and secrets.compare_digest(str(token), str(p.get("share_token") or "")):
        return True
    u = svc.accounts.user_for_token(auth.split(" ", 1)[1].strip()) if auth and auth.lower().startswith("bearer ") else None
    return bool(u) and (u["role"] == "admin" or is_approved_tech(u) or u["user_id"] in (p.get("owner_id"), p.get("technician_id")))


def install(app, get_service) -> None:
    @app.middleware("http")
    async def _share_gate(request, call_next):
        path, method = request.url.path, request.method
        if method == "POST" and PLAN_UPLOAD.match(path) and _plan_limited(request.client.host if request.client else "-"):
            return JSONResponse({"detail": "도면을 너무 자주 올렸어요. 잠시 뒤에 다시 올려 주세요"}, status_code=429)
        m = PROJECT.match(path)
        if enabled() and method in WRITE and m and m.group(1) != "from-plan":
            rest = m.group(2) or ""
            if rest and not OWN_CHECK.match(rest):  # 집 지우기(rest 없음)는 서비스가 토큰을 따로 본다
                svc = app.dependency_overrides.get(get_service, get_service)()
                token = request.headers.get("x-share-token") or request.query_params.get("t")
                if not allowed(svc, m.group(1), token, request.headers.get("authorization")):
                    return JSONResponse({"detail": "이 집의 링크로 들어와야 바꿀 수 있어요"}, status_code=403)
        return await call_next(request)
