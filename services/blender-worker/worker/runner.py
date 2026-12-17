"""작업 실행기: 스캔 처리·씬 갱신. Blender가 있으면 bpy, 없으면 순수 Python 폴백."""
from __future__ import annotations

from contextlib import contextmanager
import json
import math
import os
import shutil
import subprocess
import threading
from pathlib import Path

from core.models import Room
from core.store import atomic_write_text

from .converter import convert_usdz
from .tidy import tidy_objects
from .glb import boxes_for_room, room_to_glb
from .plan_render import render_png
from .pointcloud import read_ply
from .sidecar import NAME as SIDECAR, read_sidecar

SCRIPT = Path(__file__).parent / "bpy_scripts" / "build_scene.py"
# 웹과 같은 제품·가구 모델을 렌더에도 쓴다 (build_products.py, build_furniture.py 결과)
MODELS_DIR = Path(__file__).resolve().parents[3] / "apps" / "web" / "models" / "products"
FURNITURE_DIR = MODELS_DIR.parent / "furniture"
WEB_DIR = MODELS_DIR.parents[1]  # apps/web (조명 모델 경로 models/lights/*.glb의 기준)
_BLENDER_LOCK = threading.Lock()  # 작은 서버라 Blender는 한 번에 하나만 돈다


def blender_bin() -> str | None:
    return os.getenv("BLENDER_BIN") or shutil.which("blender")


def process_scan(usdz: Path, out_dir: Path) -> Room:
    """스캔 → room.json. 전용 앱 묶음에서 꺼낸 points.ply·objects.json이 USDZ 옆에 있으면 물체를 그것으로 다시 잡는다 (worker/pointcloud.py)"""
    out_dir.mkdir(parents=True, exist_ok=True)
    ply, layers, info = usdz.parent / "points.ply", usdz.parent / "objects.json", usdz.parent / SIDECAR
    points = read_ply(ply.read_bytes()) if ply.exists() else None
    layer_file = json.loads(layers.read_text(encoding="utf-8")) if layers.exists() else None
    sidecar = read_sidecar(info.read_bytes()) if info.exists() else None  # 룸스캔 정보 파일: 형식이 다르면 없는 것처럼 (worker/sidecar.py)
    room = tidy_objects(convert_usdz(usdz, points=points, layers=layer_file, sidecar=sidecar))  # 서로 파고든 스캔 가구를 푼다 (변환기는 스캔 그대로, 집에 쓸 때 바로잡는다)
    atomic_write_text(out_dir / "room.json", room.model_dump_json(indent=2), encoding="utf-8")
    return room


