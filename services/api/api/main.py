"""FastAPI 백엔드 (기획 §6.1 api). 웹 정적 파일도 함께 서빙한다 (plan.md ADR-8)."""
from __future__ import annotations

import json
import math
import logging
import mimetypes
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import lru_cache
from typing import Annotated, Literal, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Path, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from core.generated_kitchen_design import GeneratedDesign
from core import config
from core.decor import decor_items
from core import google_auth
from core.accounts import AuthError, Conflict, Forbidden, NeedInfo, is_approved_tech
from core.service import Invalid, NotFound, Service
from core.service_design_text import enabled as design_text_enabled
from core.service_main_hauni import guided_appliance_clear_request
from core.progress import job_id
from core.photoreal import Unavailable
from core.service_photoreal import TooMany
from core.service_handover import Gone
from recommender.finder import Conditions
from recommender.style_ref import CabinetPhotoSample, Materials, ReferenceAnalysis

WEB_DIR = config.ROOT / "apps" / "web"
# Windows 레지스트리에 따라 .js가 text/plain으로 잡히면 모듈 스크립트가 안 뜬다. 웹앱 매니페스트도 함께 지정.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/manifest+json", ".webmanifest")
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_MB", 200)) * 1024 * 1024
MAX_SIDECAR = 2 * 1024 * 1024  # 룸스캔 정보 파일 (worker/sidecar.MAX_BYTES와 같게)


@lru_cache
def get_service() -> Service:
    return Service()


app = FastAPI(title="LG 빌트인 공간 설계 (시연)", version="0.1.0")


def cors_origins() -> list[str]:
    """웹을 다른 주소(Cloudflare Pages 등)에 올렸을 때 API를 불러도 되는 웹 주소. 쉼표로 구분, 비우면 CORS 안 씀."""
    return [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]


if cors_origins():
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["content-type", "authorization", "x-share-token"],
        max_age=600,
    )


@app.middleware("http")
async def _no_sniff(request, call_next):
    # 올린 파일을 브라우저가 내용으로 짐작해 다른 종류(HTML 등)로 열지 않게
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    return resp


_REQ_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_ACCESS_LOG = logging.getLogger("housetwin.access")
_ERROR_LOG = logging.getLogger("housetwin.error")


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    raw_id = (request.headers.get("x-request-id") or "").strip()
    req_id = raw_id if _REQ_ID_RE.match(raw_id) else secrets.token_hex(8)
    t0 = time.monotonic()
    try:
        response = await call_next(request)
    except Exception:
        # 예상 못 한 오류: 여기서 500으로 바꿔야 바깥의 CORS가 허용 헤더를 붙인다.
        # 그냥 올려 보내면 Starlette가 CORS 밖에서 답해서 다른 주소의 웹에는 'Failed to fetch'만 뜬다
        _ERROR_LOG.exception("unhandled error %s %s request_id=%s", request.method, request.url.path, req_id)
        response = JSONResponse({"detail": "서버에서 문제가 생겼어요. 잠시 뒤 다시 시도해 주세요"}, status_code=500)
    ms = round((time.monotonic() - t0) * 1000, 1)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers["X-Request-ID"] = req_id
    _ACCESS_LOG.info(
        json.dumps(
            {
                "request_id": req_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": ms,
            },
            ensure_ascii=False,
        )
    )
    return response


async def _read_upload_limited(file: UploadFile, max_bytes: int, too_big_msg: str) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(65536):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(413, too_big_msg)
        chunks.append(chunk)
    return b"".join(chunks)


@app.exception_handler(NotFound)
async def _nf(_, e):
    return JSONResponse({"detail": str(e).strip("'")}, status_code=404)


@app.exception_handler(Invalid)
async def _inv(_, e):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(KeyError)
async def _ke(_, e):
    return JSONResponse({"detail": f"찾을 수 없음: {e}"}, status_code=404)


@app.exception_handler(AuthError)
async def _auth(_, e):
    return JSONResponse({"detail": str(e) or "로그인이 필요합니다"}, status_code=401,
                        headers={"WWW-Authenticate": "Bearer"})


@app.exception_handler(Forbidden)
async def _forbidden(_, e):
    return JSONResponse({"detail": str(e) or "권한이 없습니다"}, status_code=403)


@app.exception_handler(Gone)
async def _gone(_, e):
    return JSONResponse({"detail": str(e) or "고객이 링크를 끊었어요"}, status_code=410)


@app.exception_handler(Unavailable)
async def _unavail(_, e):
    return JSONResponse({"detail": str(e)}, status_code=503)


@app.exception_handler(TooMany)
async def _toomany(_, e):
    return JSONResponse({"detail": str(e)}, status_code=429)


@app.exception_handler(Conflict)
async def _conflict(_, e):
    return JSONResponse({"detail": str(e)}, status_code=409)


S = Depends(get_service)

from . import gate  # noqa: E402

gate.install(app, get_service)  # 집을 바꾸는 요청은 그 집 링크를 가진 사람만 (지예, 2026-12-04)

# CORS는 맨 마지막에 붙여 가장 바깥에 둔다: 문지기가 바로 돌려주는 403·429에도 CORS 헤더가 붙어야
# 웹(다른 사이트)에서 'Failed to fetch' 대신 그 문장이 보인다
if cors_origins():
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["content-type", "authorization", "x-share-token"],
        max_age=600,
    )


# ---------- 로그인 ----------
# 웹(housetwin.pages.dev)과 API가 다른 사이트라서 쿠키 대신 Authorization: Bearer 토큰을 쓴다.
def _bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    return None


def optional_user(authorization: Optional[str] = Header(None), s: Service = S) -> Optional[dict]:
    return s.accounts.user_for_token(_bearer(authorization))


def current_user(u: Optional[dict] = Depends(optional_user)) -> dict:
    if u is None:
        raise AuthError("로그인이 필요합니다")
    return u


def technician_user(u: dict = Depends(current_user)) -> dict:
    if not is_approved_tech(u):
        raise Forbidden("승인된 기사 계정만 볼 수 있어요" if u["role"] == "technician" else "기사 전용 화면입니다")
    return u


def admin_user(u: dict = Depends(current_user)) -> dict:
    if u["role"] != "admin":
        raise Forbidden("관리자만 할 수 있어요")
    return u


ME, ME_OPT, TECH, ADMIN = Depends(current_user), Depends(optional_user), Depends(technician_user), Depends(admin_user)

# 비밀번호 대입 막기: 10분 동안 같은 이메일로 5번, 같은 IP에서 20번 틀리면 잠깐 막는다
# (강의실처럼 여러 명이 같은 공유기를 쓰면 IP가 같아서 IP 쪽은 넉넉하게)
LOGIN_WINDOW_S = 600
LOGIN_MAX_FAILS = {"ie": 5, "ip": 20, "su": 10}
_fails: dict[str, deque] = defaultdict(deque)
_FAIL_LOCK = threading.Lock()


def reset_login_limits() -> None:
    with _FAIL_LOCK:
        _fails.clear()


def _limited(keys: list[str]) -> bool:
    cut = time.monotonic() - LOGIN_WINDOW_S
    with _FAIL_LOCK:
        for k in keys:
            q = _fails.get(k)
            if not q:
                continue
            while q and q[0] < cut:
                q.popleft()
            if not q:
                _fails.pop(k, None)
                continue
            if len(q) >= LOGIN_MAX_FAILS[k.split(":", 1)[0]]:
                return True
    return False


def _record_limit_hit(keys: list[str]) -> None:
    now_t = time.monotonic()
    with _FAIL_LOCK:
        for k in keys:
            _fails[k].append(now_t)


class SignupIn(BaseModel):
    model_config = {"extra": "forbid"}
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=40)
    role: str = Field(pattern=r"^(customer|designer|technician)$")
    phone: Optional[str] = Field(None, max_length=30)
    center: Optional[str] = Field(None, max_length=60)
    employee_no: Optional[str] = Field(None, max_length=30)


class LoginIn(BaseModel):
    model_config = {"extra": "forbid"}
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class GoogleIn(BaseModel):
    model_config = {"extra": "forbid"}
    credential: str = Field(min_length=10, max_length=4096)
    role: str = Field("customer", pattern=r"^(customer|designer|technician)$")
    phone: Optional[str] = Field(None, max_length=30)
    center: Optional[str] = Field(None, max_length=60)
    employee_no: Optional[str] = Field(None, max_length=30)


class TechStatusIn(BaseModel):
    model_config = {"extra": "forbid"}
    status: str = Field(pattern=r"^(pending|approved|suspended|rejected)$")


class ClaimIn(BaseModel):
    model_config = {"extra": "forbid"}
    share_token: str = Field(min_length=1, max_length=64)


class SaveIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field("manual", pattern=r"^(manual|auto)$")
    label: Optional[str] = Field(None, max_length=60)
    save_id: Optional[str] = Field(None, min_length=1, max_length=120, pattern=r"^[\w.\-]+$")  # 있으면 그 저장본에 덮어쓰기


@app.post("/api/auth/signup", status_code=201)
def signup(body: SignupIn, request: Request, s: Service = S):
    su_keys = [f"su:{request.client.host if request.client else '-'}"]
    if _limited(su_keys):
        raise HTTPException(429, "가입 요청이 너무 많아요. 잠시 뒤에 다시 해 주세요")
    _record_limit_hit(su_keys)
    try:
        token, user = s.accounts.signup(body.email, body.password, body.name, body.role, body.phone, body.center,
                                        body.employee_no)
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e))
    return {"token": token, "user": user}


@app.post("/api/auth/login")
def login(body: LoginIn, request: Request, s: Service = S):
    ip = request.client.host if request.client else "-"
    email_key = body.email.strip().lower()
    keys = [f"ie:{ip}:{email_key}", f"ip:{ip}"]
    if _limited(keys):
        s.db.audit("login_rate_limited", None, {"ip": ip})
        raise HTTPException(429, "로그인 시도가 너무 많아요. 10분 뒤에 다시 해 주세요")
    try:
        token, user = s.accounts.login(body.email, body.password)
    except AuthError:
        _record_limit_hit(keys)
        raise
    return {"token": token, "user": user}


@app.get("/api/auth/google/config")
def google_config():
    """웹이 구글 버튼을 그릴 때 쓰는 클라이언트 ID(공개값). 없으면 버튼을 숨긴다."""
    return {"client_id": google_auth.client_id()}


@app.post("/api/auth/google")
async def google_login(body: GoogleIn, request: Request, s: Service = S):
    if not google_auth.client_id():
        raise HTTPException(503, "구글 로그인이 아직 설정되지 않았어요")
    keys = [f"ip:{request.client.host if request.client else '-'}"]
    if _limited(keys):
        raise HTTPException(429, "로그인 시도가 너무 많아요. 10분 뒤에 다시 해 주세요")
    try:
        g = await run_in_threadpool(google_auth.verify, body.credential)
    except google_auth.GoogleError as e:
        for k in keys:
            _fails[k].append(time.monotonic())
        raise AuthError(str(e))
    try:
        token, user, created = s.accounts.google_login(g, body.role, body.phone, body.center, body.employee_no)
    except NeedInfo as e:
        raise HTTPException(428, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"token": token, "user": user, "created": created}  # created: 방금 만든 계정 (웹이 가입 설문을 띄운다)


class PrefsIn(BaseModel):
    model_config = {"extra": "forbid"}
    purpose: Optional[Literal["move", "remodel", "appliance", "browse"]] = None
    interests: list[str] = Field(default_factory=list, max_length=20)


@app.put("/api/me/prefs")
def set_my_prefs(body: PrefsIn, u: dict = ME, s: Service = S):
    try:
        return s.set_prefs(u["user_id"], body.purpose, body.interests)
    except ValueError as e:
        raise HTTPException(422, str(e))


class BelongingFromIn(BaseModel):
    model_config = {"extra": "forbid"}
    pid: Optional[str] = Field(None, max_length=60)
    object_id: Optional[str] = Field(None, max_length=60)
    owned_id: Optional[str] = Field(None, max_length=60)
    home: Optional[str] = Field(None, max_length=60)


class BelongingIn(BaseModel):
    """내 짐 하나: 스캔에서 담은 것(scan), 보유 가전에서 담은 것(owned), 치수로 만든 모의 가전(custom)."""
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=40)
    kind: Literal["scan", "owned", "custom"]
    category: str = Field(max_length=40)
    label: str = Field(min_length=1, max_length=40)
    size_m: list[float] = Field(min_length=3, max_length=3)
    from_: Optional[BelongingFromIn] = Field(None, alias="from")
    added_at: Optional[str] = Field(None, max_length=40)


class BelongingsIn(BaseModel):
    model_config = {"extra": "forbid"}
    items: list[BelongingIn] = Field(max_length=200)


@app.get("/api/me/belongings")
def my_belongings(u: dict = ME, s: Service = S):
    return s.accounts.belongings(u["user_id"])


@app.put("/api/me/belongings")
def set_my_belongings(body: BelongingsIn, u: dict = ME, s: Service = S):
    try:
        return s.accounts.set_belongings(u["user_id"], [i.model_dump(by_alias=True, exclude_none=True) for i in body.items])
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/auth/logout", status_code=204)
def logout(authorization: Optional[str] = Header(None), s: Service = S):
    tok = _bearer(authorization)
    if tok:
        s.accounts.logout(tok)


@app.get("/api/auth/me")
def me(u: dict = ME):
    return u


@app.get("/api/me/projects")
def my_projects(u: dict = ME, s: Service = S):
    return s.my_projects(u)


@app.get("/api/me/requests")
def my_requests(u: dict = ME, s: Service = S):
    return s.my_requests(u)


@app.get("/api/admin/technicians")
def admin_technicians(_: dict = ADMIN, s: Service = S):
    return s.accounts.technicians()


@app.patch("/api/admin/technicians/{uid}")
def admin_set_technician(uid: str, body: TechStatusIn, _: dict = ADMIN, s: Service = S):
    return s.accounts.set_technician_status(uid, body.status)


@app.post("/api/projects/{pid}/claim")
def claim_project(pid: str, body: ClaimIn, u: dict = ME, s: Service = S):
    return s.claim_project(pid, u, body.share_token)


@app.get("/api/projects/{pid}/saves")
def list_saves(pid: str, u: dict = ME, s: Service = S):
    return s.list_saves(pid, u)


@app.post("/api/projects/{pid}/saves", status_code=201)
def save_project(pid: str, body: SaveIn, u: dict = ME, s: Service = S):
    return s.save_snapshot(pid, u, body.kind, body.label, body.save_id)


@app.post("/api/projects/{pid}/saves/{sid}/restore")
def restore_save(pid: str, sid: str, u: dict = ME, s: Service = S):
    return s.restore_save(pid, sid, u)


@app.delete("/api/projects/{pid}/saves/{sid}", status_code=204)
def delete_save(pid: str, sid: str, u: dict = ME, s: Service = S):
    s.delete_save(pid, sid, u)


# ---------- 입력 모델 ----------
class RequestIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    contact: str = Field(min_length=1, max_length=50)
    address: str = Field(min_length=1, max_length=200)
    preferred_at: Optional[str] = None
    scope: Optional[str] = Field(default=None, max_length=40)
    note: Optional[str] = Field(default=None, max_length=500)


class VisitIn(BaseModel):
    """방문 스캔 신청. 필수: 이름·연락처·주소·희망 날짜·개인정보 동의. 선택: 시간대·스캔 범위·메모."""
    name: str = Field(min_length=1, max_length=50)
    contact: str = Field(min_length=1, max_length=50)
    address: str = Field(min_length=1, max_length=200)
    preferred_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    preferred_slot: Optional[Literal["am", "pm"]] = None
    scope: Optional[str] = Field(default=None, max_length=40)
    note: Optional[str] = Field(default=None, max_length=500)
    agree: Literal[True]


class VisitPatchIn(BaseModel):
    model_config = {"extra": "forbid"}
    technician_id: Optional[str] = Field(default=None, max_length=64)
    visit_at: Optional[str] = Field(default=None, max_length=16)
    status: Optional[Literal["canceled", "installed"]] = None
    report: Optional[str] = Field(default=None, max_length=1000)


class MeasureIn(BaseModel):
    length_m: Optional[float] = None
    height_m: Optional[float] = None
    depth_m: Optional[float] = None
    by: str = "technician"
    confirm: bool = False  # 스캔과 30% 넘게 다를 때 '이 벽이 맞다'고 한 번 더 누른 것


class SiteMeasureIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    w_mm: Optional[float] = Field(None, ge=50, le=30000, description="가전 자리 안쪽 폭 (줄자, mm)")
    h_mm: Optional[float] = Field(None, ge=50, le=30000, description="가전 자리 높이 (줄자, mm)")
    d_mm: Optional[float] = Field(None, ge=50, le=30000, description="벽감 깊이 (줄자, mm)")


class WallSiteIn(SiteMeasureIn):
    at: list[float] = Field(min_length=2, max_length=2, description="벽 앞 방 쪽 한 점 [x, z] (m)")


class ZoneIn(BaseModel):
    purpose: str = Field(pattern=r"^[a-z_]{2,30}$")
    polygon_m: list[tuple[float, float]] = Field(min_length=3, max_length=64)
    wall_ids: Optional[list[str]] = None
    name: Optional[str] = None
    replace_overlap: bool = False  # 겹친 기존 영역에서 그 자리를 떼고 남은 곳은 '기타'로 (직접 그린 영역)


class ZonePatch(BaseModel):
    purpose: Optional[str] = None
    polygon_m: Optional[list[tuple[float, float]]] = None
    wall_ids: Optional[list[str]] = None
    name: Optional[str] = None
    replace_overlap: bool = False  # 꼭짓점을 끌어 옆 영역을 덮으면 고친 영역이 그 자리를 차지


class StyleIn(BaseModel):
    prompt: Optional[str] = None
    palette: Optional[list[str]] = None
    materials: Optional[list[str]] = None
    zone_id: Optional[str] = None


class MaterialIn(BaseModel):
    target: str
    hex_color: str
    finish: Optional[str] = None
    wall_id: Optional[str] = None


class InstallationSurfaceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["countertop", "wall", "ceiling", "opening"]
    id: str = Field(min_length=1, max_length=100)


class MineIn(BaseModel):
    """내 짐을 놓을 때: 짐 번호와 이름 (core/accounts.py belongings)."""
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=40)


class PlaceIn(BaseModel):
    """zone_id를 주면 영역 안 자동 배치, center_xz를 주면 그 자리에 놓기."""
    model_config = {"extra": "forbid"}
    sku: str
    zone_id: Optional[str] = None
    center_xz: Optional[list[float]] = Field(None, min_length=2, max_length=2)
    yaw_rad: float = 0.0
    snap: bool = True
    color: Optional[str] = None
    size_m: Optional[list[float]] = Field(None, min_length=3, max_length=3, description="꾸미기 가구 크기 (m, 폭·높이·깊이)")
    base_m: Optional[float] = Field(None, ge=0, le=10, description="벽걸이 제품을 거는 높이 (바닥에서 밑면까지, m)")
    slot: bool = Field(True, description="빌트인을 가까운 장 줄에 끼워 넣기 (겹친 장은 칸을 내준다)")
    strict: bool = Field(False, strict=True)
    installation_surface: Optional[InstallationSurfaceIn] = None
    mine: Optional[MineIn] = None


class PoseIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: str
    center_xz: list[float] = Field(min_length=2, max_length=2)
    yaw_rad: float = 0.0
    snap: bool = True
    placement_id: Optional[str] = None
    cabinet_id: Optional[str] = None
    size_m: Optional[list[float]] = Field(None, min_length=3, max_length=3, description="꾸미기 가구 크기 (m, 폭·높이·깊이)")
    base_m: Optional[float] = Field(None, ge=0, le=10, description="벽걸이 제품을 거는 높이 (바닥에서 밑면까지, m)")
    slot: bool = Field(True, description="빌트인을 가까운 장 줄에 끼워 넣기 (겹친 장은 칸을 내준다)")
    strict: bool = Field(False, strict=True)
    installation_surface: Optional[InstallationSurfaceIn] = None


class MoveIn(BaseModel):
    model_config = {"extra": "forbid"}
    center_xz: Optional[list[float]] = Field(None, min_length=2, max_length=2)
    yaw_rad: Optional[float] = None
    snap: bool = True
    color: Optional[str] = None
    sku: Optional[str] = Field(None, description="같은 모델의 다른 색·재질 SKU")
    hex: Optional[str] = Field(None, pattern=r"^(#[0-9A-Fa-f]{6})?$", description="꾸미기 가구 색. 빈 글자면 원래 색으로")
    top_hex: Optional[str] = Field(None, pattern=r"^(#[0-9A-Fa-f]{6})?$", description="상판 색 (상판이 있는 가구만). 빈 글자면 원래 상판으로")
    part: Optional[str] = Field(None, pattern=r"^[a-z_]{1,20}$", description="색을 바꿀 부위 (상판 top, 다리 leg 등). 없으면 대표 색")
    size_m: Optional[list[float]] = Field(None, min_length=3, max_length=3, description="꾸미기 가구 크기 (m, 폭·높이·깊이)")
    base_m: Optional[float] = Field(None, ge=0, le=10, description="벽걸이 제품을 거는 높이 (바닥에서 밑면까지, m)")
    slot: bool = Field(True, description="빌트인을 가까운 장 줄에 끼워 넣기 (겹친 장은 칸을 내준다)")
    check: Literal["path", "end", "off"] = Field("path", description="옮기는 길 검사: path 경로 전체, end 도착 자리만(화면이 이미 경로를 본 경우), off 안 봄(되돌리기)")


class SiteIn(BaseModel):
    model_config = {"extra": "forbid"}
    north_deg: Optional[float] = None
    region: Optional[str] = None
    address: Optional[str] = Field(default=None, max_length=200)
    auto_north: bool = False


class RouterIn(BaseModel):
    model_config = {"extra": "forbid"}
    center_xz: list[float] = Field(min_length=2, max_length=2)
    band: str = "5"
    yaw_rad: float | None = None
    channel_mhz: Optional[Literal[20, 40, 80, 160]] = None  # 생략하면 전에 정한 값 그대로
    enclosure: Optional[Literal["open", "cabinet", "metal"]] = None


class WallMaterialIn(BaseModel):
    model_config = {"extra": "forbid"}
    material: Optional[str] = Field(default=None, max_length=40)  # null이면 추정값으로 되돌린다


class HiddenIn(BaseModel):
    hidden: bool = True


class ObjectPoseIn(BaseModel):
    model_config = {"extra": "forbid"}
    center_xz: list[float] = Field(..., min_length=2, max_length=2)
    yaw_rad: float = 0.0
    size_m: list[float] | None = Field(None, min_length=3, max_length=3, description="[폭, 높이, 깊이] m. 없으면 전에 바꾼 크기 그대로")
    check: Literal["path", "end"] = Field("path", description="path 경로 전체 검사, end 도착 자리만 (화면이 이미 경로를 본 경우)")


class HiddenManyIn(BaseModel):
    """object_ids가 없으면 스캔 가구 전부"""
    model_config = {"extra": "forbid"}
    hidden: bool = True
    object_ids: Optional[list[str]] = Field(None, max_length=500)


# ---------- 엔드포인트 ----------
@app.get("/api/health")
def health(s: Service = S):
    from worker.runner import blender_bin
    return {"ok": True, "blender": bool(blender_bin()), "catalog_size": len(s.catalog.products),
            "catalog_demo_only": sum(p.demo_only for p in s.catalog.products)}


@app.post("/api/requests", status_code=201)
def create_request(body: VisitIn, u: Optional[dict] = ME_OPT, s: Service = S):
    return s.create_request(body.name, body.contact, body.address, body.preferred_date, body.preferred_slot,
                            scope=body.scope, note=body.note, agree=body.agree, user=u)


@app.get("/api/requests")
def list_requests(u: dict = TECH, s: Service = S):
    """고객 이름·연락처·주소가 있어서 승인된 기사와 관리자만 본다. 기사는 내 배정과 안 맡은 신청만."""
    return s.list_requests(u)


@app.get("/api/requests/{rid}")
def get_visit_request(rid: str, k: Optional[str] = None, u: Optional[dict] = ME_OPT, s: Service = S):
    """신청한 사람만: 신청 때 받은 토큰(k)이나 신청한 계정 로그인."""
    return s.customer_request(rid, key=k, user=u)


@app.post("/api/requests/{rid}/cancel")
def cancel_visit_request(rid: str, k: Optional[str] = None, u: Optional[dict] = ME_OPT, s: Service = S):
    return s.cancel_request(rid, key=k, user=u)


@app.patch("/api/requests/{rid}")
def update_visit_request(rid: str, body: VisitPatchIn, u: dict = TECH, s: Service = S):
    """배정·방문 시간·취소. 관리자는 아무 기사나, 기사는 안 맡은 신청 맡기와 내 배정 시간 확정."""
    return s.update_request(rid, u, body.model_dump(exclude_unset=True))


@app.post("/api/projects", status_code=201)
async def upload_scan(file: UploadFile = File(...), info: Optional[UploadFile] = File(None), request_id: Optional[str] = Form(None),
                      scanned_by: str = Form("technician"), name: Optional[str] = Form(None),
                      job: Optional[str] = Form(None), u: Optional[dict] = ME_OPT, s: Service = S):
    """info: 룸스캔 정보 파일(RoomScan-housetwin.json). 선택이고, 없으면 USDZ만으로 만든다"""
    data = await _read_upload_limited(file, MAX_UPLOAD, "파일이 너무 큽니다")
    if not data:
        raise HTTPException(422, "빈 파일")
    extra = await _read_upload_limited(info, MAX_SIDECAR, "정보 파일이 너무 커요") if info is not None else None
    # 변환하는 동안에도 화면이 /api/progress로 단계를 물을 수 있게 따로 돌린다
    return await _with_progress(s, job, s.create_project_from_usdz, data, file.filename or "room.usdz",
                                request_id or None, scanned_by, user=u, name=name, info=extra or None)


async def _with_progress(s: Service, job: Optional[str], fn, *args, **kw):
    job = job_id(job)
    try:
        out = await run_in_threadpool(fn, *args, on_stage=lambda st: s.progress.set(job, st), **kw)
    except Exception:
        s.progress.set(job, "error")
        raise
    s.progress.set(job, "done")
    return out


@app.get("/api/progress/{job}")
def get_progress(job: str, s: Service = S):
    """3D로 만드는 중인 작업의 단계. 모르는 작업이면 stage가 null (아직 올리는 중일 수 있다)."""
    if not job_id(job):
        raise HTTPException(422, "작업 이름이 올바르지 않아요")
    return s.progress.get(job)


MAX_PLAN_UPLOAD = 20 * 1024 * 1024  # 도면 한 장. 이보다 크면 읽는 쪽에서 받지 않는다


@app.post("/api/projects/from-plan", status_code=201)
async def upload_plan_as_home(file: UploadFile = File(...), name: Optional[str] = Form(None),
                              job: Optional[str] = Form(None), u: Optional[dict] = ME_OPT, s: Service = S):
    """스캔 없이 도면만으로 집을 만든다."""
    data = await _read_upload_limited(file, MAX_PLAN_UPLOAD, "도면 파일이 너무 커요. 20MB 아래로 올려 주세요")
    if not data:
        raise HTTPException(422, "빈 파일")
    return await _with_progress(s, job, s.create_project_from_plan, data, file.filename or "floorplan.png", user=u, name=name)


@app.get("/api/projects")
def list_projects(u: Optional[dict] = ME_OPT, s: Service = S):
    return s.visible_projects(u)


@app.delete("/api/projects/{pid}", status_code=204)
def delete_project(pid: str, t: Optional[str] = None, x_share_token: Optional[str] = Header(None),
                   u: Optional[dict] = ME_OPT, s: Service = S):
    s.delete_project(pid, u, t or x_share_token)


@app.get("/api/projects/{pid}")
def get_project(pid: str, t: Optional[str] = None, x_share_token: Optional[str] = Header(None),
                u: Optional[dict] = ME_OPT, s: Service = S):
    """고객 링크 토큰은 이미 이 집에 들어올 수 있는 사람(링크를 가진 사람, 주인, 승인된 기사, 관리자)에게만 보인다.
    집 번호는 p_001, p_002…로 이어져서, 아무에게나 보이면 남의 집을 가져가거나 지울 수 있다.
    링크 토큰은 x-share-token 헤더나 ?t= 로 받는다."""
    tok = x_share_token or t
    p = s.project_view(pid, user=u, share_token=tok)
    has_link = bool(tok) and secrets.compare_digest(str(tok), str(p.get("share_token") or ""))
    mine = is_approved_tech(u) or (bool(u) and (u.get("role") == "admin"
                                               or u["user_id"] in (p.get("owner_id"), p.get("technician_id"))))
    if not (has_link or mine):
        p = {k: v for k, v in p.items() if k not in ("share_token", "customer_url")}
    return p


@app.get("/api/projects/{pid}/version")
def get_version(pid: str, s: Service = S):
    """웹이 폴링: 채팅(MCP)에서 상태가 바뀌면 version이 오른다."""
    return {"version": s.get_project(pid)["version"]}


@app.get("/api/projects/{pid}/room")
def get_room(pid: str, s: Service = S):
    got = s.get_room(pid)
    room = {**got.model_dump(), "outline": s.wall_outline(pid, got)}  # 웹 벽 옮기기 범위가 서버와 같은 테두리에서 멈추게
    # 붙박이장 앞면은 문·트인 곳이 아니다: 웹은 이 목록으로 벽 고치기·문 달기·걸어 보기를 하니 뺀다 (3D 벽 구멍은 glb에 그대로)
    # 가구가 드나드는 구멍이라는 것은 화면 충돌 계산도 알아야 한다 (빼기만 하면 막힌 벽이 돼 꺼낸 장이 다시 안 들어간다)
    room["closet_fronts"] = [o for o in room["openings"] if o.get("closet")]
    room["openings"] = [o for o in room["openings"] if not o.get("closet")]
    room["object_homes"] = s.object_homes(pid)
    return room


@app.get("/api/projects/{pid}/thumb.svg")
def home_thumb(pid: str, v: Optional[int] = None, s: Service = S):
    """카드 그림. 주소의 v(집 버전)가 바뀌면 새로 받으니 브라우저가 오래 들고 있어도 된다"""
    svg = s.home_thumb(pid)
    if svg is None:
        raise HTTPException(404, "그릴 것이 없음")
    return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "no-store" if v is None else "private, max-age=86400"})


@app.put("/api/projects/{pid}/walls/{wid}/measured")
def set_measured(pid: str, wid: str, body: MeasureIn, u: Optional[dict] = ME_OPT, s: Service = S):
    # '기사 실측'은 승인된 기사만 적을 수 있다 (기사 실측은 판정 여유를 더 좁게 쓴다)
    by = body.by if body.by != "technician" or is_approved_tech(u) else "customer"  # 관리자도 포함
    return s.set_measurement(pid, wid, body.length_m, body.height_m, body.depth_m, by, confirm=body.confirm)


@app.delete("/api/projects/{pid}/walls/{wid}/measured")
def clear_measured(pid: str, wid: str, s: Service = S):
    return s.clear_measurement(pid, wid)


@app.get("/api/projects/{pid}/placements/{plid}/site")
def get_site(pid: str, plid: str, s: Service = S):
    """놓은 가전 자리(벽감·벽 구간)의 지금 폭·높이·깊이와 잰 값"""
    return s.site_info(pid, plid)


@app.put("/api/projects/{pid}/placements/{plid}/site")
def set_site(pid: str, plid: str, body: SiteMeasureIn, s: Service = S):
    """줄자로 잰 자리 치수: 그 자리 벽만 옮기고 판정을 실측 기준으로 다시 한다"""
    return s.set_site_measure(pid, plid, body.w_mm, body.h_mm, body.d_mm)


@app.delete("/api/projects/{pid}/placements/{plid}/site")
def clear_site(pid: str, plid: str, s: Service = S):
    return s.clear_site_measure(pid, plid)


# 가전 없이 벽으로 고른 자리 (빈 벽감·벽 구간). x, y는 벽 앞 방 쪽 한 점 (어느 쪽이 방인지 정한다)
@app.get("/api/projects/{pid}/walls/{wid}/site")
def get_wall_site(pid: str, wid: str, x: float, y: float, s: Service = S):
    return s.site_info(pid, wall_id=wid, at=(x, y))


@app.put("/api/projects/{pid}/walls/{wid}/site")
def set_wall_site(pid: str, wid: str, body: WallSiteIn, s: Service = S):
    return s.set_site_measure(pid, None, body.w_mm, body.h_mm, body.d_mm, wall_id=wid, at=body.at)


@app.delete("/api/projects/{pid}/walls/{wid}/site")
def clear_wall_site(pid: str, wid: str, x: float, y: float, s: Service = S):
    return s.clear_site_measure(pid, wall_id=wid, at=(x, y))


@app.get("/api/projects/{pid}/zones")
def list_zones(pid: str, s: Service = S):
    return s.list_zones(pid)


@app.post("/api/projects/{pid}/zones", status_code=201)
def create_zone(pid: str, body: ZoneIn, s: Service = S):
    return s.create_zone(pid, body.purpose, body.polygon_m, body.wall_ids, body.name, body.replace_overlap)


@app.post("/api/projects/{pid}/zones/tidy")
def tidy_zones(pid: str, s: Service = S):
    return s.tidy_zone_overlaps(pid)


@app.post("/api/projects/{pid}/zone-clips/{key}/undo")
def undo_zone_clip(pid: str, key: str, s: Service = S):
    s.undo_zone_clip(pid, key)
    return {"ok": True}


@app.post("/api/projects/{pid}/zones/from-rooms")
def zones_from_rooms(pid: str, s: Service = S):
    return {"zones": s.zones_from_rooms(pid)}


@app.patch("/api/projects/{pid}/zones/{zid}")
def patch_zone(pid: str, zid: str, body: ZonePatch, s: Service = S):
    return s.update_zone(pid, zid, **body.model_dump())


@app.delete("/api/projects/{pid}/zones/{zid}", status_code=204)
def delete_zone(pid: str, zid: str, s: Service = S):
    s.delete_zone(pid, zid)


@app.post("/api/projects/{pid}/zones/{zid}/undo-create")
def undo_create_zone(pid: str, zid: str, s: Service = S):
    s.undo_create_zone(pid, zid)
    return {"ok": True}


@app.post("/api/projects/{pid}/zones/{zid}/restore")
def restore_zone(pid: str, zid: str, s: Service = S):
    return s.restore_zone(pid, zid)


@app.put("/api/projects/{pid}/style")
def set_style(pid: str, body: StyleIn, s: Service = S):
    return s.set_style(pid, body.prompt, body.palette, body.materials, body.zone_id)


class FinishIn(BaseModel):
    finish_id: str = Field(min_length=1, max_length=64)
    tone: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    room_id: Optional[str] = Field(default=None, max_length=32)
    remember: bool = False  # 되돌리기 한 번에 칠하기 전으로 (asm_history)


class AiStyleIn(BaseModel):
    prompt: str = Field(max_length=500)
    zone_id: Optional[str] = None
    apply_finishes: bool = True


@app.get("/api/finishes")
def finishes(s: Service = S):
    return {"finishes": [f.model_dump() for f in s.finishes]}


@app.post("/api/projects/{pid}/finishes")
def apply_finish(pid: str, body: FinishIn, s: Service = S):
    return s.apply_finish(pid, body.finish_id, body.tone, body.room_id, body.remember)


@app.get("/api/projects/{pid}/rooms")
def list_rooms(pid: str, s: Service = S):
    return s.rooms(pid)


@app.post("/api/projects/{pid}/style/ai")
def ai_style(pid: str, body: AiStyleIn, s: Service = S):
    return s.ai_style(pid, body.prompt, body.zone_id, body.apply_finishes)


class CombosIn(BaseModel):
    categories: list[str] = Field(default_factory=list, max_length=6)
    budget: Optional[int] = Field(default=None, ge=100_000, le=100_000_000)
    prompt: str = Field(default="", max_length=500)
    zone_id: Optional[str] = None


@app.post("/api/projects/{pid}/combos")
def make_combos(pid: str, body: CombosIn, s: Service = S):
    return s.make_combos(pid, body.categories, body.budget, body.prompt, body.zone_id)


class LifeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    people: Optional[int] = Field(None, ge=1, le=12)
    baby: bool = False
    lots_of_food: bool = False
    kimchi: Optional[Literal["none", "small", "lots"]] = None
    dual_income: bool = False
    pet: bool = False


class DesignZoneIn(BaseModel):
    model_config = {"extra": "forbid"}
    zone_id: str = Field(min_length=1, max_length=40)
    name: Optional[str] = Field(None, max_length=100)
    purpose: Optional[str] = Field(None, max_length=40)


class NeedPrefsIn(BaseModel):
    model_config = {"extra":"forbid"}
    cooktop_kind: Optional[Literal["induction", "electric_range", "radiant", "cooktop"]] = None
    burners_min: Optional[int] = Field(None,ge=1,le=8)
    burners: Optional[int] = Field(None,ge=1,le=8)
    place_settings: Optional[int] = Field(None,ge=1,le=20)
    capacity: Optional[Literal["large","small"]] = None
    color: Optional[str] = Field(None,max_length=40)
    strict: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list,max_length=24)


CatalogCategory = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")]


class NeedDimensionIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: Literal["body", "space", "cutout"]
    axis: Literal["w", "h", "d"]
    max_mm: float = Field(gt=0, le=100000, allow_inf_nan=False)


class NeedsIn(BaseModel):
    """하우니 대화·왼쪽 패널이 같이 쓰는 가전 조건 (core/appliance_needs.py merge_needs와 같은 모양)."""
    model_config = {"extra":"forbid"}
    wanted: list[CatalogCategory] = Field(default_factory=list,max_length=64)
    owned: list[CatalogCategory] = Field(default_factory=list,max_length=64)
    excluded: list[CatalogCategory] = Field(default_factory=list,max_length=64)
    query: Optional[str] = Field(None,max_length=160)
    quantities: dict[CatalogCategory, Annotated[int, Field(ge=1,le=20)]] = Field(default_factory=dict,max_length=64)
    unit_caps: dict[CatalogCategory, Annotated[int, Field(ge=1,le=1_000_000_000)]] = Field(default_factory=dict,max_length=64)
    dimensions: dict[Annotated[str, Field(min_length=1,max_length=64,pattern=r"^(?:\*|[a-z][a-z0-9_]*)$")], Annotated[list[NeedDimensionIn], Field(max_length=9)]] = Field(default_factory=dict,max_length=64)
    budget_krw: Optional[int] = Field(None,ge=1,le=1_000_000_000)
    budget_scope: Optional[Literal["each","total"]] = None
    sort: Optional[Literal["price_asc","price_desc","size_asc","size_desc"]] = None
    prefs: NeedPrefsIn = Field(default_factory=NeedPrefsIn)
    caps: dict[CatalogCategory, Annotated[int, Field(ge=1, le=1_000_000_000)]] = Field(default_factory=dict, max_length=64)  # 품목 하나에 건 예산


class DesignDraftIn(BaseModel):
    """하우니와 설계하기: 왼쪽 설계 패널의 지금 초안 요약 (하우니가 아는 것을 다시 묻지 않게). 저장하지 않는다."""
    model_config = {"extra": "forbid"}
    area_first: bool = False
    zone_picker_3d: bool = False
    guided_kitchen: bool = False
    furniture_review_started: bool = False
    guide_survey: bool = False
    guide_budget_done: bool = False
    appliance_picker_open: bool = False
    guide_fit: Optional[Literal["cabinet","cutout"]] = None
    guide_fit_done: bool = False
    people_count: Optional[int] = Field(None, ge=1, le=12, strict=True)
    zone_id: Optional[str] = Field(None, max_length=40)
    zone_name: Optional[str] = Field(None, max_length=100)
    zone_purpose: Optional[str] = Field(None, max_length=40)
    zones: list[DesignZoneIn] = Field(default_factory=list, max_length=100)
    no_appliances: bool = False
    appliance_mode: Optional[Literal["recommend", "manual", "keep", "buy", "none"]] = None
    needs_wall: bool = False
    interests: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=20)
    scope: Optional[Literal["kitchen", "wall", "space"]] = None
    skus: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)
    displayed_skus: list[Annotated[str, Field(min_length=1,max_length=80)]] = Field(default_factory=list,max_length=80)
    viewed_skus: list[Annotated[str, Field(min_length=1,max_length=80)]] = Field(default_factory=list,max_length=80)
    preserve_finishes: list[Literal["countertop","wall","floor","cabinet"]] = Field(default_factory=list,max_length=4)
    existing: int = Field(0, ge=0, le=50)  # 설계에 쓰기로 고른 이미 놓은 가전 수
    categories: list[CatalogCategory] = Field(default_factory=list, max_length=64)
    construction: Optional[Literal["keep", "furniture", "utilities"]] = None
    priority: Optional[Literal["storage", "flow"]] = None
    finish: list[Annotated[str, Field(max_length=20)]] = Field(default_factory=list, max_length=6)
    skipped: list[Literal["scope", "zone", "interests", "appliances", "construction", "priority", "finish"]] = Field(default_factory=list, max_length=7)
    asked: Optional[Literal["scope", "zone", "interests", "appliances", "appliance_selection", "budget_scope", "construction", "priority",
                            "finish", "finish_profiles"]] = None
    needs: Optional[NeedsIn] = None  # 대화로 모은 가전 조건 (추천 패널과 같은 것)