@contextmanager
def _blender_file_lock(lock_path: Path):
    """API ↔ MCP 동시 Blender 실행 충돌을 막는 프로세스 간 파일 락."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+b")
    try:
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                fh.write(b"\0")
                fh.flush()
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        except OSError:
            pass
        yield
    finally:
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        fh.close()


def use_blender() -> str | None:
    """렌더는 상자 목록만 받으므로 스캔 파일이 없는 집(도면으로 만든 집)도 쓴다"""
    exe = blender_bin()
    return exe if exe and os.getenv("USE_BLENDER", "1") == "1" else None


def _run_blender(exe: str, job: dict, out_dir: Path, png: Path) -> bool:
    """job을 넘겨 Blender를 화면 없이 돌린다. 실패하면 blender.log를 남기고 False"""
    job_p = out_dir / "job.json"
    job_p.write_text(json.dumps(job), encoding="utf-8")
    png.unlink(missing_ok=True)
    cmd = [exe, "-b", "-P", str(SCRIPT), "--", "--job", str(job_p)]
    if os.name == "posix" and shutil.which("nice"):  # 렌더하는 동안에도 웹 요청이 밀리지 않게
        cmd = ["nice", "-n", "10", *cmd]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=int(os.getenv("BLENDER_TIMEOUT_S", 300)))
        log, ok = r.stdout[-20000:] + r.stderr[-20000:], r.returncode == 0 and png.exists()
    except (OSError, subprocess.TimeoutExpired) as e:
        log, ok = f"{type(e).__name__}: {e}", False
    if not ok:
        (out_dir / "blender.log").write_text(log, encoding="utf-8")
    return ok


def light_jobs(state: dict) -> list[dict]:
    """웹에 단 조명 → Blender가 읽을 [{light, model, glb}]. 모르는 모델·안 보이는 조명(높이 미정)은 뺀다"""
    from recommender.light_policy import load_catalog
    models = {m["key"]: m for m in load_catalog(WEB_DIR.parents[1] / "data" / "lights")["models"]}
    out = []
    for L in state.get("ceiling_lights") or []:
        m = models.get(L.get("model"))
        seen = m and (L.get("lamps") if m["place"] == "pendant" else L.get("position_y_mm") is not None)
        if seen and (WEB_DIR / m["glb"]).exists():
            out.append({"light": L, "model": m, "glb": str(WEB_DIR / m["glb"])})
    return out


CUT_SKUS = frozenset({"decor:door", "decor:glassdoor", "decor:window"})  # 벽에 다는 문·창: 그 자리 벽을 뚫는다


def swap_cut_boxes(boxes: list[dict], room: Room, state: dict) -> list[dict]:
    """실사 렌더용: 달아 둔 문·창 자리마다 벽을 뚫는 상자(kind "cut")를 더하고, 새로 단 문·창·세운 벽으로 바뀐
    원래 문·창은 뺀다 (웹 3D와 같다. 새로 놓은 것이 그 자리를 차지한다)."""
    from recommender.pose import replaced_openings

    placements = state.get("placements") or []
    gone = replaced_openings(room, placements)
    out = [b for b in boxes if not (b["kind"] in ("door", "window", "opening") and b["name"] in gone)]
    for p in placements:
        if p.get("sku") not in CUT_SKUS or not p.get("size_m") or not p.get("center_xz"):
            continue
        w_, h_, _ = p["size_m"]
        out.append({"name": f"cut:{p.get('placement_id')}", "kind": "cut", "center": [p["center_xz"][0], (p.get("base_m") or 0.0) + h_ / 2, p["center_xz"][1]],
                    "size": [w_, h_, 0.3], "yaw": (p.get("yaw_rad") or 0.0) - math.pi / 2})
    return out


def _job(room: Room, state: dict, out_dir: Path, png: Path) -> dict:
    state_p = out_dir / "scene_state.json"
    state_p.write_text(json.dumps(state), encoding="utf-8")
    return {"boxes": swap_cut_boxes(boxes_for_room(room, state), room, state), "state": str(state_p), "out_png": str(png),
            "models_dir": str(MODELS_DIR) if MODELS_DIR.exists() else None,
            "furniture_dir": str(FURNITURE_DIR) if FURNITURE_DIR.exists() else None,
            "engine": os.getenv("BLENDER_ENGINE") or None, "title": state.get("title"),
            "sun": state.get("sun"), "lights": light_jobs(state)}  # 채광과 같은 해 (sim.daylight.sun_light), 없으면 기본 해


def render_view(room: Room, state: dict, out_dir: Path, camera: dict) -> bytes | None:
    """웹에서 보던 시점 그대로 한 장(PNG). camera = {pos, target, fov} (웹 3D 좌표, fov는 세로 각도).

    Blender가 없거나 다른 렌더가 돌고 있거나 실패하면 None.
    """
    exe = use_blender()
    if not exe or not _BLENDER_LOCK.acquire(blocking=False):
        return None
    try:
        view_dir = out_dir / "view"  # 장면 렌더(job.json, render.png)와 파일이 섞이지 않게 따로 둔다
        view_dir.mkdir(parents=True, exist_ok=True)
        png = view_dir / "view.png"
        with _blender_file_lock(out_dir / ".blender.lock"):
            ok = _run_blender(exe, {**_job(room, state, view_dir, png), "camera": camera}, view_dir, png)
        return png.read_bytes() if ok else None
    finally:
        _BLENDER_LOCK.release()


def build_scene(room: Room, usdz: Path | None, state: dict, out_dir: Path, render: bool = False) -> dict:
    """glb(항상), png(render=True일 때)를 만든다. 반환: {glb, png, engine}

    웹 3D 파일(scene.glb)은 Blender 유무와 관계없이 glb.py가 만든다. 웹이 노드 이름(o1, w1)과
    extras(kind, category), 단위 상자 scale로 가구를 고르고 모델을 바꾸고 벽을 흐리게 하기 때문이다.
    Blender는 렌더 이미지(render.png, scene.blend)만 맡고, 렌더를 누를 때만 띄운다.
    engine은 렌더를 누가 맡는지를 뜻한다.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    glb, png = out_dir / "scene.glb", out_dir / "render.png"
    room_to_glb(room, glb, state)
    exe = use_blender()
    if not render:
        return {"glb": glb, "png": None, "engine": "blender" if exe else "fallback"}
    if exe:
        with _BLENDER_LOCK, _blender_file_lock(out_dir / ".blender.lock"):
            job = {**_job(room, state, out_dir, png), "out_blend": str(out_dir / "scene.blend")}
            if _run_blender(exe, job, out_dir, png):
                return {"glb": glb, "png": png, "engine": "blender"}
    render_png(room, png, state, title=state.get("title"))
    return {"glb": glb, "png": png, "engine": "fallback"}