class PhotoConfirmationIn(BaseModel):
    model_config = {"extra": "forbid"}
    token: str = Field(min_length=1, max_length=16_000)
    target_id: str = Field(min_length=1, max_length=120)


class ExistingDesignTextIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=80)
    mode: Literal["keep", "move"]


class DesignTextIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    previous_turn: Optional[str] = Field(None, min_length=1, max_length=64)
    existing: list[ExistingDesignTextIn] = Field(default_factory=list, max_length=50)


class CabAnswersIn(BaseModel):
    """하우니와 짜는 맞춤장의 답 (core/service_cabagent.py)"""
    model_config = {"extra": "ignore"}
    apps: list[str] = Field(default_factory=list, max_length=3)  # 장에 넣을 모델 SKU
    fill: Optional[str] = Field(None, max_length=20)  # 남은 벽 채우기 (tall·base_wall·base·none·wardrobe…)
    finish: Optional[str] = Field(None, max_length=40)  # 문 색 (맞춤장 패널 id)
    at: Optional[Literal["left", "right"]] = None  # 가전 칸을 붙일 끝


class CabSessionIn(BaseModel):
    """하우니와 짜는 중인 맞춤장. 화면이 받은 cab를 그대로 돌려보낸다 (모르는 값은 버림)"""
    model_config = {"extra": "ignore"}
    wall_id: str = Field(max_length=40)
    toward_xz: Optional[tuple[float, float]] = None
    label: str = Field("", max_length=80)
    prompt: str = Field("", max_length=500)
    answers: CabAnswersIn = Field(default_factory=CabAnswersIn)


class MainChatDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    zone_id: str = Field(min_length=1, max_length=40)
    active: bool = False
    skus: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=20)
    existing_ids: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=50)
    appliances_confirmed: bool = False
    furniture_review_started: bool = False
    furniture_review_step: Optional[Literal["furniture", "construction", "finish"]] = None
    construction: Optional[Literal["keep", "furniture", "utilities"]] = None
    priority: Optional[Literal["storage", "flow"]] = None
    finish: list[Annotated[str, Field(max_length=20)]] = Field(default_factory=list, max_length=6)
    no_appliances: bool = False


class MainChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drafts: list[MainChatDraftIn] = Field(default_factory=list, max_length=40)
    previous_turn: Optional[str] = Field(None, min_length=1, max_length=64)
    focus_hash: Optional[str] = Field(None, pattern=r"^[0-9a-f]{4,8}$")


class AssistIn(BaseModel):
    prompt: str = Field("", max_length=500)
    image: Optional[str] = Field(None, max_length=7_500_000)  # 하우니에 붙인 사진 (data URL, 5MB 안). 저장하지 않는다
    # 생활 이야기로 고른 가전으로 이어서 배치 추천할 때
    categories: Optional[list[Literal["refrigerator", "kimchi_refrigerator", "washer", "washer_dryer", "dishwasher",
                                      "air_purifier", "dryer"]]] = Field(None, max_length=6)
    life: Optional[LifeIn] = None  # 그때 읽은 생활 사실 (용량 범위를 조합에서도 지키려고)
    budget: Optional[int] = Field(None, ge=100_000, le=100_000_000)  # 생활에 맞는 가전을 고를 때 지킬 LG 가전 합계
    kitchen_active: bool = False  # 하우니 주방 만들기 카드가 열려 있음 (모델 고르는 말만 그 카드로 보낸다)
    design: Optional[DesignDraftIn] = None  # 하우니와 설계하기 모드: 말을 초안 조건으로만 바꾼다 (집은 그대로)
    design_text: Optional[DesignTextIn] = None
    main_chat: Optional[MainChatIn] = None
    photo_confirmation: Optional[PhotoConfirmationIn] = None
    clear_scene_version: Optional[int] = Field(None, ge=0)
    aim_at: Optional[dict[str, tuple[float, float]]] = Field(None, max_length=8)  # {#번호: 포인터로 누른 점 [x, z]}
    cab: Optional[CabSessionIn] = None  # 하우니와 짜는 중인 맞춤장 (이어서 고치는 말)


class ScopeIn(BaseModel):
    prompt: str = Field(default="", max_length=2000)


@app.post("/api/hauni/scope")
def hauni_scope(body: ScopeIn):
    """하우니에게 한 말이 범위 밖(서버·키·다른 고객 정보·집과 상관없는 말)인지 규칙으로만 본다. 집은 안 바뀐다"""
    from core.hauni_scope import check
    blocked = check(body.prompt)
    return {"ok": False, **blocked} if blocked else {
        "ok": True, "design_text_enabled": design_text_enabled(),
        **({"guided_clear": True} if guided_appliance_clear_request(body.prompt) else {}),
    }


@app.post("/api/projects/{pid}/assist")
def assist(pid: str, body: AssistIn, s: Service = S):
    if (body.main_chat is not None and body.design is None
            and body.photo_confirmation is None and body.categories is None and body.clear_scene_version is None):
        return s.main_chat_turn(pid, body.prompt, body.main_chat.model_dump(), image=body.image)
    if (body.design_text is not None and body.design is not None and body.design.area_first and not body.design.guided_kitchen
            and body.image is None and body.photo_confirmation is None):
        if body.categories is None and guided_appliance_clear_request(body.prompt):
            reply = s.main_chat_turn(pid, body.prompt, {}, guided_clear={"zone_id": body.design.zone_id})
            return {**reply, "guided_clear": True}
        if design_text_enabled():
            return s.design_text_turn(pid, body.prompt, body.design.model_dump(), body.design_text.model_dump())
    return s.assist(pid, body.prompt, body.image, body.categories, body.life.model_dump() if body.life else None, body.budget,
                    kitchen_active=body.kitchen_active, design=body.design.model_dump() if body.design else None,
                    photo_confirmation=body.photo_confirmation.model_dump() if body.photo_confirmation else None,
                    clear_scene_version=body.clear_scene_version,
                    aim_at={k[:8]: list(v) for k, v in body.aim_at.items()} if body.aim_at else None,
                    cab=body.cab.model_dump() if body.cab else None)


class CabPlanIn(BaseModel):
    model_config = {"extra": "forbid"}
    wall_id: str = Field(max_length=40)
    toward_xz: Optional[tuple[float, float]] = None
    answers: CabAnswersIn = Field(default_factory=CabAnswersIn)


@app.post("/api/projects/{pid}/agent-cabinet")
def agent_cabinet(pid: str, body: CabPlanIn, s: Service = S):
    """하우니가 고른 답으로 맞춤장 안 계산 (저장 안 함, 화면이 맞춤장 편집기에 띄운다)"""
    return s.cab_plan(pid, body.wall_id, body.toward_xz, body.answers.model_dump())


class DesignTextProposalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=64)


@app.post("/api/projects/{pid}/assist/main/apply")
def main_chat_apply(pid: str, body: DesignTextProposalIn, s: Service = S):
    return s.main_chat_apply(pid, body.token)


@app.post("/api/projects/{pid}/design/text/preview")
def design_text_preview(pid: str, body: DesignTextProposalIn, s: Service = S):
    return s.design_text_proposal(pid, body.token, apply=False)


@app.post("/api/projects/{pid}/design/text/apply")
def design_text_apply(pid: str, body: DesignTextProposalIn, s: Service = S):
    return s.design_text_proposal(pid, body.token, apply=True)


class SpaceDesignIn(BaseModel):
    model_config = {"extra": "forbid"}
    space: Literal["kitchen"] = "kitchen"
    wall_id: str = Field(max_length=40)
    style: str = Field(max_length=30)
    clear: bool = False  # 고른 벽 앞 가구·가전을 치우고
    fill: bool = False   # 가전 칸에 추천 가전까지 (아니면 비워 둔다)


@app.post("/api/projects/{pid}/space-design")
def space_design(pid: str, body: SpaceDesignIn, s: Service = S):
    """하우니로 공간 꾸미기: 치우기 + 스타일 장·마감 + 가전 칸 (되돌리기 한 번). 못 꾸미면 ok=false, 아무것도 안 바뀜"""
    return s.space_design(pid, body.model_dump())


class DesignApplyIn(BaseModel):
    confirm: bool = False  # 직접 놓은 장을 바꾸게 되면 한 번 묻고, 고객이 '바꾸기'를 누르면 true


class AreaFinishIn(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=80)
    tone: Optional[str] = Field(None, max_length=7)


class AreaFinishesIn(BaseModel):
    model_config = {"extra": "forbid"}
    wall: Optional[AreaFinishIn] = None
    floor: Optional[AreaFinishIn] = None


class ProfileFinishIdsIn(BaseModel):
    base_front_id: Optional[str] = Field(None, min_length=1, max_length=40)
    base_top_id: Optional[str] = Field(None, min_length=1, max_length=40)
    island_front_id: Optional[str] = Field(None, min_length=1, max_length=40)
    island_top_id: Optional[str] = Field(None, min_length=1, max_length=40)
    photo_finish_samples: Optional[list[CabinetPhotoSample]] = Field(None, max_length=10)


class AreaDesignIn(ProfileFinishIdsIn):
    model_config = {"extra": "forbid"}
    generated_design: Optional[GeneratedDesign] = None
    zone_id: str = Field(min_length=1, max_length=40)
    action: Literal["tv_storage", "finishes", "cabinet_finishes"]
    reference_id: Optional[str] = Field(None, max_length=64)
    finishes: Optional[AreaFinishesIn] = None
    photo_materials: Optional[Materials] = None
    photo_floor_kind: Optional[Literal["wood", "tile", "unknown"]] = None
    photo_changes_token: Optional[str] = Field(None, min_length=1, max_length=16_000)
    design_profile_id: Optional[str] = Field(None, min_length=1, max_length=64)
    preserve_finishes: Optional[list[Literal["countertop", "wall", "floor", "cabinet"]]] = Field(None, max_length=4)
    expected_fingerprint: Optional[str] = Field(None, min_length=1, max_length=64)


class AreaDesignApplyIn(AreaDesignIn):
    expected_fingerprint: str = Field(min_length=1, max_length=64)


@app.post("/api/projects/{pid}/design/area/preview")
def area_design_preview(pid: str, body: AreaDesignIn, s: Service = S):
    return s.area_design(pid, body.model_dump(exclude_none=True), commit=False)


@app.post("/api/projects/{pid}/design/area/apply")
def area_design_apply(pid: str, body: AreaDesignApplyIn, s: Service = S):
    return s.area_design(pid, body.model_dump(exclude_none=True), commit=True)


class FurnitureOpIn(BaseModel):
    model_config = {"extra": "ignore"}  # 제안 카드의 설명 칸(label, why 등)은 받아도 쓰지 않는다
    op: Literal["hide", "remove", "add", "light"]
    object_id: Optional[str] = Field(None, max_length=80)
    placement_id: Optional[str] = Field(None, max_length=80)
    sku: Optional[str] = Field(None, max_length=120)
    model: Optional[str] = Field(None, max_length=40)
    center_xz: Optional[list[float]] = Field(None, min_length=2, max_length=2)
    yaw_rad: Optional[float] = None
    expect: Optional[dict] = None


class FurnitureStyleIn(BaseModel):
    model_config = {"extra": "forbid"}
    zone_id: str = Field(min_length=1, max_length=40)
    ops: list[FurnitureOpIn] = Field(min_length=1, max_length=24)


@app.post("/api/projects/{pid}/design/furniture/preview")
def furniture_style_preview(pid: str, body: FurnitureStyleIn, s: Service = S):
    """하우니 가구 제안 미리 보기: 저장하지 않고 바뀐 장면만 돌려준다 (core/service_furniture_style.py)."""
    return s.furniture_style_preview(pid, body.zone_id, [o.model_dump(exclude_none=True) for o in body.ops])


@app.post("/api/projects/{pid}/design/furniture/apply")
def furniture_style_apply(pid: str, body: FurnitureStyleIn, s: Service = S):
    """'이 안 적용': 최신 장면으로 다시 확인하고 저장. 되돌리기 한 번(/assembly/undo)에 모두 돌아간다."""
    return s.furniture_style_apply(pid, body.zone_id, [o.model_dump(exclude_none=True) for o in body.ops])


class DesignStyleIn(BaseModel):
    # 스타일만, 사진만(그 사진의 첫 스타일), 또는 둘 다
    style: Optional[Literal["french_classic", "nordic", "mediterranean", "modern", "minimal", "natural", "white", "dark", "hotel",
                            "vintage"]] = None
    reference_id: Optional[str] = Field(None, max_length=64)


@app.get("/api/projects/{pid}/design")
def design_get(pid: str, s: Service = S):
    return s.design(pid)


@app.post("/api/projects/{pid}/design/plans/{plan_id}/preview")
def design_preview(pid: str, plan_id: str = Path(max_length=40), s: Service = S):
    return s.design_preview(pid, plan_id)


@app.post("/api/projects/{pid}/design/plans/{plan_id}/apply")
def design_apply(pid: str, body: DesignApplyIn, plan_id: str = Path(max_length=40), s: Service = S):
    return s.design_apply(pid, plan_id, body.confirm)


class DesignEditIn(BaseModel):
    edit_id: str = Field(max_length=40)
    ops: Optional[list[int]] = Field(None, max_length=20)  # '하나씩 고르기'로 고른 바뀌는 것 번호. 없으면 모두


@app.post("/api/projects/{pid}/design/edit/apply")
def design_edit_apply(pid: str, body: DesignEditIn, s: Service = S):
    return s.design_edit_apply(pid, body.edit_id, body.ops)


@app.put("/api/projects/{pid}/design/style")
def design_style(pid: str, body: DesignStyleIn, s: Service = S):
    return s.set_design_style(pid, body.style, body.reference_id)


@app.delete("/api/projects/{pid}/combos/applied")
def clear_combo(pid: str, s: Service = S):
    return s.clear_combo(pid)


@app.post("/api/projects/{pid}/combos/{combo_id}/apply")
def apply_combo(pid: str, combo_id: str, s: Service = S):
    return s.apply_combo(pid, combo_id)


@app.get("/api/projects/{pid}/addons")
def addons(pid: str, s: Service = S):
    return s.addons(pid)


@app.post("/api/projects/{pid}/addons/{addon_id}/apply")
def apply_addon(pid: str, addon_id: str, s: Service = S):
    return s.apply_addon(pid, addon_id)


@app.post("/api/projects/{pid}/materials")
def apply_material(pid: str, body: MaterialIn, s: Service = S):
    return s.apply_material(pid, body.target, body.hex_color, body.finish, body.wall_id)


@app.post("/api/projects/{pid}/placements")
def place(pid: str, body: PlaceIn, s: Service = S):
    if body.center_xz is not None:
        exact = {"strict": True, "installation_surface": body.installation_surface.model_dump() if body.installation_surface else None} if body.strict else {}
        return s.place_at(pid, body.sku, body.center_xz, body.yaw_rad, body.snap, body.color, size_m=body.size_m, base_m=body.base_m, slot=body.slot,
                          mine=body.mine.model_dump() if body.mine else None, **exact)
    if body.strict:
        raise HTTPException(422, "확정할 위치를 먼저 선택해 주세요")
    if body.zone_id is None:
        raise HTTPException(422, "zone_id 또는 center_xz가 필요합니다")
    return s.place_product(pid, body.zone_id, body.sku, body.color)


class AutoPlaceIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: str
    color: Optional[str] = None
    size_m: Optional[list[float]] = Field(None, min_length=3, max_length=3, description="꾸미기 가구 크기 (m, 폭·높이·깊이)")
    mine: Optional[MineIn] = None


@app.post("/api/projects/{pid}/auto-place")
def auto_place(pid: str, body: AutoPlaceIn, s: Service = S):
    return s.auto_place(pid, body.sku, body.color, body.size_m, mine=body.mine.model_dump() if body.mine else None)


@app.post("/api/projects/{pid}/auto-spot")
def auto_spot(pid: str, body: AutoPlaceIn, s: Service = S):
    """배치하기 미리 보기 자리: auto-place가 놓을 자리를 저장 없이."""
    return s.auto_spot(pid, body.sku, body.size_m)


class AgentSpotsIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: str
    replace: list[str] = Field(default_factory=list, max_length=20)


@app.post("/api/projects/{pid}/agent-spots")
def agent_spots(pid: str, body: AgentSpotsIn, s: Service = S):
    """하우니가 직접 놓을 때 고를 자리(영역마다 하나)와 색. 저장하지 않는다."""
    return s.agent_spots(pid, body.sku, body.replace)


class AlignSpotIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: str
    center_xz: list[float] = Field(min_length=2, max_length=2)
    yaw_rad: float
    size_m: Optional[list[float]] = Field(None, min_length=3, max_length=3, description="꾸미기 가구 크기 (m, 폭·높이·깊이)")


@app.post("/api/projects/{pid}/align-spot")
def align_spot(pid: str, body: AlignSpotIn, s: Service = S):
    """배치 미리보기의 '벽에 붙이기': 놓인 제품의 벽에 붙이기와 같은 자리를 저장 없이."""
    return s.align_spot(pid, body.sku, body.center_xz, body.yaw_rad, body.size_m)


@app.post("/api/projects/{pid}/placements/{plid}/copy")
def copy_placement(pid: str, plid: str, s: Service = S):
    return s.copy_placement(pid, plid)


@app.get("/api/decor")
def decor_list():
    """공간 꾸미기 라이브러리 (일반 가구·수납·소품·가벽, 모양만)."""
    return {"items": decor_items()}


# ---- 빌트인 주방 맞춤장 (docs/specs/builtin-kitchen.md) ----
CabKind = Literal["fridge", "appliance_tall", "dishwasher", "sink", "drawer", "base", "wall", "pantry", "tall", "glass_wall", "glass_tall", "low", "low_wall",
                  "corner", "island_storage", "tvwall", "oven_tall", "cooktop_base", "hood_cab", "counter", "filler", "end_panel"]
Mm = Annotated[float, Field(ge=0, le=4000)]


class MmBox(BaseModel):
    model_config = {"extra": "forbid"}
    w: Optional[Mm] = None
    h: Optional[Mm] = None
    d: Optional[Mm] = None


class InnerCell(BaseModel):
    model_config = {"extra": "forbid"}
    mm: Optional[Mm] = Field(None, description="칸 치수. 없으면 남는 만큼 똑같이")
    d: Optional[Mm] = Field(None, description="칸 깊이 (앞에서부터). 없으면 끝까지")


class InnerLine(BaseModel):
    model_config = {"extra": "forbid"}
    mm: Optional[Mm] = None
    cells: list[InnerCell] = Field(min_length=1, max_length=9)


class CabParts(BaseModel):
    model_config = {"extra": "forbid"}
    side_l: Optional[Mm] = None
    side_r: Optional[Mm] = None
    back: Optional[Mm] = None
    counter: Optional[Mm] = None
    filler_l: Optional[Mm] = None
    filler_r: Optional[Mm] = None
    end_l: Optional[Mm] = None
    end_r: Optional[Mm] = None
    upper_h: Optional[Mm] = None
    toe_kick: Optional[Mm] = None
    toe_recess: Optional[Mm] = None
    shelves: Optional[int] = Field(None, ge=0, le=8)
    drawers: Optional[int] = Field(None, ge=0, le=6)
    doors: Optional[int] = Field(None, ge=0, le=4)
    kick_across: Optional[bool] = None
    bowl: Optional[bool] = None
    style: Optional[Literal["door", "drawer", "open", "pullout", "flap", "homecafe", "niche", "hanger", "hanger2", "shoe", "rail", "rail2"]] = None
    hinge: Optional[Literal["l", "r"]] = None
    niche_y: Optional[Mm] = None
    niche_h: Optional[Mm] = None
    niche_dividers: Optional[int] = Field(None, ge=0, le=4)
    display: Optional[bool] = None
    internal_light: Optional[bool] = None
    door_profile: Optional[Literal["flat", "shaker"]] = None
    frame_w: Optional[Mm] = None
    hood_style: Optional[Literal["hidden", "chimney"]] = None
    leg_b: Optional[Mm] = None
    corner: Optional[Literal["l", "r"]] = None
    door_leg: Optional[Literal["a", "b"]] = None
    overhang: Optional[Mm] = None
    storage: Optional[Literal["front", "back", "both"]] = None
    attach_wall: Optional[bool] = None
    side_w: Optional[Mm] = None
    media_h: Optional[Mm] = None
    cable: Optional[bool] = None
    vent: Optional[Mm] = None
    cutout_w: Optional[Mm] = None
    cutout_d: Optional[Mm] = None
    inner: Optional[dict[Annotated[str, Field(max_length=8)], Annotated[list[InnerLine], Field(min_length=1, max_length=6)]]] = Field(
        None, max_length=4, description="안쪽 칸 나누기. {}이면 기본 칸으로")


FinishId = Annotated[str, Field(pattern=r"^[a-z_]{2,30}$")]


class CabFinish(BaseModel):
    model_config = {"extra": "forbid"}
    front: Optional[FinishId] = None
    body: Optional[FinishId] = None
    top: Optional[FinishId] = None
    handle: Optional[FinishId] = None


def _clean(m: Optional[BaseModel]) -> Optional[dict]:
    return None if m is None else m.model_dump(exclude_none=True)


class CabinetIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: CabKind
    mode: Literal["new", "existing"] = "new"
    sku: Optional[str] = Field(None, max_length=40, description="넣을 LG 가전 (냉장고장·식기세척기 자리)")
    center_xz: Optional[list[float]] = Field(None, min_length=2, max_length=2, description="없으면 알맞은 자리에")
    yaw_rad: float = 0.0
    outer_mm: Optional[MmBox] = None
    measured_mm: Optional[MmBox] = Field(None, description="기존 장 안쪽 실측값 (mm)")
    parts: Optional[CabParts] = None
    finish: Optional[CabFinish] = None
    glass: Optional[Literal["clear", "bronze", "smoke", "ribbed"]] = None
    snap: bool = Field(True, description="false면 center_xz 그대로 (화면에서 벽에 붙여 둔 자리)")
    base_mm: Optional[Mm] = Field(None, description="거는 장(상부장 등)의 밑면 높이. 정면도에서 높이를 정해 놓을 때")
    join: Optional[str] = Field(None, max_length=40, description="이 장이 든 세트(그룹)에 같이 넣기 (맞춤장 id)")


class CabinetPatch(BaseModel):
    model_config = {"extra": "forbid"}
    mode: Optional[Literal["new", "existing"]] = None
    outer_mm: Optional[MmBox] = None
    measured_mm: Optional[MmBox] = None
    parts: Optional[CabParts] = None
    finish: Optional[CabFinish] = None
    glass: Optional[Literal["clear", "bronze", "smoke", "ribbed"]] = None
    base_mm: Optional[Mm] = None
    center_xz: Optional[tuple[float, float]] = Field(None, description="3D에서 장 끝을 끌어 늘일 때 새 가운데 (m). 잡지 않은 끝은 그대로")
    inside_mm: Optional[MmBox] = Field(None, description="새 장의 안쪽(가전 칸) 폭·높이·깊이. 겉 크기는 판재만큼 따라간다")


class CabApplianceIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: Optional[str] = Field(None, max_length=40, description="없으면 가전을 뺀다")
    resize: bool = Field(False, description="새 장 설계에서 이 모델의 공식 권장 안쪽 치수로 다시 맞추기")


class CabAddonIn(BaseModel):
    model_config = {"extra": "forbid"}
    addon: str = Field(max_length=40, description="추가 부품 id (GET /api/cabinet/addons)")
    on: bool = Field(True, description="False면 뗀다")
    mirror: bool = Field(False, description="좌우를 뒤집어 붙인다")


class CabFinishAll(BaseModel):
    model_config = {"extra": "forbid"}
    ids: list[str] = Field(min_length=1, max_length=50)
    part: Literal["front", "body", "top", "handle", "glass"]
    finish: FinishId


@app.get("/api/cabinet/kinds")
def cabinet_kinds(s: Service = S):
    return s.cabinet_kinds()


@app.post("/api/projects/{pid}/cabinets")
def add_cabinet(pid: str, body: CabinetIn, s: Service = S):
    measured = body.measured_mm.model_dump() if body.measured_mm else None
    return s.add_cabinet(pid, body.kind, body.mode, body.sku, body.center_xz, body.yaw_rad, _clean(body.outer_mm), measured,
                         _clean(body.parts), _clean(body.finish), body.glass, snap=body.snap, base_mm=body.base_mm, join=body.join)


class CabBesideIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: CabKind
    side: Literal[-1, 1] = Field(1, description="붙일 쪽: 1 오른쪽, -1 왼쪽 (장 정면에서 볼 때)")
    parts: Optional[CabParts] = Field(None, description="부재·구성. 문 없는 오픈 칸은 {style: open}")
    sku: Optional[str] = Field(None, max_length=40, description="가전 장에 넣을 제품. 그 제품 설치 규격 크기로 만든다")


@app.post("/api/projects/{pid}/cabinets/{plid}/beside")
def cabinet_beside(pid: str, plid: str, body: CabBesideIn, s: Service = S):
    return s.add_cabinet_beside(pid, plid, body.kind, body.side, _clean(body.parts), body.sku)


class CabEvenIn(BaseModel):
    ids: list[str] = Field(..., min_length=2, max_length=40, description="맞출 맞춤장 id들")
    what: Literal["w", "h", "d"] = Field(..., description="w: 사이를 같은 너비로 채우기, h: 낮은 장은 높이를, 거는 장은 위 끝을 가장 높은 장에, d: 깊이를 가장 깊은 장에 (앞면 한 줄)")


@app.post("/api/projects/{pid}/cabinets/even")
def cabinets_even(pid: str, body: CabEvenIn, s: Service = S):
    return s.even_cabinets(pid, body.ids, body.what)


@app.patch("/api/projects/{pid}/cabinets/{plid}")
def patch_cabinet(pid: str, plid: str, body: CabinetPatch, s: Service = S):
    patch = {"mode": body.mode, "outer_mm": _clean(body.outer_mm), "parts": _clean(body.parts), "finish": _clean(body.finish),
             "glass": body.glass, "base_mm": body.base_mm, "center_xz": list(body.center_xz) if body.center_xz else None,
             "inside_mm": body.inside_mm.model_dump(exclude_none=True) if body.inside_mm else None,
             "measured_mm": body.measured_mm.model_dump(exclude_unset=True) if body.measured_mm else None}
    return s.set_cabinet(pid, plid, patch)


# ---- 인덕션 설치 조건과 후드 (docs/specs/cooktop-hood.md) ----
class SiteValueIn(BaseModel):
    model_config = {"extra": "forbid"}
    mm: float = Field(ge=0, le=5000)
    origin: Literal["measured", "scan", "design", "mock"] = Field(description="값이 어디서 왔는지: 실측·스캔·설계값·모의 입력")


class SiteAnswerIn(BaseModel):
    model_config = {"extra": "forbid"}
    state: Literal["ok", "bad", "recirc"]
    origin: Literal["measured", "mock"]


class CooktopValuesIn(BaseModel):
    model_config = {"extra": "forbid"}
    cutout_w: Optional[SiteValueIn] = None
    cutout_d: Optional[SiteValueIn] = None
    depth_below_top: Optional[SiteValueIn] = None
    countertop_t: Optional[SiteValueIn] = None
    bottom_to_support: Optional[SiteValueIn] = None
    bottom_to_below: Optional[SiteValueIn] = None
    hood_gap: Optional[SiteValueIn] = None


class HoodChecksIn(BaseModel):
    model_config = {"extra": "forbid"}
    support: Optional[SiteAnswerIn] = None
    duct: Optional[SiteAnswerIn] = None
    power: Optional[SiteAnswerIn] = None


class CooktopInstallIn(BaseModel):
    """준 것만 바꾼다. null을 주면 그 값을 지운다."""
    model_config = {"extra": "forbid"}
    config: Optional[Literal["built_in", "freestanding_case", "built_in_case"]] = None
    case_model: Optional[str] = Field(None, pattern=r"^[A-Z0-9]{4,12}$")
    below: Optional[Literal["none", "oven", "dishwasher", "other"]] = None
    hood_need: Optional[Literal["required", "optional"]] = Field(None, description="후드가 꼭 필요한지. null이면 '확인 필요'")
    hood_need_basis: Optional[Literal["site", "official"]] = None
    hood_plan: Optional[Literal["new", "none"]] = Field(None, description="new: 후드를 달 계획, none: 달지 않음")
    hood_kind: Optional[Literal["wall", "island"]] = Field(None, description="후보 후드 방식: 벽부형·천장형")
    values: Optional[CooktopValuesIn] = None
    hood_checks: Optional[HoodChecksIn] = None


class HoodAddIn(BaseModel):
    model_config = {"extra": "forbid"}
    use: Optional[str] = Field(None, description="이미 놓여 있는 후드의 배치 id. 없으면 후보 자리에 새로 놓는다")


@app.patch("/api/projects/{pid}/cooktops/{plid}/install")
def patch_cooktop_install(pid: str, plid: str, body: CooktopInstallIn, s: Service = S):
    ch = body.model_dump(exclude_unset=True)
    for k in ("config", "hood_plan", "hood_kind"):
        if k in ch and ch[k] is None:
            raise HTTPException(422, f"{k}는 비울 수 없어요")
    if any((v or {}).get("state") == "recirc" for k, v in (ch.get("hood_checks") or {}).items() if k != "duct"):
        raise HTTPException(422, "순환식은 배기 경로에만 고를 수 있어요")
    return s.cooktop_install(pid, plid, ch)


@app.post("/api/projects/{pid}/cooktops/{plid}/hood")
def add_cooktop_hood(pid: str, plid: str, body: HoodAddIn, s: Service = S):
    return s.hood_add(pid, plid, body.use)


@app.put("/api/projects/{pid}/cabinets/{plid}/appliance")
def cabinet_appliance(pid: str, plid: str, body: CabApplianceIn, s: Service = S):
    return s.set_cabinet_appliance(pid, plid, body.sku, body.resize)


@app.get("/api/cabinet/addons")
def cabinet_addons(s: Service = S):
    return s.cabinet_addons()


@app.post("/api/projects/{pid}/cabinets/{plid}/addons")
def cabinet_addon(pid: str, plid: str, body: CabAddonIn, s: Service = S):
    return s.set_cabinet_addon(pid, plid, body.addon, body.on, body.mirror)


@app.post("/api/projects/{pid}/cabinets/finish")
def cabinet_finish(pid: str, body: CabFinishAll, s: Service = S):
    return s.cabinet_finish(pid, body.ids, body.part, body.finish)


class RunApp(BaseModel):
    model_config = {"extra": "forbid"}
    id: Optional[str] = Field(None, max_length=40, description="이미 놓은 가전을 이 장에 연결 (새로 만들지 않음)")
    sku: Optional[str] = Field(None, max_length=40, description="이 모델을 장에 새로 넣기")


class RunModule(BaseModel):
    model_config = {"extra": "forbid"}
    id: Optional[str] = Field(None, max_length=40, description="이 세트에 이미 있는 장 (없으면 새 장)")
    preset: Optional[str] = Field(None, pattern=r"^[a-z0-9_]{2,40}$")
    kind: Optional[CabKind] = None
    gap_mm: Mm = 0
    outer_mm: Optional[MmBox] = None
    parts: Optional[CabParts] = None
    finish: Optional[CabFinish] = None
    glass: Optional[Literal["clear", "bronze", "smoke", "ribbed"]] = None
    base_mm: Optional[Mm] = None
    mode: Optional[Literal["new", "existing"]] = None
    measured_mm: Optional[MmBox] = None
    drawing_mm: Optional[MmBox] = Field(None, description="기존 장 안쪽: 도면에서 읽은 값 (실측과 따로 둠)")
    scanned_mm: Optional[MmBox] = Field(None, description="기존 장 안쪽: 스캔에서 잰 값 (실측과 따로 둠)")
    dims_by: Optional[Literal["user"]] = None
    app: Optional[RunApp] = None
    s_mm: Optional[float] = Field(None, ge=-2000, le=20000, description="정면도 왼쪽 끝에서 이 장 왼쪽 면까지 (absolute일 때). 없으면 빈 자리를 제안")
    fill: Optional[bool] = Field(None, description="천장까지 마감판 (키큰장·상부장, 기본 켬)")
    over: Optional[str] = Field(None, max_length=40, description="이 냉장고(놓인 것) 위에 수납장 자리를 잡는다")


class RunRows(BaseModel):
    model_config = {"extra": "forbid"}
    base: list[RunModule] = Field(default_factory=list, max_length=30)
    wall: list[RunModule] = Field(default_factory=list, max_length=30)


class RunStart(BaseModel):
    model_config = {"extra": "forbid"}
    base: float = Field(0, ge=-2000, le=20000)
    wall: float = Field(0, ge=-2000, le=20000)


class RunKitchen(BaseModel):
    model_config = {"extra": "forbid"}
    scope: Optional[Literal["full", "edit", "fridge"]] = Field(None, description="설계 범위: 주방 전체 / 기존 주방 수정 / 냉장고장만")
    keep_sink: Optional[bool] = Field(None, description="기존 주방 수정: 다른 곳 싱크대를 그대로 둠")
    ceiling_mm: Optional[float] = Field(None, gt=0, le=10000, description="확인한 천장 높이; null은 미확인으로 해제")


class RunMove(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(max_length=40, description="옮길 냉장고 (장은 따라가지 않는다)")
    s_mm: float = Field(ge=-2000, le=20000, description="냉장고 본체 왼쪽 면의 정면도 자리")


class RunIn(BaseModel):
    model_config = {"extra": "forbid"}
    run_id: Optional[str] = Field(None, max_length=40)
    wall_id: str = Field(max_length=40)
    room: Optional[Literal["kitchen", "living", "storage", "bedroom", "entrance", "utility"]] = None
    inward_xz: Optional[tuple[Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)], Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)]]] = Field(None, description="장 정면 쪽 점 (방 세트가 영역에서 정함, 세트에 저장)")
    toward_xz: Optional[tuple[Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)], Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)]]] = Field(None, description="벽을 누른 쪽 점. 새 세트는 그 쪽으로 뻗은 벽에서 끊긴 벽면에 놓는다")
    start_mm: RunStart = Field(default_factory=RunStart)
    rows: RunRows = Field(default_factory=RunRows)
    align: bool = Field(False, description="하부 장 상판 높이를 다리 높이로 맞추기 (가전 매입부는 그대로)")
    anchor_app: Optional[str] = Field(None, max_length=40, description="이 가전(이미 놓은 것)이 있던 자리에 가전 장 가운데를 맞춰 세트 시작 위치를 정함")
    align_front: bool = Field(False, description="새로 설계하는 옆 키큰장·하부장 깊이를 가전 장 앞면에 맞추기 (기존 장은 그대로)")
    absolute: bool = Field(False, description="모듈 자리를 s_mm 절대값으로 (옆 장을 고쳐도 밀리지 않음)")
    kitchen: Optional[RunKitchen] = None
    moves: list[RunMove] = Field(default_factory=list, max_length=10)


def _run_spec(body: RunIn) -> dict:
    d = body.model_dump(exclude_none=True)
    if body.kitchen and "ceiling_mm" in body.kitchen.model_fields_set:
        d.setdefault("kitchen", {})["ceiling_mm"] = body.kitchen.ceiling_mm
    for t in ("base", "wall"):  # app을 빼는 요청(null)은 그대로 넘긴다
        for m, src in zip(d["rows"][t], getattr(body.rows, t)):
            if "app" in src.model_fields_set and src.app is None:
                m["app"] = None
    return d


@app.get("/api/cabinet/presets")
def cabinet_presets(s: Service = S):
    return s.cabinet_presets()


# 고른 가전에 맞춘 새 장 크기 (놓기 전 미리보기가 놓은 뒤와 같은 크기가 되게)
@app.get("/api/cabinet/fit")
def cabinet_fit(kind: str, sku: str, s: Service = S):
    return s.cabinet_fit_size(kind, sku)


class RunSetIn(BaseModel):
    model_config = {"extra": "forbid"}
    wall_id: str = Field(max_length=40)
    set_id: Optional[str] = Field(None, max_length=40, description="cabinet_presets.json starters id. 없으면 그 방 기본 세트")
    toward_xz: Optional[tuple[float, float]] = None  # 벽을 누른 쪽 점 (양쪽이 다 영역인 벽)


@app.post("/api/projects/{pid}/runs/set")
def run_set(pid: str, body: RunSetIn, s: Service = S):
    return s.run_set(pid, body.wall_id, body.set_id, body.toward_xz)


@app.post("/api/projects/{pid}/runs/preview")
def preview_run(pid: str, body: RunIn, s: Service = S):
    return s.preview_run(pid, _run_spec(body))


@app.post("/api/projects/{pid}/runs")
def confirm_run(pid: str, body: RunIn, s: Service = S):
    return s.confirm_run(pid, _run_spec(body))


@app.get("/api/projects/{pid}/runs/{rid}")
def get_run(pid: str, rid: str, s: Service = S):
    return s.get_run(pid, rid)


@app.delete("/api/projects/{pid}/runs/{rid}")
def delete_run(pid: str, rid: str, s: Service = S):
    return s.delete_run(pid, rid)


# ---------- 빌트인 설계안 (벽 자동 채움 · 가전 교체 재조정, docs/builtin-layout/PLAN.md) ----------
class AsmAppIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: Optional[str] = Field(None, max_length=40)
    recommended: bool = False


class AsmAppsIn(BaseModel):
    model_config = {"extra": "forbid"}
    fridges: list[AsmAppIn] = Field(default_factory=list, max_length=12)
    dishwasher: Optional[AsmAppIn] = None
    cooktop: Optional[AsmAppIn] = None


class AutofillIn(BaseModel):
    model_config = {"extra": "forbid"}
    wall_id: str = Field(max_length=40)
    tall_side: Optional[Literal["l", "r"]] = None
    apps: Optional[AsmAppsIn] = None


class SwapIn(BaseModel):
    model_config = {"extra": "forbid"}
    run_id: str = Field(max_length=40)
    slot_id: str = Field(max_length=60)
    sku: str = Field(max_length=40)


@app.get("/api/projects/{pid}/assembly")
def get_assembly(pid: str, s: Service = S):
    return {"assembly": s.get_assembly(pid)}


@app.post("/api/projects/{pid}/assembly/autofill/preview")
def preview_autofill(pid: str, body: AutofillIn, s: Service = S):
    return s.assembly_autofill(pid, body.model_dump(), commit=False)


@app.post("/api/projects/{pid}/assembly/autofill")
def confirm_autofill(pid: str, body: AutofillIn, s: Service = S):
    return s.assembly_autofill(pid, body.model_dump(), commit=True)


class CandWallIn(BaseModel):
    model_config = {"extra": "forbid"}
    wall_id: str = Field(max_length=40)
    roles: list[Literal["tall", "sink", "dishwasher", "cooktop"]] = Field(max_length=4)
    tall_side: Optional[Literal["l", "r"]] = None
    corner: dict[Literal["l", "r"], float] = Field(default_factory=dict)
    reserve: dict[Literal["l", "r"], float] = Field(default_factory=dict)
    lead: bool = False
    dw_first: bool = False  # 식기세척기를 싱크 앞(키큰장 쪽)에
    cooktop_first: bool | None = None
    fridges: Optional[list[Annotated[int, Field(ge=0, lt=12)]]] = Field(None, max_length=12)  # 이 벽이 맡을 냉장고 번호 (보관 구역 분리)
    span_mm: Optional[list[Annotated[float, Field(ge=0, allow_inf_nan=False)]]] = Field(None, min_length=2, max_length=2)
    extra_storage_mm: float = Field(0, ge=0, allow_inf_nan=False)
    optional_uppers: bool = False
    base_order: Optional[list[Literal["sink", "dishwasher", "cooktop"]]] = Field(None, max_length=3)


class PeninsulaIn(BaseModel):
    model_config = {"extra": "forbid"}
    side: Literal["l", "r"]
    len: float = Field(ge=600, le=3000)


class CompositionIn(BaseModel):
    model_config = {"extra": "forbid"}
    lower: Literal["mixed", "drawers", "doors"] = "mixed"
    upper: Literal["closed", "glass_mixed", "niche_mixed", "open", "none"] = "glass_mixed"
    pantry: Literal["off", "prefer"] = "prefer"
    reference_id: Optional[str] = Field(None, min_length=1, max_length=80)
    appliance_niche: Optional[Literal["off","prefer"]] = None
    display_tall: Optional[Literal["off","prefer"]] = None
    hood_style: Optional[Literal["hidden","chimney"]] = None


class PlanningOptionsIn(BaseModel):
    model_config = {"extra":"forbid"}
    scope: Optional[Literal["kitchen","wall"]] = None
    zone_id: Optional[str] = Field(None,max_length=40)
    wall_id: Optional[str] = Field(None,max_length=40)
    wall_range_mm: Optional[list[float]] = Field(None,min_length=2,max_length=2)
    skus: Optional[list[str]] = Field(None,max_length=12)
    clear: Optional[list[str]] = Field(None,max_length=100)
    island_shapes: Optional[list[Literal["rectangle","waterfall","l_return","dining_recess","peninsula"]]] = Field(None,max_length=5)
    island_functions: Optional[list[Literal["storage","sink","cooktop","mixed"]]] = Field(None,max_length=4)
    island_seating: Optional[int] = Field(None,ge=0,le=6)
    dining_mode: Optional[Literal["separate","island","none"]] = None
    dining_seats: Optional[int] = Field(None,ge=1,le=6)
    display_tall: Optional[Literal["off","prefer"]] = None
    hood_style: Optional[Literal["hidden","chimney"]] = None


class FurnitureMoveIn(BaseModel):
    model_config = {"extra": "forbid"}
    object_id: str = Field(min_length=1, max_length=100)
    center_xz: tuple[Annotated[float, Field(allow_inf_nan=False)], Annotated[float, Field(allow_inf_nan=False)]]
    yaw_rad: Optional[float] = Field(default=None, allow_inf_nan=False, ge=-math.tau, le=math.tau)


class ReplacementApplianceIn(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=40)
    sku: str = Field(min_length=1, max_length=80)
    with_sku: str = Field(min_length=1, max_length=80)


class CandSpecIn(ProfileFinishIdsIn):
    model_config = {"extra": "forbid"}
    generated_design: Optional[GeneratedDesign] = None
    layout: Literal["straight", "l", "u", "galley", "island", "peninsula", "distributed"]
    walls: list[CandWallIn] = Field(max_length=3)
    appliance_only: bool = False
    appliance_first: bool = False
    island: bool = False
    peninsula: Optional[PeninsulaIn] = None
    pantry: bool = False
    storage_split: bool = False  # 냉장고·김치냉장고를 두 벽으로 나눈 안
    composition: Optional[CompositionIn] = None
    dropped: list[Literal["dishwasher"]] = Field(default_factory=list)
    aisle_mm: Optional[float] = None
    scope: Optional[Literal["kitchen", "wall", "space"]] = None
    reference: Optional[dict] = None
    photo_materials: Optional[Materials] = None
    photo_floor_kind: Optional[Literal["wood", "tile", "unknown"]] = None
    reference_id: Optional[str] = Field(None, min_length=1, max_length=40)
    design_profile_id: Optional[str] = Field(None, min_length=1, max_length=60)
    preserve_finishes: list[Literal["countertop","wall","floor","cabinet"]] = Field(default_factory=list,max_length=4)
    reference_revision: Optional[str] = Field(None, min_length=1, max_length=64)
    clear_objects: list[str] = Field(default_factory=list, max_length=100)  # 적용할 때 숨길 스캔 가구 (주방 영역 '치우기')
    # 주방 영역 (배치안 카드가 그대로 돌려보냄). 서버는 이 값을 믿지 않고 저장된 주방 영역으로 다시 계산한다
    furniture_review: bool = Field(False, strict=True)
    keep_objects: list[str] = Field(default_factory=list, max_length=100)
    furniture_moves: list[FurnitureMoveIn] = Field(default_factory=list, max_length=8)
    furniture_hide: list[str] = Field(default_factory=list, max_length=8)
    area: Optional[list[list[list[float]]]] = Field(default=None, max_length=8)
    zone_id: Optional[str] = Field(None, max_length=40)
    area_finishes: Optional[AreaFinishesIn] = None  # 선택한 영역에만 적용할 실제 벽지·바닥재
    requested_skus: list[str] = Field(default_factory=list, max_length=12)
    reuse_ids: Optional[list[str]] = Field(None, max_length=50)  # 장에 넣어도 되는 이미 놓은 가전 (assembly/plans가 넣는다)
    replace_appliance: Optional[ReplacementApplianceIn] = None
    appliance_choice_preview: bool = Field(False, strict=True)
    conditions_revision: Optional[str] = Field(None, max_length=64)
    wall_range_mm: Optional[list[float]] = Field(None, min_length=2, max_length=2)
    island_function: Optional[Literal["storage", "sink", "cooktop", "mixed"]] = None
    island_seating: int = Field(0, ge=0, le=6)
    island_shape: Optional[Literal["rectangle","waterfall","l_return","dining_recess","peninsula"]] = None
    island_variant: Optional[Literal["compact","standard","generous"]] = None
    island_size_mm: Optional[list[Annotated[float, Field(gt=0, le=10000, allow_inf_nan=False)]]] = Field(None,min_length=2,max_length=2)
    island_center_m: Optional[tuple[Annotated[float, Field(allow_inf_nan=False)], Annotated[float, Field(allow_inf_nan=False)]]] = None
    island_alignment: Optional[Literal["parallel", "perpendicular"]] = None
    island_order: Optional[Literal["sink_then_cooktop", "cooktop_then_sink"]] = None
    movement_priority: Optional[Literal["advisory"]] = None
    dining_mode: Optional[Literal["separate","island","none"]] = None
    dining_seats: Optional[int] = Field(None,ge=1,le=6)
    dining_hint_id: Optional[str] = Field(None,max_length=40)
    planning_options: Optional[PlanningOptionsIn] = None


    @model_validator(mode="after")
    def validate_scope(self):
        if not self.design_profile_id and any((
                self.base_front_id, self.base_top_id, self.island_front_id, self.island_top_id, self.photo_finish_samples)):
            raise ValueError("부위별 마감을 적용할 디자인 프로필을 선택해 주세요")
        if self.scope == "space" and (not self.zone_id or self.walls or not self.appliance_only):
            raise ValueError("가전을 배치할 영역 한 곳을 선택해 주세요")
        if self.scope != "space" and not self.walls:
            raise ValueError("배치할 벽을 선택해 주세요")
        if self.appliance_only and (self.scope not in ("space", "wall") or self.island or self.peninsula
                                    or self.scope == "wall" and len(self.walls) != 1):
            raise ValueError("가전만 배치할 영역 또는 벽 한 면을 선택해 주세요")
        return self


class ExtraAppIn(AsmAppIn):
    sku: str = Field(min_length=1, max_length=40)


class CandidateAppsIn(AsmAppsIn):
    extra: list[ExtraAppIn] = Field(default_factory=list, max_length=12)


class CandApplyIn(BaseModel):
    model_config = {"extra": "forbid"}
    spec: CandSpecIn
    apps: Optional[CandidateAppsIn] = None


class CandsIn(BaseModel):
    model_config = {"extra": "forbid"}
    apps: Optional[AsmAppsIn] = None
    skus: list[str] = Field(default_factory=list, max_length=12)  # 고객이 고른 가전 (apps보다 먼저 본다)


@app.post("/api/projects/{pid}/assembly/candidates")
def assembly_candidates(pid: str, body: CandsIn, s: Service = S):
    return s.assembly_candidates(pid, body.apps.model_dump() if body.apps else None, body.skus)


class KitchenCheckAnswerIn(BaseModel):
    model_config = {"extra": "forbid"}
    answer: Literal["skip", "existing", "substitute"]
    basis: str = Field(pattern=r"^[a-f0-9]{64}$")


class KitchenCheckExistingIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: str = Field(min_length=1, max_length=80)
    mode: Literal["keep", "move"]


class KitchenCheckIn(BaseModel):
    model_config = {"extra": "forbid"}
    new_skus: list[str] = Field(max_length=12)
    existing: dict[str, KitchenCheckExistingIn] = Field(default_factory=dict, max_length=50)
    answers: dict[Literal["refrigerator", "cooking"], KitchenCheckAnswerIn] = Field(default_factory=dict)


KitchenVisionImage = Annotated[str, Field(max_length=3_000_000, pattern=r"^data:image/(jpeg|png|webp);base64,")]


class KitchenVisionBriefIn(ProfileFinishIdsIn):
    model_config = {"extra": "forbid"}
    summary: str = Field(max_length=400)
    design_intent: Optional[Literal["finish_only", "layout"]] = None
    shape: Optional[Literal["straight", "l", "u", "galley", "island", "peninsula"]] = None
    sink: Optional[Literal["wall", "island"]] = None
    cooktop: Optional[Literal["wall", "island"]] = None
    wall_order: Optional[Literal["sink_then_cooktop", "cooktop_then_sink"]] = None
    island_order: Optional[Literal["sink_then_cooktop", "cooktop_then_sink"]] = None
    island_direction: Optional[Literal["parallel", "perpendicular"]] = None


class KitchenVisionIn(BaseModel):
    model_config = {"extra": "forbid"}
    generated_design: Optional[GeneratedDesign] = None
    profile_id: Optional[str] = Field(None, max_length=60)
    words: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=12)
    prompt: Optional[str] = Field(None, max_length=1000)
    image: Optional[KitchenVisionImage] = None
    reference_analysis: Optional[KitchenVisionBriefIn] = None


class KitchenVisionStyleIn(BaseModel):
    model_config = {"extra": "forbid"}
    generate_design: bool = Field(False, strict=True)
    zone_id: str = Field(min_length=1, max_length=40)
    prompt: str = Field(default="", max_length=1000)
    image: Optional[KitchenVisionImage] = None


class PlansIn(BaseModel):
    model_config = {"extra": "forbid"}
    scope: Literal["kitchen", "wall", "space"]
    wall_id: Optional[str] = Field(None, max_length=40)
    zone_id: Optional[str] = Field(None, max_length=40)
    wall_range_mm: Optional[list[float]] = Field(None, min_length=2, max_length=2)
    island_functions: list[Literal["storage", "sink", "cooktop", "mixed"]] = Field(default_factory=lambda: ["storage", "sink", "cooktop", "mixed"], max_length=4)
    island_seating: int = Field(0, ge=0, le=6)
    skus: list[str] = Field(default_factory=list, max_length=12)
    walls: Optional[list[str]] = Field(None, max_length=40)  # 주방 전체에서 쓸 벽 (없으면 자동)
    clear: list[str] = Field(default_factory=list, max_length=100)  # 치우고 계산할 스캔 가구
    reference_id: Optional[str] = Field(None, min_length=1, max_length=40)
    reference_analysis: Optional[ReferenceAnalysis] = None
    photo_mode: Optional[Literal["layout", "finish"]] = None
    preserve_finishes: list[Literal["countertop", "wall", "floor", "cabinet"]] = Field(default_factory=list, max_length=4)
    area_finishes: Optional[AreaFinishesIn] = None
    design_profile_id: Optional[str] = Field(None, min_length=1, max_length=60)
    island_shapes: Optional[list[Literal["rectangle","waterfall","l_return","dining_recess","peninsula"]]] = Field(None,max_length=5)
    dining_mode: Optional[Literal["separate","island","none"]] = None
    dining_seats: Optional[int] = Field(None,ge=1,le=6)
    dining_required: Optional[bool] = None  # 미지정은 기존 API와 같이 사용자가 고른 식사 조건
    display_tall: Optional[Literal["off","prefer"]] = None
    hood_style: Optional[Literal["hidden","chimney"]] = None
    construction: Optional[Literal["keep", "furniture", "utilities"]] = None  # 공사 범위: 설비 유지(keep·furniture)면 공사가 필요한 안은 따로
    priority: Optional[Literal["flow", "storage"]] = None  # 먼저 볼 것: 동선(기본) | 수납·작업대
    reuse_ids: Optional[list[str]] = Field(None, max_length=50)  # 하우니와 설계하기: 장에 넣어도 되는 이미 놓은 가전 (None = 같은 모델 자동)
    furniture_review: bool = Field(False, strict=True)
    offer_appliance_replacement: bool = Field(False, strict=True)
    keep_objects: list[str] = Field(default_factory=list, max_length=100)
    kitchen_check: Optional[KitchenCheckIn] = None  # 하우니 전체 주방에서 실제로 배치안을 만들 때만 보낸다
    ai_kitchen: Optional[KitchenVisionIn] = None


class RecommendationsIn(BaseModel):
    prefer_install_docs: bool = Field(False, strict=True)
    modeled_only: bool = Field(False, strict=True)
    comparison_people_count: Optional[int] = Field(None,ge=1,le=12)
    model_config = {"extra":"forbid"}
    needs: Optional[NeedsIn] = None
    before_area: bool = Field(False,strict=True)
    scope: Literal["kitchen","wall","space"] = "kitchen"
    space: Optional[Literal["kitchen","living","bedroom","utility","other"]] = None
    zone_id: Optional[str] = Field(None,max_length=40)
    wall_id: Optional[str] = Field(None,max_length=40)
    wall_range_mm: Optional[list[float]] = Field(None,min_length=2,max_length=2)


@app.post("/api/projects/{pid}/assembly/recommendations")
def assembly_recommendations(pid: str, body: RecommendationsIn, s: Service = S):
    data = body.model_dump()
    if data["needs"]:
        data["needs"]["prefs"] = {k: v for k, v in data["needs"]["prefs"].items() if v is not None}
    return s.assembly_recommendations(pid,**data)


@app.post("/api/projects/{pid}/assembly/plans")
def assembly_plans(pid: str, body: PlansIn, s: Service = S):
    """범위·벽·고른 가전으로 배치안 (저장 안 함). 미리보기·적용은 candidates/preview·apply에 카드의 spec·apps를 그대로."""
    try:
        return s.assembly_plans(pid, body.scope, body.wall_id, body.skus, body.walls, body.clear,
                                zone_id=body.zone_id, wall_range_mm=body.wall_range_mm,
                                island_functions=body.island_functions, island_seating=body.island_seating,reference_id=body.reference_id,
                                reference_analysis=body.reference_analysis.model_dump(mode="json") if body.reference_analysis else None,
                                photo_mode=body.photo_mode,preserve_finishes=body.preserve_finishes,
                                area_finishes=body.area_finishes.model_dump(exclude_none=True) if body.area_finishes else None,
                                design_profile_id=body.design_profile_id,
                                island_shapes=body.island_shapes,dining_mode=body.dining_mode,dining_seats=body.dining_seats,
                                display_tall=body.display_tall,hood_style=body.hood_style,reuse_ids=body.reuse_ids,
                                construction=body.construction,priority=body.priority,
                                dining_required=body.dining_required, furniture_review=body.furniture_review,
                                keep_objects=body.keep_objects, kitchen_confirmation=body.kitchen_check.model_dump() if body.kitchen_check else None,
                                offer_appliance_replacement=body.offer_appliance_replacement,
                                ai_kitchen=body.ai_kitchen.model_dump() if body.ai_kitchen is not None else None)
    except NotFound:
        raise
    except KeyError:
        raise HTTPException(404, f"벽 없음: {body.wall_id}")


@app.post("/api/projects/{pid}/assembly/ai-style")
def assembly_ai_style(pid: str, body: KitchenVisionStyleIn, s: Service = S):
    return s.kitchen_vision_style(pid, body.zone_id, body.prompt, body.image, generate_design=body.generate_design)


class SiteCheckIn(BaseModel):
    model_config = {"extra": "forbid"}
    state: Literal["ok", "bad", "unknown"] = "unknown"
    origin: Literal["measured", "reported", "scan"] = "reported"
    source: Optional[str] = Field(None, max_length=500)


class KitchenSiteIn(BaseModel):
    model_config = {"extra": "forbid"}
    site_checks: dict[Literal["hood_support", "beam_clearance", "exhaust_route", "exhaust_exit", "hood_power", "cooktop_power", "compatibility", "sink_supply", "sink_drain", "dishwasher_connections"], SiteCheckIn] = Field(default_factory=dict)
    hood_model: Optional[str] = Field(None, max_length=80)
    hood_mount: Literal["ceiling", "wall", "unknown"] = "unknown"
    hood_height_mm: Optional[float] = Field(None, gt=0, le=10000)
    hood_height_origin: Literal["measured", "reported", "scan"] = "reported"


@app.get("/api/projects/{pid}/assembly/context")
def kitchen_context(pid: str, s: Service = S):
    return s.kitchen_planning_context(pid)


@app.patch("/api/projects/{pid}/assembly/context")
def kitchen_context_update(pid: str, body: KitchenSiteIn, s: Service = S):
    return s.update_kitchen_planning_context(pid, body.model_dump(exclude_unset=True))


@app.post("/api/projects/{pid}/assembly/candidates/preview")
def preview_candidate(pid: str, body: CandApplyIn, s: Service = S):
    return s.assembly_apply_candidate(pid, body.spec.model_dump(exclude_none=True), body.apps.model_dump() if body.apps else None, commit=False)


@app.post("/api/projects/{pid}/assembly/candidates/apply")
def apply_candidate(pid: str, body: CandApplyIn, s: Service = S):
    return s.assembly_apply_candidate(pid, body.spec.model_dump(exclude_none=True), body.apps.model_dump() if body.apps else None, commit=True)


class AsmModuleIn(BaseModel):
    model_config = {"extra": "forbid"}
    run_id: str = Field(max_length=40)
    placement_id: str = Field(max_length=40)
    action: Literal["resize", "replace", "delete", "lock", "unlock"]
    w: Optional[float] = Field(None, ge=100, le=3000)
    preset: Optional[str] = Field(None, max_length=40)
    mode: Optional[Literal["gap", "expand", "storage"]] = None


class AsmFinishIn(BaseModel):
    model_config = {"extra": "forbid"}
    front: Optional[str] = Field(None, max_length=40)
    body: Optional[str] = Field(None, max_length=40)
    top: Optional[str] = Field(None, max_length=40)
    handle: Optional[str] = Field(None, max_length=40)


class AsmPaletteIn(ProfileFinishIdsIn):
    model_config = {"extra": "forbid"}
    palette_id: Optional[str] = Field(None, min_length=1, max_length=60)
    profile_id: Optional[str] = Field(None, min_length=1, max_length=60)
    preserve_finishes: list[Literal["countertop","wall","floor","cabinet"]] = Field(default_factory=list,max_length=4)
    zone_id: Optional[str] = Field(None, min_length=1, max_length=40)
    expected_version: Optional[int] = Field(None, ge=0)


class DesignProfilesIn(BaseModel):
    model_config = {"extra": "forbid"}
    zone_id: str = Field(min_length=1, max_length=40)
    words: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(default_factory=list, max_length=20)


class RefApplyIn(BaseModel):
    model_config = {"extra": "forbid"}
    reference_id: Optional[str] = Field(None, max_length=40)
    analysis: Optional[dict] = None
    zone_id: Optional[str] = Field(None,max_length=40)
    conditions_revision: Optional[str] = Field(None,max_length=64)
    reference_revision: Optional[str] = Field(None,max_length=64)
    skus: Optional[list[str]] = Field(None,max_length=12)
    scope: Literal["kitchen","wall"] = "kitchen"
    wall_id: Optional[str] = Field(None,max_length=40)
    wall_range_mm: Optional[list[float]] = Field(None,min_length=2,max_length=2)
    clear: list[str] = Field(default_factory=list,max_length=100)
    island_shapes: Optional[list[Literal["rectangle","waterfall","l_return","dining_recess","peninsula"]]] = Field(None,max_length=5)
    island_functions: Optional[list[Literal["storage","sink","cooktop","mixed"]]] = Field(None,max_length=4)
    island_seating: int = Field(0,ge=0,le=6)
    dining_mode: Optional[Literal["separate","island","none"]] = None
    dining_seats: Optional[int] = Field(None,ge=1,le=6)
    display_tall: Optional[Literal["off","prefer"]] = None
    hood_style: Optional[Literal["hidden","chimney"]] = None


@app.get("/api/references")
def list_references(s: Service = S):
    return s.references()


@app.post("/api/references/analyze")
async def analyze_reference(file: UploadFile = File(...), s: Service = S):
    data = await file.read()
    if not data or len(data) > 10 * 1024 * 1024:
        raise HTTPException(422, "사진은 10MB 아래로 올려 주세요")
    mime = file.content_type if file.content_type in ("image/jpeg", "image/png", "image/webp") else "image/jpeg"
    return await run_in_threadpool(s.analyze_reference, data, mime, "upload")


@app.post("/api/projects/{pid}/assembly/reference/preview")
def preview_reference(pid: str, body: RefApplyIn, s: Service = S):
    return s.assembly_reference(pid, body.reference_id, body.analysis, commit=False,zone_id=body.zone_id,
        skus=body.skus,scope=body.scope,wall_id=body.wall_id,wall_range_mm=body.wall_range_mm,clear=body.clear,
        conditions_revision=body.conditions_revision,reference_revision=body.reference_revision,
        island_shapes=body.island_shapes,dining_mode=body.dining_mode,dining_seats=body.dining_seats,
        display_tall=body.display_tall,hood_style=body.hood_style,island_functions=body.island_functions,island_seating=body.island_seating)


@app.post("/api/projects/{pid}/assembly/reference")
def apply_reference(pid: str, body: RefApplyIn, s: Service = S):
    return s.assembly_reference(pid, body.reference_id, body.analysis, commit=True,zone_id=body.zone_id,conditions_revision=body.conditions_revision,
        skus=body.skus,scope=body.scope,wall_id=body.wall_id,wall_range_mm=body.wall_range_mm,clear=body.clear,reference_revision=body.reference_revision,
        island_shapes=body.island_shapes,dining_mode=body.dining_mode,dining_seats=body.dining_seats,
        display_tall=body.display_tall,hood_style=body.hood_style,island_functions=body.island_functions,island_seating=body.island_seating)


@app.post("/api/projects/{pid}/assembly/module/preview")
def preview_asm_module(pid: str, body: AsmModuleIn, s: Service = S):
    return s.assembly_module(pid, body.model_dump(exclude_none=True), commit=False)


@app.post("/api/projects/{pid}/assembly/module")
def apply_asm_module(pid: str, body: AsmModuleIn, s: Service = S):
    return s.assembly_module(pid, body.model_dump(exclude_none=True), commit=True)


@app.post("/api/projects/{pid}/assembly/finish")
def asm_finish(pid: str, body: AsmFinishIn, s: Service = S):
    return s.assembly_finish(pid, body.model_dump(exclude_none=True))


@app.get("/api/kitchen-palettes")
def list_kitchen_palettes(s: Service = S):
    return s.kitchen_palettes()


@app.post("/api/projects/{pid}/assembly/palette")
def asm_palette(pid: str, body: AsmPaletteIn, s: Service = S):
    return s.assembly_palette(pid, body.palette_id, profile_id=body.profile_id,
                              zone_id=body.zone_id, expected_version=body.expected_version,
                              preserve_finishes=body.preserve_finishes, finish_ids=body.model_dump(exclude_none=True))


@app.post("/api/projects/{pid}/design-profiles")
def project_design_profiles(pid: str, body: DesignProfilesIn, s: Service = S):
    return s.design_profiles(pid, body.zone_id, body.words)


@app.post("/api/projects/{pid}/assembly/undo")
def asm_undo(pid: str, s: Service = S):
    return s.assembly_undo(pid)


@app.post("/api/projects/{pid}/assembly/redo")
def asm_redo(pid: str, s: Service = S):
    return s.assembly_undo(pid, redo=True)


@app.post("/api/projects/{pid}/assembly/refit/preview")
def asm_refit_preview(pid: str, s: Service = S):
    return s.assembly_refit(pid, commit=False)


@app.post("/api/projects/{pid}/assembly/refit/apply")
def asm_refit_apply(pid: str, s: Service = S):
    return s.assembly_refit(pid, commit=True)


@app.post("/api/projects/{pid}/assembly/swap/preview")
def preview_swap(pid: str, body: SwapIn, s: Service = S):
    return s.assembly_swap(pid, body.run_id, body.slot_id, body.sku, commit=False)


@app.post("/api/projects/{pid}/assembly/swap")
def confirm_swap(pid: str, body: SwapIn, s: Service = S):
    return s.assembly_swap(pid, body.run_id, body.slot_id, body.sku, commit=True)


@app.put("/api/projects/{pid}/walls/{wid}/hidden")
def hide_wall(pid: str, wid: str, body: HiddenIn, s: Service = S):
    return s.set_wall_hidden(pid, wid, body.hidden)


class ObjectColorIn(BaseModel):
    model_config = {"extra": "forbid"}
    hex: Optional[str] = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$", description="없으면 원래 색으로")
    part: Optional[str] = Field(None, pattern=r"^[a-z_]{1,20}$", description="색을 바꿀 부위 (상판 top, 다리 leg 등). 없으면 대표 색")


@app.put("/api/projects/{pid}/objects/{oid}/color")
def color_object(pid: str, oid: str, body: ObjectColorIn, s: Service = S):
    return s.set_object_color(pid, oid, body.hex, body.part)


class ClosetDesignIn(BaseModel):
    model_config = {"extra": "forbid"}
    door: Optional[Literal["flat", "slim", "shaker", "rib", "mirror", "glass"]] = None
    open: Optional[Literal["hinged", "sliding"]] = None
    handle: Optional[Literal["bar_long", "bar_short", "edge", "groove", "knob", "push"]] = None
    doors: Optional[int] = Field(None, ge=1, le=64, description="없으면 장 폭에 맞춰")
    front: Optional[str] = Field(None, max_length=40, description="맞춤장 문 마감 id, 또는 직접 칠한 색 hex_#RRGGBB")
    metal: Optional[str] = Field(None, max_length=40, description="손잡이·틀 색 id")


class ClosetDesignsIn(BaseModel):
    model_config = {"extra": "forbid"}
    designs: dict[str, Optional[ClosetDesignIn]] = Field(min_length=1, max_length=64, description="{붙박이장 id: 디자인. null이면 처음 모습}")


@app.get("/api/projects/{pid}/closets")
def closets(pid: str, s: Service = S):
    return {"closets": s.closets(pid)}


@app.put("/api/projects/{pid}/closets")
def design_closets(pid: str, body: ClosetDesignsIn, s: Service = S):
    return {"closets": s.set_closet_designs(pid, body.model_dump()["designs"])}


@app.put("/api/projects/{pid}/openings/{oid}/hidden")
def hide_opening(pid: str, oid: str, body: HiddenIn, s: Service = S):
    return s.set_opening_hidden(pid, oid, body.hidden)


WindowStyle = Literal["auto", "fixed", "sliding2", "sliding4"]


class OpeningSizeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    width_m: Optional[float] = Field(None, gt=0, le=10, description="폭 (m)")
    height_m: Optional[float] = Field(None, gt=0, le=5, description="높이 (m)")
    sill_m: Optional[float] = Field(None, ge=0, le=4, description="바닥에서 창 아래까지 (m)")
    style: Optional[WindowStyle] = Field(None, description="창 종류: auto(크기로) · fixed 고정창 · sliding2·sliding4 미닫이")
    offset_m: Optional[float] = Field(None, ge=0, le=60, description="벽을 따라 옮길 자리: 벽 시작에서 문·창 시작까지 (m)")
    wall_id: Optional[str] = Field(None, max_length=64, description="다른 벽으로 옮길 때 그 벽 (offset_m과 같이)")


@app.put("/api/projects/{pid}/openings/{oid}/size")
def size_opening(pid: str, oid: str, body: OpeningSizeIn, s: Service = S):
    return s.set_opening_size(pid, oid, body.width_m, body.height_m, body.sill_m, body.style, body.offset_m, body.wall_id)


class WallMoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    distance_m: float = Field(ge=-6, le=6, description="벽에 수직으로 옮길 거리 (m). + = 집 바깥쪽")


class WallHeightIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    height_m: float = Field(ge=0.1, le=5)


class WallOpeningAddIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["door", "window"]
    width_m: float = Field(ge=0.4, le=6)
    height_m: Optional[float] = Field(None, ge=0.3, le=5)
    sill_m: Optional[float] = Field(None, ge=0, le=4)
    offset_m: Optional[float] = Field(None, ge=0, le=100)
    style: Optional[WindowStyle] = None
    # 붙여넣은 문: 원래 문처럼 열리게 (여는 방식·경첩·여는 쪽)
    operation: Optional[Literal["swing", "sliding"]] = None
    hinge: Optional[Literal["start", "end", "both"]] = None
    swing: Optional[Literal["left", "right"]] = None


@app.post("/api/projects/{pid}/walls/{wid}/move")
async def move_wall(pid: str, wid: str, body: WallMoveIn, s: Service = S):
    """발코니 확장: 벽을 수직으로 옮긴다. 닿은 벽은 늘고 줄고, 나란한 벽(새시)까지 밀면 합친다. 3D를 다시 만든다"""
    return await run_in_threadpool(s.move_wall, pid, wid, body.distance_m)


@app.put("/api/projects/{pid}/walls/{wid}/height")
async def wall_height(pid: str, wid: str, body: WallHeightIn, s: Service = S):
    return await run_in_threadpool(s.set_wall_height, pid, wid, body.height_m)


@app.post("/api/projects/{pid}/walls/{wid}/openings")
async def add_wall_opening(pid: str, wid: str, body: WallOpeningAddIn, s: Service = S):
    return await run_in_threadpool(s.add_wall_opening, pid, wid, body.type, body.width_m, body.height_m, body.sill_m, body.style, body.offset_m,
                                   body.operation, body.hinge, body.swing)


class WallAddIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: Annotated[list[float], Field(min_length=2, max_length=2)]
    end: Annotated[list[float], Field(min_length=2, max_length=2)]


@app.post("/api/projects/{pid}/walls/add")
async def add_wall(pid: str, body: WallAddIn, s: Service = S):
    """3D 벽 고치기 '새 벽 그리기': 진짜 벽으로 세운다 (평면도·벽 고치기에 보임). 높이는 옆 벽이나 지금 집 높이"""
    return await run_in_threadpool(s.add_wall, pid, body.start, body.end)


@app.post("/api/projects/{pid}/walls/undo")
async def undo_wall_change(pid: str, s: Service = S):
    """가장 최근의 벽 옮기기·벽 높이·벽에 창 넣기를 되돌린다"""
    return await run_in_threadpool(s.undo_wall_change, pid)


class OpeningHangIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hinge: Literal["start", "end", "both"] = Field(..., description="경첩 쪽: 벽 start 쪽 끝, end 쪽 끝, 양쪽(양여닫이)")
    swing: Literal["left", "right"] = Field(..., description="열리는 쪽: 벽 start→end 방향의 왼쪽·오른쪽")


@app.put("/api/projects/{pid}/openings/{oid}/hang")
def hang_opening(pid: str, oid: str, body: OpeningHangIn, s: Service = S):
    return s.set_opening_hang(pid, oid, body.hinge, body.swing)


@app.post("/api/projects/{pid}/placements/{plid}/auto-align")
def auto_align(pid: str, plid: str, s: Service = S):
    return s.auto_align(pid, plid)


class FixSpotIn(PoseIn):
    stretch: bool = Field(False, description="폭을 바꿀 수 있는 장이면 틈에 맞게 폭도 바꾼다")


@app.post("/api/projects/{pid}/fix-spot")
def fix_spot(pid: str, body: FixSpotIn, s: Service = S):
    """미리보기의 '맞추기': 놓을 수 있는 가장 가까운 자리(와 폭)를 저장 없이."""
    return s.fix_spot(pid, body.sku, body.center_xz, body.yaw_rad, body.size_m, body.placement_id, body.base_m, body.stretch,
                      body.strict, body.installation_surface.model_dump() if body.installation_surface else None)


class FixIn(BaseModel):
    model_config = {"extra": "forbid"}
    stretch: bool = False


@app.post("/api/projects/{pid}/placements/{plid}/fix")
def fix_placement(pid: str, plid: str, body: FixIn, s: Service = S):
    """놓은 것의 '맞추기': 놓을 수 있는 가장 가까운 자리로 옮긴다. 없으면 422와 까닭 한 줄."""
    return s.fix_placement(pid, plid, body.stretch)


@app.post("/api/projects/{pid}/placements/{plid}/fit-gap")
def fit_gap(pid: str, plid: str, s: Service = S):
    return s.fit_gap(pid, plid)


@app.get("/api/projects/{pid}/placements/{plid}/alternatives")
def alternatives(pid: str, plid: str, limit: int = Query(3, ge=1, le=10), s: Service = S):
    """놓은 제품이 불가·조건부일 때 같은 자리에 들어가는 같은 종류 제품 (저장하지 않음)."""
    return s.alternatives(pid, plid, limit)


class AlternativeApplyIn(BaseModel):
    model_config = {"extra": "forbid"}
    sku: str = Field(min_length=1, max_length=40)


@app.post("/api/projects/{pid}/placements/{plid}/alternatives/apply")
def apply_alternative(pid: str, plid: str, body: AlternativeApplyIn, s: Service = S):
    """추천한 제품으로 바꿔 같은 자리에 놓는다 (자리는 서버가 다시 계산)."""
    return s.apply_alternative(pid, plid, body.sku)


class SuggestIn(BaseModel):
    model_config = {"extra": "forbid"}
    skus: list[str] = Field(max_length=60)
    limit: int = Field(default=3, ge=1, le=10)


@app.post("/api/projects/{pid}/suggest")
def suggest(pid: str, body: SuggestIn, s: Service = S):
    return s.suggest(pid, body.skus, body.limit)


@app.post("/api/projects/{pid}/pose-check")
def pose_check(pid: str, body: PoseIn, s: Service = S):
    exact = {"strict": True, "installation_surface": body.installation_surface.model_dump() if body.installation_surface else None} if body.strict else {}
    if body.cabinet_id is not None:
        exact["cabinet_id"] = body.cabinet_id
    return s.pose_check(pid, body.sku, body.center_xz, body.yaw_rad, body.snap, body.placement_id, body.size_m, body.base_m, body.slot,
                        **exact)


class InstallAnswerIn(BaseModel):
    model_config = {"extra": "forbid"}
    condition_type: str = Field(min_length=1, max_length=80)
    value: Optional[float | Annotated[str, Field(max_length=120)]] = Field(None, union_mode="left_to_right")
    confirmed: Optional[bool] = None
    photo: Optional[str] = Field(None, max_length=3000000, pattern=r"^data:image/(jpeg|png|webp);base64,")


@app.put("/api/projects/{pid}/placements/{plid}/install-answer")
def install_answer(pid: str, plid: str, body: InstallAnswerIn, s: Service = S):
    return s.save_install_answer(pid, plid, body.condition_type, body.value, body.confirmed, body.photo)


@app.patch("/api/projects/{pid}/placements/{plid}")
def move(pid: str, plid: str, body: MoveIn, s: Service = S):
    check = {"path": True, "end": "end", "off": False}[body.check]
    return s.move_placement(pid, plid, body.center_xz, body.yaw_rad, body.snap, body.color, body.sku, body.size_m, body.hex, body.base_m, body.slot, body.top_hex, body.part, check)


class GroupIn(BaseModel):
    model_config = {"extra": "forbid"}
    ids: list[str] = Field(min_length=1, max_length=40, description="묶을 놓은 가구 placement_id (두 개 이상)")


class GroupMoveIn(BaseModel):
    model_config = {"extra": "forbid"}
    delta_xz: list[float] = Field(min_length=2, max_length=2, description="그룹 전체를 옮길 거리 (m, 평면 x·y)")
    check: Literal["path", "end"] = Field("path", description="path 경로 전체 검사, end 도착 자리만 (화면이 이미 경로를 본 경우)")
    delta_y: float = Field(0.0, ge=-5, le=5, description="벽에 건 것만 올리고 내릴 높이 (m)")


@app.post("/api/projects/{pid}/groups")
def create_group(pid: str, body: GroupIn, s: Service = S):
    return s.create_group(pid, body.ids)


@app.delete("/api/projects/{pid}/groups/{gid}")
def delete_group(pid: str, gid: str, s: Service = S):
    return s.ungroup(pid, gid)


@app.post("/api/projects/{pid}/groups/{gid}/move")
def move_group(pid: str, gid: str, body: GroupMoveIn, s: Service = S):
    return s.move_group(pid, gid, body.delta_xz, body.check == "end", delta_y=body.delta_y)


class MoveManyIn(GroupMoveIn):
    ids: list[str] = Field(min_length=1, max_length=40, description="같이 옮길 놓은 가구 placement_id (Ctrl·Shift로 고른 것)")


@app.post("/api/projects/{pid}/move-many")
def move_many(pid: str, body: MoveManyIn, s: Service = S):
    return s.move_many(pid, body.ids, body.delta_xz, body.check == "end", delta_y=body.delta_y)


class SelectionPoseIn(BaseModel):
    model_config = {"extra": "forbid"}
    center_xz: list[float] = Field(min_length=2, max_length=2)
    yaw_rad: float
    size_m: Optional[list[float]] = Field(None, min_length=3, max_length=3)


class PosesIn(BaseModel):
    model_config = {"extra": "forbid"}
    placements: dict[str, SelectionPoseIn] = Field(default_factory=dict, max_length=200)
    objects: dict[str, Optional[SelectionPoseIn]] = Field(default_factory=dict, max_length=200, description="null이면 스캔 자리로")


class SelectionIn(BaseModel):
    model_config = {"extra": "forbid"}
    op: Literal["move", "turn", "remove", "restore"]
    ids: list[str] = Field(default_factory=list, max_length=60, description="고른 놓은 물건 placement_id")
    objects: list[str] = Field(default_factory=list, max_length=60, description="고른 스캔 가구 object_id")
    delta_xz: Optional[list[float]] = Field(None, min_length=2, max_length=2, description="move: 옮길 거리 (m)")
    turn_rad: Optional[float] = Field(None, ge=-2 * math.pi, le=2 * math.pi, description="turn: 고른 것 전체 바닥 외곽 가운데 둘레로 돌릴 각도")
    poses: Optional[PosesIn] = Field(None, description="restore: 되돌릴 자리 (move·turn 응답의 before)")
    dry_run: bool = Field(False, description="검사만 하고 저장하지 않는다 (미리 보기)")


@app.post("/api/projects/{pid}/selection")
def edit_selection(pid: str, body: SelectionIn, s: Service = S):
    """드래그·Ctrl+클릭으로 고른 것 한꺼번에: 하나라도 막히면 아무것도 바꾸지 않는다 (docs/specs/collide.md)."""
    return s.edit_selection(pid, body.op, body.ids, body.objects, body.delta_xz, body.turn_rad,
                            body.poses.model_dump() if body.poses else None, body.dry_run)


class RestoreIn(BaseModel):
    model_config = {"extra": "forbid"}
    token: str = Field(min_length=3, max_length=20, pattern=r"^c_[0-9a-f]+$", description="모두 치우기 응답의 cleared.token")


@app.post("/api/projects/{pid}/furniture/clear")
def clear_furniture(pid: str, s: Service = S):
    return s.clear_furniture(pid)


@app.post("/api/projects/{pid}/furniture/restore")
def restore_furniture(pid: str, body: RestoreIn, s: Service = S):
    return s.restore_cleared(pid, body.token)


# ---- 하우니로 시작: 빌트인 주방 비교 (docs/specs/hauni-kitchen.md) ----
KitchenSlot = Literal["refrigerator", "kimchi", "cooktop", "dishwasher"]
Sku = Annotated[str, Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")]


class KitchenBriefIn(BaseModel):
    model_config = {"extra": "forbid"}
    need: list[KitchenSlot] = Field(max_length=4, description="새로 들일 품목")
    owned: list[Sku] = Field(default_factory=list, max_length=10, description="이미 가진 가전 (금액에 넣지 않음)")
    purpose: Optional[str] = Field(None, max_length=100)
    keep_existing: Optional[bool] = Field(None, description="기존 주방 가구를 그대로 두고 계산 (기본은 철거하고 계산)")


class KitchenPicksIn(BaseModel):
    model_config = {"extra": "forbid"}
    slot: KitchenSlot
    skus: list[Sku] = Field(max_length=3, description="이 품목에서 비교할 모델 (같은 주방에 같이 넣지 않음)")
    qty: Optional[int] = Field(None, ge=1, le=2, description="같은 품목을 두 대 넣을 때만 2")


class KitchenSayIn(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(min_length=1, max_length=500)


class KitchenLayoutIn(BaseModel):
    model_config = {"extra": "forbid"}
    layout: int = Field(0, ge=0, le=5)


@app.get("/api/projects/{pid}/kitchen")
def kitchen(pid: str, s: Service = S):
    return s.kitchen(pid)


@app.put("/api/projects/{pid}/kitchen/brief")
def kitchen_brief(pid: str, body: KitchenBriefIn, s: Service = S):
    return s.kitchen_brief(pid, body.need, body.owned, body.purpose, body.keep_existing)


@app.put("/api/projects/{pid}/kitchen/picks")
def kitchen_picks(pid: str, body: KitchenPicksIn, s: Service = S):
    return s.kitchen_picks(pid, body.slot, body.skus, body.qty)


@app.post("/api/projects/{pid}/kitchen/say")
def kitchen_say(pid: str, body: KitchenSayIn, s: Service = S):
    return s.kitchen_say(pid, body.text)


@app.post("/api/projects/{pid}/kitchen/cases")
def kitchen_cases(pid: str, s: Service = S):
    return s.kitchen_cases(pid)


@app.post("/api/projects/{pid}/kitchen/cases/{cid}/preview")
def kitchen_preview(pid: str, cid: str, body: KitchenLayoutIn, s: Service = S):
    return s.kitchen_preview(pid, cid, body.layout)


@app.post("/api/projects/{pid}/kitchen/cases/{cid}/apply")
def kitchen_apply(pid: str, cid: str, body: KitchenLayoutIn, s: Service = S):
    return s.kitchen_apply(pid, cid, body.layout)


@app.delete("/api/projects/{pid}/placements/{plid}")
def delete_placement(pid: str, plid: str, keep_inside: bool = False, s: Service = S):
    # keep_inside: 맞춤장만 지우고 안에 넣은 가전은 그 자리에 남긴다
    return s.delete_placement(pid, plid, keep_inside=keep_inside)


@app.put("/api/projects/{pid}/site")
def set_site(pid: str, body: SiteIn, s: Service = S):
    return s.set_site(pid, body.north_deg, body.region, body.address, body.auto_north)


@app.get("/api/projects/{pid}/sim/daylight")
def daylight(pid: str, date: str, time: Optional[str] = None, heatmap: bool = True, path: bool = False, s: Service = S):
    return s.daylight(pid, date, time, heatmap, path)


@app.put("/api/projects/{pid}/router")
def set_router(pid: str, body: RouterIn, s: Service = S):
    return s.set_router(pid, body.center_xz, body.band, body.yaw_rad, body.channel_mhz, body.enclosure)


@app.put("/api/projects/{pid}/walls/{wid}/material")
def set_wall_material(pid: str, wid: str, body: WallMaterialIn, s: Service = S):
    return s.set_wall_material(pid, wid, body.material)


@app.get("/api/projects/{pid}/sim/wifi")
def wifi(pid: str, band: Optional[str] = None, s: Service = S):
    return s.wifi(pid, band)


@app.get("/api/projects/{pid}/sim/wifi/best")
def wifi_best(pid: str, band: str = "5", s: Service = S):
    if band not in ("2.4", "5", "6"):
        raise HTTPException(422, "band는 2.4, 5, 6")
    return s.wifi_best(pid, band)


class MarkIn(BaseModel):
    model_config = {"extra": "forbid"}
    center_xz: list[float] = Field(min_length=2, max_length=2)


@app.put("/api/projects/{pid}/marks/{name}")
def set_mark(pid: str, name: str, body: MarkIn, s: Service = S):
    return s.set_mark(pid, name, body.center_xz)


@app.delete("/api/projects/{pid}/marks/{name}")
def del_mark(pid: str, name: str, s: Service = S):
    return s.set_mark(pid, name, None)


@app.get("/api/projects/{pid}/life-check")
def life_check(pid: str, date: Optional[str] = None, s: Service = S):
    return s.life_check(pid, date)


@app.get("/api/projects/{pid}/sim/flow")
def flow(pid: str, s: Service = S):
    return s.flow(pid)


@app.get("/api/regions")
def regions():
    from sim.regions import REGIONS
    return REGIONS


@app.put("/api/projects/{pid}/objects/hidden")
def hide_objects(pid: str, body: HiddenManyIn, s: Service = S):
    return s.set_objects_hidden(pid, body.hidden, body.object_ids)


@app.post("/api/projects/{pid}/objects/scanned-appliances/clear")
def clear_scanned_appliances(pid: str, s: Service = S):
    return s.clear_scanned_appliances(pid)


@app.put("/api/projects/{pid}/objects/{oid}/pose")
def move_object(pid: str, oid: str, body: ObjectPoseIn, s: Service = S):
    return s.move_object(pid, oid, body.center_xz, body.yaw_rad, body.size_m, body.check)


@app.delete("/api/projects/{pid}/objects/{oid}/pose")
def reset_object(pid: str, oid: str, s: Service = S):
    return s.reset_object(pid, oid)


class LockIn(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=64, description="놓은 물건 placement_id 또는 스캔 가구 object_id")
    locked: bool = True


@app.put("/api/projects/{pid}/locked")
def lock_item(pid: str, body: LockIn, s: Service = S):
    return s.set_locked(pid, body.id, body.locked)


@app.put("/api/projects/{pid}/objects/{oid}/hidden")
def hide_object(pid: str, oid: str, body: HiddenIn, s: Service = S):
    return s.set_object_hidden(pid, oid, body.hidden)


@app.delete("/api/projects/{pid}/placements/{zid}/{sku}")
def unplace(pid: str, zid: str, sku: str, s: Service = S):
    return s.remove_product(pid, zid, sku)


class RenderBody(BaseModel):
    date: Optional[str] = None  # 주면 채광과 같은 해로 렌더 (YYYY-MM-DD)
    time: Optional[str] = None  # HH:MM


@app.post("/api/projects/{pid}/render")
def render(pid: str, body: Optional[RenderBody] = None, s: Service = S):
    return s.render(pid, body.date if body else None, body.time if body else None)


Coord = Annotated[float, Field(ge=-1000, le=1000)]


class ViewCamera(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pos: Annotated[list[Coord], Field(min_length=3, max_length=3)]     # 웹 3D 좌표 (m, Y가 위)
    target: Annotated[list[Coord], Field(min_length=3, max_length=3)]
    fov: float = Field(ge=10, le=120)                                   # 세로 화각 (도)


class PhotoProduct(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(pattern=r"^[A-Za-z0-9_.-]{2,40}$")
    box: Annotated[list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=4, max_length=4)]  # 화면 자리 (0~1)


class PhotoObject(BaseModel):
    """화면에 보이는 물건 하나: 배치 id, 스캔 가구 'obj:<id>', 공유기 'router'"""
    model_config = ConfigDict(extra="forbid")
    ref: str = Field(pattern=r"^(router|obj:[A-Za-z0-9_-]{1,40}|[A-Za-z0-9_-]{1,40})$")
    sku: Optional[str] = Field(None, pattern=r"^(decor:)?[A-Za-z0-9_.-]{2,40}$")  # unsaved preview item
    box: Annotated[list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=4, max_length=4)]  # 화면 자리 (0~1)


class PhotoDaylight(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")


class PhotorealIn(BaseModel):
    image: str = Field(max_length=12_000_000)  # 지금 3D 화면 (data URL)
    mask: str = Field(max_length=12_000_000)   # 같은 시점, LG 제품만 흰색
    reference_image: Optional[str] = Field(None, max_length=28_000_000)  # 원본 사진 (20MiB + base64)
    spot: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9_:-]{1,60}$")  # 둘러보기에서 들르는 곳 (곳마다 한 장씩 남긴다)
    camera: Optional[ViewCamera] = None  # 지금 시점. 이미지 AI를 못 쓸 때 서버의 Blender가 같은 자리에서 그린다
    products: Optional[list[PhotoProduct]] = Field(None, max_length=24)  # 화면에 보이는 LG 제품 (실제 사진을 참고로)
    daylight: Optional[PhotoDaylight] = None  # 채광 화면에서 고른 날짜·시각 (그 해로 비춘다)
    objects: Optional[list[PhotoObject]] = Field(None, max_length=120)  # 화면에 보이는 물건 전부 (이것만 그 자리에 그리게)
    frame: Optional[Annotated[list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=4, max_length=4)]] = None  # 3:2 판 안의 화면 자리


@app.post("/api/projects/{pid}/photoreal")
def photoreal(pid: str, body: PhotorealIn, s: Service = S):
    return s.photoreal(pid, body.image, body.mask, body.spot, body.camera.model_dump() if body.camera else None,
                       [x.model_dump() for x in body.products] if body.products else None,
                       body.daylight.model_dump() if body.daylight else None,
                       [x.model_dump() for x in body.objects] if body.objects is not None else None, body.frame,
                       reference_image=body.reference_image)


@app.get("/api/projects/{pid}/photoreal/spots")
def photoreal_spots(pid: str, s: Service = S):
    return s.photoreal_spots(pid)


@app.get("/api/projects/{pid}/photoreal/spots/{name}")
def photoreal_spot_file(pid: str, name: str, s: Service = S):
    p = s.photoreal_spot_path(pid, name)
    if p is None:
        raise HTTPException(404, "아직 생성되지 않음")
    return FileResponse(p, headers={"Cache-Control": "no-store"})


@app.get("/api/projects/{pid}/zones/{zid}/recommendations")
def recommend(pid: str, zid: str, category: Optional[str] = None, s: Service = S):
    return s.recommend(pid, zid, category)


@app.get("/api/projects/{pid}/results")
def results(pid: str, s: Service = S):
    return s.results(pid)


@app.post("/api/projects/{pid}/install-request", status_code=201)
def install_request(pid: str, body: RequestIn, s: Service = S):
    return s.create_install_request(pid, body.name, body.contact, body.address, body.preferred_at)


@app.get("/api/projects/{pid}/files/before.glb")
def before_file(pid: str, s: Service = S):
    return FileResponse(s.before_glb(pid), headers={"Cache-Control": "no-store"})


# ---- 우리 집 정보 · 보유 가전 · 설비 핀 (docs/specs/utility-pins.md) ----
class _Strict(BaseModel):
    model_config = {"extra": "forbid"}


class ApplianceIn(_Strict):
    category: str = Field(min_length=1, max_length=40)
    sku: Optional[str] = Field(default=None, max_length=40)


class SpaceIn(_Strict):
    on: bool = False
    sink: Literal["keep", "move", "unknown"] = "unknown"
    utility: Literal["existing", "consider", "unknown"] = "unknown"


class SpacesIn(_Strict):
    kitchen: Optional[SpaceIn] = None
    living: Optional[SpaceIn] = None
    veranda: Optional[SpaceIn] = None
    other: Optional[SpaceIn] = None


class HomeProfileIn(_Strict):
    people: Literal["1인", "2인", "3인", "4인 이상", "unknown"] = "unknown"
    people_count: Optional[int] = Field(None,strict=True,ge=1,le=12)
    comparison_space: Optional[Literal["kitchen","living","bedroom","utility","other"]] = None
    comparison_zone_id: Optional[str] = Field(None,min_length=1,max_length=40)
    owned: Optional[list[ApplianceIn]] = Field(default=None, max_length=30)
    planned: list[ApplianceIn] = Field(default_factory=list, max_length=30)
    remodel: Literal["none", "partial", "full", "unknown"] = "unknown"
    spaces: SpacesIn = Field(default_factory=SpacesIn)
    area_m2: Optional[float] = Field(None,strict=True,gt=0,le=2000,allow_inf_nan=False)


XZ = Annotated[list[float], Field(min_length=2, max_length=2)]


class OwnedPlaceIn(_Strict):
    center_xz: XZ
    yaw_rad: float = 0.0
    wall_id: Optional[str] = Field(default=None, max_length=40)
    precision: Literal["exact", "approx"] = "exact"
    approx_label: Optional[str] = Field(default=None, max_length=40)
    source: Literal["user", "measured", "floorplan", "scan"] = "user"
    host_id: Optional[str] = Field(default=None, max_length=40, description="가구 칸에 넣었으면 그 가구 배치 id")
    space: Optional[Literal["kitchen", "living", "veranda", "other"]] = Field(default=None, description="온보딩 공간. 영역 안이면 영역 용도를 따른다")


class PlanPlaceIn(_Strict):
    center_xz: XZ
    yaw_rad: float = 0.0


class OwnedPatch(_Strict):
    place: Optional[OwnedPlaceIn] = None
    plan_place: Optional[PlanPlaceIn] = None
    keep: Optional[bool] = None


class OwnedRegister(_Strict):
    category: CatalogCategory
    zone_id: str = Field(min_length=1, max_length=40)
    model: Optional[str] = Field(None, max_length=100)
    dimensions_mm: Optional[tuple[Annotated[float, Field(gt=0, le=10000, allow_inf_nan=False)],
                                  Annotated[float, Field(gt=0, le=10000, allow_inf_nan=False)],
                                  Annotated[float, Field(gt=0, le=10000, allow_inf_nan=False)]]] = None


class RouteIn(_Strict):
    length_m: Optional[float] = Field(default=None, gt=0, le=30, description="직접 잰 실제 호스·배관 경로 길이 (m)")
    note: Optional[str] = Field(default=None, max_length=80)


class PinIn(_Strict):
    kind: Literal["power", "water", "drain"]
    status: Literal["existing", "estimated", "candidate"]
    source: Literal["user", "measured", "floorplan", "scan", "estimate"] = "user"
    xz: XZ
    wall_id: Optional[str] = Field(default=None, max_length=40)
    height_m: Optional[float] = Field(default=None, ge=0, le=3)
    route: Optional[RouteIn] = None
    conn_checked: bool = False
    for_id: Optional[str] = Field(default=None, max_length=40)
    from_pin: Optional[str] = Field(default=None, max_length=40)
    space: Optional[Literal["kitchen", "living", "veranda", "other"]] = Field(default=None, description="온보딩 공간. 영역 안이면 영역 용도를 따른다")


class PinPatch(_Strict):
    status: Optional[Literal["existing", "estimated", "candidate"]] = None
    confirm: bool = False
    xz: Optional[XZ] = None
    wall_id: Optional[str] = Field(default=None, max_length=40)
    height_m: Optional[float] = Field(default=None, ge=0, le=3)
    route: Optional[RouteIn] = None
    conn_checked: Optional[bool] = None
    for_id: Optional[str] = Field(default=None, max_length=40)
    space: Optional[Literal["kitchen", "living", "veranda", "other"]] = None


@app.get("/api/home/template")
def home_template(s: Service = S):
    return s.home_template()


@app.get("/api/projects/{pid}/home")
def home_get(pid: str, s: Service = S):
    return s.get_home(pid)


@app.put("/api/projects/{pid}/home/profile")
def home_profile(pid: str, body: HomeProfileIn, s: Service = S):
    data=body.model_dump(exclude_unset=True)
    # An omitted choice is preserved; owned:null retains the original contract.
    if data.get("owned",False) is None:
        data.pop("owned")
    return s.put_home_profile(pid,data)


@app.post("/api/projects/{pid}/home/skip")
def home_skip(pid: str, s: Service = S):
    return s.skip_home(pid)


@app.post("/api/projects/{pid}/owned", status_code=201)
def owned_register(pid: str, body: OwnedRegister, s: Service = S):
    return s.register_owned(pid, body.model_dump())


class OwnedFromScan(_Strict):
    object_id: str = Field(min_length=1, max_length=80)


@app.post("/api/projects/{pid}/owned/from-scan", status_code=201)
def owned_from_scan(pid: str, body: OwnedFromScan, s: Service = S):
    return s.own_scanned(pid, body.object_id)


@app.delete("/api/projects/{pid}/owned/{oid}")
def owned_delete(pid: str, oid: str, s: Service = S):
    return s.delete_owned(pid, oid)


@app.patch("/api/projects/{pid}/owned/{oid}")
def owned_patch(pid: str, oid: str, body: OwnedPatch, s: Service = S):
    return s.patch_owned(pid, oid, body.model_dump(exclude_unset=True))


@app.post("/api/projects/{pid}/pins")
def pin_add(pid: str, body: PinIn, s: Service = S):
    return s.add_pin(pid, body.model_dump())


@app.patch("/api/projects/{pid}/pins/{pin_id}")
def pin_patch(pid: str, pin_id: str, body: PinPatch, s: Service = S):
    return s.patch_pin(pid, pin_id, body.model_dump(exclude_unset=True))


@app.delete("/api/projects/{pid}/pins/{pin_id}")
def pin_delete(pid: str, pin_id: str, s: Service = S):
    return s.delete_pin(pid, pin_id)


@app.get("/api/projects/{pid}/utility-check")
def utility_check(pid: str, s: Service = S):
    return s.utility_check(pid)


@app.get("/api/projects/{pid}/install-check")
def install_check(pid: str, s: Service = S):
    return s.install_check(pid)


# ---- 함께 보는 기준본 (docs/superpowers/specs/2026-12-19-handover-design.md) ----
Mm = Annotated[int, Field(ge=0, le=10000)]
Txt = lambda n: Optional[Annotated[str, Field(max_length=n)]]  # noqa: E731


class HoAccessIn(BaseModel):
    model_config = {"extra": "forbid"}
    elevator: Optional[Literal["passenger", "freight", "ladder", "stairs"]] = None
    door_mm: Optional[Mm] = None
    note: Txt(200) = None


class HoCabinetIn(BaseModel):
    model_config = {"extra": "forbid"}
    base_w_mm: Optional[Mm] = None
    plinth_h_mm: Optional[Mm] = None
    plinth_material: Txt(40) = None
    top_material: Txt(40) = None
    gas_oven: Optional[bool] = None


class HoContactIn(BaseModel):
    model_config = {"extra": "forbid"}
    name: Txt(50) = None
    phone: Txt(50) = None
    address: Txt(200) = None


class HandoverProfileIn(BaseModel):
    model_config = {"extra": "forbid"}
    journey: Optional[Literal["remodel", "move_new", "move_existing"]] = None
    move_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    work_from: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    work_to: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    access: Optional[HoAccessIn] = None
    cabinet: Optional[HoCabinetIn] = None
    drain_h_mm: Optional[Mm] = None
    contact: Optional[HoContactIn] = None


class HandoverLinkIn(BaseModel):
    model_config = {"extra": "forbid"}
    role: Literal["designer", "installer"]
    with_contact: Optional[bool] = None
    code: Optional[str] = Field(default=None, min_length=1, max_length=20)
    direct: bool = False  # 코드 없이 기사에게 바로 (집을 맡은 기사, 없으면 승인된 기사 모두가 보고 한 명이 맡는다)


class HoValuesIn(BaseModel):
    model_config = {"extra": "forbid"}
    w_mm: Optional[Annotated[int, Field(ge=1, le=10000)]] = None
    h_mm: Optional[Annotated[int, Field(ge=1, le=10000)]] = None
    d_mm: Optional[Annotated[int, Field(ge=1, le=10000)]] = None


class HandoverAnswerIn(BaseModel):
    model_config = {"extra": "forbid"}
    item_id: str = Field(min_length=1, max_length=120)
    status: Literal["ok", "issue"]
    values: Optional[HoValuesIn] = None
    note: Txt(300) = None
    sig: Optional[str] = Field(default=None, max_length=20)


def handover_reader(pid: str, t: Optional[str] = None, x_share_token: Optional[str] = Header(None),
                    authorization: Optional[str] = Header(None), s: Service = S) -> None:
    """역할 링크 토큰과 연락처가 들어 있다: 보기(GET)라도 고객 링크나 주인·기사·관리자만"""
    if gate.enabled() and not gate.allowed(s, pid, x_share_token or t, authorization):
        raise Forbidden("이 집의 고객 링크가 아닙니다")


@app.get("/api/projects/{pid}/handover", dependencies=[Depends(handover_reader)])
def handover_view(pid: str, s: Service = S):
    return s.handover_view(pid)


@app.get("/api/projects/{pid}/handover/rev", dependencies=[Depends(handover_reader)])
def handover_rev(pid: str, s: Service = S):
    return {"rev": s.handover_rev(pid)}


@app.get("/api/me/handovers")
def my_handovers(u: dict = ME, s: Service = S):
    return s.my_handovers(u)


@app.post("/api/me/handovers/{token}/take")
def take_handover(token: str = Path(max_length=64), u: dict = TECH, s: Service = S):
    """기사 모두에게 온 집을 내가 맡는다"""
    return s.take_handover(token, u)


# ---- 기사 메모 (요소마다, 고객에게는 안 보임) ----
class NoteIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: Literal["wall", "opening", "object", "placement"]
    id: str = Field(min_length=1, max_length=80)
    label: Optional[str] = Field(default=None, max_length=80)
    xz: Optional[list[float]] = Field(default=None, min_length=2, max_length=2)
    text: str = Field(max_length=500)


class NotePatchIn(BaseModel):
    model_config = {"extra": "forbid"}
    done: bool


@app.get("/api/projects/{pid}/notes")
def list_notes(pid: str, u: dict = TECH, s: Service = S):
    return s.list_notes(pid, u)


@app.post("/api/projects/{pid}/notes", status_code=201)
def add_note(pid: str, body: NoteIn, u: dict = TECH, s: Service = S):
    return s.add_note(pid, u, body.kind, body.id, body.text, label=body.label, xz=body.xz)


@app.patch("/api/projects/{pid}/notes/{nid}")
def patch_note(pid: str, nid: str, body: NotePatchIn, u: dict = TECH, s: Service = S):
    return s.set_note_done(pid, nid, u, body.done)


@app.delete("/api/projects/{pid}/notes/{nid}", status_code=204)
def delete_note(pid: str, nid: str, u: dict = TECH, s: Service = S):
    s.delete_note(pid, nid, u)


@app.get("/api/notes/counts")
def note_counts(u: dict = TECH, s: Service = S):
    """집마다 안 끝낸 기사 메모 수"""
    return s.note_counts()


@app.put("/api/projects/{pid}/handover/profile")
def handover_profile(pid: str, body: HandoverProfileIn, s: Service = S):
    return s.set_handover_profile(pid, body.model_dump(exclude_unset=True))


@app.post("/api/projects/{pid}/handover/versions")
def handover_freeze(pid: str, s: Service = S):
    return s.freeze_handover(pid)


@app.post("/api/projects/{pid}/handover/links")
def handover_link(pid: str, body: HandoverLinkIn, s: Service = S):
    return s.create_handover_link(pid, body.role, body.with_contact, body.code, direct=body.direct)


@app.delete("/api/projects/{pid}/handover/links/{lid}", status_code=204)
def handover_unlink(pid: str, lid: str, s: Service = S):
    s.revoke_handover_link(pid, lid)


@app.post("/api/projects/{pid}/handover/answers/{aid}/apply")
def handover_apply(pid: str, aid: str, s: Service = S):
    return s.apply_handover_measure(pid, aid)


@app.get("/api/handover/{token}")
def handover_role_view(token: str = Path(max_length=64), s: Service = S):
    return s.handover_for_token(token)


@app.get("/api/handover/{token}/rev")
def handover_role_rev(token: str = Path(max_length=64), s: Service = S):
    return {"rev": s.handover_rev_for_token(token)}


@app.post("/api/handover/{token}/answers")
def handover_answer(body: HandoverAnswerIn, token: str = Path(max_length=64), s: Service = S):
    vals = body.values.model_dump(exclude_none=True) if body.values else None
    return s.answer_handover(token, body.item_id, body.status, vals or None, body.note, body.sig)


class BenefitsEstimateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    models: Optional[list[Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{2,40}$")]]] = Field(None, max_length=20)
    preferred_channel: Optional[str] = Field("LGE.COM", max_length=40)
    preferred_card_issuer: Optional[str] = Field(None, max_length=40)
    include_affiliate_cards: bool = True


@app.post("/api/projects/{pid}/benefits/estimate")
async def estimate_project_benefits_post(pid: str, body: BenefitsEstimateIn, s: Service = S):
    return await run_in_threadpool(
        s.estimate_benefits,
        pid,
        body.models,
        body.preferred_channel,
        body.preferred_card_issuer,
        body.include_affiliate_cards,
    )


@app.get("/api/projects/{pid}/benefits/estimate")
async def estimate_project_benefits_get(
    pid: str,
    channel: Optional[str] = Query("LGE.COM", max_length=40),
    card_issuer: Optional[str] = Query(None, max_length=40),
    include_affiliate_cards: bool = Query(True),
    s: Service = S,
):
    return await run_in_threadpool(s.estimate_benefits, pid, None, channel, card_issuer, include_affiliate_cards)


@app.post("/api/projects/{pid}/floorplan", status_code=201)
async def upload_floorplan(pid: str, file: UploadFile = File(...), s: Service = S):
    data = await _read_upload_limited(file, MAX_PLAN_UPLOAD, "도면 파일이 너무 커요. 20MB 아래로 올려 주세요")
    s.set_floorplan(pid, data, file.filename or "floorplan.png")
    return await run_in_threadpool(s.apply_floorplan, pid)  # 스캔한 집이면 도면 치수로 벽 길이를 맞춘다


class PlanPlaceIn(BaseModel):
    model_config = {"extra": "forbid"}
    auto: bool = False
    rot_deg: float | None = None
    scale: float | None = None
    tx: float | None = None
    ty: float | None = None


@app.get("/api/projects/{pid}/floorplan/compare")
def get_floorplan_compare(pid: str, s: Service = S):
    """도면에 적힌 치수와 만든 집의 같은 구간 길이 비교"""
    return s.floorplan_compare(pid)


class NewOpeningIn(_Strict):
    type: Literal["door", "window"]
    offset_m: float = Field(ge=0, le=100)  # 벽 start에서
    width_m: float = Field(ge=0.4, le=6)


class WallOpeningIn(NewOpeningIn):
    wall_id: str = Field(min_length=1, max_length=40)


class NewWallIn(_Strict):
    start: XZ
    end: XZ
    openings: list[NewOpeningIn] = Field(default_factory=list, max_length=10)


class WallsIn(_Strict):
    remove: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=300)
    add: list[NewWallIn] = Field(default_factory=list, max_length=100)
    openings: list[WallOpeningIn] = Field(default_factory=list, max_length=100)  # 남은 벽에 넣을 문·창
    remove_openings: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=300)


@app.get("/api/projects/{pid}/walls/check")
def get_wall_check(pid: str, s: Service = S):
    """도면 벽 확인 화면: 벽·문·창과 밑에 깔 도면 그림 자리. 도면에서 온 벽이 아니면 needed=false"""
    return s.wall_check(pid)


@app.put("/api/projects/{pid}/walls")
async def put_walls(pid: str, body: WallsIn, s: Service = S):
    """벽 확인 결과를 한 번에 저장: 지울 벽, 새로 그린 벽 (m), 넣고 뺄 문·창. 3D를 다시 만든다"""
    put = [(i, o.type, o.offset_m, o.width_m) for i, w in enumerate(body.add) for o in w.openings]
    put += [(o.wall_id, o.type, o.offset_m, o.width_m) for o in body.openings]
    return await run_in_threadpool(s.edit_walls, pid, body.remove, [(w.start, w.end) for w in body.add], put, body.remove_openings)


@app.get("/api/projects/{pid}/floorplan/place")
def get_floorplan_place(pid: str, s: Service = S):
    return s.floorplan_place(pid)


@app.put("/api/projects/{pid}/floorplan/place")
def put_floorplan_place(pid: str, body: PlanPlaceIn, s: Service = S):
    """스캔한 부분을 도면 위 어디에 놓을지: 사람이 놓은 자리 또는 auto=true면 코드가 다시 찾은 자리"""
    return s.set_floorplan_place(pid, body.rot_deg, body.scale, body.tx, body.ty, auto=body.auto)


class PlanSearchIn(BaseModel):
    model_config = {"extra": "forbid"}
    at: Annotated[list[float], Field(min_length=2, max_length=2, description="도면에서 짚은 점 (도면 좌표 m)")]
    radius_m: float = Field(default=2.0, ge=0.5, le=5.0)


@app.post("/api/projects/{pid}/floorplan/search")
def post_floorplan_search(pid: str, body: PlanSearchIn, s: Service = S):
    """도면에서 짚은 점 둘레만 스캔 자리를 다시 찾는다. 확정이면 합치고, 아니면 후보(floorplan.match)만 돌려준다"""
    return s.search_floorplan_place(pid, body.at, body.radius_m)


class PlanChoiceIn(BaseModel):
    model_config = {"extra": "forbid"}
    key: str = Field(min_length=1, max_length=64)
    pick: Literal["scan", "plan"]


@app.put("/api/projects/{pid}/floorplan/choice")
def put_floorplan_choice(pid: str, body: PlanChoiceIn, s: Service = S):
    """도면과 다른 벽 하나를 스캔대로/도면대로"""
    return s.set_floorplan_choice(pid, body.key, body.pick)


@app.delete("/api/projects/{pid}/floorplan")
def delete_floorplan(pid: str, s: Service = S):
    return s.clear_floorplan(pid)


@app.get("/api/projects/{pid}/files/floorplan")
def floorplan_file(pid: str, fit: Optional[str] = None, s: Service = S):
    """fit: 벽 확인 화면이 받은 값이면 만든 벽 자리에 맞춰 늘이고 줄인 그림 (값은 캐시를 새로 받게 하는 데만 쓴다)"""
    hit = s.floorplan_fit_path(pid) if fit else s.floorplan_path(pid)
    if hit is None:
        raise HTTPException(404, "도면 없음")
    headers = {"Cache-Control": "no-store", "Content-Security-Policy": "sandbox"}
    if hit[1] == "application/pdf":
        headers["Content-Disposition"] = 'attachment; filename="floorplan.pdf"'
    return FileResponse(hit[0], media_type=hit[1], headers=headers)


@app.get("/api/projects/{pid}/files/{name}")
def project_file(pid: str, name: str, s: Service = S):
    allowed = {"scene.glb": "scene/scene.glb", "render.png": "scene/render.png", "photoreal.png": "scene/photoreal.png",
               "room.json": "scan/room.json"}
    if name not in allowed:
        raise HTTPException(404)
    s.get_project(pid)
    p = s.scene_file(pid) if name == "scene.glb" else s.pdir(pid) / allowed[name]
    if not p.exists():
        raise HTTPException(404, "아직 생성되지 않음")
    return FileResponse(p, headers={"Cache-Control": "no-store"})


def find_conditions(
    category: Optional[str] = None,
    use: Optional[str] = Query(None, description="공간 용도 (kitchen, living, ...)"),
    install: Optional[Literal["built_in", "freestanding"]] = None,
    capacity_min: Optional[float] = Query(None, ge=0, description="용량 L 이상"),
    capacity_max: Optional[float] = Query(None, ge=0, description="용량 L 이하"),
    color: Optional[Literal["화이트", "베이지", "실버·그레이", "블랙", "그린", "기타"]] = None,
    price_min: Optional[int] = Query(None, ge=0, description="원"),
    price_max: Optional[int] = Query(None, ge=0, description="원"),
    space_w: Optional[float] = Query(None, gt=0, le=20000, description="설치 공간 폭 mm"),
    space_h: Optional[float] = Query(None, gt=0, le=20000, description="설치 공간 높이 mm"),
    space_d: Optional[float] = Query(None, gt=0, le=20000, description="설치 공간 깊이 mm"),
    fits_only: bool = False,
    sort: Literal["recommended", "size", "price"] = "recommended",
    limit: Optional[int] = Query(None, ge=1, le=500),
) -> Conditions:
    return Conditions(category=category, zone=use, install=install, capacity_min=capacity_min, capacity_max=capacity_max,
                      color=color, price_min=price_min, price_max=price_max, space_w=space_w, space_h=space_h,
                      space_d=space_d, fits_only=fits_only, sort=sort, limit=limit)


@app.get("/api/catalog/find")
def catalog_find(cond: Conditions = Depends(find_conditions), s: Service = S):
    """조건(종류·용량·색상·가격·설치 공간)으로 제품 찾기. 판정과 순서는 서버가 계산한다."""
    return s.find(cond)


@app.get("/api/projects/{pid}/find")
def project_find(pid: str, zone_id: Optional[str] = None, cond: Conditions = Depends(find_conditions), s: Service = S):
    """같은 조건 찾기를 우리 집 기준으로: 공간 치수를 안 넣으면 그려 둔 영역에 들어가는지로 판정한다."""
    return s.find(cond, pid, zone_id)


@app.get("/api/catalog/families")
def catalog_families(s: Service = S):
    return [{**family, "variants": [{**v, "benefit": s.benefit(v["sku"], v.get("price_krw"))}
                                    for v in family["variants"]]}
            for family in s.catalog.visible_families()]


@app.get("/api/catalog/benefits")
def catalog_benefits(s: Service = S):
    """할인 기준 시각·카드 결제일 할인 조건·안내 문구. 모델별 할인은 /api/catalog 각 제품의 benefit."""
    return s.benefits_meta()


@app.get("/api/catalog")
def catalog(category: Optional[str] = None, zone: Optional[str] = None, q: Optional[str] = None, s: Service = S):
    from core.catalog_query import category_metadata
    from core.plan_eligibility import plan_eligible
    metadata = {row["id"]: row for row in category_metadata(s.catalog.search())}
    place = s.place_clearances()  # 벽에 붙이는 여유와 공식 판정 데이터는 구분한다.
    return [{**p.model_dump(), "category_label": metadata.get(p.category, {}).get("label", p.category),
             "capabilities": {**(p.model_dump().get("capabilities") or {}), "auto_layout": plan_eligible(p.sku)},
             "category_aliases": metadata.get(p.category, {}).get("aliases", []),
             "benefit": s.benefit(p.sku, p.price_krw),
             **({"place_clearance_mm": place[p.sku]} if p.sku in place else {})}
            for p in s.catalog.search(category, zone, q, global_model_query=bool(q))]


SAMPLES = {"synthetic_room.usdz", "apt_living_kitchen.usdz", "studio_living.usdz", "ugscan_2026-11-18.usdz"}


@app.get("/api/samples/{name}")
def sample_scan(name: str):
    if name not in SAMPLES:
        raise HTTPException(404)
    return FileResponse(config.ROOT / "data" / "samples" / name, filename=name)


# ---- 업로드 조명과 세탁 적층: 미리보기·저장은 같은 Service 판정 사용 ----
PointXZ = Annotated[list[FiniteFloat], Field(min_length=2, max_length=2)]


class CeilingZoneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=80)
    kind: Literal["ceiling", "beam", "opening"]
    polygon_m: list[PointXZ] = Field(min_length=3, max_length=128)
    height_mm: Optional[FiniteFloat] = Field(None, ge=100, le=20000)
    source: Optional[str] = Field(None, max_length=80)
    confirmed: bool = Field(False, strict=True)


class CeilingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_mm: Optional[FiniteFloat] = Field(None, ge=100, le=20000)
    base_source: Optional[str] = Field(None, max_length=80)
    base_confirmed: Optional[bool] = Field(None, strict=True)
    zones: Optional[list[CeilingZoneIn]] = Field(None, max_length=80)


class LightSiteChecksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    power: Optional[bool] = Field(None, strict=True)
    support: Optional[bool] = Field(None, strict=True)
    manufacturer_installation: Optional[bool] = Field(None, strict=True)


class LightPoseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    table_id: Optional[str] = Field(None, min_length=1, max_length=80)
    support_id: Optional[str] = Field(None, min_length=1, max_length=80)
    wall_id: Optional[str] = Field(None, min_length=1, max_length=80)
    center_xz: Optional[list[FiniteFloat]] = Field(None, min_length=2, max_length=2)
    gap_mm: Optional[FiniteFloat] = Field(None, ge=0, le=20000)
    bottom_mm: Optional[FiniteFloat] = Field(None, ge=0, le=20000)
    height_mm: Optional[FiniteFloat] = Field(None, ge=0, le=20000)
    ceiling_void_mm: Optional[FiniteFloat] = Field(None, ge=0, le=2000)
    length_mm: Optional[FiniteFloat] = Field(None, gt=0, le=20000)
    spacing_mm: Optional[FiniteFloat] = Field(None, ge=0, le=20000)
    row_rad: Optional[FiniteFloat] = None
    follow: Optional[bool] = Field(None, strict=True)
    on: Optional[bool] = Field(None, strict=True)
    site_checks: Optional[LightSiteChecksIn] = None
    dry_run: bool = Field(True, strict=True)


class LightPlaceIn(LightPoseIn):
    model: str = Field(min_length=1, max_length=80)


class LightPatchIn(LightPoseIn):
    snap_table: Optional[bool] = Field(None, strict=True)


@app.get("/api/ceiling-lights/models")
def light_models(s: Service = S):
    return s.light_models()


@app.get("/api/projects/{pid}/ceiling")
def ceiling_info(pid: str, s: Service = S):
    return s.ceiling_info(pid)


@app.put("/api/projects/{pid}/ceiling")
def set_ceiling(pid: str, body: CeilingIn, s: Service = S):
    return {**s.set_ceiling(pid, body.model_dump(exclude_unset=True)), "applied": True}


@app.post("/api/projects/{pid}/ceiling-lights")
def place_light(pid: str, body: LightPlaceIn, s: Service = S):
    return s.place_light(pid, body.model_dump(exclude_none=True))


@app.patch("/api/projects/{pid}/ceiling-lights/{light_id}")
def update_light(pid: str, light_id: str, body: LightPatchIn, s: Service = S):
    return s.update_light(pid, light_id, body.model_dump(exclude_none=True))


@app.delete("/api/projects/{pid}/ceiling-lights/{light_id}")
def delete_light(pid: str, light_id: str, s: Service = S):
    return s.delete_light(pid, light_id)


class CurtainTargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["opening", "placement"]
    id: str = Field(min_length=1, max_length=80)


class CurtainPlaceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1, max_length=80)
    target: CurtainTargetIn
    mount: Optional[Literal["ceiling", "wall_top"]] = None
    outer_color: Optional[str] = Field(None, min_length=1, max_length=40)
    replace: bool = Field(False, strict=True)
    dry_run: bool = Field(False, strict=True)


class CurtainPatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inner_open: Optional[FiniteFloat] = Field(None, ge=0, le=1)
    outer_open: Optional[FiniteFloat] = Field(None, ge=0, le=1)
    outer_color: Optional[str] = Field(None, min_length=1, max_length=40)
    mount: Optional[Literal["ceiling", "wall_top"]] = None
    target: Optional[CurtainTargetIn] = None
    dry_run: bool = Field(False, strict=True)


@app.get("/api/curtains/models")
def curtain_models(s: Service = S):
    return s.curtain_models()


@app.get("/api/projects/{pid}/curtains/windows")
def curtain_windows(pid: str, s: Service = S):
    return s.curtain_windows(pid)


@app.post("/api/projects/{pid}/curtains")
def place_curtain(pid: str, body: CurtainPlaceIn, s: Service = S):
    return s.place_curtain(pid, body.model_dump(exclude_none=True))


@app.patch("/api/projects/{pid}/curtains/{curtain_id}")
def update_curtain(pid: str, curtain_id: str, body: CurtainPatchIn, s: Service = S):
    return s.update_curtain(pid, curtain_id, body.model_dump(exclude_none=True))


@app.delete("/api/projects/{pid}/curtains/{curtain_id}")
def delete_curtain(pid: str, curtain_id: str, s: Service = S):
    return s.delete_curtain(pid, curtain_id)


class LaundryStackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lower_id: str = Field(min_length=1, max_length=80)
    upper_id: Optional[str] = Field(None, min_length=1, max_length=80)
    upper_sku: Optional[str] = Field(None, min_length=1, max_length=40)
    kit_sku: Optional[str] = Field(None, min_length=1, max_length=40)
    dry_run: bool = Field(True, strict=True)


@app.get("/api/projects/{pid}/placements/{placement_id}/laundry")
def laundry_options(pid: str, placement_id: str, s: Service = S):
    return s.laundry_options(pid, placement_id)


@app.post("/api/projects/{pid}/laundry-stacks")
def stack_laundry(pid: str, body: LaundryStackIn, s: Service = S):
    if (body.upper_id is None) == (body.upper_sku is None):
        raise HTTPException(422, "놓은 건조기 또는 선택한 건조기 모델을 하나만 지정해 주세요")
    return s.laundry_stack(pid, **body.model_dump(exclude_none=True))


class DoorPocketIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    length_mm: Optional[FiniteFloat] = Field(None, ge=100, le=6000)
    depth_mm: Optional[FiniteFloat] = Field(None, ge=10, le=400)
    structure_ok: bool = Field(False, strict=True)
    services_ok: bool = Field(False, strict=True)
    by: Optional[Literal["technician", "customer", "floorplan", "builder"]] = None
    evidence: Optional[str] = Field(None, max_length=800)
    confirmed: Optional[bool] = Field(None, strict=True)  # computed again by Service


class DoorStateValueIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: FiniteFloat = Field(0, ge=0, strict=True)
    unit: Optional[Literal["mm", "deg"]] = None


class DoorPutIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    door_id: str = Field(min_length=1, max_length=20)
    face: Literal["left", "right"]
    operation: Literal["wall_slide", "pocket", "swing"]
    open_to: Optional[Literal["start", "end"]] = None
    hinge: Optional[Literal["start", "end"]] = None
    operation_evidence: Optional[str] = Field(None, max_length=800)
    pocket: Optional[DoorPocketIn] = None
    state: Optional[DoorStateValueIn] = None
    limit: Optional[dict] = None  # legacy preview hint, never trusted or persisted
    dry_run: bool = Field(False, strict=True)


class DoorStateIn(DoorStateValueIn):
    limit: Optional[dict] = None


@app.get("/api/doors/models")
def door_models(s: Service = S):
    return s.door_models()


@app.put("/api/projects/{pid}/doors/{opening_id}")
def put_door(pid: str, opening_id: str, body: DoorPutIn, s: Service = S):
    return s.put_door(pid, opening_id, **body.model_dump(exclude_none=True))


@app.patch("/api/projects/{pid}/doors/{install_id}/state")
def set_door_state(pid: str, install_id: str, body: DoorStateIn, s: Service = S):
    return s.set_door_state(pid, install_id, body.value, body.limit)


@app.delete("/api/projects/{pid}/doors/{install_id}")
def delete_door(pid: str, install_id: str, s: Service = S):
    return s.delete_door(pid, install_id)


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")


def run():
    import uvicorn
    from core.store_pg import DatabaseSetupError
    try:
        get_service()  # 저장소 설정이 틀렸으면 첫 요청이 아니라 켤 때 확인할 점을 보이고 멈춘다
    except DatabaseSetupError as e:
        raise SystemExit(str(e)) from None
    uvicorn.run("api.main:app", host=os.getenv("API_HOST", "127.0.0.1"), port=int(os.getenv("API_PORT", 8000)))


if __name__ == "__main__":
    run()
