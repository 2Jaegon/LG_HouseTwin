"""서비스 계층 — 웹 API와 MCP 도구가 똑같이 이 함수를 호출한다.

그래서 Claude·Codex에서 바꾼 상태가 웹 화면에 그대로 보인다 (기획 §6.2 "채팅과 웹 화면을 같은 프로젝트 상태로").
"""
from __future__ import annotations

import json
import copy
import hashlib
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import re
import secrets
import shutil
import time
import zipfile
from collections import OrderedDict
from threading import RLock
from datetime import datetime, timedelta, timezone
from pathlib import Path

from recommender.areas import kind_of
from recommender.cmf import rank_cmf
from recommender.benefits import LgbClient, estimate_benefits as calc_benefits
from recommender.finishes import TEXTURE_KO, load_finishes, rank_finishes
from recommender.fit import FitConfig, Verdict, check_fit
from recommender.install import install_checklist
from recommender.feasibility import assess
from recommender.gaps import fill_width, measure as measure_gaps
from recommender.pose import SURFACE_MAX_M as PRODUCT_SURFACE_MAX_M, FLOOR_FIRST, OPEN_FLOOR, HOOD_GAP_M, ISLAND_HOOD, MOUNT_SKUS, _clear, product_size, support_size, WALL_CABS, WALL_HOOD, floats, is_hood, WALL_LIKE, can_sit, needs_counter, settle_on, surface_under, Pose, check_pose, find_spot, snap_door, snap_to_wall, against_wall
from sim.regions import REGIONS
from recommender.mount import REACH_M as MOUNT_REACH_M, WALL, hang, mount_kind
from recommender.geometry import point_segment_distance
from recommender.site import label as site_label, site_at
from recommender.slot import DOOR_BACK_M as SLOT_HOSTS, cover as slot_cover, slot_in, slotable
from recommender.finder import Conditions, find_products, _ORDER as FIND_ORDER, _slack as find_slack
from recommender import reference
from recommender.recommend import recommend_zone
from recommender.variants import families, shape_key

from . import config
from .service_appliance_install import ApplianceInstallMixin, merged_feasibility, site_signature
from .ai_products import chat_message, interpret_products
from .ai_style import interpret_style
from .accounts import Accounts, Conflict, Forbidden, is_approved_tech
from .store import Store, atomic_write_text, open_store
from .decor import MAX_MM as MAX_DECOR_MM, TOP_COLOUR_SKUS, cab_kind, decor_product, is_decor, is_flat
from .model_datum import drop_m as model_drop_m, env_m as model_env_m, review_for as model_review_for, review_product as model_review_product
from recommender.cabinet import KINDS as CAB_KINDS
from recommender.cabrow import row_base_m
from recommender.cabinet import cavity_floor_mm, envelope_mm as cab_envelope_mm
from .models import MeasuredDims, Product, Room, Zone
from .progress import Progress
from .zone_square import square_zone
from .service_addons import AddonMixin
from .service_handover import HandoverMixin
from .service_alternatives import AlternativesMixin
from .service_assembly import AssemblyMixin
from .service_layouts import LayoutMixin
from .service_plans import PlanMixin
from .service_area import AreaMixin
from .service_asm_edit import AsmEditMixin
from .service_reference import ReferenceMixin
from .service_reflib import RefLibMixin
from .service_cabinet import CabinetMixin
from .service_closet import ClosetMixin
from .service_catalog import CatalogPlacementMixin
from .service_combos import ComboMixin
from .service_cooktop import CooktopMixin
from .service_design import DesignMixin
from .service_design_text import DesignTextMixin
from .service_main_hauni import PHOTO_FINISH_KIND, MainHauniMixin

from .service_kitchen_vision import KitchenVisionMixin
from .service_area_design import AreaDesignMixin
from .service_doors import DoorMixin
from .service_fix import FixMixin
from .service_groups import GroupMixin
from .service_select import SelectionMixin
from .service_home import HomeMixin, new_home
from .service_lights import LightMixin
from .service_curtains import CurtainMixin
from .service_kitchen import KitchenMixin
from .service_life import LifeMixin
from .service_laundry import LaundryMixin
from .service_photoreal import PhotorealMixin
from .service_runs import RunMixin, app_out
from .service_cabagent import CabAgentMixin
from .service_walls import WallMixin, hidden_aside, hidden_back, unpaint_built_walls
from .service_sites import SiteMixin
from .service_target import TargetMixin
from .service_space import SpaceMixin
from .service_furniture_style import FurnitureStyleMixin
from .service_agent import AgentMixin
from .service_paint import PaintMixin
from .service_visits import VisitMixin
from .store import Store

KST = timezone(timedelta(hours=9))
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
MATERIAL_TARGETS = ("wall", "floor", "door", "window", "object")


HOME_NAME_MAX = 40
MIN_SPLIT_M2 = 1.0  # 이어진 칸을 이름마다 나눌 때 이보다 작은 조각은 영역으로 만들지 않는다
SCAN_NO_WALLS = ("이 스캔 파일에는 벽이 없어요. 사진처럼 찍은 3D 메시로 내보낸 파일로 보여요. "
                 "스캔 앱에서 방 구조(RoomPlan)로 내보낸 USDZ를 올려 주세요")


class NotFound(KeyError):
    pass


class Invalid(ValueError):
    pass


def now() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


_PID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _validate_usdz_zip(path: Path) -> None:
    if not zipfile.is_zipfile(path):
        raise ValueError("올바른 USDZ 압축 파일이 아닙니다.")
    total_uncompressed = 0
    with zipfile.ZipFile(path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > 500:
            raise ValueError("USDZ 내부 파일 수가 허용 한도를 초과했습니다.")
        for info in infos:
            fn = info.filename
            if fn.startswith(("/", "\\")) or ":" in fn or ".." in fn.replace("\\", "/").split("/"):
                raise ValueError("USDZ 내부에 허용되지 않는 경로가 있습니다.")
            total_uncompressed += max(0, info.file_size)
            if total_uncompressed > 500_000_000:
                raise ValueError("USDZ 압축 해제 크기가 허용 한도를 초과했습니다.")


# ---------------- 카탈로그 ----------------
class Catalog:
    def __init__(self, paths: list[Path], lineup: Path | None = None, *, public_skus: set[str] | None = None):
        self.products: list[Product] = []
        for p in paths:
            if not p.exists():
                continue
            data = json.loads(p.read_text(encoding="utf-8"))
            items = data["products"] if isinstance(data, dict) else data
            self.products += [Product.model_validate(x) for x in items]
        # 내놓는 모델 목록이 있으면 거기 적힌 것만 목록·추천에 나온다. 나머지는 전에 놓아 둔 집을 열 수 있게 남겨만 둔다
        if lineup and lineup.exists():
            data = json.loads(lineup.read_text(encoding="utf-8"))
            models, withdrawn = data["models"], data.get("withdrawn", {})
            for p in self.products:
                p.withdrawn = p.sku in withdrawn
                m = models.get(p.sku) or withdrawn.get(p.sku)
                p.listed = not p.withdrawn and (p.demo_only or p.sku in models)
                if m:
                    p.lineup_family, p.lineup_note = m.get("family_id"), m.get("note")
        for p in self.products:
            if public_skus is not None:
                # Keep the labeled, manual showroom prop outside the real-product allowlist.
                showcase_washer = p.sku == "DEMO-WM-01" and p.demo_only and not p.withdrawn
                p.withdrawn = p.sku not in public_skus and not showcase_washer
                p.listed = not p.withdrawn
            if not p.purchase_eligible:
                p.listed = False

    def get(self, sku: str) -> Product:
        for p in self.products:
            if p.sku == sku:
                return p
        raise NotFound(f"카탈로그에 없는 제품: {sku}")

    def search(self, category: str | None = None, zone: str | None = None, query: str | None = None,
               install_type: str | None = None, *, global_model_query: bool = False) -> list[Product]:
        from .catalog_query import query_products
        return query_products((p for p in self.products if not p.withdrawn), query, category, zone, install_type,
                              global_model_query=global_model_query)

    def families(self) -> list[dict]:
        """같은 모델(종류·치수·도면 모양이 같음)의 색·재질 다른 SKU를 묶는다."""
        if not hasattr(self, "_families"):
            shapes = {}
            for p in self.products:
                f = config.ROOT / "data" / "drawings" / f"{p.sku}.json"
                shapes[p.sku] = shape_key(json.loads(f.read_text(encoding="utf-8"))) if f.exists() else None
                if p.lineup_family:  # 전달받은 묶음은 그쪽 제품군대로 묶는다 (치수가 같아도 모양이 다른 모델이 있다)
                    shapes[p.sku] = "lineup:" + p.lineup_family
            self._families = families([p.model_dump() for p in self.products], shapes)
            for f in self._families:
                for v in f["variants"]:
                    v["tabletop"] = can_sit(self.get(v["sku"]))  # 식탁·아일랜드 위에 올려 둘 수 있는 가전
                    v["slot"] = slotable(self.get(v["sku"]))  # 하부장·키큰장 칸에 끼워 넣는 빌트인
                    v["mount"] = mount_kind(self.get(v["sku"]))  # 벽에 걸거나(wall) 붙여(flush·builtin) 설치하는 제품
                    v.update(self.product_media(v["sku"]))
        return self._families

    @staticmethod
    def product_media(sku: str) -> dict:
        from .service_photoreal import _photo_refs

        web = config.ROOT / "apps/web"
        thumb = next((f"img/{d}/{sku}.webp" for d in ("products", "demo")
                      if (web / f"img/{d}/{sku}.webp").is_file()), None)
        local = f"img/official-products/{sku}.webp"
        return {"thumb": thumb, "photo_url": local if (web / local).is_file() else _photo_refs().get(sku)}

    def visible_families(self) -> list[dict]:
        from recommender.variants import family_name

        visible = {p.sku for p in self.products if not p.withdrawn}
        result = []
        for family in self.families():
            variants = [v for v in family["variants"] if v["sku"] in visible]
            if variants:
                result.append({**family, "family_id": variants[0]["sku"],
                               "name": family_name([v["name"] for v in variants]), "variants": variants})
        return result

    def family_of(self, sku: str) -> dict:
        self.get(sku)
        return next(f for f in self.families() if any(v["sku"] == sku for v in f["variants"]))


# ---------------- 서비스 ----------------
PLAN_SCALE_OK = (0.9, 1.1)  # 치수가 적힌 도면: 스캔을 이 배율 밖으로 키워야 겹치면 자리를 잘못 놓은 것


class Service(FixMixin, ApplianceInstallMixin, RefLibMixin, AreaDesignMixin, CurtainMixin, DesignMixin, DoorMixin, CatalogPlacementMixin, LightMixin, LaundryMixin, ComboMixin, PhotorealMixin, LifeMixin, AddonMixin, CabinetMixin, RunMixin, CooktopMixin, GroupMixin, SelectionMixin, KitchenMixin,
              AssemblyMixin, ClosetMixin, LayoutMixin, PlanMixin, AreaMixin, AsmEditMixin, ReferenceMixin, HomeMixin, WallMixin, VisitMixin,
              AlternativesMixin, SiteMixin, TargetMixin, HandoverMixin, AgentMixin, CabAgentMixin, PaintMixin, FurnitureStyleMixin,
              SpaceMixin, KitchenVisionMixin, DesignTextMixin, MainHauniMixin):
    def __init__(self, storage: Path | None = None, catalog: Catalog | None = None, fit_cfg: FitConfig | None = None,
                 stylist=None, product_reader=None, benefit_client: LgbClient | None = None):
        self.root = Path(storage or config.storage_dir())
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = open_store(self.root)
        self.catalog = catalog or Catalog(config.catalog_paths(), config.catalog_lineup(), public_skus=config.catalog_public_skus())
        self.fit_cfg = fit_cfg or FitConfig.from_env()
        self.finishes = load_finishes(config.ROOT / "data" / "finishes" / "finishes.json")
        self.stylist = stylist or interpret_style  # (prompt, catalog_brief) -> StyleIntent
        self.product_reader = product_reader or interpret_products  # (prompt) -> ProductIntent
        self.benefit_client = benefit_client or LgbClient()
        self.accounts = Accounts(self.db)
        self._design_proposals = OrderedDict()
        self._design_proposals_lock = RLock()
        self._main_chat_turns = OrderedDict()
        self._main_chat_lock = RLock()
        self.progress = Progress()  # 3D로 만드는 동안의 단계 (화면 게이지용)

    # ---- 경로 ----
    def pdir(self, pid: str) -> Path:
        if not isinstance(pid, str) or not _PID_RE.match(pid):
            raise Invalid("올바르지 않은 프로젝트 ID")
        base = (self.root / "projects").resolve()
        target = (base / pid).resolve()
        if not target.is_relative_to(base) or target == base:
            raise Invalid("올바르지 않은 프로젝트 ID")
        return target

    # ---- F1 방문 스캔 신청·배정은 service_visits.VisitMixin ----
    def create_install_request(self, pid: str, name: str, contact: str, address: str, preferred_at: str | None) -> dict:
        """놓아 본 제품 그대로 방문 설치 상담을 신청한다. 기사가 미리 볼 수 있게 제품과 설치 전 확인 결과를 같이 남긴다."""
        p, check = self.get_project(pid), self.install_check(pid)
        if not check["items"]:
            raise Invalid("놓은 제품이 없어요. 제품을 먼저 놓아 주세요")
        products = []
        for it in check["items"]:
            prod = self.catalog.get(it["sku"])
            placement = next(x for x in p["scene_state"]["placements"] if x["placement_id"] == it["placement_id"])
            products.append({"placement_id": it["placement_id"], "sku": it["sku"], "name": it["name"], "status": it["status"],
                             "pose": {k: placement.get(k) for k in ("center_xz", "yaw_rad", "wall_id")},
                             "feasibility": it["feasibility"], "answers": p.get("install_answers", {}).get(it["placement_id"], {}),
                             "measurements": self.get_room(pid).model_dump().get("walls", []),
                             "open": [c["label"] for c in it["checks"] if c["status"] in ("check", "blocked")],
                             "source_url": prod.source_url})
        rid = self.db.next_id("r")
        req = {"request_id": rid, "kind": "install", "project_id": pid, "customer": {"name": name, "contact": contact},
               "address": address, "preferred_at": preferred_at, "status": "requested", "created_at": now(),
               "products": products, "summary": check["summary"]}
        self.db.put("request", rid, req)
        p["install_request_id"] = rid
        self._save_project(p)
        return req

    def before_glb(self, pid: str) -> Path:
        """스캔한 그대로의 집(가구 그대로, 마감·제품 없음). 지금 모습과 견줘 보는 용도라 한 번 만들어 두고 쓴다."""
        from worker.glb import room_to_glb

        self.get_project(pid)
        out, src = self.pdir(pid) / "scene" / "before.glb", self.pdir(pid) / "scan" / "room.json"
        if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
            out.parent.mkdir(parents=True, exist_ok=True)
            room_to_glb(self._load_room(pid), out, {"materials": {}, "finish": None, "placements": []})
        return out

    def my_requests(self, user: dict) -> list[dict]:
        """로그인한 사용자가 신청한 방문 스캔 요청 목록. 스캔이 끝났으면 3D 집 링크 토큰을 같이 돌려준다."""
        uid = user["user_id"]
        out = []
        for r in self.db.list("request"):
            if r.get("user_id") != uid:
                continue
            item = self._visit_view(r)
            pid = item.get("project_id")
            if pid:
                p = self.db.get("project", pid)
                if p and (user.get("role") == "admin" or uid in (p.get("owner_id"), p.get("technician_id")) or p.get("owner_id") is None):
                    item["share_token"] = p.get("share_token")
            out.append(item)
        return out

    def get_request(self, rid: str) -> dict:
        r = self.db.get("request", rid)
        if r is None:
            raise NotFound(rid)
        return r

    def _set_request_status(self, rid: str | None, status: str, project_id: str | None = None,
                            technician_id: str | None = None) -> None:
        if not rid:
            return
        r = self.db.get("request", rid)
        if r:
            if project_id:
                r["project_id"] = project_id
            if technician_id and not r.get("technician_id"):
                r["technician_id"] = technician_id  # 안 맡은 신청은 스캔을 올린 기사가 맡는다
            self._move(r, status)

    # ---- F2·F4 스캔 등록 ----
    def create_project_from_usdz(self, data: bytes, filename: str = "room.usdz", request_id: str | None = None,
                                 scanned_by: str = "technician", user: dict | None = None,
                                 name: str | None = None, on_stage=None, info: bytes | None = None) -> dict:
        """info: 룸스캔 정보 파일(RoomScan-housetwin.json) 내용. 선택이고, 없거나 형식이 다르면 USDZ만 올린 것과 같다"""
        from worker.runner import process_scan  # 지연 import: pxr 로딩 비용
        from worker.sidecar import NAME as SIDECAR

        req = self.get_request(request_id) if request_id else None
        self.check_scan_request(req, user)
        if scanned_by not in ("technician", "customer"):
            raise Invalid("scanned_by는 technician 또는 customer")
        name = (name or "").strip()
        if len(name) > HOME_NAME_MAX:
            raise Invalid(f"집 이름은 {HOME_NAME_MAX}자까지 쓸 수 있어요")
        name = name or Path(filename).stem.strip()[:HOME_NAME_MAX] or None  # 이름을 안 주면 올린 파일 이름
        pid = self.db.next_id("p")
        d = self.pdir(pid)
        (d / "scan").mkdir(parents=True, exist_ok=True)
        ext = Path(filename).suffix.lower() or ".usdz"
        if ext not in (".usdz", ".usda", ".usdc", ".usd", ".zip"):
            shutil.rmtree(d, ignore_errors=True)
            raise Invalid("USDZ(USD) 파일이나 전용 앱 스캔 묶음(zip)만 업로드할 수 있습니다")
        usdz = d / "scan" / f"room{ext}"
        usdz.write_bytes(data)
        stage = on_stage or (lambda _: None)
        stage("convert")
        try:
            if ext == ".zip":  # 전용 앱 묶음: room.usdz·points.ply·objects.json을 꺼내 같이 쓴다 (worker/scanpack.py)
                from worker.scanpack import unpack

                pack, usdz = usdz, unpack(usdz, d / "scan")
                pack.unlink()
            if usdz.suffix == ".usdz":
                _validate_usdz_zip(usdz)
            if info:  # 따로 올린 정보 파일이 묶음 안 것보다 앞선다
                (usdz.parent / SIDECAR).write_bytes(info)
            room = process_scan(usdz, d / "scan")
        except Exception as e:
            shutil.rmtree(d, ignore_errors=True)
            raise Invalid("스캔 변환 실패: 올바른 USDZ 파일인지 확인해 주세요") from e
        if not room.walls:
            shutil.rmtree(d, ignore_errors=True)
            raise Invalid(SCAN_NO_WALLS)
        scan = {"source": "roomscan_package" if ext == ".zip" else "ugscan_roomplan_usdz", "usdz": str(usdz.relative_to(self.root)),
                "room_json": str((d / "scan" / "room.json").relative_to(self.root)), "scanned_by": scanned_by,
                **({"sidecar": str((usdz.parent / SIDECAR).relative_to(self.root))} if (usdz.parent / SIDECAR).exists() else {})}
        self.db.put("project", pid, self._new_project(pid, name, scan, user, request_id, req=req))
        tech = user["user_id"] if user and user.get("role") == "technician" and is_approved_tech(user) else None
        self._set_request_status(request_id, "scanned", project_id=pid, technician_id=tech)
        stage("scene")
        self._rebuild(pid)
        return self.get_project(pid)

    def _new_project(self, pid: str, name: str | None, scan: dict, user: dict | None,
                     request_id: str | None = None, req: dict | None = None) -> dict:
        owner_id = user["user_id"] if user and user["role"] == "customer" else (req.get("customer_user_id") if req else None)
        return {
            "project_id": pid, "name": name, "request_id": request_id, "created_at": now(), "status": "scanned",
            "scan": scan,
            "scene": {"glb": None, "png": None, "engine": None},
            "scene_state": {"materials": {}, "finish": None, "placements": [], "home": new_home()},
            "style": {"prompt": None, "reference_image": None, "palette": [], "materials": []},
            "share_token": secrets.token_urlsafe(16), "version": 0,
            # 로그인한 채로 올리면 고객은 주인, 기사는 담당 기사가 된다 (방문 신청 고객 계정도 이어받는다)
            "owner_id": owner_id,
            "technician_id": user["user_id"] if is_approved_tech(user) and user["role"] == "technician" else None,
        }

    def create_project_from_plan(self, data: bytes, filename: str, user: dict | None = None,
                                 name: str | None = None, reader=None, on_stage=None) -> dict:
        """스캔 없이 도면(이미지·PDF)만으로 집을 만든다. 도면에서 벽·문·창을 읽어 room.json을 쓴다.

        가구는 없다(도면의 가구 그림은 읽지 않는다). 천장 높이는 도면에 없어서 2.4 m로 둔다.
        """
        from worker.plan_room import room_from_plan

        from .plan_read import PlanReadError

        ext = Path(filename).suffix.lower()
        if ext not in self.FLOORPLAN_TYPES:
            raise Invalid("도면은 PNG·JPG·WEBP·PDF만 올릴 수 있습니다")
        if not data:
            raise Invalid("빈 파일")
        ext = self._plan_ext(data, ext)
        name = (name or "").strip()
        if len(name) > HOME_NAME_MAX:
            raise Invalid(f"집 이름은 {HOME_NAME_MAX}자까지 쓸 수 있어요")
        name = name or Path(filename).stem.strip()[:HOME_NAME_MAX] or None
        stage = on_stage or (lambda _: None)
        stage("read")
        try:
            plan = (reader or self.plan_reader or self._plan_read_cached)(data, self.FLOORPLAN_TYPES[ext], Path(filename).name)
            room = room_from_plan(plan)
        except (PlanReadError, ValueError, OverflowError) as e:
            raise Invalid(str(e)) from e
        pid = self.db.next_id("p")
        d = self.pdir(pid)
        (d / "scan").mkdir(parents=True, exist_ok=True)
        (d / "scan" / "room.json").write_text(room.model_dump_json(indent=1), encoding="utf-8")
        # scale_from: dimensions(도면 치수) | door_width(치수가 없어 방문 폭 90 cm로 어림)
        scan = {"source": "floorplan_image", "usdz": None, "scale_from": plan.scale_from,
                "room_json": str((d / "scan" / "room.json").relative_to(self.root)), "scanned_by": "customer"}
        self.db.put("project", pid, self._new_project(pid, name, scan, user))
        p = self.set_floorplan(pid, data, filename)  # 읽은 도면은 그대로 붙여 둔다 (도면·실측 창에서 다시 볼 수 있게)
        self._sync_plan_builtin_objects(p, room, from_plan=True)
        self._north_from_plan(p, plan.north_deg)  # 도면만으로 만든 집은 도면 좌표 그대로다
        self._save_project(p)
        (d / "plan" / "read.json").write_text(plan.model_dump_json(), encoding="utf-8")  # 도면 치수 대조에 쓴다
        stage("scene")
        self._rebuild(pid)
        try:  # 벽 수정 창 밑그림(벽 줄 찾기·늘인 그림)을 만드는 화면에서 미리 해 둔다. 처음 열 때 4~5초 걸렸다
            self.floorplan_fit_path(pid)
        except Exception:  # 밑그림을 못 만들어도 집은 만든다 (창을 열 때 다시 해 본다)
            pass
        return self.get_project(pid)

    def list_projects(self) -> list[dict]:
        return self.db.list("project")

    def visible_projects(self, user: dict | None) -> list[dict]:
        """웹 목록용. 기사·관리자는 전부, 고객은 내 집만, 로그인 안 했으면 아무것도 안 보인다."""
        if is_approved_tech(user):
            return self.list_projects()
        return self.my_projects(user) if user else []

    def delete_project(self, pid: str, user: dict | None, share_token: str | None = None) -> None:
        """집 지우기. 주인 있는 집은 주인·관리자만, 주인 없는 집은 고객 링크를 가진 사람만."""
        p = self.get_project(pid)
        if p.get("owner_id"):
            if not user or not (user["role"] == "admin" or user["user_id"] == p["owner_id"]):
                raise Forbidden("이 집을 지울 권한이 없습니다")
        elif not (user and user["role"] == "admin") and not secrets.compare_digest(str(share_token or ""), str(p["share_token"])):
            raise Forbidden("이 집의 고객 링크가 아닙니다")
        for kind, key in (("save", "save_id"), ("zone", "zone_id")):
            for x in self.db.list(kind, parent=pid):
                self.db.delete(kind, x[key])
        with self._ho_lock(pid):  # 역할 링크도 같이 끊는다. 보내는 중이면 다 보낸 뒤에 지운다
            self._ho_drop(pid)
            self.db.delete("project", pid)
            self.db.delete_by_parent(PHOTO_FINISH_KIND, pid)
        self.db.audit("project_deleted", user["user_id"] if user else None, {"project_id": pid})
        shutil.rmtree(self.pdir(pid), ignore_errors=True)

    # ---- 내 집 · 저장 ----
    def my_projects(self, user: dict) -> list[dict]:
        uid = user["user_id"]
        mine = [p for p in self.db.list("project") if uid in (p.get("owner_id"), p.get("technician_id"))]
        # 다른 이름으로 저장한 저장본은 같은 집 안에 쌓인다. 목록에서 '주방 2안' 같은 이름으로 구분되게 붙여 준다
        for p in mine:
            manual = [x for x in self.db.list("save", parent=p["project_id"]) if x["kind"] == "manual"]
            manual.sort(key=lambda x: (x["saved_at"], x["save_id"]), reverse=True)
            p["saves"] = [{"save_id": x["save_id"], "label": x["label"], "saved_at": x["saved_at"]} for x in manual]
        return mine

    def claim_project(self, pid: str, user: dict, share_token: str) -> dict:
        """로그인 전에 꾸미던 집을 내 계정으로 가져온다. 고객 링크의 토큰이 있어야 한다."""
        p = self.get_project(pid)
        if not secrets.compare_digest(str(share_token), str(p["share_token"])):
            raise Forbidden("이 집의 고객 링크가 아닙니다")
        if p.get("owner_id") == user["user_id"]:
            return p
        if p.get("owner_id"):
            raise Forbidden("이미 다른 계정에 저장된 집입니다")
        if user["role"] != "customer":
            raise Forbidden("집을 내 계정으로 가져오는 건 고객 계정만 됩니다")
        p["owner_id"] = user["user_id"]
        self._save_project(p)
        self.db.audit("project_claimed", user["user_id"], {"project_id": pid})
        return self.get_project(pid)

    def _can_save(self, p: dict, user: dict) -> None:
        if user["role"] == "admin" or user["user_id"] in (p.get("owner_id"), p.get("technician_id")):
            return
        raise Forbidden("이 집을 저장할 권한이 없습니다. 내 계정으로 가져온 집만 저장돼요")

    # 저장본에 넣지 않는 것: 스캔 원본·3D 파일 경로·주인 정보처럼 되돌리면 안 되는 값
    _KEEP = ("project_id", "request_id", "created_at", "status", "scan", "scene", "share_token", "version",
             "updated_at", "owner_id", "technician_id", "floorplan", "customer_url", "technician_url", "install_request_id")

    def save_snapshot(self, pid: str, user: dict, kind: str = "manual", label: str | None = None,
                      save_id: str | None = None) -> dict:
        if kind not in ("manual", "auto"):
            raise Invalid("kind는 manual 또는 auto")
        p = self.get_project(pid)
        self._can_save(p, user)
        room = self._load_room(pid)
        state = {"project": {k: v for k, v in p.items() if k not in self._KEEP},
                 "zones": self.list_zones(pid),
                 "measured": {w.wall_id: (w.measured.model_dump() if w.measured else None) for w in room.walls}}
        prev = None
        if kind == "auto":  # 자동 저장은 사람마다 한 칸을 계속 덮어쓴다
            sid = f"{pid}.auto.{user['user_id']}"
        elif save_id:  # 저장: 지금 열어 둔 저장본에 덮어쓴다 (이름은 그대로)
            prev = self._get_save(pid, save_id)
            if prev["kind"] != "manual":
                raise Invalid("자동 저장 칸에는 덮어쓸 수 없어요")
            sid = save_id
        else:
            manual = [x for x in self.db.list("save", parent=pid) if x["kind"] == "manual"]
            if len(manual) >= 30:
                raise Invalid("저장본은 집마다 30개까지예요. 안 쓰는 저장본을 지워 주세요")
            sid = self.db.next_id("s")
        body = {"save_id": sid, "project_id": pid, "kind": kind,
                "label": (label or "").strip()[:60] or (prev and prev["label"])
                         or ("자동 저장" if kind == "auto" else f"저장 {self.db.next_id('sv.' + pid).split('_')[-1].lstrip('0')}"),
                "by": user["user_id"], "by_name": user["name"], "saved_at": now(), "project_version": p["version"],
                "placements": len(p["scene_state"].get("placements") or []), "zones": len(state["zones"]),
                "state": state}
        self.db.put("save", sid, body, parent=pid)
        return {k: v for k, v in body.items() if k != "state"}

    def list_saves(self, pid: str, user: dict) -> list[dict]:
        self._can_save(self.get_project(pid), user)
        out = [{k: v for k, v in x.items() if k != "state"} for x in self.db.list("save", parent=pid)]
        return sorted(out, key=lambda x: x["saved_at"], reverse=True)

    def _get_save(self, pid: str, sid: str) -> dict:
        s = self.db.get("save", sid)
        if not s or s["project_id"] != pid:
            raise NotFound(f"저장본 없음: {sid}")
        return s

    def delete_save(self, pid: str, sid: str, user: dict) -> None:
        self._can_save(self.get_project(pid), user)
        self._get_save(pid, sid)
        self.db.delete("save", sid)

    def restore_save(self, pid: str, sid: str, user: dict) -> dict:
        p = self.get_project(pid)
        self._can_save(p, user)
        st = self._get_save(pid, sid)["state"]
        # 프로젝트 상태
        p = {k: v for k, v in p.items() if k in self._KEEP}
        p.update(st["project"])
        # 영역
        for z in self.db.list("zone", parent=pid):
            self.db.delete("zone", z["zone_id"])
        for z in st["zones"]:
            self.db.put("zone", z["zone_id"], z, parent=pid)
        # 벽 실측값
        room = self._load_room(pid)
        for w in room.walls:
            m = st["measured"].get(w.wall_id)
            w.measured = MeasuredDims.model_validate(m) if m else None
        self._save_room(pid, room)
        # 저장본의 가구·문은 저장본의 실측값과 함께 판정한다. 먼저 저장하면
        # 복원 전 낮은 천장/주변 조건으로 열린 문을 줄인 뒤 되살릴 수 없다.
        self._sync_plan_builtin_objects(p, room)
        self._save_project(p)
        self._rebuild(pid)
        return self.get_project(pid)

    def get_project(self, pid: str) -> dict:
        p = self.db.get("project", pid)
        if p is None:
            raise NotFound(f"프로젝트 없음: {pid}")
        p["customer_url"] = f"{config.public_base_url()}/#/c/{pid}?t={p['share_token']}"
        p["technician_url"] = f"{config.public_base_url()}/#/t/{pid}"
        self._fix_cooktop_height(p)
        self._model_review_placements(p)
        return p

    @staticmethod
    def _fix_cooktop_height(p: dict) -> None:
        """예전 저장본: 장 안 인덕션을 상판 아랫면 높이로 저장해 3D에서 상판 속에 묻혔다. 읽을 때 조리대 윗면으로 바로잡는다."""
        pls = (p.get("scene_state") or {}).get("placements") or []
        hosts = {x["placement_id"]: x for x in pls if (x.get("cab") or {}).get("kind") == "cooktop_base"}
        for y in pls:
            h = hosts.get(y.get("in_cab"))
            if h is not None:
                y["base_m"] = round((h.get("base_m") or 0) + cavity_floor_mm(h["cab"]) / 1000, 3)

    def _save_project(self, p: dict, *, expected_version: int | None = None) -> dict:
        p = {k: v for k, v in p.items() if k not in ("customer_url", "technician_url")}
        self._capture_plan_builtin_hidden(p)
        self._model_review_placements(p)
        self._sync_lights(p)
        self._sync_curtains(p)
        self._sync_doors(p)
        rt = (p.get("scene_state") or {}).get("router")
        if rt and p.get("scan"):  # 책상을 치우거나 옮기면 그 위 공유기도 같이 내려온다
            rt["height_m"] = self._surface_top(p, tuple(rt["center_xz"]))
        self._tidy_groups(p)  # 지운 가구는 그룹에서도 뺀다
        p["version"] = int(p.get("version", 0)) + 1
        p["updated_at"] = now()
        pid = p["project_id"]
        if expected_version is None:
            self.db.put("project", pid, p)
        elif not self.db.replace_project_version(pid, p, expected_version):
            raise Conflict("그 사이 집이 바뀌었어요. 새 상태에서 다시 요청해 주세요")
        return p

    @staticmethod
    def _capture_plan_builtin_hidden(p: dict) -> None:
        """기존 숨기기·되돌리기 경로의 결과를 원본 도면/가구 키에 기록한다. 이전 집은 대상이 아니다."""
        ss = p["scene_state"]
        mapped = ss.get("plan_builtin_objects") or {}
        if not mapped:
            return
        hidden, deleted = set(ss.get("hidden_objects") or []), set(ss.get("hidden_plan_builtins") or [])
        replacements = ss.get("plan_builtin_scan_replacements") or {}
        for object_id, source in mapped.items():
            if object_id in hidden:
                deleted.add(source)
                hidden.update(replacements.get(source, ()))
            else:
                deleted.discard(source)
                hidden.difference_update(replacements.get(source, ()))
        previous = ss.get("hidden_objects") or []
        ss["hidden_objects"] = [oid for oid in previous if oid in hidden] + sorted(hidden.difference(previous))
        if deleted:
            ss["hidden_plan_builtins"] = sorted(deleted)
        else:
            ss.pop("hidden_plan_builtins", None)

    @staticmethod
    def _match_plan_builtin_sources(registry: dict, room: Room) -> dict:
        """같은 이미지의 원래 도면 좌표에서만, 서로 유일한 30 mm 이내 재인식 오차를 연결한다."""
        aliases, shapes = registry.setdefault("aliases", {}), registry.setdefault("shapes", {})
        current = {}
        for o in room.objects:
            meta = getattr(o, "plan_builtin", None)
            if meta is not None:
                current[meta.source_id] = [o.position[0], o.position[2], o.bbox_m.w, o.bbox_m.d, o.yaw_rad]
        occupied = {aliases[source] for source in current if source in aliases}

        def near(a, b):
            turn = (a[4] - b[4] + math.pi) % (2 * math.pi) - math.pi
            return all(abs(x - y) <= 0.030001 for x, y in zip(a[:4], b[:4])) and abs(turn) <= math.radians(3)

        choices = {source: [known for known, shape in shapes.items() if known not in occupied and near(at, shape)]
                   for source, at in current.items() if source not in aliases}
        for source, candidates in choices.items():
            unique = len(candidates) == 1 and sum(candidates[0] in ids for ids in choices.values()) == 1
            aliases[source] = candidates[0] if unique else source
        for source, at in current.items():
            shapes.setdefault(aliases[source], at)  # 최초 근거를 고정: 재처리마다 조금씩 다른 장으로 이동하지 않는다
        return aliases

    def _sync_plan_builtin_objects(self, p: dict, room: Room, *, from_plan: bool = False, source_room: Room | None = None) -> None:
        """신규 생성/명시적 도면 재처리에서만 가구 ID를 연결한다. 원본 room과 일반 가구는 그대로 둔다.

        저장본은 floorplan을 되돌리지 않는다. 그래서 과거 cl1의 숨김 표시를 새 도면의 cl1에
        적용하지 않고 도면 내용 해시와 안정적인 source_id가 모두 같은 객체에만 적용한다.
        """
        ss = p["scene_state"]
        old = ss.get("plan_builtin_objects") or {}
        builtins = [(o.object_id, getattr(o, "plan_builtin", None)) for o in room.objects]
        builtins = [(oid, meta) for oid, meta in builtins if meta is not None]
        if not old and not builtins:
            return
        self._capture_plan_builtin_hidden(p)
        fp, scan = p.get("floorplan") or {}, p.get("scan") or {}
        scope = fp.get("source_id") if from_plan else scan.get("plan_builtin_source_id") or fp.get("source_id")
        if not scope and builtins and fp.get("file"):
            scope = hashlib.sha256((self.root / fp["file"]).read_bytes()).hexdigest()
            fp["source_id"] = scope
        aliases = {}
        if scope and builtins:
            if from_plan:
                scan = p.setdefault("scan", {})
                scan["plan_builtin_source_id"] = scope
                registry = scan.setdefault("plan_builtin_sources", {}).setdefault(scope, {})
                aliases = self._match_plan_builtin_sources(registry, source_room or room)
            else:
                aliases = ((scan.get("plan_builtin_sources") or {}).get(scope) or {}).get("aliases") or {}
        mapped = {oid: f"{scope}:{aliases.get(meta.source_id, meta.source_id)}" for oid, meta in builtins} if scope else {}
        # 생성 번호는 다른 도면에서 재사용될 수 있다. 편집값도 삭제와 같은 원본에만 이어 붙인다.
        for key in ("object_poses", "object_colors", "object_part_colors", "object_designs"):
            if key not in ss:
                continue
            values = ss[key] or {}
            by_source = {source: values[oid] for oid, source in old.items() if oid in values}
            kept = {oid: value for oid, value in values.items() if oid not in old}
            kept.update({oid: by_source[source] for oid, source in mapped.items() if source in by_source})
            ss[key] = kept
        hidden = [oid for oid in ss.get("hidden_objects") or [] if oid not in old]
        deleted = set(ss.get("hidden_plan_builtins") or [])
        hidden.extend(oid for oid, source in mapped.items() if source in deleted and oid not in hidden)
        ss["hidden_objects"] = hidden
        if mapped:
            ss["plan_builtin_objects"] = mapped
        else:
            ss.pop("plan_builtin_objects", None)

    # ---- room ----
    def _load_room(self, pid: str) -> Room:
        """스캔 그대로(+실측). 저장할 때는 이걸 고쳐서 저장한다 (가구 옮긴 자리가 스캔에 섞이지 않게)."""
        from worker.plan_room import mark_closet_fronts
        from worker.sink_seat import seat_sinks
        from worker.tidy import tidy_objects, tidy_openings

        p = self.get_project(pid)
        path = self.root / p["scan"]["room_json"]
        room = Room.model_validate_json(path.read_text(encoding="utf-8"))
        untangled = tidy_objects(room)
        if untangled is not room:
            # 예전에 만든 집: 서로 파고든 스캔 가구를 풀기 전 모습을 한 번만 남겨 되돌릴 수 있게 한다
            keep = path.with_name("room_before_objects.json")
            if not keep.exists():
                keep.write_text(room.model_dump_json(indent=2), encoding="utf-8")
        fixed = seat_sinks(mark_closet_fronts(tidy_openings(untangled)), bath=lambda: self._raw_bath_sinks(pid, room))
        fixed = self._close_stale_gaps(p, fixed)
        if fixed is not room:
            # 예전에 만든 집: 벽이 가로지르는 문, 겹친 문, 하부장 안에 묻힌 개수대, 표시 없는 붙박이장 앞면을 바로잡아 다시 써 두고 3D도 새로 만든다
            path.write_text(fixed.model_dump_json(indent=2), encoding="utf-8")
            if p.get("scene"):
                self._rebuild(pid)
        return fixed

    def _close_stale_gaps(self, p: dict, room: Room) -> Room:
        """도면+스캔 집: 예전 트인 곳 규칙으로 도면 벽에 낸 구멍 가운데 지금 규칙으로는 안 낼 것을 집을 열 때 한 번 메운다.
        고치기 전 집은 plan/room_before_gaps.json에 한 번만 남겨 되돌릴 수 있다. 판(GAPS_RULE)을 적어 다음부터는 안 본다"""
        from recommender.plandiff import GAPS_RULE, stale_gaps
        from worker.outline import floor_outline
        from worker.plan_place import scan_faces

        fp = p.get("floorplan") or {}
        base = self.pdir(p["project_id"]) / "plan" / "scan_room.json"
        if not (fp.get("place") or {}).get("found") or fp.get("gaps") == GAPS_RULE or not base.exists():
            return room
        if any(o.opening_id.startswith("so") for o in room.openings):
            scan = Room.model_validate_json(base.read_text(encoding="utf-8"))
            floors = scan.floors or ([scan.floor] if scan.floor else [o for o in [floor_outline(scan.walls)] if o])
            gone = stale_gaps(scan_faces(scan).walls, room.walls, room.openings, floors)
            if gone:
                keep = base.parent / "room_before_gaps.json"
                if not keep.exists():
                    keep.write_text(room.model_dump_json(indent=2), encoding="utf-8")
                room = room.model_copy(update={"openings": [o for o in room.openings if o.opening_id not in gone]})
        p["floorplan"] = {**fp, "gaps": GAPS_RULE}
        self._save_project(p)
        return room

    def get_room(self, pid: str) -> Room:
        """지금 집 모습: 스캔 + 잰 가전 자리(scene_state.site_measures) + 옮기거나 크기를 바꾼 가구(scene_state.object_poses)."""
        p = self.get_project(pid)
        room, poses = self._with_sites(self._load_room(pid), p), p["scene_state"].get("object_poses") or {}
        if not poses:
            return room
        return room.model_copy(update={"objects": [o.posed(poses.get(o.object_id)) for o in room.objects]})

    def _save_room(self, pid: str, room: Room) -> None:
        p = self.get_project(pid)
        atomic_write_text(self.root / p["scan"]["room_json"], room.model_dump_json(indent=2), encoding="utf-8")
        if self._sync_doors(p, room):
            self._save_project(p)

    # ---- F3 실측 보정 ----
    @staticmethod
    def _reestimate(room: Room) -> None:
        """잰 벽을 기준으로 나머지 벽 길이를 다시 바로잡는다 (recommender.reference). 잰 벽이 없으면 바로잡은 값을 지운다.

        도면으로 만든 집은 그림에서 읽은 길이라 집 전체 배율이 크게 틀릴 수 있어서 도면용 기준을 쓴다.
        """
        est = reference.estimate(room.walls, plan=room.source == "floorplan_image")
        for w in room.walls:
            m = w.measured
            if m is not None and m.length_m is not None and m.by != reference.ESTIMATED_BY:
                continue
            length = est.lengths.get(w.wall_id)
            old = m or MeasuredDims()
            if length is not None:
                w.measured = MeasuredDims(length_m=length, height_m=old.height_m, depth_m=old.depth_m,
                                          by=reference.ESTIMATED_BY, at=now())
            elif m is not None and m.by == reference.ESTIMATED_BY:
                rest = m.model_copy(update={"length_m": None, "by": None, "at": None})
                w.measured = rest if (rest.height_m is not None or rest.depth_m is not None) else None

    def _rescale_house(self, p: dict, room: Room, k_target: float | None = None) -> bool:
        """잰 벽에서 구한 배율이 바뀌었으면 3D 집 전체(벽·문·창·스캔 가구·영역·놓은 제품 자리)를 그 비율로 다시 맞춘다.

        높이는 그대로. 놓은 LG 제품은 크기 그대로 자리만 옮긴다. 늘 지난 배율에서 새 배율로 한 번에 옮겨서
        잰 값을 지우면(배율 1) 처음 모양으로 돌아간다. 바뀌었으면 True."""
        ss = p["scene_state"]
        k_old = ss.get("house_scale") or 1.0
        k_new = k_target if k_target is not None else reference.estimate(room.walls, plan=room.source == "floorplan_image").scale
        scaled = abs(k_new - k_old) >= 1e-6
        if scaled:
            self._scale_house(p, room, k_old, k_new)
        return self._refit_taped(p, room, k_new, undo=k_target is not None) or scaled

    def _refit_taped(self, p: dict, room: Room, k: float, undo: bool = False) -> bool:
        """잰 벽이 여럿이면 배율로 늘린 집을 각 잰 값에 맞춘다 (reference.fit_taped). 바뀌었으면 True.

        옮긴 양은 scene_state.taped_fit에 둔다: fit = {잰 벽: 그 벽을 늘이거나 줄인 m}, grow = {벽: 늘거나 준 m}.
        다음에 잴 때는 새로 맞출 양에서 지난번 양을 빼서 그만큼만 더 옮기고, undo(도면 맞추기 전 스캔 크기로)는 다 되돌린다.
        room.json에 바로 써서 문·벽 고치기가 맞춘 모양 위에서 그대로 저장된다. 길이 글자 = 스캔 × 배율 + grow."""
        ss = p["scene_state"]
        state = ss.get("taped_fit") or {"fit": {}, "grow": {}}
        want = {} if undo else reference.taped_gaps(room.walls)
        need = {w: want.get(w, 0.0) - state["fit"].get(w, 0.0) for w in {*want, *state["fit"]}}
        taped = [w.wall_id for w in room.walls if reference.is_measured(w)]
        fitted, done, grow = reference.fit_taped(room, need, keep=taped)
        room.walls[:], room.openings[:] = fitted.walls, fitted.openings
        fit, total = dict(state["fit"]), dict(state["grow"])
        for w, d in done.items():
            fit[w] = fit.get(w, 0.0) + d
        for w, g in grow.items():
            total[w] = total.get(w, 0.0) + g
        fit = {w: round(d, 6) for w, d in fit.items() if abs(d) > 1e-6}
        total = {w: round(g, 6) for w, g in total.items() if abs(g) > 1e-6}
        for w in room.walls:
            m = w.measured
            if m is not None and m.by == reference.ESTIMATED_BY and m.length_m is not None and not undo:
                w.measured = m.model_copy(update={"length_m": round(w.scanned.length_m * k + total.get(w.wall_id, 0.0), 3)})
        if fit or total:
            ss["taped_fit"] = {"fit": fit, "grow": total}
        else:
            ss.pop("taped_fit", None)
        return bool(done)

    def _scale_house(self, p: dict, room: Room, k_old: float, k_new: float) -> None:
        ss = p["scene_state"]
        f = k_new / k_old
        if ss.get("taped_fit"):  # 맞추느라 옮긴 양도 집과 같이 늘고 준다
            ss["taped_fit"] = {key: {w: round(d * f, 6) for w, d in v.items()} for key, v in ss["taped_fit"].items()}
        if not ss.get("house_scale_origin"):  # 집 가운데를 기준으로 늘리고 줄인다
            xs = [q[0] for w in room.walls for q in (w.start, w.end)] or [0.0]
            zs = [q[1] for w in room.walls for q in (w.start, w.end)] or [0.0]
            ss["house_scale_origin"] = [round((min(xs) + max(xs)) / 2, 4), round((min(zs) + max(zs)) / 2, 4)]
        ox, oz = ss["house_scale_origin"]
        sc = lambda x, z: (round(ox + (x - ox) * f, 6), round(oz + (z - oz) * f, 6))  # noqa: E731
        for w in room.walls:
            w.start, w.end = sc(*w.start), sc(*w.end)
        for o in room.openings:
            o.offset_m, o.width_m = round(o.offset_m * f, 6), round(o.width_m * f, 6)
        for ob in room.objects:
            x, z = sc(ob.position[0], ob.position[2])
            ob.position = (x, ob.position[1], z)
            ob.bbox_m = ob.bbox_m.model_copy(update={"w": round(ob.bbox_m.w * f, 6), "d": round(ob.bbox_m.d * f, 6)})
        for x in [*(ss.get("placements") or []), *(x for c in ss.get("cleared") or [] for x in c.get("placements") or [])]:
            x["center_xz"] = list(sc(*x["center_xz"]))  # 모두 치우기로 치워 둔 것도 같이 (되돌리면 맞는 자리에)
        for q in (ss.get("object_poses") or {}).values():
            q["center_xz"] = list(sc(*q["center_xz"]))
            if q.get("size_m"):  # 크기를 바꾼 스캔 가구도 폭·깊이를 같은 비율로 (높이는 그대로)
                w, h, d = q["size_m"]
                q["size_m"] = [round(w * f, 6), h, round(d * f, 6)]
        for z in self.list_zones(p["project_id"]):
            z["polygon_m"] = [list(sc(*pt)) for pt in z["polygon_m"]]
            self.db.put("zone", z["zone_id"], z, parent=p["project_id"])
        if abs(k_new - 1.0) < 1e-6:
            ss.pop("house_scale", None)
            ss.pop("house_scale_origin", None)
        else:
            ss["house_scale"] = k_new

    @staticmethod
    def _plan_built(p: dict) -> bool:
        """도면 기준 구조가 붙어 있나 (그동안은 도면 치수가 기준이라 잰 비율로 집을 늘리지 않는다)"""
        return ((p.get("floorplan") or {}).get("applied") or {}).get("by") == "plan"

    def _unscale_for_plan(self, pid: str, p: dict) -> None:
        """도면을 맞추기 전에, 잰 비율로 늘렸던 집을 스캔 크기로 되돌린다 (잰 값은 남긴다)"""
        if (p["scene_state"].get("house_scale") or 1.0) == 1.0 and not p["scene_state"].get("taped_fit"):
            return
        room = self._load_room(pid)
        self._rescale_house(p, room, 1.0)
        self._save_room(pid, room)
        self._save_project(p)

    def _after_measure(self, pid: str, p: dict, room: Room) -> None:
        self._reestimate(room)
        moved = False if self._plan_built(p) else self._rescale_house(p, room)
        self._save_room(pid, room)
        if moved:
            self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        if moved and p.get("scene"):
            self._rebuild(pid)

    def set_measurement(self, pid: str, wall_id: str, length_m: float | None = None, height_m: float | None = None,
                        depth_m: float | None = None, by: str = "technician", confirm: bool = False) -> dict:
        p = self.get_project(pid)
        if by not in ("technician", "customer"):
            raise Invalid("by는 technician 또는 customer")
        if length_m is None and height_m is None and depth_m is None:
            raise Invalid("잰 길이·높이·깊이 가운데 하나는 넣어 주세요")
        for name, v in (("length_m", length_m), ("height_m", height_m), ("depth_m", depth_m)):
            if v is not None and not (0.05 <= v <= 30):
                raise Invalid(f"{name} 값이 범위를 벗어남: {v}")
        room = self._load_room(pid)
        try:
            w = room.wall(wall_id)
        except KeyError:
            raise NotFound(f"벽 없음: {wall_id}")
        old = w.measured or MeasuredDims()
        if length_m is not None:
            scan = w.scanned.length_m
            src = "도면에서 읽은" if room.source == "floorplan_image" else "스캔한"
            if reference.refused(scan, length_m):
                raise Invalid(f"{src} 길이와 세 배 넘게 달라요. 고른 벽과 넣은 값을 다시 확인해 주세요")
            if reference.needs_confirm(scan, length_m) and not confirm:
                pct = round(abs(length_m / scan - 1) * 100)
                raise Conflict(f"{src} 길이({scan * 1000:,.0f} mm)와 {pct}% 달라요. 이 벽이 맞으면 '이 벽이 맞아요'를 눌러 주세요. 집 전체를 이 비율로 고쳐요")
        elif old.by in ("floorplan", reference.ESTIMATED_BY):
            # 높이·깊이만 잰 벽: 길이는 여전히 도면·기준 벽에서 온 값이다
            w.measured = old.model_copy(update={"height_m": height_m if height_m is not None else old.height_m,
                                                "depth_m": depth_m if depth_m is not None else old.depth_m})
            self._save_room(pid, room)
            self._save_project(p)
            return w.model_dump()
        w.measured = MeasuredDims(
            length_m=length_m if length_m is not None else old.length_m,
            height_m=height_m if height_m is not None else old.height_m,
            depth_m=depth_m if depth_m is not None else old.depth_m,
            by=by, at=now(),
        )
        self._after_measure(pid, p, room)
        return w.model_dump()

    # ---- 도면 (선택) ----
    plan_reader = None  # 도면 읽는 함수를 바꿔 끼울 때 (테스트). 없으면 core.plan_read.read_plan_cached

    def _plan_read_cached(self, data: bytes, content_type: str, filename: str):
        """AI가 읽은 도면을 storage/plan_cache에도 둔다. 서버를 다시 켜도 같은 도면은 바로 만든다"""
        from .plan_read import read_plan_cached
        return read_plan_cached(data, content_type, filename, cache_dir=self.root / "plan_cache")
    FLOORPLAN_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg",
                       ".webp": "image/webp", ".pdf": "application/pdf"}

    # 파일 앞머리로 진짜 그 종류인지 본다: 이름만 .jpg로 바꾼 HTML 같은 것을 그림으로 내주지 않게.
    # 이름과 속이 다른 그림(.jpg인데 속은 PNG 등)은 흔하니 막지 않고 속에 맞는 확장자로 고쳐 둔다.
    _PLAN_MAGIC = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"%PDF-", ".pdf"))

    @classmethod
    def _plan_ext(cls, data: bytes, ext: str) -> str:
        """data의 진짜 종류에 맞는 확장자. 그림·PDF가 아니면 Invalid."""
        real = ".webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else next(
            (e for magic, e in cls._PLAN_MAGIC if data.startswith(magic)), None)
        if real is None:
            raise Invalid("도면 파일이 그림(PNG·JPG·WEBP)이나 PDF가 아니에요. 도면 사진이나 PDF를 그대로 올려 주세요")
        return ext if cls.FLOORPLAN_TYPES[ext] == cls.FLOORPLAN_TYPES[real] else real

    def set_floorplan(self, pid: str, data: bytes, filename: str) -> dict:
        """고객이 가진 도면(이미지·PDF)을 참고 자료로 붙인다. 판정에는 쓰지 않는다."""
        p = self.get_project(pid)
        ext = Path(filename).suffix.lower()
        if ext not in self.FLOORPLAN_TYPES:
            raise Invalid("도면은 PNG·JPG·WEBP·PDF만 올릴 수 있습니다")
        if not data:
            raise Invalid("빈 파일")
        ext = self._plan_ext(data, ext)
        d = self.pdir(pid) / "plan"
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("floorplan.*"):
            old.unlink()
        path = d / f"floorplan{ext}"
        path.write_bytes(data)
        p["floorplan"] = {"file": str(path.relative_to(self.root)), "name": Path(filename).name, "source_id": hashlib.sha256(data).hexdigest(),
                          "content_type": self.FLOORPLAN_TYPES[ext], "uploaded_at": now()}
        return self._save_project(p)

    def apply_floorplan(self, pid: str, reader=None) -> dict:
        """스캔으로 만든 집에 붙인 도면을 읽어, 스캔한 부분이 도면의 어디인지 찾고 그 자리에서 벽 길이를 바로잡는다.

        3D는 스캔한 부분만 그대로 둔다. 도면은 위치를 찾고(worker.plan_place) 겹친 벽을 도면 벽 면에 붙여
        길이를 고치는 데만 쓴다(recommender.planfit). 자리를 못 찾으면 예전처럼 길이가 비슷한 벽끼리만 맞추고,
        사람이 '도면에 맞추기'에서 직접 놓게 한다. 줄자로 잰 값(기사·고객 실측)이 있는 벽은 건드리지 않는다.
        도면을 못 읽어도 첨부는 그대로 두고 이유만 적는다.
        """
        from worker.plan_place import scan_faces
        from worker.plan_room import PlanRead, room_from_plan

        from .plan_read import PlanReadError

        p = self.get_project(pid)
        fp = p.get("floorplan")
        if not fp or p["scan"].get("source") == "floorplan_image":
            return p
        try:
            read = (reader or self.plan_reader or self._plan_read_cached)((self.root / fp["file"]).read_bytes(), fp["content_type"], fp["name"])
            plan = room_from_plan(read)
        except (PlanReadError, ValueError, OverflowError) as e:  # 무한대 같은 이상한 좌표도 못 읽은 것으로
            p["floorplan"] = {**fp, "applied": None, "place": None, "note": str(e)}
            self._north_from_plan(p, None)  # 못 읽은 도면의 방위표는 쓰지 않는다
            if self._back_to_scan(pid, p):  # 전에 맞춘 도면이 있었으면 그 벽선·문·창·길이를 스캔 그대로 되돌린다
                self._save_project(p)
                self._rebuild(pid)
                return self.get_project(pid)
            return self._save_project(p)
        d = self.pdir(pid) / "plan"
        (d / "read.json").write_text(PlanRead.model_validate(read).model_dump_json(), encoding="utf-8")
        if not (d / "scan_room.json").exists():
            self._unscale_for_plan(pid, p)
        room = self._load_room(pid)
        base = scan_faces(self._scan_base(pid))  # 도면 면에는 스캔이 잰 방 쪽 면을 댄다 (벽선은 두께 가운데 줄)
        pl, found = self._find_place(read.scale_from, plan, base)
        fp = {**fp, "scale_from": read.scale_from, "dims_checked": read.scale_from == "dimensions" and self._numbers_checked(read),
              "image": self._plan_image(fp, plan), "match": found}
        out = self._apply_place(p, fp, room, plan, pl)
        try:  # 도면만 올린 집처럼 벽 확인·도면에 맞추기 밑그림(늘인 그림)을 미리 만들어 둔다
            self.floorplan_fit_path(pid)
        except Exception:  # 못 만들어도 맞춘 집은 그대로 (창을 열 때 다시 해 본다)
            pass
        return out

    @staticmethod
    def _find_place(scale_from: str | None, plan: Room, base: Room, at=None, radius_m: float = 2.0):
        """스캔한 곳(방 쪽 면으로 옮긴 집 base)이 도면 집 plan의 어디인지. (자리, floorplan.match에 적을 것)을 준다.

        치수가 적힌 도면은 후보를 모두 뽑아 근거로 지우고 남은 것으로 정한다 (worker.plan_match, docs/specs/plan-match.md):
        확정(found)·한 곳(unsure)이면 그 자리로 합치고, 여럿(ambiguous)·없음(none)이면 합치지 않고 후보만 적는다.
        at: 사람이 도면에서 짚은 점 (도면 m). 그 둘레 radius_m 안만 찾는다.
        방문 폭으로 어림한 도면은 축척을 넓게 봐야 해서 예전처럼 가장 잘 겹치는 자리 하나를 고른다 (worker.plan_place, match는 None)."""
        from worker.plan_place import Place, place as find_place

        if scale_from != "dimensions":
            return find_place(base.walls, plan, free_scale=True, scan_openings=base.openings, scan_labels=base.labels), None
        from worker.plan_match import match

        m = match(base, plan, at=at, radius_m=radius_m)
        ok = m.status in ("found", "unsure")
        pl = m.candidates[0].place(found=ok) if m.candidates else Place(0, 1, 0, 0, found=False, fit=0.0)
        return pl, {**m.as_dict(), "at": [float(at[0]), float(at[1])] if at is not None else None,
                    "radius_m": float(radius_m) if at is not None else None}

    def _plan_room(self, pid: str):
        from worker.plan_room import PlanRead, room_from_plan

        f = self.pdir(pid) / "plan" / "read.json"
        if not f.exists():
            raise Invalid("도면을 아직 읽지 못했어요. 도면을 다시 올려 주세요")
        return room_from_plan(PlanRead.model_validate_json(f.read_text(encoding="utf-8")))

    def floorplan_compare(self, pid: str) -> dict:
        """도면에 적힌 치수 숫자와 만든 집의 같은 구간 길이 (recommender.dimcompare). 비교할 수 없으면 까닭을 준다."""
        from recommender.dimcompare import TOL_MM, compare
        from worker.plan_room import PlanRead
        from worker.plan_vector import to_mm

        from .plan_read import SIZE_ONLY_NOTE

        p = self.get_project(pid)
        fp = p.get("floorplan")
        plan_only = p["scan"].get("source") == "floorplan_image"

        def no(reason: str) -> dict:
            return {"available": False, "reason": reason, "rows": [], "conflicts": [], "notes": [],
                    "ok": 0, "check": 0, "tolerance_mm": TOL_MM}

        if not fp:
            return no("도면을 올리면 도면에 적힌 치수와 비교할 수 있어요")
        f = self.pdir(pid) / "plan" / "read.json"
        if not f.exists():
            return no("이 집은 도면에서 읽은 치수를 저장하기 전에 만들었어요. 도면으로 집을 다시 만들면 비교할 수 있어요")
        read = PlanRead.model_validate_json(f.read_text(encoding="utf-8"))
        if not read.dim_values or SIZE_ONLY_NOTE in read.notes:
            return no("이 도면에서는 치수 숫자를 따로 읽지 못해 비교할 수 없어요")
        if not plan_only and (fp.get("applied") or {}).get("by") != "plan":
            return no("도면에서 이 집 자리를 아직 못 찾았어요. '도면 맞추기'로 자리를 잡으면 비교할 수 있어요")
        rot = 0.0 if plan_only else fp["place"]["rot_deg"]
        out = compare(self._load_room(pid).walls, to_mm(read.dim_values, []), rot_deg=rot)
        # 두 치수줄이 다르다는 안내는 아래 conflicts로 한 번만 알린다
        told = [(f"{c['a']['mm']:,}", f"{c['b']['mm']:,}") for c in out["conflicts"]]
        notes = [n for n in read.notes if not any(a in n and b in n for a, b in told)]
        return {"available": True, "reason": "", "notes": notes, **out}

    def _plan_image(self, fp: dict, plan: Room) -> dict | None:
        """도면 집 좌표(m) → 그림 픽셀: px = o + x·px_per_m. 그림 속 집 테두리(두꺼운 벽선)에 도면 집 테두리를 맞춘다."""
        if not fp["content_type"].startswith("image/"):
            return None
        from PIL import Image

        from worker.plan_room import EXTERIOR_M

        from .plan_tiles import house_box
        from .plan_underlay import drawn_walls, refit

        try:
            with Image.open(self.root / fp["file"]) as im:
                im.load()
                size = im.size
                box = house_box(im)
            drawn = drawn_walls(self.root / fp["file"])
        except Exception:  # 그림을 못 열면 겹쳐 보기만 그림 없이 한다
            return None
        xs = [v for w in plan.walls for v in (w.start[0], w.end[0])]
        ys = [v for w in plan.walls for v in (w.start[1], w.end[1])]
        h = max((w.thickness_m or EXTERIOR_M) for w in plan.walls) / 2  # 좌표는 바깥벽 중심선, 그림 테두리는 바깥 면
        x0, y0, sx, sy = min(xs) - h, min(ys) - h, max(xs) - min(xs) + 2 * h, max(ys) - min(ys) + 2 * h
        if box is None:
            k = 0.8 * min(size[0] / sx, size[1] / sy)
            box = ((size[0] - sx * k) / 2, (size[1] - sy * k) / 2, (size[0] + sx * k) / 2, (size[1] + sy * k) / 2)
        k = ((box[2] - box[0]) / sx + (box[3] - box[1]) / sy) / 2
        mx, my = x0 + sx / 2, y0 + sy / 2
        ox, oy = (box[0] + box[2]) / 2 - mx * k, (box[1] + box[3]) / 2 - my * k
        # 테두리 상자는 처음 잡는 자리일 뿐이다. 그림 속 벽 줄에 만든 벽 줄을 가로·세로 따로 다시 맞춘다
        (kx, ox), (ky, oy) = refit(drawn, plan.walls, k, ox, oy) or ((k, ox), (k, oy))
        k = (kx + ky) / 2  # 한 배율만 쓰는 화면에는 두 배율의 가운데 값으로, 집 가운데가 제자리에 오게
        return {"w": size[0], "h": size[1], "px_per_m": round(k, 4),
                "ox": round(ox + (kx - k) * mx, 2), "oy": round(oy + (ky - k) * my, 2),
                "x": [round(kx, 4), round(ox, 2)], "y": [round(ky, 4), round(oy, 2)]}

    def _scan_base(self, pid: str) -> Room:
        """도면에 맞추기 전 스캔 그대로의 집 (벽 자리·문·창). 맞출 때마다 여기서 다시 시작한다."""
        f = self.pdir(pid) / "plan" / "scan_room.json"
        return Room.model_validate_json(f.read_text(encoding="utf-8")) if f.exists() else self._load_room(pid)

    def _keep_base(self, pid: str) -> None:
        f = self.pdir(pid) / "plan" / "scan_room.json"
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(self._load_room(pid).model_dump_json(indent=2), encoding="utf-8")

    @staticmethod
    def _from_base(base: Room, now_room: Room, drop=(), calibrated: dict | None = None, restore=()) -> Room:
        """스캔 그대로의 벽 자리·문·창에, 지금 집의 가구와 줄자로 잰 값을 얹는다 (도면으로 맞춘 값은 뺀다).
        drop: 앞서 도면에서 가져다 놓은 물건 id. restore: 도면 붙박이장이 대체했던 스캔 id만 복구한다.
        calibrated: 도면 벽에 맞춰 보정했던 스캔 가구 좌표(직접 옮기지 않았으면 원래 스캔 자리로 복원)"""
        measured = {w.wall_id: w.measured for w in now_room.walls}
        walls = []
        for w in base.walls:
            m = measured.get(w.wall_id, w.measured)  # 도면 벽으로 바뀐 동안은 스캔 벽에 잰 값을 그대로 둔다
            if m and m.by == "floorplan":
                rest = m.model_copy(update={"length_m": None, "by": None, "at": None})
                m = rest if (rest.height_m is not None or rest.depth_m is not None) else None
            walls.append(w.model_copy(update={"measured": m}))
        base_objs = {o.object_id: o for o in base.objects}
        cal = calibrated or {}
        objs = []
        for o in now_room.objects:
            if o.object_id in drop:
                continue
            prev = cal.get(o.object_id)
            if prev and o.object_id in base_objs and [list(o.position), o.yaw_rad] == prev:
                objs.append(base_objs[o.object_id])
            else:
                objs.append(o)
        present = {o.object_id for o in objs}
        objs.extend(o for o in base.objects if o.object_id in restore and o.object_id not in present)
        return base.model_copy(update={"walls": walls, "objects": objs})

    def _apply_place(self, p: dict, fp: dict, room: Room, plan: Room, pl) -> dict:
        """도면 위 자리에서 스캔한 부분을 도면에 맞춘다 (치수가 적힌 도면만).

        - 벽: 겹친 도면 벽 면으로 3D 벽선을 옮기고(planfit.outline), 길이를 도면 치수로 적는다(by=floorplan).
        - 문·창: 도면 자리·폭으로 옮기고, 도면에만 있는 것은 새로 단다(planfit.fit_openings).
        스캔 그대로의 집(plan/scan_room.json)에서 매번 다시 맞추므로 몇 번을 맞춰도 쌓이지 않는다.
        자리를 못 찾았거나 어림한 도면이면 3D는 스캔 그대로 두고, 못 찾았을 때만 길이가 비슷한 벽끼리 맞춘다.
        """
        from recommender.plandiff import GAPS_RULE, reconcile
        from recommender.planfit import calibrate_scan_objects, plan_builtin_scan_duplicates, plan_structure, plan_transform, scan_beams
        from worker.ceiling import scan_ceiling_m
        from worker.orient import clear_side_walls, fix_wall_facing_fixtures
        from worker.outline import floor_outline
        from worker.plan_place import scan_faces
        from worker.plan_spaces import outside_walls
        from worker.tidy import tidy_objects, tidy_openings
        from worker.wall_edit import replay

        pid = p["project_id"]
        self._keep_base(pid)
        # 참고 도면을 교체하면 floorplan.objects는 새로 시작한다. 앞 도면에서 만든 붙박이장은
        # scene의 원본 연결에도 남아 있으므로 스캔 가구로 다시 섞이지 않게 함께 뺀다.
        prior_objects = set(fp.get("objects") or ()) | set(p["scene_state"].get("plan_builtin_objects") or {})
        room = scan = self._from_base(self._scan_base(pid), room, drop=prior_objects, calibrated=fp.get("calibrated"),
                                     restore=p["scene_state"].get("plan_builtin_replaced_scan_ids") or ())
        dims = fp.get("scale_from") == "dimensions"
        changed, added, diffs, plan_objects, calibrated = [], [], [], [], {}
        builtin_reviews, duplicates = list(getattr(plan, "plan_builtin_reviews", [])), {}
        size = "none"
        if pl.found:
            same = PLAN_SCALE_OK[0] <= pl.scale <= PLAN_SCALE_OK[1]
            if dims and not same:
                if self._dims_checked(pid, fp):
                    raise Invalid("도면과 스캔 크기가 너무 달라요. 도면에 맞추기에서 크기를 다시 맞춰 주세요")
                # 치수 숫자를 그림 눈금과 맞춰 보지 못한 도면 (AI가 그림 전체를 보고 어림한 좌표)은 축척을 믿을 수 없다.
                # 사람이 다른 크기로 놓았으면 그 크기를 믿고, 치수 없는 도면처럼 모양만 도면·크기는 스캔으로 합친다
                dims = False
            # 도면 기준 구조: 집 전체 벽·문·창·바닥은 도면으로, 스캔은 가구와 디테일을 더한다 (지예, 2026-12-02 · 12-07).
            # 치수가 적힌 도면은 도면 길이 그대로, 어림한 도면은 모양만 도면이고 크기는 스캔에 맞춘다.
            size = "plan" if dims else "scan"
            lengths = {}
            place = (pl.rot_deg, pl.scale, pl.tx, pl.ty)
            ceiling = scan_ceiling_m(room.walls)  # 천장은 스캔 벽의 최대 높이 (지예, 2026-12-08)
            faces = scan_faces(room)  # 도면 벽 면은 스캔이 잰 방 쪽 면에 맞춘다 (벽선은 두께 가운데 줄)
            floors = room.floors or ([room.floor] if room.floor else [o for o in [floor_outline(room.walls)] if o])
            walls, openings, added, changed, wall_map, labels, plan_objects = plan_structure(
                faces.walls, faces.openings, plan.walls, plan.openings, place, keep_size=dims, height_m=ceiling,
                plan_labels=plan.labels, plan_objects=plan.objects, scan_floors=floors, outside_walls=outside_walls(plan),
                scan_objects=room.objects, builtin_reviews=builtin_reviews)
            duplicates = plan_builtin_scan_duplicates(room.objects, plan_objects)
            replaced = {sid for ids in duplicates.values() for sid in ids}
            scan_objs = calibrate_scan_objects(room.objects, faces.walls, walls)
            # 도면 벽이 스캔 벽보다 안쪽이라 옆면이 벽에 묻힌 장 줄은 빼낸다. 스캔에서 이미 벽에 걸쳐 있던 것(벽을 가운데 줄로 그린 파일)은 그대로 둔다
            in_scan = {o.object_id for o, c in zip(room.objects, clear_side_walls(room.objects, room.walls)) if c.position != o.position}
            scan_objs = [o if o.object_id in in_scan else c for o, c in zip(scan_objs, clear_side_walls(scan_objs, walls))]
            scan_objs = fix_wall_facing_fixtures(scan_objs, walls)
            calibrated = {n.object_id: [list(n.position), n.yaw_rad]
                          for old, n in zip(room.objects, scan_objs) if (n.position, n.yaw_rad) != (old.position, old.yaw_rad)}
            scan_objs = [o for o in scan_objs if o.object_id not in replaced]
            # 방 이름·전체 바닥: 집 전체를 아는 도면 이름을 쓰고(없으면 스캔 구역 이름 그대로), 집 전체 벽 테두리가 바닥이 되도록 부분 스캔 바닥은 비운다
            room = tidy_openings(tidy_objects(room.model_copy(update={"walls": walls, "openings": openings, "objects": scan_objs + plan_objects,
                                                         "plan_builtin_reviews": builtin_reviews,
                                                         "floor": None, "floors": None,
                                                         **({"labels": labels} if labels else {})})))
            # 도면과 스캔이 다를 때 (지예, 2026-12-07): 벽은 도면 그대로, 스캔에서 뚫린 곳만 도면 벽에 트인 곳으로 낸다.
            # 트인 곳은 벽 끝까지 갈 수 있어 문·창 자리 바로잡기(tidy_openings) 뒤에 낸다
            fixed_up = reconcile(faces.walls, room.walls, room.openings, floors)
            # 보: 도면은 그리지 않는다. 스캔이 통로 위에 잰 윗벽은 도면 통로 위 천장 밑에 보로 남긴다 (벽은 세우지 않는다, 지예 2026-12-08)
            beams = scan_beams(scan.walls, scan.openings, fixed_up.walls, ceiling_m=ceiling)
            room = room.model_copy(update={"walls": fixed_up.walls, "openings": fixed_up.openings, "beams": beams or None})
            diffs = fixed_up.diffs
            gone = []
            if fp.get("wall_edits"):  # 고객이 벽 확인에서 지우고 그린 벽은 다시 맞춰도 남는다
                room, gone, _ = replay(room, fp["wall_edits"], plan_transform(faces.walls, place, dims)[0])
            self._remap_walls(p, wall_map)
            if gone:
                self._forget_walls(p, set(gone), room)
            fp = {**fp, "wall_map": {**(fp.get("wall_map") or {}), **wall_map}}  # 도면을 빼면 거꾸로 돌려놓는다
            by = "plan"
        else:  # 못 찾으면 3D는 스캔 그대로. 스캔한 곳의 길이는 스캔을 믿는다 (지예, 2026-12-03)
            lengths, by = {}, "none"
        fixed = []
        for wall_id, length in lengths.items():
            w = room.wall(wall_id)
            if w.measured and w.measured.length_m is not None and w.measured.by not in ("floorplan", reference.ESTIMATED_BY):
                continue
            if abs(length - w.scanned.length_m) > max(0.5, 0.2 * w.scanned.length_m):  # 50 cm(또는 20%) 넘게 다르면 다른 벽
                continue
            old = w.measured or MeasuredDims()
            w.measured = MeasuredDims(length_m=length, height_m=old.height_m, depth_m=old.depth_m, by="floorplan", at=now())
            fixed.append(wall_id)
        self._reestimate(room)
        self._carry_room_paint(pid, p, room)
        self._save_room(pid, room)
        asked = fp.get("choices") or {}
        diffs = [{**d, "asked": d["key"] in asked} for d in diffs]
        p["floorplan"] = {**fp, "place": pl.as_dict(), "note": None, "diffs": diffs,
                          "objects": [o.object_id for o in plan_objects], "calibrated": calibrated, "gaps": GAPS_RULE,
                          "applied": {"walls": fixed, "openings": changed, "added": added, "by": by, "size": size, "at": now()}}
        self._sync_plan_builtin_objects(p, room, from_plan=True, source_room=plan)
        ss = p["scene_state"]
        if duplicates:
            ss["plan_builtin_replaced_scan_ids"] = sorted({sid for ids in duplicates.values() for sid in ids})
            mapped = ss.get("plan_builtin_objects") or {}
            ss["plan_builtin_scan_replacements"] = {mapped[oid]: ids for oid, ids in duplicates.items() if oid in mapped}
            hidden = self._hidden(p)
            for oid, ids in duplicates.items():
                if any(sid in hidden for sid in ids) and oid not in hidden:
                    hidden.append(oid)
        else:
            ss.pop("plan_builtin_replaced_scan_ids", None)
            ss.pop("plan_builtin_scan_replacements", None)
        self._capture_plan_builtin_hidden(p)
        self._north_from_plan(p, self._plan_north(pid), pl)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        self._rebuild(pid)
        return self.get_project(pid)

    def _plan_north(self, pid: str) -> float | None:
        """도면에서 읽은 방위표 방향 (도면 좌표). 없거나 못 읽었으면 None"""
        from worker.plan_room import PlanRead

        f = self.pdir(pid) / "plan" / "read.json"
        try:
            return PlanRead.model_validate_json(f.read_text(encoding="utf-8")).north_deg if f.exists() else None
        except ValueError:
            return None

    def _north_from_plan(self, p: dict, plan_north: float | None, place=None) -> None:
        """도면 방위표로 채광 북쪽을 정한다. 직접 돌린 나침반(manual)은 건드리지 않는다.

        place: 스캔한 집이면 스캔이 도면의 어디에 놓였는지 (도면 = R(rot) · 스캔). 자리를 못 찾았으면 돌릴 수 없어 정하지 않는다."""
        from sim.orientation import plan_north_to_room

        site = dict(p.get("site") or {"region": "서울", **REGIONS["서울"]})
        if site.get("north_basis") == "manual":
            return
        if plan_north is not None and (place is None or place.found):
            site.update(north_deg=plan_north_to_room(plan_north, place.rot_deg if place is not None else 0.0), north_basis="plan")
        elif site.get("north_basis") == "plan":  # 방위표 없는 도면으로 바꿨거나 자리를 잃었으면 예전 도면 북쪽을 지운다
            site.pop("north_deg", None)
            site.pop("north_basis", None)
        else:
            return
        p["site"] = site

    def _remap_walls(self, p: dict, wall_map: dict) -> None:
        """스캔 벽을 가리키던 놓은 제품·영역·숨긴 벽을 같은 자리 도면 벽으로 옮겨 적는다"""
        if not wall_map:
            return
        ss = p["scene_state"]
        for x in [*(ss.get("placements") or []), *(x for c in ss.get("cleared") or [] for x in c.get("placements") or [])]:
            if x.get("wall_id") in wall_map:
                x["wall_id"] = wall_map[x["wall_id"]]
        if ss.get("hidden_walls"):
            ss["hidden_walls"] = [wall_map.get(w, w) for w in ss["hidden_walls"]]
        for z in self.list_zones(p["project_id"]):
            if any(w in wall_map for w in z.get("wall_ids") or []):
                z["wall_ids"] = [wall_map.get(w, w) for w in z["wall_ids"]]
                self.db.put("zone", z["zone_id"], z, parent=p["project_id"])

    @staticmethod
    def _rebase_opening(o, old, new):
        """벽선이 옮겨져도 문·창은 그 자리에 둔다: 옛 벽 위 가운데 점을 새 벽에 내려 offset을 다시 잰다"""
        if old is None or new is None:
            return o
        L0 = math.dist(old.start, old.end) or 1.0
        c = o.offset_m + o.width_m / 2
        px = old.start[0] + (old.end[0] - old.start[0]) / L0 * c
        py = old.start[1] + (old.end[1] - old.start[1]) / L0 * c
        L1 = math.dist(new.start, new.end) or 1.0
        t = ((px - new.start[0]) * (new.end[0] - new.start[0]) + (py - new.start[1]) * (new.end[1] - new.start[1])) / L1
        off = min(max(t - o.width_m / 2, 0.0), max(L1 - o.width_m, 0.0))
        return o.model_copy(update={"offset_m": round(off, 4)})

    def floorplan_place(self, pid: str) -> dict:
        """'도면에 맞추기' 화면에 그릴 것: 스캔 벽, 도면 벽·문·창(도면 좌표 m), 도면 그림 자리, 지금 자리"""
        p = self.get_project(pid)
        fp = p.get("floorplan")
        if not fp or p["scan"].get("source") == "floorplan_image":
            raise NotFound("스캔한 집에 붙인 도면이 없어요")
        from worker.plan_place import scan_faces

        plan, room = self._plan_room(pid), scan_faces(self._scan_base(pid))  # 도면 면에 대 보는 것은 스캔이 잰 방 쪽 면
        line = lambda w: {"id": w.wall_id, "a": list(w.start), "b": list(w.end), "t": w.thickness_m}

        def gaps(r: Room) -> list[dict]:  # 문·창을 벽 위 선분으로
            ws, out = {w.wall_id: w for w in r.walls}, []
            for o in r.openings:
                w = ws.get(o.wall_id)
                L = math.dist(w.start, w.end) if w else 0
                if not L:
                    continue
                u = ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L)
                a = (w.start[0] + u[0] * o.offset_m, w.start[1] + u[1] * o.offset_m)
                out.append({"type": o.type, "a": [round(v, 4) for v in a],
                            "b": [round(a[0] + u[0] * o.width_m, 4), round(a[1] + u[1] * o.width_m, 4)]})
            return out

        return {"scan": [line(w) for w in room.walls], "scan_openings": gaps(room),
                "plan": {"walls": [line(w) for w in plan.walls], "openings": gaps(plan)},
                "image": self._fitted_image(fp), "place": fp.get("place"), "scale_from": fp.get("scale_from"),
                "dims_checked": self._dims_checked(pid, fp), "applied": fp.get("applied"), "match": fp.get("match")}

    def _fitted_image(self, fp: dict) -> dict | None:
        """도면 그림 자리에, 벽 확인 화면과 같은 늘인 그림 주소 값(fit)을 붙인다 (축 맞춤을 한 그림만)"""
        img = fp.get("image")
        return {**img, "fit": self._fit_key(fp, None, img)} if img and img.get("x") else img

    @staticmethod
    def _numbers_checked(read) -> bool:
        """치수 숫자를 줄마다 읽어 그림 눈금과 맞춰 본 읽기인지 (core.plan_read). 못 맞춰 봤으면 AI가 그림 전체를 보고 어림한 좌표다"""
        from .plan_read import SIZE_ONLY_NOTE

        return bool(read.dim_values) and SIZE_ONLY_NOTE not in read.notes

    def _dims_checked(self, pid: str, fp: dict) -> bool:
        """치수가 적힌 도면의 축척을 믿어도 되는지. 이 표시가 없던 때 올린 도면은 남겨 둔 읽기(plan/read.json)로 정하고,
        그것도 없으면 예전처럼 믿는다"""
        if fp.get("scale_from") != "dimensions":
            return False
        if "dims_checked" in fp:
            return bool(fp["dims_checked"])
        from worker.plan_room import PlanRead

        f = self.pdir(pid) / "plan" / "read.json"
        if not f.exists():
            return True
        return self._numbers_checked(PlanRead.model_validate_json(f.read_text(encoding="utf-8")))

    def set_floorplan_place(self, pid: str, rot_deg: float | None = None, scale: float | None = None,
                            tx: float | None = None, ty: float | None = None, auto: bool = False) -> dict:
        """사람이 도면 위에 놓은 자리(또는 auto=True면 코드가 다시 찾은 자리)로 벽 길이를 다시 바로잡는다."""
        from worker.plan_place import Place, scan_faces, share_on_plan

        p = self.get_project(pid)
        fp = p.get("floorplan")
        if not fp or p["scan"].get("source") == "floorplan_image":
            raise NotFound("스캔한 집에 붙인 도면이 없어요")
        plan, room = self._plan_room(pid), self._load_room(pid)
        base = scan_faces(self._scan_base(pid))
        if auto:
            pl, found = self._find_place(fp.get("scale_from"), plan, base)
            fp = {**fp, "match": found}
        else:
            vals = (rot_deg, scale, tx, ty)
            if any(v is None or not math.isfinite(v) for v in vals) or not (0.3 <= scale <= 3):
                raise Invalid("도면 위 자리를 다시 놓아 주세요")
            share = share_on_plan(base.walls, plan, Place(rot_deg % 360, scale, tx, ty))
            # 사람이 놓은 자리는 그대로 믿는다. 겹친 벽이 적어도 붙일 수 있는 벽만 붙인다
            pl = Place(round(rot_deg % 360, 3), round(scale, 5), round(tx, 4), round(ty, 4), found=True,
                       fit=share, auto=False)
        return self._apply_place(p, fp, room, plan, pl)

    PLAN_TAP_RADIUS_M = (0.5, 5.0)   # 짚은 점 둘레로 받는 반경

    def search_floorplan_place(self, pid: str, at, radius_m: float = 2.0) -> dict:
        """도면에서 사람이 짚은 점(도면 m) 둘레만 다시 찾는다. 스캔 가운데가 반경 안에 오는 자리만 본다.

        확정이면 그 자리로 합친다. 아니면 3D는 그대로 두고 후보만 floorplan.match에 적는다 (화면에서 골라 PUT /floorplan/place로 보낸다)."""
        from worker.plan_place import scan_faces

        p = self.get_project(pid)
        fp = p.get("floorplan")
        if not fp or p["scan"].get("source") == "floorplan_image":
            raise NotFound("스캔한 집에 붙인 도면이 없어요")
        if fp.get("scale_from") != "dimensions":
            raise Invalid("치수가 적힌 도면에서만 짚어서 찾을 수 있어요. 빨간 평면을 끌어 직접 놓아 주세요")
        lo, hi = self.PLAN_TAP_RADIUS_M
        try:
            ok = len(at) == 2 and all(math.isfinite(float(v)) for v in at) and lo <= float(radius_m) <= hi
        except (TypeError, ValueError):
            ok = False
        if not ok:
            raise Invalid("도면에서 스캔한 곳을 다시 짚어 주세요")
        plan = self._plan_room(pid)
        pl, found = self._find_place("dimensions", plan, scan_faces(self._scan_base(pid)), at=(float(at[0]), float(at[1])), radius_m=float(radius_m))
        fp = {**fp, "match": found}
        if found["status"] == "found":
            return self._apply_place(p, fp, self._load_room(pid), plan, pl)
        p["floorplan"] = fp
        return self._save_project(p)

    def set_floorplan_choice(self, pid: str, key: str, pick: str) -> dict:
        """도면과 다른 벽 하나를 스캔대로/도면대로 고른다. 고른 벽은 다시 묻지 않는다."""
        from worker.plan_place import Place

        p = self.get_project(pid)
        fp = p.get("floorplan")
        if not fp or not fp.get("place") or not fp["place"].get("found"):
            raise NotFound("도면에 맞춘 스캔이 없어요")
        if pick not in ("scan", "plan"):
            raise Invalid("스캔대로 또는 도면대로 중에 골라 주세요")
        if key not in {d["key"] for d in fp.get("diffs") or []}:
            raise NotFound("도면과 다른 벽을 찾지 못했어요. 새로 고침해 주세요")
        before = (fp.get("choices") or {}).get(key, "scan")  # 안 고른 벽은 스캔대로 맞춰져 있다
        fp["choices"] = {**(fp.get("choices") or {}), key: pick}
        fp["diffs"] = [{**d, "pick": pick, "asked": True} if d["key"] == key else d for d in fp.get("diffs") or []]
        if before == pick:  # 3D는 그대로, 고른 것만 적어 다시 묻지 않는다
            self._save_project(p)
            return self.get_project(pid)
        pl = Place(**fp["place"])
        return self._apply_place(p, fp, self._load_room(pid), self._plan_room(pid), pl)

    def _back_to_scan(self, pid: str, p: dict, fp: dict | None = None) -> bool:
        """도면에 맞춘 벽 자리·문·창·길이를 스캔 그대로 되돌린다. 맞춘 적이 없으면 False

        도면 벽으로 옮겨 적었던 벽 연결(놓은 제품·영역·숨긴 벽)도 스캔 벽으로 돌려놓고, 잰 값이 있으면 그 비율로 다시 늘린다."""
        base = self.pdir(pid) / "plan" / "scan_room.json"
        if not base.exists():
            return False
        meta = fp or p.get("floorplan") or {}
        prior_objects = set(meta.get("objects") or ()) | set(p["scene_state"].get("plan_builtin_objects") or {})
        room = self._from_base(self._scan_base(pid), self._load_room(pid), drop=prior_objects, calibrated=meta.get("calibrated"),
                               restore=p["scene_state"].get("plan_builtin_replaced_scan_ids") or ())
        base.unlink()
        back = {}
        for scan_id, plan_id in ((fp or p.get("floorplan") or {}).get("wall_map") or {}).items():
            back.setdefault(plan_id, scan_id)
        self._remap_walls(p, back)
        self._reestimate(room)
        self._rescale_house(p, room)
        self._save_room(pid, room)
        self._rejudge_all(self.get_room(pid), p)
        self._sync_plan_builtin_objects(p, room)
        p["scene_state"].pop("plan_builtin_replaced_scan_ids", None)
        p["scene_state"].pop("plan_builtin_scan_replacements", None)
        return True

    def clear_floorplan(self, pid: str) -> dict:
        p = self.get_project(pid)
        fp = p.pop("floorplan", None)
        if fp:
            (self.root / fp["file"]).unlink(missing_ok=True)
            if self._back_to_scan(pid, p, fp):
                self._save_project(p)
                self._rebuild(pid)
                return self.get_project(pid)
            if fp.get("applied"):  # 도면으로 맞춘 길이도 같이 되돌린다
                room = self._load_room(pid)
                for w in room.walls:
                    if w.measured and w.measured.by == "floorplan":
                        rest = w.measured.model_copy(update={"length_m": None, "by": None, "at": None})
                        w.measured = rest if (rest.height_m is not None or rest.depth_m is not None) else None
                self._reestimate(room)
                self._save_room(pid, room)
        return self._save_project(p)

    def floorplan_path(self, pid: str) -> tuple[Path, str] | None:
        fp = self.get_project(pid).get("floorplan")
        if not fp:
            return None
        path = self.root / fp["file"]
        return (path, fp["content_type"]) if path.exists() else None

    def clear_measurement(self, pid: str, wall_id: str) -> dict:
        room = self._load_room(pid)
        w = room.wall(wall_id)
        w.measured = None
        self._after_measure(pid, self.get_project(pid), room)
        return w.model_dump()

    # ---- F5 영역 ----
    def create_zone(self, pid: str, purpose: str, polygon_m: list, wall_ids: list[str] | None = None,
                    name: str | None = None, replace_overlap: bool = False) -> dict:
        p = self.get_project(pid)
        room = self.get_room(pid)
        polygon_m = square_zone(polygon_m, room.walls)  # 벽 방향에서 조금 어긋난 모서리는 직각으로 (core.zone_square)
        self._check_new_zone(room, purpose, polygon_m, wall_ids)
        zid = self.db.next_id("z")
        body = self._new_zone_body(p, room, zid, purpose, polygon_m, wall_ids, name)
        self.db.put("zone", zid, body, parent=pid)
        p = self.get_project(pid)
        clip = self._keep_clip(p, zid, self._give_way(p, room, body)) if replace_overlap else None
        self._save_project(p)
        return {**self.get_zone(pid, zid), **({"clip": clip} if clip else {})}

    def _check_new_zone(self, room, purpose: str, polygon_m: list, wall_ids: list[str] | None) -> None:
        if len(polygon_m) < 3:
            raise Invalid("영역 다각형은 꼭짓점 3개 이상")
        for wid in wall_ids or []:
            room.wall(wid)
        self._check_kitchen_zone(room, purpose, polygon_m)

    def _new_zone_body(self, p: dict, room, zid: str, purpose: str, polygon_m: list,
                       wall_ids: list[str] | None = None, name: str | None = None) -> dict:
        """저장할 새 영역 (DB는 부르지 않는다): 자동 감지한 벽, 집 스타일이 있으면 그 스타일"""
        z = Zone(zone_id=zid, purpose=purpose, polygon_m=[tuple(map(float, pt)) for pt in polygon_m],
                 wall_ids=wall_ids or [])
        body = {**z.model_dump(), "project_id": p["project_id"], "name": name or purpose}
        if not z.wall_ids:  # 자동 감지 결과를 보여 준다
            from recommender.fit import zone_walls
            body["auto_wall_ids"] = [w.wall_id for w in zone_walls(room, z, self.fit_cfg)]
        st = p["style"]
        if (st.get("palette") or st.get("materials")) and not (body["style_tags"]["palette"] or body["style_tags"]["materials"]):
            body["style_tags"] = {"palette": st["palette"], "materials": st["materials"]}
        return body

    ZONE_CLIPS_N = 10  # 되돌리기로 겹침 정리를 풀 수 있는 최근 영역 수

    def _give_way(self, p: dict, room, new: dict, among: list[dict] | None = None) -> dict | None:
        """새 영역이 겹친 기존 영역(among, 없으면 나머지 전부)에서 겹친 자리만 뗀다 (새로 그리거나 고친 것이 차지).
        남은 곳은 원래 이름 그대로인데, 같은 용도(거실 위에 거실)이거나 절반 넘게 덮였으면 '기타'가 된다 (조각이 여럿이면 여럿).
        벽 두께·격자 오차처럼 얇게(30 cm 미만) 걸친 것은 늘 원래 이름 그대로. 다 덮인 영역은 지우고 거기 놓인 제품은 새 영역으로 옮긴다.
        p의 제품만 고치고 저장은 부른 쪽이 한다. 되돌리기 기록을 돌려준다 (바뀐 게 없으면 None)"""
        from recommender.fit import zone_walls
        from .kitchen_area import poly_area
        from .zone_clip import MIN_SIDE_M, clip
        pid, nid = p["project_id"], new["zone_id"]
        rec = {"changed": [], "removed": [], "added": [], "moved": {}}

        def piece(z, poly, keep):
            purpose, name = (z["purpose"], z.get("name")) if keep else ("other", "기타")
            zz = Zone(zone_id=z["zone_id"], purpose=purpose, polygon_m=poly)
            return {**z, "purpose": purpose, "name": name, "polygon_m": zz.polygon_m, "wall_ids": [],
                    "auto_wall_ids": [w.wall_id for w in zone_walls(room, zz, self.fit_cfg)]}

        for z in self.db.list("zone", parent=pid) if among is None else among:
            if z["zone_id"] == nid or len(z.get("polygon_m") or []) < 3:
                continue
            cut = clip(z["polygon_m"], new["polygon_m"])
            if cut is None:
                continue
            rest = cut["pieces"]
            keep = cut["thick"] < MIN_SIDE_M or (z.get("purpose") != new.get("purpose")
                                                 and cut["area"] < 0.5 * poly_area(z["polygon_m"]))
            if not rest:
                rec["removed"].append(z)
                self.db.delete("zone", z["zone_id"])
                for x in p["scene_state"]["placements"]:
                    if x.get("zone_id") == z["zone_id"]:
                        rec["moved"][x["placement_id"]] = z["zone_id"]
                        x["zone_id"] = nid
                continue
            rec["changed"].append(z)
            self.db.put("zone", z["zone_id"], piece(z, rest[0], keep), parent=pid)
            for poly in rest[1:]:
                aid = self.db.next_id("z")
                self.db.put("zone", aid, piece({**z, "zone_id": aid}, poly, keep), parent=pid)
                rec["added"].append(aid)
        return rec if rec["changed"] or rec["removed"] else None

    def _keep_clip(self, p: dict, key: str, rec: dict | None) -> dict | None:
        """겹침 정리 기록을 되돌리기용으로 p에 남기고(최근 것만) 화면에 줄 요약을 돌려준다"""
        if not rec:
            return None
        clips = p["scene_state"].setdefault("zone_clips", {})
        clips.pop(key, None)
        clips[key] = rec
        for k in list(clips)[:-self.ZONE_CLIPS_N]:
            del clips[k]
        return {"id": key, "changed": [z["zone_id"] for z in rec["changed"]],
                "removed": [z["zone_id"] for z in rec["removed"]], "added": rec["added"]}

    def _unclip(self, p: dict, key: str) -> bool:
        rec = (p["scene_state"].get("zone_clips") or {}).pop(key, None)
        if not rec:
            return False
        pid = p["project_id"]
        for x in p["scene_state"]["placements"]:
            if x["placement_id"] in rec["moved"]:
                x["zone_id"] = rec["moved"][x["placement_id"]]
        for aid in rec["added"]:
            if self.db.get("zone", aid) is not None:
                self.db.delete("zone", aid)
        for z in rec["changed"] + rec["removed"]:
            self.db.put("zone", z["zone_id"], z, parent=pid)
        return True

    def undo_zone_clip(self, pid: str, key: str) -> None:
        """영역을 고쳐 겹친 영역에서 떼어 낸 것을 원래대로 (고친 영역 모양은 되돌리기가 따로 PATCH한다)."""
        p = self.get_project(pid)
        if not self._unclip(p, key):
            raise NotFound(f"되돌릴 겹침 정리 없음: {key}")
        self._save_project(p)

    def undo_create_zone(self, pid: str, zid: str) -> None:
        """새로 그린 영역을 지우고, 그 영역이 겹쳐서 줄이거나 지운 기존 영역과 옮긴 제품을 원래대로 (영역·설비 창 되돌리기)."""
        self.get_zone(pid, zid)
        p = self.get_project(pid)
        if self._unclip(p, zid):
            self._save_project(p)
        self.delete_zone(pid, zid)

    def tidy_zone_overlaps(self, pid: str) -> dict:
        """예전에 겹친 채 저장된 영역 정리: 나중에 만든 영역이 이긴다 (먼저 만든 영역의 남은 곳은 '기타').
        영역·설비 창을 열 때 부른다. 정리할 게 없으면 집을 바꾸지 않는다."""
        p = self.get_project(pid)
        num = lambda z: int(z["zone_id"].split("_")[-1]) if z["zone_id"].split("_")[-1].isdigit() else 0
        # 영역은 한 번에 읽고 바꾼 뒤에만 다시 읽는다 (쌍마다 하나씩 읽으면 운영 DB에서 몇 초씩 걸린다)
        zs = {z["zone_id"]: z for z in self.db.list("zone", parent=pid)}
        order = [z["zone_id"] for z in sorted(zs.values(), key=num)]
        room, changed, k = None, False, 1
        while k < len(order):
            new = zs.get(order[k])
            older = [zs[i] for i in order[:k] if i in zs]
            if new is None or len(new.get("polygon_m") or []) < 3:
                k += 1
                continue
            room = room or self.get_room(pid)
            rec = self._give_way(p, room, new, among=older)
            if rec:
                changed = True
                order[k:k] = rec["added"]  # 떼어 낸 조각은 먼저 만든 영역의 몫: 뒤 영역보다 먼저인 차례
                k += len(rec["added"])
                zs = {z["zone_id"]: z for z in self.db.list("zone", parent=pid)}
            k += 1
        clipped = changed
        joined = self._join_others(p, zs, room)
        thin = self._drop_thin_others(p, {z["zone_id"]: z for z in self.db.list("zone", parent=pid)} if joined else zs)
        changed = clipped or joined or thin
        if changed:
            self._save_project(p)
        return {"changed": changed, "clipped": clipped, "joined": joined, "thinned": thin, "zones": self.list_zones(pid)}

    def _drop_thin_others(self, p: dict, zs: dict) -> bool:
        """얇은 '기타' 띠를 지운다 (12-17 전에는 대각선 경계 위에 다시 그리면 세모 자투리가 기타로 남았다).
        그 위에 놓인 제품은 그대로 두고, 놓인 자리를 품은 다른 영역이 있으면 그 영역으로 옮긴다. 저장은 부른 쪽이 한다"""
        from .kitchen_area import in_poly
        from .zone_clip import thin
        gone = [z for z in zs.values() if z.get("purpose") == "other" and z.get("name") == "기타"
                and len(z.get("polygon_m") or []) >= 3 and thin(z["polygon_m"])]
        rest = [z for z in zs.values() if z not in gone and len(z.get("polygon_m") or []) >= 3]
        for z in gone:
            self.db.delete("zone", z["zone_id"])
            for x in p["scene_state"]["placements"]:
                if x.get("zone_id") == z["zone_id"]:
                    home = next((o for o in rest if x.get("center_xz") and in_poly(tuple(x["center_xz"]), o["polygon_m"])), None)
                    if home:
                        x["zone_id"] = home["zone_id"]
                    else:
                        x.pop("zone_id", None)
        return bool(gone)

    def _join_others(self, p: dict, zs: dict, room) -> bool:
        """변을 맞대고 이어진 '기타' 영역들을 하나로 (12-16 전에는 가운데에 그리면 둘레가 기타 둘로 잘려 저장됐다).
        번호가 앞선 영역이 남고, 지운 영역에 놓인 제품은 남은 영역으로 옮긴다. p의 제품만 고치고 저장은 부른 쪽이 한다"""
        from recommender.fit import zone_walls
        from .kitchen_area import poly_area
        from .zone_clip import union
        num = lambda z: int(z["zone_id"].split("_")[-1]) if z["zone_id"].split("_")[-1].isdigit() else 0
        others = sorted((z for z in zs.values() if z.get("purpose") == "other" and z.get("name") == "기타"
                         and len(z.get("polygon_m") or []) >= 3), key=num)
        joined = False
        i = 0
        while i < len(others):
            a = others[i]
            for b in others[i + 1:]:
                poly = union([a["polygon_m"], b["polygon_m"]])
                # 겹친 기타(넓이가 합보다 작음)나 계단 근사로 넓이가 크게 바뀐 것은 건드리지 않는다
                if poly is None or abs(poly_area(poly) - poly_area(a["polygon_m"]) - poly_area(b["polygon_m"])) > 0.02 * poly_area(poly):
                    continue
                zz = Zone(zone_id=a["zone_id"], purpose="other", polygon_m=poly)
                a = {**a, "polygon_m": zz.polygon_m, "wall_ids": [],
                     "auto_wall_ids": [w.wall_id for w in zone_walls(room or self.get_room(p["project_id"]), zz, self.fit_cfg)]}
                self.db.put("zone", a["zone_id"], a, parent=p["project_id"])
                self.db.delete("zone", b["zone_id"])
                for x in p["scene_state"]["placements"]:
                    if x.get("zone_id") == b["zone_id"]:
                        x["zone_id"] = a["zone_id"]
                others.remove(b)
                others[i] = a
                joined = True
                break
            else:
                i += 1
        return joined

    def zones_from_rooms(self, pid: str) -> list[dict]:
        """영역이 하나도 없을 때 벽으로 닫힌 방 이름(도면 글자 등)으로 영역을 미리 만든다. 용도를 모르는 방·한 칸짜리 집은 건너뛴다."""
        from recommender.areas import purposes_of_name
        if self.list_zones(pid):
            return []
        try:
            rooms = self.rooms(pid)["rooms"]
        except Exception:  # 벽이 열린 스캔 등은 방을 못 나눈다
            return []
        if len(rooms) < 2:
            return []
        from worker.rooms import reading_order, split_by_spots

        from .kitchen_area import poly_area
        # 운영 DB는 왕복마다 수십 ms: 영역마다 집을 다시 읽고 저장하면 19개에 15초였다 (12-17). 다 만든 뒤 한 번에 저장한다
        p, room = self.get_project(pid), self.get_room(pid)
        labels = room.labels
        out = []
        for r in [rooms[i] for i in reading_order([r["polygon"] for r in rooms])]:  # 번호가 오른쪽 위부터 이어지게 그 차례로 만든다
            if len(r["polygon"]) < 3:
                continue
            # 벽 없이 이어진 칸에 용도가 다른 이름이 여럿이면 (집도면 '주방 및 식당'·'거실') 이름 자리마다 나눈다.
            # 하나로 두면 주방 영역이 없어 하우니가 주방을 못 고른다 (12-15)
            named = self._name_spots(labels, r["polygon"])
            parts = [(r["name"], (purposes_of_name(r["name"]) or [None])[0], r["polygon"])]
            if len(named) >= 2:
                cut = split_by_spots(r["polygon"], [x[2] for x in named])
                parts = [(n, k, [list(q) for q in poly]) for (n, k, _), poly in zip(named, cut)
                         if len(poly) >= 3 and poly_area(poly) >= MIN_SPLIT_M2]
            for name, kind, poly in parts:
                if not kind:
                    continue
                try:
                    self._check_new_zone(room, kind, poly, None)
                except Invalid:  # 주방 검사에 걸린 칸은 직접 그리게 둔다
                    continue
                out.append((name, kind, poly))
        if not out:
            return []
        made = [self._new_zone_body(p, room, zid, kind, poly, name=name)
                for zid, (name, kind, poly) in zip(self.db.next_ids("z", len(out)), out)]
        self.db.put_many("zone", [(z["zone_id"], z) for z in made], parent=pid)
        self._save_project(p)
        return made

    @staticmethod
    def _name_spots(labels, poly) -> list[tuple]:
        """칸 안의 도면 이름 가운데 용도가 서로 다른 것만 (이름, 용도, 자리). 용도가 같으면 앞의 것"""
        from recommender.areas import purposes_of_name

        from .kitchen_area import in_poly
        named, seen = [], set()
        for lb in labels:
            k = purposes_of_name(lb.text)
            if k and k[0] not in seen and in_poly(tuple(lb.at), poly):
                seen.add(k[0])
                named.append((lb.text, k[0], tuple(lb.at)))
        return named

    def _square_split_zones(self, pid: str, room, cells: list[dict], zones: list[dict]) -> bool:
        """예전 나누기로 저장된 자동 영역을 지금 나누기로 바꾼다. 예전 나누기 둘:
        12-17 전 수직 이등분선(경계가 대각선), 그 뒤 선 너머 막힌 구석까지 한쪽에 붙이던 것(복도 구석이 거실로).
        그 칸의 이름 영역이 모두 예전 모양 그대로일 때만 (하나라도 손댔으면 그대로 둔다). 바꾼 게 있으면 True"""
        import math

        from recommender.fit import zone_walls
        from worker.rooms import bisect_by_spots, split_by_spots

        same = lambda a, b: len(a) == len(b) and all(math.dist(p, q) < 0.01 for p, q in zip(a, b))  # noqa: E731
        changed = False
        for c in cells:
            named = self._name_spots(room.labels, c["polygon"])
            if len(named) < 2:
                continue
            spots = [x[2] for x in named]
            new = split_by_spots(c["polygon"], spots)
            for old in (bisect_by_spots(c["polygon"], spots), split_by_spots(c["polygon"], spots, apart=False)):
                hits = []
                for (_, kind, _), was, now in zip(named, old, new):
                    z = next((z for z in zones if z.get("purpose") == kind and same(z.get("polygon_m") or [], was)), None)
                    if z is None or len(now) < 3:
                        break
                    hits.append((z, now))
                else:
                    break
            else:
                continue
            if hits:
                for z, now in hits:
                    if same(z["polygon_m"], now):
                        continue
                    zz = Zone(zone_id=z["zone_id"], purpose=z["purpose"], polygon_m=[tuple(map(float, q)) for q in now])
                    self.db.put("zone", z["zone_id"], {**z, "polygon_m": zz.polygon_m, "wall_ids": [],
                                                       "auto_wall_ids": [w.wall_id for w in zone_walls(room, zz, self.fit_cfg)]},
                                parent=pid)
                    changed = True
        return changed

    def list_zones(self, pid: str) -> list[dict]:
        p = self.get_project(pid)
        zones = self.db.list("zone", parent=pid)
        # 예전 자동 영역 바로잡기: 고칠 게 있을 때만 저장한다 (읽기만 하는 요청이 집을 바꾸지 않게).
        # shortcut: 같은 영역 모양이면 다시 보지 않는다. 벽만 고쳐 새로 생긴 좁은 칸은 영역을 고칠 때까지 그대로
        seen = self.__dict__.setdefault("_tidy_seen", {})
        key = tuple((z["zone_id"], z.get("name"), len(z.get("polygon_m") or [])) for z in zones)
        if zones and seen.get(pid) != key:
            seen[pid] = key
            if self._tidy_auto_zones(pid, p, zones):
                zones = self.db.list("zone", parent=pid)
            if self._unsliver_zones(pid, zones):
                zones = self.db.list("zone", parent=pid)
            if self._number_zones(pid, zones):
                zones = self.db.list("zone", parent=pid)
            seen[pid] = tuple((z["zone_id"], z.get("name"), len(z.get("polygon_m") or [])) for z in zones)
        return zones

    def _unsliver_zones(self, pid: str, zones: list[dict]) -> bool:
        """12-21 전에 겹친 영역을 자르면 옆 영역 테두리를 따라 1~2 cm 실오라기가 붙은 채 저장됐다 (core.zone_clip.unsliver).
        그 기타를 고르면 옆 주방 테두리까지 같이 골라져 보였다. 실오라기만 떼어 다시 저장한다. 바꾼 게 있으면 True"""
        from recommender.fit import zone_walls

        from .kitchen_area import poly_area
        from .zone_clip import unsliver
        changed, room = False, None
        for z in zones:
            poly = z.get("polygon_m") or []
            new = unsliver(poly) if len(poly) >= 3 else None
            if new is None or abs(poly_area(new) - poly_area(poly)) > 0.05 * poly_area(poly):
                continue
            room = room or self.get_room(pid)
            zz = Zone(zone_id=z["zone_id"], purpose=z["purpose"], polygon_m=new)
            self.db.put("zone", z["zone_id"], {**z, "polygon_m": zz.polygon_m, "wall_ids": z.get("wall_ids") or [],
                                               "auto_wall_ids": [w.wall_id for w in zone_walls(room, zz, self.fit_cfg)]},
                        parent=pid)
            changed = True
        return changed

    NUMBERED_PURPOSES = ("bedroom", "room", "bathroom")

    def _number_zones(self, pid: str, zones: list[dict]) -> bool:
        """침실·방·욕실이 둘 이상이면 이름 뒤에 번호 (침실 1, 침실 2 …). 차례는 만든 차례(영역 번호)라서
        나중에 더한 것은 다음 번호, 앞 번호를 지우면 뒤 번호가 당겨진다. 사람이 붙인 이름(아이방 등)은 건드리지 않는다.
        거실·주방처럼 집에 하나인 곳은 겹친 영역에 잘려 조각이 둘이 되어도 번호를 달지 않는다.
        처음 도면으로 만든 영역은 zones_from_rooms가 오른쪽 위부터 만든다. 바꾼 게 있으면 True"""
        from recommender.areas import PURPOSES
        NUMBERED_PURPOSES = self.NUMBERED_PURPOSES

        def auto(z):
            label = PURPOSES.get(z.get("purpose"))
            name = (z.get("name") or "").strip()
            return z.get("purpose") in NUMBERED_PURPOSES and (
                name in ("", z["purpose"]) or re.fullmatch(re.escape(label) + r"\s*\d*", name))

        groups: dict[str, list[dict]] = {}
        for z in sorted(zones, key=lambda z: int(re.sub(r"\D", "", z["zone_id"]) or 0)):
            if auto(z):
                groups.setdefault(z["purpose"], []).append(z)
        changed = False
        for purpose, zs in groups.items():
            label = PURPOSES[purpose]
            for n, z in enumerate(zs, 1):
                want = f"{label} {n}" if len(zs) > 1 else label
                if z.get("name") != want:
                    self.db.put("zone", z["zone_id"], {**z, "name": want}, parent=pid)
                    changed = True
        return changed

    def _tidy_auto_zones(self, pid: str, p: dict, zones: list[dict]) -> bool:
        """도면 방 이름으로 미리 만든 예전 영역 바로잡기 (worker.rooms.auto_zone_fixes): 붙박이장·좁은 칸의 '방'은 지우고(되돌리기로 살림),
        발코니 칸의 '방'은 발코니로, 여러 방 이름을 이어 붙인 이름은 하나로. 바꾼 게 있으면 True"""
        from recommender.areas import purposes_of_name
        from worker.rooms import auto_zone_fixes, balconies, find_rooms, is_nook

        try:
            room = self._standing(self.get_room(pid), p)
            cells, sides = find_rooms(room.walls)
            fixes = auto_zone_fixes(zones, cells, room.labels, {c["room_id"] for c in cells if is_nook(c, room.labels)},
                                    balconies(cells, sides, room.walls, room.openings))
        except Exception:  # 벽이 열린 스캔 등은 칸을 못 나눈다
            return False
        for zid, name in fixes:
            try:
                if name is None:
                    self.delete_zone(pid, zid)
                else:
                    self.update_zone(pid, zid, name=name, purpose=(purposes_of_name(name) or ["other"])[0])
            except (Invalid, NotFound):
                continue
        if fixes:
            zones = self.db.list("zone", parent=pid)
        keep = [c for c in cells if not is_nook(c, room.labels)]
        return self._square_split_zones(pid, room, keep, zones) or bool(fixes)

    def get_zone(self, pid: str, zid: str) -> dict:
        z = self.db.get("zone", zid)
        if z is None or z["project_id"] != pid:
            raise NotFound(f"영역 없음: {zid}")
        return z

    @staticmethod
    def _check_kitchen_zone(room, purpose: str, polygon_m) -> None:
        """주방 영역은 배치 계산에 쓰이니 방 밖·넓이 없는 영역을 서버에서 거절한다 (core.kitchen_area)."""
        if purpose != "kitchen":
            return
        from .kitchen_area import check_zone
        why = check_zone(room, polygon_m)
        if why:
            raise Invalid(why)

    def update_zone(self, pid: str, zid: str, replace_overlap: bool = False, **fields) -> dict:
        z = dict(self.get_zone(pid, zid))
        if fields.get("polygon_m") is not None:
            fields["polygon_m"] = square_zone(fields["polygon_m"], self.get_room(pid).walls)
        for k in ("purpose", "polygon_m", "wall_ids", "name"):
            if fields.get(k) is not None:
                z[k] = fields[k]
        if fields.get("polygon_m") is not None or fields.get("purpose") is not None:  # 이름만 바꾸면 모양은 다시 보지 않는다
            self._check_kitchen_zone(self.get_room(pid), z.get("purpose"), z.get("polygon_m") or [])
        Zone.model_validate({k: z[k] for k in Zone.model_fields if k in z})
        self.db.put("zone", zid, z, parent=pid)
        p = self.get_project(pid)
        clip = None
        if replace_overlap and fields.get("polygon_m") is not None:  # 꼭짓점을 끌어 옆 영역을 덮으면 고친 영역이 차지
            clip = self._keep_clip(p, f"{zid}.{p.get('version', 0)}", self._give_way(p, self.get_room(pid), z))
        self._save_project(p)
        return {**z, **({"clip": clip} if clip else {})}

    ZONE_TRASH_N = 10  # 되돌리기로 살릴 수 있는 지운 영역 수 (가장 최근 것부터)

    def delete_zone(self, pid: str, zid: str) -> None:
        z = self.get_zone(pid, zid)
        self.db.delete("zone", zid)
        p = self.get_project(pid)
        gone = [x for x in p["scene_state"]["placements"] if x.get("zone_id") == zid]
        p["scene_state"]["placements"] = [x for x in p["scene_state"]["placements"] if x.get("zone_id") != zid]
        trash = [t for t in p["scene_state"].get("zone_trash") or [] if t["zone"]["zone_id"] != zid]
        p["scene_state"]["zone_trash"] = [*trash, {"zone": z, "placements": gone}][-self.ZONE_TRASH_N:]
        self._save_project(p)
        self._rebuild(pid)

    def restore_zone(self, pid: str, zid: str) -> dict:
        """지운 영역을 같은 번호로, 같이 빠졌던 제품과 함께 되살린다 (영역·설비 창 되돌리기)."""
        p = self.get_project(pid)
        trash = p["scene_state"].get("zone_trash") or []
        t = next((t for t in trash if t["zone"]["zone_id"] == zid), None)
        if t is None:
            raise NotFound(f"되살릴 영역 없음: {zid}")
        self.db.put("zone", zid, t["zone"], parent=pid)
        have = {x["placement_id"] for x in p["scene_state"]["placements"]}
        p["scene_state"]["placements"] += [x for x in t["placements"] if x["placement_id"] not in have]
        p["scene_state"]["zone_trash"] = [x for x in trash if x is not t]
        self._save_project(p)
        self._rebuild(pid)
        return self.get_zone(pid, zid)

    def _zone_model(self, pid: str, zid: str) -> Zone:
        z = self.get_zone(pid, zid)
        return Zone.model_validate({k: z[k] for k in Zone.model_fields if k in z})

    # ---- F6 스타일 ----
    def set_style(self, pid: str, prompt: str | None = None, palette: list[str] | None = None,
                  materials: list[str] | None = None, zone_id: str | None = None,
                  reference_image: str | None = None) -> dict:
        """LLM이 프롬프트·이미지를 해석해 팔레트(hex)와 재질 키워드로 저장. zone_id가 없으면 프로젝트 전체."""
        for h in palette or []:
            if not HEX_RE.match(h):
                raise Invalid(f"팔레트 색은 #RRGGBB 형식: {h}")
        if palette is not None and not (0 < len(palette) <= 8):
            raise Invalid("팔레트는 1~8색")
        p = self.get_project(pid)
        tags = {"palette": [h.upper() for h in palette or []], "materials": [m.lower() for m in materials or []]}
        if zone_id:
            z = self.get_zone(pid, zone_id)
            z["style_tags"] = tags
            z["inherits_style"] = False
            if prompt:
                z["style_prompt"] = prompt
            self.db.put("zone", zone_id, z, parent=pid)
        else:
            p["style"] = {"prompt": prompt, "reference_image": reference_image, **tags}
            for z in self.list_zones(pid):  # 영역별 스타일이 없는 영역에 전파
                if z.get("inherits_style", True):
                    z["style_tags"] = tags
                    z["inherits_style"] = True
                    self.db.put("zone", z["zone_id"], z, parent=pid)
        p["status"] = "designed"
        self._save_project(p)
        self._set_request_status(p.get("request_id"), "designed")
        return {"project_style": self.get_project(pid)["style"], "zones": self.list_zones(pid)}

    # ---- F7 디자인 조작 ----
    def apply_material(self, pid: str, target: str, hex_color: str, finish: str | None = None,
                       wall_id: str | None = None) -> dict:
        if target not in MATERIAL_TARGETS:
            raise Invalid(f"target은 {MATERIAL_TARGETS} 중 하나")
        if not HEX_RE.match(hex_color):
            raise Invalid("색은 #RRGGBB 형식")
        if finish is not None and finish not in ("matte", "glossy", "satin"):
            raise Invalid("finish는 matte | glossy | satin")
        p = self.get_project(pid)
        st = p["scene_state"]
        if wall_id:
            self.get_room(pid).wall(wall_id)
            st.setdefault("wall_colors", {})[wall_id] = hex_color.upper()
        else:
            st["materials"][target] = hex_color.upper()
        if finish:
            st["finish"] = finish
        self._save_project(p)
        return self._rebuild(pid)

    # ---- 벽지·바닥재 (data/finishes) ----
    def get_finish(self, finish_id: str):
        for f in self.finishes:
            if f.id == finish_id:
                return f
        raise NotFound(f"마감재 없음: {finish_id}")

    def rooms(self, pid: str) -> dict:
        """벽으로 닫힌 칸 = 방. 이름은 안에 있는 가구·가전으로 붙인다 (침실·주방·거실·욕실·방).
        붙박이장·발코니 밖 띠처럼 좁고 작은 칸(is_nook)은 방으로 치지 않는다.
        sides = 벽마다 왼쪽·오른쪽 면이 보는 방 (벽 start→end 방향 기준)
        zone_sides = 같은 모양으로 벽면마다 닿은 그린 영역 (영역 단위로 벽지 칠하기)
        bath_sinks = 개수대 가운데 욕실 세면대인 것 (주방 싱크대로 셈하지 않는다)"""
        from worker.rooms import area_sides, balconies, bath_sinks, find_rooms, is_nook, name_rooms, paint_sides

        p = self.get_project(pid)
        room = self._standing(self.get_room(pid), p)
        hidden = set(p["scene_state"].get("hidden_objects") or [])
        things = [(o.category, (o.position[0], o.position[2])) for o in room.objects if o.object_id not in hidden]
        for x in p["scene_state"].get("placements") or []:
            if is_decor(x.get("sku")):  # 꾸미기 가구·맞춤장은 카탈로그에 없다 (방 이름은 LG 가전과 스캔 가구로)
                continue
            prod = self.catalog.get(x.get("sku"))
            if prod and x.get("center_xz"):
                things.append((prod.category, tuple(x["center_xz"])))
        cells, raw = find_rooms(room.walls)
        rooms = [r for r in cells if not is_nook(r, room.labels)]
        keep = {r["room_id"] for r in rooms}
        sides = {w: {k: [g for g in segs if g[2] in keep] for k, segs in s.items()} for w, s in raw.items()}
        named = name_rooms(rooms, things, room.labels, balconies(rooms, sides, room.walls, room.openings))
        # 벽지: 좁은 칸·덕트 벽도 맞닿은 방 것으로 (지예 12-16: 방을 다 칠해도 붙박이장 띠·발코니 바깥 띠 벽이 그대로)
        sides = paint_sides(cells, raw, room.walls, keep)
        zones = [z for z in self.list_zones(pid) if len(z.get("polygon_m") or []) >= 3]
        zone_sides = area_sides(room.walls, [{"id": z["zone_id"], "polygon": z["polygon_m"]} for z in zones], sides, rooms) if zones else {}
        sinks = [(o.object_id, (o.position[0], o.position[2])) for o in room.objects if o.category == "sink"]
        basins = bath_sinks(sinks, named, self.list_zones(pid), things) if sinks else set()
        return {"rooms": named, "sides": sides, "zone_sides": zone_sides, "bath_sinks": sorted(basins)}

    def _raw_bath_sinks(self, pid: str, room) -> set[str]:
        """불러오는 중인 스캔 그대로의 room에서 욕실 세면대 id (get_room을 다시 부르지 않는다). 못 나누면 빈 집합"""
        from worker.rooms import balconies, bath_sinks, find_rooms, is_nook, name_rooms

        try:
            things = [(o.category, (o.position[0], o.position[2])) for o in room.objects]
            cells, sides = find_rooms(room.walls)
            cells = [r for r in cells if not is_nook(r, room.labels)]
            named = name_rooms(cells, things, room.labels, balconies(cells, sides, room.walls, room.openings))
            sinks = [(o.object_id, (o.position[0], o.position[2])) for o in room.objects if o.category == "sink"]
            return bath_sinks(sinks, named, self.list_zones(pid), things)
        except Exception:
            return set()

    def _bath_sinks(self, pid: str) -> set[str]:
        """욕실 세면대인 개수대 id. 방을 못 나누는 집(열린 스캔 등)은 빈 집합 (그때는 모두 싱크대)"""
        try:
            return set(self.rooms(pid)["bath_sinks"])
        except Exception:
            return set()

    def _kitchen_sinks(self, pid: str, room) -> list:
        """주방 싱크대로 셀 개수대 (욕실 세면대는 뺀다)"""
        sinks = [o for o in room.objects if o.category == "sink"]
        if not sinks or not pid:  # 저장 안 된 임시 프로젝트(검사용)는 방·영역을 못 읽으니 그대로
            return sinks
        # shortcut: 배치안마다 방 나누기를 다시 하지 않게 2초 동안 기억한다. 벽·영역을 고친 직후 2초는 예전 값일 수 있다
        memo = self.__dict__.setdefault("_bath_memo", {})
        at, basins = memo.get(pid, (0.0, None))
        if basins is None or time.monotonic() - at > 2:
            basins = self._bath_sinks(pid)
            memo[pid] = (time.monotonic(), basins)
        return [o for o in sinks if o.object_id not in basins]

    def apply_finish(self, pid: str, finish_id: str, tone: str | None = None, room_id: str | None = None,
                     remember: bool = False, *, wall_id: str | None = None) -> dict:
        """실제 벽지·바닥재를 집 전체(벽·바닥) 또는 방·그린 영역 하나에 적용. 3D 색은 그 톤(근사색), 질감은 웹이 finish_ids로 그린다.
        room_id(방 또는 영역 id)가 있으면 벽지는 그곳 벽면만(scene_state.room_finishes), 바닥재는 그곳 바닥만(room_floors).
        wall_id가 있으면 지정한 벽 하나의 색만(scene_state.wall_colors) 바꾼다.
        집 전체로 칠하면 방마다 칠한 것은 지운다.
        remember면 칠하기 전 마감을 되돌리기 목록(asm_history)에 쌓는다: 웹 되돌리기 한 번에 원래 벽지·세운 벽 색으로."""
        f = self.get_finish(finish_id)
        try:
            t = f.tone(tone)
        except ValueError as e:
            raise Invalid(str(e)) from None
        p = self.get_project(pid)
        st = p["scene_state"]
        before = copy.deepcopy(p) if remember else None
        if wall_id is not None:
            if room_id is not None or f.kind != "wall":
                raise Invalid("벽 하나에는 벽 색만 적용할 수 있어요")
            if wall_id in (st.get("hidden_walls") or []) or not any(w.wall_id == wall_id for w in self.get_room(pid).walls):
                raise NotFound("선택한 벽을 찾을 수 없어요. 벽을 다시 골라 주세요")
            st.setdefault("wall_colors", {})[wall_id] = t.hex
        elif room_id:
            shapes = {r["room_id"]: r["polygon"] for r in self.rooms(pid)["rooms"]} | {z["zone_id"]: z.get("polygon_m") for z in self.list_zones(pid)}
            if room_id not in shapes:
                raise NotFound(f"방·영역 없음: {room_id}")
            key = "room_finishes" if f.kind == "wall" else "room_floors"
            st.setdefault(key, {})[room_id] = {"id": f.id, "tone": t.hex}
            if f.kind == "wall":
                unpaint_built_walls(st, shapes[room_id])
        else:
            st.setdefault("finish_ids", {})[f.kind] = {"id": f.id, "tone": t.hex}
            st["materials"][f.kind] = t.hex
            if f.kind == "wall":
                st.pop("wall_colors", None)  # 벽마다 칠한 색보다 벽지가 우선
                unpaint_built_walls(st)
                st.pop("room_finishes", None)  # 집 전체로 칠하면 방마다 칠한 것도 같이 바뀐다
            else:
                st.pop("room_floors", None)
        if before:
            self._asm_remember(before, p, finishes=True)
        self._save_project(p)
        result = self._rebuild(pid)
        if wall_id is not None:
            result["version"] = self.get_project(pid)["version"]
        return result

    def finishes_brief(self) -> str:
        return "\n".join(f"- [{'벽' if f.kind == 'wall' else '바닥'}] {f.brand} {f.name} ({TEXTURE_KO[f.texture]}): {f.trend or ''}"
                         for f in self.finishes)

    def ai_style(self, pid: str, prompt: str, zone_id: str | None = None, apply_finishes: bool = True) -> dict:
        """고객의 말 → 스타일 저장 → 코드가 벽지·바닥재 순위 계산 → (선택) 1순위 적용. 가전 색 추천도 이 스타일을 따른다.

        제품 조건(종류·용량·색·가격·놓을 자리)을 말하면 카탈로그에서 맞는 제품도 찾아 products에 담는다.
        제품만 물었으면 벽지·바닥재와 저장된 스타일은 건드리지 않는다."""
        prompt = (prompt or "").strip()
        if not prompt:
            raise Invalid("원하는 분위기를 적어 주세요")
        if len(prompt) > 500:
            raise Invalid("500자 안으로 적어 주세요")
        self.get_project(pid)
        from .hauni_scope import check as scope_check
        if (blocked := scope_check(prompt)) is not None:  # 하우니 범위 밖 말은 AI에 보내지 않는다
            return blocked
        with ThreadPoolExecutor(max_workers=2) as pool:   # 두 해석을 같이 보내 기다리는 시간을 줄인다
            want_f = pool.submit(self.product_reader, prompt)
            style_f = pool.submit(self.stylist, prompt, catalog_brief=self.finishes_brief())
            want, intent = want_f.result(), style_f.result()
        products = self._chat_products(pid, zone_id, want) if want.wants_products else None
        if products and not want.also_style:
            st = self.get_project(pid)["style"]
            return {"engine": want.engine, "summary": products["message"], "style": st,
                    "intent": {"wall_texture": None, "floor_texture": None},
                    "finishes": {"wall": [], "floor": []}, "applied": {}, "products": products}
        style = self.set_style(pid, prompt, intent.palette, intent.materials, zone_id)
        ranked = {k: rank_finishes(self.finishes, k, intent.palette, intent.materials,
                                   intent.wall_texture if k == "wall" else intent.floor_texture, top_k=3)
                  for k in ("wall", "floor")}
        applied = {}
        if apply_finishes:
            for k, r in ranked.items():
                if r and r[0].score > 0:
                    self.apply_finish(pid, r[0].finish.id, r[0].tone.hex)
                    applied[k] = r[0].to_dict()
        summary = f"{intent.summary} {products['message']}" if products else intent.summary
        p = self.get_project(pid)
        p["style"]["summary"] = intent.summary
        p["style"]["engine"] = intent.engine
        self._save_project(p)
        return {"engine": intent.engine, "summary": summary,
                "style": {**style["project_style"], "summary": intent.summary, "engine": intent.engine},
                "intent": {"wall_texture": intent.wall_texture, "floor_texture": intent.floor_texture},
                "finishes": {k: [m.to_dict() for m in r] for k, r in ranked.items()}, "applied": applied,
                "products": products}

    CHAT_PRODUCTS = 5

    def _chat_products(self, pid: str, zone_id: str | None, want, *, verified_space=False, sku=None) -> dict:
        """대화에서 읽은 조건으로 찾기. 놓을 자리 치수를 말했으면 거기 들어가는 것만 고른다."""
        conds = want.conditions()
        typed = any(k in conds for k in ("space_w", "space_h", "space_d"))
        res = self.find(Conditions(**conds, fits_only=typed, verified_space=verified_space and typed,
                                   sku=sku, sort=want.sort, limit=self.CHAT_PRODUCTS), pid, zone_id)
        return {"engine": want.engine, "conditions": conds, "sort": want.sort, "items": res["items"], "total": res["total"],
                "zone_id": res["zone_id"], "message": chat_message(conds, res["total"], len(res["items"]), want.sort)}

    def place_product(self, pid: str, zone_id: str, sku: str, color: str | None = None) -> dict:
        prod = self.catalog.get(sku)
        room, zone = self.get_room(pid), self._zone_model(pid, zone_id)
        fit = self._model_fit(room, zone, prod)
        if fit.placement is None:
            raise Invalid(f"배치할 수 없습니다: {fit.verdict.label} ({', '.join(fit.notes) or '치수 부족'})")
        opt = None
        if color:
            opt = next((o for o in prod.cmf_options if o.color == color), None)
            if opt is None:
                raise Invalid(f"제품 색상 옵션에 없음: {color}")
        else:
            ranked = rank_cmf(prod, zone.style_tags, 1)
            opt = ranked[0].option if ranked else None
        p = self.get_project(pid)
        before=copy.deepcopy(p['scene_state']['placements'])
        pl = [x for x in p["scene_state"]["placements"] if not (x["sku"] == sku and x.get("zone_id") == zone_id)]
        pl.append({"placement_id": self.db.next_id("pl"), "sku": sku, "zone_id": zone_id, **fit.placement,
                   "color": opt.color if opt else None, "hex": opt.hex_approx if opt else None,
                   "verdict": fit.verdict.value, "wall_id": fit.wall_id, "reasons": []})
        p["scene_state"]["placements"] = pl
        self._assert_floor_changes(room,p,before)
        self._utility_sync(p, room)  # 영역에 놓기는 전체 재판정을 안 거쳐 설비 경고만 따로
        self._save_project(p)
        out = self._rebuild(pid)
        out["fit"] = fit.to_dict()
        return out

    # ---- 자유 배치 (plans/virtual-remodel.md S2~S4) ----
    def _color_option(self, prod: Product, color: str | None):
        if color is None:
            return prod.cmf_options[0] if prod.cmf_options else None
        opt = next((o for o in prod.cmf_options if o.color == color), None)
        if opt is None:
            raise Invalid(f"제품 색상 옵션에 없음: {color}")
        return opt

    def _hidden(self, p: dict) -> list[str]:
        return p["scene_state"].setdefault("hidden_objects", [])

    @staticmethod
    def _standing(room: Room, p: dict) -> Room:
        """철거한 벽(과 그 벽의 문·창)을 뺀 방. 동선·와이파이처럼 벽이 막는 계산에 쓴다."""
        gone = set(p["scene_state"].get("hidden_walls") or [])
        shut = set(p["scene_state"].get("hidden_openings") or [])  # 없앤 창
        if not gone and not shut:
            return room
        return room.model_copy(update={"walls": [w for w in room.walls if w.wall_id not in gone],
                                       "openings": [o for o in room.openings if o.wall_id not in gone and o.opening_id not in shut]})

    def _carry_room_paint(self, pid: str, p: dict, room: Room) -> None:
        """방마다 칠한 벽지·바닥재를 벽을 고친 뒤의 방으로 옮겨 적는다 (지예 12-17: 고친 벽은 벽지가 안 바뀜).
        방 id가 두른 벽 id라 벽을 옮기거나 헐거나 새로 그리면 바뀐다. room·p = 고친 뒤, 저장된 것 = 고치기 전"""
        ss = p["scene_state"]
        if not (ss.get("room_finishes") or ss.get("room_floors")):
            return
        from worker.rooms import carry_rooms, find_rooms

        old, _ = find_rooms(self._standing(self._load_room(pid), self.get_project(pid)).walls)
        new, _ = find_rooms(self._standing(room, p).walls)
        for key in ("room_finishes", "room_floors"):
            if ss.get(key):
                ss[key] = carry_rooms(ss[key], old, new)

    def _blocked_off(self, p: dict) -> list[str]:
        """판정에서 빼는 것: 치운 가구 + 철거한 벽."""
        return self._hidden(p) + list(p["scene_state"].get("hidden_walls") or [])

    def _item(self, sku: str, size_m=None) -> Product:
        """LG 제품은 카탈로그에서, 공간 꾸미기 가구(decor:)는 배치 크기로 판정용 Product를 만든다."""
        if is_decor(sku):
            try:
                return decor_product(sku, size_m)
            except KeyError:
                raise NotFound(f"없는 가구: {sku}") from None
            except ValueError as e:
                raise Invalid(str(e)) from None
        return self.catalog.get(sku)

    def _others(self, p: dict, exclude: str | None = None) -> list[dict]:
        """겹침을 보는 다른 배치. 러그 같은 바닥 깔개는 위에 놓아도 되니 뺀다."""
        skip = self._cab_others_skip(p, exclude)  # 맞춤장과 그 안 가전은 서로 겹쳐도 된다
        return [x for x in p["scene_state"]["placements"]
                if x.get("placement_id") != exclude and x.get("placement_id") not in skip and x.get("size_m") and not is_flat(x.get("sku"))] \
            + self._owned_obstacles(p, exclude)  # '현재 위치 유지'로 찍은 보유 가전도 막는다

    def _gap_others(self, p: dict, exclude: str | None = None) -> list[dict]:
        """틈을 잴 때 보는 다른 배치. 옆 가전이 요구하는 옆 여유(side_mm, LGE.COM 값)를 같이 넘긴다."""
        out = []
        for x in self._others(p, exclude):
            side = None
            clearance = None
            if not is_decor(x.get("sku")):
                try:
                    gap = self.catalog.get(x.get("model_sku") or x["sku"]).clearance_mm
                    side = gap.side
                    clearance = gap.model_dump()
                except KeyError:
                    side = None
            out.append({**x, "side_mm": side or 0, **({"clearance_mm": clearance} if clearance else {})})
        return out

    def _front_requirement(self, prod: Product) -> dict | None:
        if prod.category != "dishwasher":
            return None
        from recommender.door_clearance import door_front_requirement

        return door_front_requirement(prod, self.cab_rules.get(prod.sku))

    def _gaps(self, room: Room, p: dict, prod: Product, pose: Pose, exclude: str | None, base: float,
              *, support_id: str | None = None, cabinet_id: str | None = None, include_front: bool = True) -> dict:
        if is_flat(prod.sku):
            return {}
        others = self._gap_others(p, exclude)
        others += self._cab_gap_parts(p, exclude)
        if self._undersink(prod.sku):  # 하부장 안에 들어간 정수기: 그 하부장은 옆 틈이 아니다
            others = [x for x in others if x.get("sku") not in self.CABINETS]
        elif prod.sku in self.CABINETS:
            others = [x for x in others if not self._inset(x.get("sku"))]
        # 올려 둔 가구(support_id)는 어느 쪽 틈에서도 뺀다: 저장 높이를 mm로 반올림하면 윗면보다 조금 낮아져 옆·뒤 0 mm로 잡힌다
        return measure_gaps(
            room, prod, pose, self.fit_cfg, others=others, hidden=[*self._blocked_off(p), *([support_id] if support_id else [])], base=base,
            front_requirement=self._front_requirement(prod) if include_front else None,
            excluded_ids=tuple(x for x in (support_id, cabinet_id) if x),
            hidden_openings=p["scene_state"].get("hidden_openings") or (),
            include_front=include_front,
        )

    def place_clearances(self) -> dict:
        """벽에 붙일 때 띄울 여유(mm) {sku: {side, back, top}}. 카탈로그 값과 다른 모델만. 판정은 카탈로그 값 그대로 본다.
        - LG 여유 값이 없는 모델: 같은 종류·같은 설치 방식 모델의 값을 빌린다 (장 안에 넣을 때와 같은 값, recommender.cabinet_fit)
        - 세탁기·건조기류: LG 세탁기 설치 가이드의 최소 50 mm (laundry_stack.GUIDE)"""
        if getattr(self, "_place_clear", None) is None:
            from recommender.cabinet_fit import borrowed_clearances
            from .service_home import LAUNDRY_CATS
            borrowed, out = borrowed_clearances(self.catalog.products), {}
            for q in self.catalog.products:
                c, b = q.clearance_mm, borrowed.get(q.sku, {})
                got = {a: getattr(c, a) if getattr(c, a) is not None else b.get(a) for a in ("side", "back", "top")}
                if q.category in LAUNDRY_CATS:
                    got.update({a: max(50.0, got[a] or 0) for a in ("side", "back")})
                if any(got[a] != getattr(c, a) for a in got):
                    out[q.sku] = got
            self._place_clear = out
        return self._place_clear

    def _placing(self, prod: Product) -> Product:
        """벽에 붙일 자리를 잡을 때 쓰는 제품: 띄울 여유를 채운 사본."""
        got = self.place_clearances().get(prod.sku)
        return prod.model_copy(update={"clearance_mm": prod.clearance_mm.model_copy(update=got)}) if got else prod

    def _pose(self, room: Room, prod: Product, center_xz, yaw_rad: float, snap: bool, p: dict | None = None) -> Pose:
        if len(center_xz) != 2:
            raise Invalid("center_xz는 [x, z]")
        pose = Pose((float(center_xz[0]), float(center_xz[1])), float(yaw_rad))
        if not snap:
            return pose
        gone = set((p or {}).get("scene_state", {}).get("hidden_walls") or [])
        if prod.sku in MOUNT_SKUS:  # 문·창은 스캔 벽이나 가벽 가운데 줄에 단다
            return snap_door(self._wall_lines(room, p, gone), pose, prod.product_dims_mm.w / 1000)
        kind = WALL if prod.category == WALL_HOOD else mount_kind(prod)
        if kind == WALL:  # 벽걸이·벽 후드: 어디를 눌러도 가장 가까운 벽(가벽 포함)에 건다
            d = prod.product_dims_mm
            return hang(self._wall_faces(room, p, gone), pose, d.w / 1000, d.d / 1000) or pose if d.w and d.d else pose
        if gone:  # 철거한 벽에는 붙지 않는다
            room = room.model_copy(update={"walls": [w for w in room.walls if w.wall_id not in gone]})
        return snap_to_wall(room, self._placing(prod), pose, self.fit_cfg, reach_m=MOUNT_REACH_M if kind else None)

    @staticmethod
    def _wall_faces(room: Room, p: dict | None, gone: set[str]) -> list[tuple]:
        """벽걸이 제품을 걸 수 있는 벽: 남아 있는 스캔 벽과 놓은 가벽 (시작, 끝, 두께, id)."""
        faces = [(tuple(w.start), tuple(w.end), w.thickness_m or 0.1, w.wall_id) for w in room.walls if w.wall_id not in gone]
        for x in (p or {}).get("scene_state", {}).get("placements", []):
            if x.get("sku") == "decor:wall" and x.get("size_m"):
                u, half = x["yaw_rad"] - math.pi / 2, x["size_m"][0] / 2
                (cx, cz), dx, dz = x["center_xz"], math.cos(u) * half, math.sin(u) * half
                faces.append(((cx - dx, cz - dz), (cx + dx, cz + dz), x["size_m"][2], x["placement_id"]))
        return faces

    @staticmethod
    def _wall_lines(room: Room, p: dict | None, gone: set[str]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
        """문을 달 수 있는 선: 남아 있는 스캔 벽과 놓은 가벽·파티션의 가운데 줄."""
        import math as _m
        lines = [(tuple(w.start), tuple(w.end)) for w in room.walls if w.wall_id not in gone]
        for x in (p or {}).get("scene_state", {}).get("placements", []):
            if x.get("sku") in WALL_LIKE and x.get("size_m"):
                u, half = x["yaw_rad"] - _m.pi / 2, x["size_m"][0] / 2
                (cx, cz), dx, dz = x["center_xz"], _m.cos(u) * half, _m.sin(u) * half
                lines.append(((cx - dx, cz - dz), (cx + dx, cz + dz)))
        return lines

    def _settle(self, room: Room, p: dict, prod: Product, pose: Pose, exclude: str | None = None) -> Pose:
        """올려 두는 가전이 윗면 가장자리에 걸치면 다 올라오는 자리로 당긴다."""
        size = can_sit(prod) and support_size(prod)
        host = surface_under(pose.center_xz, self._tops(room, p, prod, exclude)) if size else None
        if not host:
            return pose
        return Pose(settle_on(host, pose.center_xz, pose.yaw_rad, *size), pose.yaw_rad, pose.wall_id)

    # ---- 장 칸에 끼워 넣기 (recommender/slot.py) ----
    SCAN_HOST_MAX_M = 1.0  # 스캔한 수납장 가운데 이보다 낮은 것(싱크대·하부장)은 칸을 내줄 수 있는 장으로 본다

    def _scan_hosts(self, room: Room, p: dict) -> list[dict]:
        """스캔한 낮은 수납장을 하부장처럼 다룬다. 스캔은 앞뒤를 모르니 벽에 가까운 쪽을 등으로 본다."""
        hidden, out = set(self._blocked_off(p)), []
        gone = set(p["scene_state"].get("hidden_walls") or [])
        walls = [w for w in room.walls if w.wall_id not in gone]
        for o in room.objects:
            top = o.position[1] + o.bbox_m.h / 2
            if o.category not in self.COUNTER_SCANNED or o.object_id in hidden or top > self.SCAN_HOST_MAX_M:
                continue
            c = (o.position[0], o.position[2])

            def off_wall(yaw: float) -> float:
                b = (c[0] - math.cos(yaw) * o.bbox_m.d / 2, c[1] - math.sin(yaw) * o.bbox_m.d / 2)
                return min((point_segment_distance(b, tuple(w.start), tuple(w.end)) for w in walls), default=0.0)

            # 스캔 yaw는 폭 축(+X), placement yaw는 정면 축이다 (collide._object/3D와 동일).
            yaw = min((o.yaw_rad + math.pi/2, o.yaw_rad + math.pi*1.5), key=off_wall)
            out.append({"placement_id": o.object_id, "sku": "decor:basecab", "scanned": True, "door_m": 0.0, "center_xz": list(c),
                        "yaw_rad": yaw, "size_m": [o.bbox_m.w, round(top, 3), o.bbox_m.d], "hex": None})
        return out

    def _slot_hosts(self, room: Room, p: dict, exclude: str | None = None) -> list[dict]:
        return [x for x in p["scene_state"]["placements"]
                if x.get("sku") in SLOT_HOSTS and x.get("size_m") and x.get("placement_id") != exclude] + self._scan_hosts(room, p)

    def _slot(self, room: Room, p: dict, prod: Product, pose: Pose, exclude: str | None = None):
        """빌트인을 가까운 장 줄에 끼운 자리와 칸을 내줄 장들. 줄이 없으면 None."""
        if is_decor(prod.sku) or not slotable(prod) or product_size(prod) is None:
            return None
        side, back, _, _ = _clear(prod)
        # 고정한 장, 안에 정수기를 넣은 장은 자르지 않는다
        keep = set(p["scene_state"].get("locked") or []) | {x["placement_id"] for x in p["scene_state"]["placements"] if x.get("host_of")}
        return slot_in(product_size(prod), pose, self._slot_hosts(room, p, exclude), side, back, keep)

    def project_view(self, pid: str, user: dict | None = None, share_token: str | None = None) -> dict:
        """웹이 받는 집 상태. 칸을 내줄 수 있는 스캔 장(scan_hosts)은 아직 아무것도 안 놓은 집에도 넣어 준다."""
        p = self.get_project(pid)
        if "scan_hosts" not in p["scene_state"]:
            hosts = self._scan_hosts(self.get_room(pid), p)
            p["scene_state"]["scan_hosts"] = [{k: c[k] for k in ("placement_id", "center_xz", "yaw_rad", "size_m")} for c in hosts]
        owner_id = p.get("owner_id")
        if owner_id:
            tok = str(p.get("share_token") or "")
            uid = user.get("user_id") if user else None
            is_priv = bool(
                user and (
                    uid == owner_id
                    or user.get("role") == "admin"
                    or (is_approved_tech(user) and p.get("technician_id") in (None, uid))
                )
            )
            tok_ok = bool(share_token and tok and secrets.compare_digest(str(share_token), tok))
            if not is_priv and not tok_ok:
                p = dict(p)
                p.pop("share_token", None)
                p.pop("customer_url", None)
        placed_skus = {x.get("sku") for x in p["scene_state"]["placements"]}
        placed_catalog = []
        for product in self.catalog.products:
            if not product.withdrawn or product.sku not in placed_skus:
                continue
            family = self.catalog.family_of(product.sku)
            variant = next(v for v in family["variants"] if v["sku"] == product.sku)
            placed_catalog.append({"product": product.model_dump(),
                                   "family": {**family, "family_id": product.sku, "name": product.name, "variants": [variant]}})
        return {**p, "placed_catalog": placed_catalog} if placed_catalog else p

    @staticmethod
    def _scratch(p: dict) -> dict:
        """저장하지 않고 칸을 내어 볼 때 쓰는 사본."""
        ss = p["scene_state"]
        return {**p, "scene_state": {**ss, "placements": [dict(x) for x in ss["placements"]], "hidden_objects": list(ss.get("hidden_objects") or [])}}

    def _apply_slot(self, room: Room, p: dict, slot, new_id=None) -> dict:
        """칸을 내준다: 겹친 장을 줄이거나 가르거나 없앤다. 되돌릴 때 쓸 바뀌기 전 값을 돌려준다.
        스캔한 장은 고칠 수 없으니 치우고, 남는 부분을 같은 크기 하부장으로 놓는다."""
        pls = p["scene_state"]["placements"]
        scans = {c["placement_id"]: c for c in self._scan_hosts(room, p)}
        mint = new_id or (lambda: self.db.next_id("pl"))
        ch = {"resized": [], "added": [], "removed": [], "hidden": []}
        for e in slot.edits:
            key = e.get("id") or e["like"]
            if key in scans:
                if key not in ch["hidden"]:
                    self._hidden(p).append(key)
                    ch["hidden"].append(key)
                if not e.get("remove"):
                    c = scans[key]
                    pls.append({"placement_id": mint(), "sku": "decor:basecab", "zone_id": None, "center_xz": list(e["center_xz"]),
                                "yaw_rad": c["yaw_rad"], "size_m": [e["w"], *c["size_m"][1:]], "wall_id": None, "color": None, "hex": None,
                                "verdict": "fit", "reasons": [], "base_m": 0.0, "on": None, "tabletop": False, "kind": "decor"})
                    ch["added"].append(pls[-1]["placement_id"])
                continue
            cab = next(x for x in pls if x["placement_id"] == key)
            if e.get("remove"):
                pls.remove(cab)
                ch["removed"].append({k: cab.get(k) for k in ("sku", "center_xz", "yaw_rad", "size_m", "color", "hex", "top_hex", "part_colors")})
            elif "id" in e:
                ch["resized"].append({"id": cab["placement_id"], "center_xz": list(cab["center_xz"]), "size_m": list(cab["size_m"])})
                cab["center_xz"], cab["size_m"] = list(e["center_xz"]), [e["w"], *cab["size_m"][1:]]
            else:
                # 갈라진 다른 쪽: 원래 장 크기는 resized에 남아 있다
                more = {**cab, "placement_id": mint(), "center_xz": list(e["center_xz"]), "size_m": [e["w"], *cab["size_m"][1:]]}
                pls.append(more)
                ch["added"].append(more["placement_id"])
        return ch

    def _slot_covers(self, room: Room, p: dict) -> None:
        """끼워 넣은 제품에 위를 덮는 상판·가림판 정보를 적는다 (웹 3D가 그린다. 그 위에 물건도 올릴 수 있다)."""
        hosts = self._slot_hosts(room, p)
        p["scene_state"]["scan_hosts"] = [{k: c[k] for k in ("placement_id", "center_xz", "yaw_rad", "size_m")} for c in hosts if c.get("scanned")]
        for x in p["scene_state"]["placements"]:
            x.pop("slot", None)
            if is_decor(x.get("sku")) or x.get("zone_id") or not x.get("size_m"):
                continue
            try:
                prod = self.catalog.get(x["sku"])
            except KeyError:
                continue
            if not slotable(prod):
                continue
            side, back, _, _ = _clear(prod)
            c = slot_cover(tuple(x["size_m"]), Pose(tuple(x["center_xz"]), x["yaw_rad"]), hosts, side, back)
            if c:
                x["slot"] = c

    CABINETS = frozenset({"decor:basecab", "decor:island", "decor:islandtable", "decor:cab_sink", "decor:cab_drawer", "decor:cab_counter"}) | frozenset(
        f"decor:cab_{kind}" for kind, spec in CAB_KINDS.items()
        if spec.get("stage") == 1 and not spec.get("hang") and (kind == "counter" or (spec.get("parts") or {}).get("counter", 0) > 0))
    COUNTER_SCANNED = frozenset({"storage"})  # 스캔한 낮은 수납장(싱크대·하부장)은 조리대로 본다

    def _inset(self, sku: str | None) -> bool:
        """하부장 안의 정수기·매립 인덕션. 포터블의 지지 면은 매립 구조가 아니다."""
        if not sku or is_decor(sku):
            return False
        try:
            return self._undersink(sku) or needs_counter(self.catalog.get(sku))
        except KeyError:
            return False

    def _counters(self, room: Room, p: dict) -> list[tuple[tuple[float, float], float]]:
        """싱크대·하부장이 있는 자리 (가운데, 폭의 반). 식기세척기를 그 옆에 붙일 때 쓴다."""
        return [(tuple(s["center_xz"]), s["w"] / 2) for s in self._surfaces(room, p, counters=True)]

    def _undersink(self, sku: str | None) -> bool:
        """싱크대 하부장 안에 들어가는 빌트인 정수기 (출수 파이프만 상판 위로 나온다)."""
        if not sku or is_decor(sku):
            return False
        try:
            prod = self.catalog.get(sku)
        except KeyError:
            return False
        return prod.category == "water_purifier" and (prod.install_type == "built_in" or prod.install_form == "빌트인")

    def _judge(self, room: Room, p: dict, prod: Product, pose: Pose, exclude: str | None = None, base_m: float | None = None):
        if base_m is None and prod.category in WALL_CABS and (size := product_size(prod)):  # 높이를 안 정한 거는 장은 옆 장 줄에 (cabrow.py)
            row = row_base_m(cab_kind(prod.sku), size, pose.center_xz, pose.yaw_rad, p["scene_state"]["placements"], exclude)
            if row is not None and (r := self._judge(room, p, prod, pose, exclude, row)).verdict != Verdict.NO_FIT:
                return r
        # 창은 스캔·도면에서 창이 있던 벽에만 단다 (없앤 창이 있던 벽도 된다). 창을 하나도 못 찾은 집은 따지지 않는다
        window_walls = {o.wall_id for o in room.openings if o.type == "window" and o.wall_id} or None
        shut = set(p["scene_state"].get("hidden_openings") or [])
        if shut:  # 없앤 창은 가릴 일이 없다
            room = room.model_copy(update={"openings": [o for o in room.openings if o.opening_id not in shut]})
        if is_flat(prod.sku):  # 러그: 가구·제품과 겹쳐도 된다 (벽과 방 밖만 본다)
            return self._floor_result(room,p,prod,check_pose(room, prod, pose, self.fit_cfg, hidden=self._blocked_off(p) + [o.object_id for o in room.objects]),exclude)
        others = self._others(p, exclude)
        # 빌트인 정수기는 하부장 안에 들어간다: 서로 겹쳐도 된다
        if self._undersink(prod.sku):
            others = [x for x in others if x.get("sku") not in self.CABINETS]
        elif prod.sku in self.CABINETS:
            others = [x for x in others if not self._inset(x.get("sku"))]
        host = surface_under(pose.center_xz, self._tops(room, p, prod, exclude)) if can_sit(prod) else None
        host = self._laundry_host(p,exclude) or host
        visual, shift = model_review_product(prod)
        checked_pose = Pose((pose.center_xz[0]+math.cos(pose.yaw_rad)*shift, pose.center_xz[1]+math.sin(pose.yaw_rad)*shift), pose.yaw_rad, pose.wall_id) if shift else pose
        cfg, site = self.fit_cfg, None
        if self._site_entries(p) and (site := site_at(room, self._site_entries(p), pose.center_xz)):
            cfg = replace(cfg, margin_scanned_mm=cfg.margin_measured_mm)  # 줄자로 잰 자리: 실측 여유로 본다
        result = check_pose(room, visual, checked_pose, cfg, others=others, hidden=self._blocked_off(p), host=host, base_m=base_m,
                            window_walls=window_walls, front_requirement=self._front_requirement(prod),
                            front_body=(prod, pose))
        if site:
            result.reasons.append({"code": "site_measured", "label": site_label(site), "ref": site.get("back"), "verdict": "fit"})
        result = self._floor_result(room,p,prod,self._laundry_cap(p,exclude,self._model_pose_result(prod, result, shift)),exclude)
        return self._appliance_site_pose(room, p, prod, result, exclude)

    @staticmethod
    def _model_note(review: dict) -> str:
        return f"{review['label']} · 첨부 모델 외곽과 공식 본체의 큰 값 기준 · 출처: {review.get('source_url') or '확인 필요'}"

    def _model_pose_result(self, prod: Product, result, shift: float = 0.):
        review = model_review_for(prod.sku)
        if review is None:
            return result
        if shift:
            at, yaw = result.pose.center_xz, result.pose.yaw_rad
            result.pose = Pose((round(at[0]-math.cos(yaw)*shift,12),round(at[1]-math.sin(yaw)*shift,12)),yaw,result.pose.wall_id)
        result.size_m = product_size(prod)
        if result.verdict == Verdict.FIT:
            result.verdict = Verdict.CONDITIONAL
        result.reasons.append({"code":"model_review","label":self._model_note(review),"ref":prod.sku,
                               "verdict":"conditional","source":review})
        return result

    def _model_fit_dict(self, prod: Product, result: dict | None) -> dict | None:
        review = model_review_for(prod.sku)
        if review is None or result is None:
            return result
        out = copy.deepcopy(result)
        if out["verdict"] == "fit":
            out["verdict"], out["label"] = "conditional", Verdict.CONDITIONAL.label
        note = self._model_note(review)
        if note not in out.setdefault("notes",[]):
            out["notes"].append(note)
        placement = out.get("placement")
        if out["verdict"] == "no_fit":
            out["placement"] = None
        elif placement:
            _, shift = model_review_product(prod)
            yaw = placement["yaw_rad"]
            placement["center_xz"] = [round(placement["center_xz"][0]-math.cos(yaw)*shift,4),
                                      round(placement["center_xz"][1]-math.sin(yaw)*shift,4)]
            size = product_size(prod)
            if size is not None:
                placement["size_m"] = list(size)
        return out

    def _model_fit(self, room: Room, zone: Zone, prod: Product):
        visual, _ = model_review_product(prod)
        result = check_fit(room, zone, visual, self.fit_cfg)
        if result.placement and result.wall_id:
            from recommender.geometry import WallFrame, centroid
            wall=room.wall(result.wall_id)
            fr=WallFrame(wall.start,wall.end,centroid(zone.polygon_m))
            x=result.placement
            u,v=fr.to_local(x['center_xz'])
            yaw=math.atan2(fr.v_axis[1],fr.v_axis[0])
            # check_fit의 표시용 4자리 반올림만 되돌린다. 바닥 허용 오차나 본체 크기를 늘리지 않는다.
            angle=(x['yaw_rad']-yaw+math.pi)%(2*math.pi)-math.pi
            if abs(angle)<=5.1e-5 and abs(v-x['size_m'][2]/2)<=1e-4:
                half=x['size_m'][0]/2
                bounded=max(half,min(fr.length-half,u)) if fr.length>=2*half else u
                if abs(bounded-u)<=1e-4:
                    u=bounded
                x['center_xz']=list(fr.to_world(u,x['size_m'][2]/2))
                x['yaw_rad']=yaw
        if model_review_for(prod.sku) is not None:
            # 벽 실측 깊이가 넉넉해도 사용자가 고른 다각형을 넘어갈 수 없다.
            from .kitchen_area import foot, polygon_inside
            # FitResult의 4자리 좌표/yaw 반올림에만 0.1 mm 계산 여유를 둔다.
            # 본체·모델 치수는 그대로이며 제조사 설치 공차가 아니다.
            outline = foot(result.placement) if result.placement else []
            if outline and not polygon_inside(outline, zone.polygon_m, tol=1e-4, interior_tol=1e-4):
                result.verdict, result.placement = Verdict.NO_FIT, None
                result.notes.append("첨부 모델 외곽 기준으로 선택 영역 밖으로 나가요")
            checked = self._model_fit_dict(prod, result.to_dict())
            result.verdict, result.notes, result.placement = Verdict(checked["verdict"]), checked["notes"], checked["placement"]
        return result

    def _model_review_placements(self, p: dict) -> None:
        """읽기·저장·최종 장 동기화 뒤 공통 처리. 공식 size_m·더 나쁜 판정은 유지한다."""
        for x in (p.get("scene_state") or {}).get("placements") or []:
            review = model_review_for(x.get("sku"))
            if review is None:
                continue
            x["model_review"] = review
            if x.get("size_m"):
                envelope = self._env_m(x)
                if envelope:
                    x["env_m"] = envelope
            if x.get("verdict") == "fit":
                x["verdict"] = "conditional"
            x["reasons"] = [r for r in x.get("reasons") or [] if r.get("code") != "model_review"]
            x["reasons"].append({"code":"model_review","label":self._model_note(review),"ref":x.get("sku"),
                                 "verdict":"conditional","source":copy.deepcopy(review)})

    # 작은 가전을 올려 둘 수 있는 가구 (윗면이 SURFACE_MAX_M 이하일 때). 스캔 가구는 탁자·수납장
    HOSTS = frozenset({"decor:table", "decor:coffee", "decor:desk", "decor:dresser", "decor:basecab", "decor:island", "decor:islandtable",
                       "decor:tvstand", "decor:cab_sink", "decor:cab_drawer", "decor:cab_dishwasher", "decor:cab_counter"}) | CABINETS

    def _tops(self, room: Room, p: dict, prod: Product, exclude: str | None = None) -> list[dict]:
        """매립 인덕션만 가공 가능한 조리대로 제한하고 포터블은 실제 탁자 윗면도 쓴다."""
        return self._surfaces(room, p, exclude, counters=needs_counter(prod))

    def _surfaces(self, room: Room, p: dict, exclude: str | None = None, counters: bool = False) -> list[dict]:
        """올려 둘 수 있는 윗면 목록 (놓은 가구 + 스캔한 탁자·수납장). yaw_rad는 폭 축 방향.
        counters=True면 조리대로 쓸 수 있는 것만."""
        out = []
        hidden = set(self._blocked_off(p))
        hosts = self.CABINETS if counters else self.HOSTS
        scanned = self.COUNTER_SCANNED if counters else self.SURFACE_SCANNED
        for x in p["scene_state"].get("placements", []):
            if x.get("sku") not in hosts or not x.get("size_m") or x.get("placement_id") == exclude or x.get("placement_id") in hidden:
                continue
            cab = x.get("cab")
            if counters and cab and cab.get("kind") != "counter" and not (cab.get("parts") or {}).get("counter"):
                continue  # an edited cabinet without its worktop is not a cooktop support
            w, h, d = x["size_m"]
            top = float(x.get("base_m") or 0) + h
            if top <= PRODUCT_SURFACE_MAX_M:
                out.append({"id": x["placement_id"], "center_xz": tuple(x["center_xz"]),
                            "yaw_rad": x.get("yaw_rad", math.pi / 2) - math.pi / 2, "w": w, "d": d, "top_m": top})
        for x in p["scene_state"].get("placements", []):  # 식기세척기 위로 이어진 상판
            c = x.get("slot")
            if not c or c["look"] == "tallcab" or x.get("placement_id") == exclude or c["top_m"] > PRODUCT_SURFACE_MAX_M:
                continue
            a, u = x["yaw_rad"] - math.pi / 2, (c["right_m"] - c["left_m"]) / 2
            out.append({"id": x["placement_id"], "yaw_rad": a, "w": x["size_m"][0] + c["left_m"] + c["right_m"], "d": c["depth_m"],
                        "top_m": float(c["top_m"]),
                        "center_xz": (x["center_xz"][0] + math.cos(a) * u + math.cos(x["yaw_rad"]) * c["off_m"],
                                      x["center_xz"][1] + math.sin(a) * u + math.sin(x["yaw_rad"]) * c["off_m"])})
        for o in room.objects:
            top = o.position[1] + o.bbox_m.h / 2
            if o.category in scanned and o.object_id not in hidden and top <= PRODUCT_SURFACE_MAX_M:
                out.append({"id": o.object_id, "center_xz": (o.position[0], o.position[2]), "yaw_rad": o.yaw_rad,
                            "w": o.bbox_m.w, "d": o.bbox_m.d, "top_m": top})
        return out

    @staticmethod
    def _seat(x: dict, r) -> None:
        """판정 결과의 높이를 배치에 적는다 (웹 3D·렌더·와이파이가 이 값을 쓴다)."""
        x["verdict"], x["reasons"] = r.verdict.value, r.reasons
        # Keep the support height used by the geometry check when the product rests on a surface.
        x["base_m"], x["on"] = r.base_m if r.on else round(r.base_m, 3), r.on

    def _on_top(self, room: Room, p: dict, prod: Product, exclude: str | None = None, where=None):
        """올려 두는 가전: 놓여 있는 가구 윗면에서 빈자리를 찾는다 (넓은 윗면부터, 가운데에서 가까운 곳). 없으면 None."""
        if not can_sit(prod):
            return None
        for s in sorted(self._tops(room, p, prod, exclude), key=lambda q: -q["w"] * q["d"]):
            ux, uz = math.cos(s["yaw_rad"]), math.sin(s["yaw_rad"])
            n = max(0, int(s["w"] / 2 / 0.1))
            for i in sorted(range(-n, n + 1), key=abs):
                c = (s["center_xz"][0] + ux * i * 0.1, s["center_xz"][1] + uz * i * 0.1)
                if where is not None and not where(c):
                    continue
                for yaw in (s["yaw_rad"] + math.pi / 2, s["yaw_rad"] - math.pi / 2):
                    r = self._judge(room, p, prod, Pose(c, yaw), exclude)
                    if r.on and r.verdict.value != "no_fit":
                        return r
        return None

    OFF_WALL_STEP_M = 0.05

    def _off_wall(self, room: Room, p: dict, prod: Product, pose: Pose, exclude: str | None = None) -> Pose:
        """벽에 붙여 둔 제품을 돌려서 모서리가 벽에 박히면, 박힌 벽에서 필요한 만큼만(5 cm씩) 방 안쪽으로 뗀다."""
        from recommender.pose import _inward

        def hit(q: Pose) -> list[str]:
            return [z["ref"] for z in self._judge(room, p, prod, q, exclude).reasons if z["code"] == "hits_wall" and z.get("ref")]

        walls = hit(pose)
        if not walls:
            return pose
        nx = sum(_inward(room, room.wall(w)).v_axis[0] for w in walls)
        nz = sum(_inward(room, room.wall(w)).v_axis[1] for w in walls)
        n = math.hypot(nx, nz) or 1.0
        dims = prod.product_dims_mm
        reach = max(1.0, max(dims.w or 0, dims.d or 0) / 2000 + 0.1)  # 긴 장을 돌리면 길이의 절반만큼은 떼야 한다
        for k in range(1, math.ceil(reach / self.OFF_WALL_STEP_M) + 1):
            d = self.OFF_WALL_STEP_M * k
            q = Pose((pose.center_xz[0] + nx / n * d, pose.center_xz[1] + nz / n * d), pose.yaw_rad, None)
            if not hit(q):
                return q
        return pose

    SINK_CABINET_M = (0.6, 0.85, 0.6)

    def _add_sink_cabinet(self, room: Room, p: dict, x: dict) -> None:
        """빌트인 정수기를 하부장 없이 놓으면 그 자리에 주방 하부장(600 x 850 x 600)을 같이 놓는다."""
        from recommender.pose import overlaps, rect
        mine = rect(tuple(x["center_xz"]), x["yaw_rad"] - math.pi / 2, x["size_m"][0], x["size_m"][2])
        for y in p["scene_state"]["placements"]:
            if y.get("sku") in self.CABINETS and y.get("size_m") and overlaps(
                    mine, rect(tuple(y["center_xz"]), y["yaw_rad"] - math.pi / 2, y["size_m"][0], y["size_m"][2])):
                return
        size = self.SINK_CABINET_M
        push = size[2] / 2 - x["size_m"][2] / 2   # 등을 정수기와 같은 벽에 맞춘다
        c = (x["center_xz"][0] + math.cos(x["yaw_rad"]) * push, x["center_xz"][1] + math.sin(x["yaw_rad"]) * push)
        prod = decor_product("decor:basecab", size)
        pose = Pose(c, x["yaw_rad"], x.get("wall_id"))
        r = self._judge(room, p, prod, pose)
        if r.verdict.value == "no_fit":
            return
        p["scene_state"]["placements"].append({
            "placement_id": self.db.next_id("pl"), "sku": "decor:basecab", "zone_id": None, "center_xz": list(c),
            "yaw_rad": x["yaw_rad"], "size_m": list(size), "wall_id": x.get("wall_id"), "color": None, "hex": None,
            "verdict": r.verdict.value, "reasons": r.reasons, "kind": "decor", "host_of": x["placement_id"],
            **({"combo": x["combo"]} if x.get("combo") else {})})

    @staticmethod
    def _env_m(x: dict) -> dict | None:
        """본체 밖으로 그린 만큼 (m). 맞춤장은 손잡이·천장 마감판·수전, LG 제품은 스펙보다 큰 모델. 설치 규격 검사는 본체(size_m) 그대로"""
        if x.get("cab"):
            e = {k: round(v / 1000, 4) for k, v in cab_envelope_mm(x["cab"]).items() if v > 0}
            return e or None
        return None if is_decor(x.get("sku")) else model_env_m(x.get("sku"), x.get("size_m"))

    def _rejudge_all(self, room: Room, p: dict) -> None:
        """한 제품이 움직이거나 가구를 치우면 나머지 배치도 다시 판정한다 (자유 배치만)."""
        self._runs_sync(room, p)  # 벽면 세트: 고치거나 지운 장이 있으면 남은 장을 다시 늘어놓는다
        self._cabinets_sync(p, room)  # 맞춤장 안 가전은 장 자리로 먼저 옮긴다
        self._slot_covers(room, p)
        self._laundry_sync(p)
        # 먼저 높이부터: 받치던 가구가 빠졌으면 바닥으로 내려온 것으로 보고 서로 판정한다
        # 바닥에 있다가 방금 책상 위로 올라간 것도 여기서 높이를 적어야, 받친 책상이 "겹침"으로 잘못 나오지 않는다
        for x in p["scene_state"]["placements"]:
            if x.get("zone_id") or x.get("hung") or x.get("float") or x.get("stack_on") or x.get("catalog_strict"):
                continue
            if x.get("on"):
                host = surface_under(tuple(x["center_xz"]), self._surfaces(room, p, x["placement_id"], counters=self._inset(x["sku"])))
                x["base_m"], x["on"] = (host["top_m"], host["id"]) if host else (0.0, None)
                continue
            try:
                prod = self._item(x["sku"], x.get("size_m"))
            except KeyError:
                continue
            if can_sit(prod) and not floats(prod):
                host = surface_under(tuple(x["center_xz"]), self._tops(room, p, prod, x["placement_id"]))
                if host:
                    x["base_m"], x["on"] = host["top_m"], host["id"]
        for x in p["scene_state"]["placements"]:
            if x.get("zone_id"):
                continue
            try:
                prod = self._item(x["sku"], x.get("size_m"))
            except KeyError:
                continue
            up = floats(prod)
            if model_drop_m(x["sku"]):  # 화면 모델이 상판 아래로 들어간 만큼 판정 상자도 내린다 (⑥)
                x["drop_m"] = model_drop_m(x["sku"])
            else:
                x.pop("drop_m", None)
            env = self._env_m(x)  # 겹침·통로 검사는 화면에 그린 외곽으로 (손잡이·마감판·수전·스펙보다 큰 모델, 지예 ⑥ Q1)
            if env:
                x["env_m"] = env
            else:
                x.pop("env_m", None)
            r = (self._catalog_pose_result(room, p, prod, x["center_xz"], x["yaw_rad"], x.get("base_m"), x.get("installation_surface"), x["placement_id"])
                 if x.get("catalog_strict") else
                 self._judge(room, p, prod, Pose(tuple(x["center_xz"]), x["yaw_rad"], x.get("wall_id")), x["placement_id"],
                             base_m=x.get("base_m") if up and (x.get("hung") or x.get("float")) else None))
            self._seat(x, r)
            x["tabletop"] = can_sit(prod)
            if up:
                x["float" if prod.category == ISLAND_HOOD else "hung"] = True  # 걸거나 매단 것: base_m이 고른 높이
        self._sync_hoods(room, p)
        self._cabinets_sync(p, room)  # 장 판정은 옆 장까지 다 놓인 뒤에
        self._model_review_placements(p)
        self._appliance_site_sync(room, p)
        self._measure_sync(room, p)
        self._utility_sync(p, room)

    def pose_check(self, pid: str, sku: str, center_xz, yaw_rad: float = 0.0, snap: bool = True,
                   placement_id: str | None = None, size_m=None, base_m: float | None = None, slot: bool = True,
                   strict: bool = False, installation_surface: dict | None = None,
                   cabinet_id: str | None = None) -> dict:
        """저장하지 않고 판정만 (끌어서 옮기는 중 미리 보기)."""
        prod, room, p = self._item(sku, size_m), self.get_room(pid), self.get_project(pid)
        if cabinet_id is not None:
            return self._cabinet_pose_preview(room, p, prod, cabinet_id, placement_id)
        cur = next((y for y in p["scene_state"]["placements"] if y.get("placement_id") == placement_id), None) if placement_id else None
        if cur and cur.get("in_cab"):
            if (cur["sku"] == sku and math.dist(center_xz, cur["center_xz"]) < 1e-6
                    and abs(math.remainder(yaw_rad - cur["yaw_rad"], math.tau)) < 1e-6):
                return self._cabinet_pose_preview(room, p, prod, cur["in_cab"], placement_id)
            p = self._scratch(p)
            self._find_placement(p, placement_id).pop("in_cab")
        if strict:
            return self._catalog_preview(room, p, prod, center_xz, yaw_rad, base_m, installation_surface, placement_id)
        pose = self._settle(room, p, prod, self._pose(room, prod, center_xz, yaw_rad, snap, p), placement_id)
        still = cur is not None and math.dist(pose.center_xz, cur["center_xz"]) < 1e-3  # 제자리 판정은 지금 자리 그대로
        bay = self._slot(room, p, prod, pose, placement_id) if slot and not still else None
        if bay:  # 장 칸에 끼운 모습으로 판정한다 (장은 저장할 때 자른다)
            pose = bay.pose
            p = self._scratch(p)
            self._apply_slot(room, p, bay, new_id=lambda: "preview")
        if base_m is None and cur:  # 걸어 둔 것을 옮겨 보는 중이면 지금 높이 그대로
            base_m = cur.get("base_m") if cur.get("hung") else None
        r = self._judge(room, p, prod, pose, placement_id, base_m=base_m)
        out = r.to_dict()
        out["gaps"] = self._gaps(room, p, prod, r.pose, placement_id, r.base_m, support_id=r.on)
        out["placement_checks"] = self._placement_checks(room, p, prod, r, placement_id)
        return out

    def place_at(self, pid: str, sku: str, center_xz, yaw_rad: float = 0.0, snap: bool = True,
                 color: str | None = None, wall_id: str | None = None, size_m=None, base_m: float | None = None,
                 slot: bool = True, strict: bool = False, installation_surface: dict | None = None,
                 mine: dict | None = None) -> dict:
        if mine and not is_decor(sku):
            raise Invalid("내 짐은 가구 모양으로만 놓을 수 있어요")
        prod, room, p = self._item(sku, size_m), self.get_room(pid), self.get_project(pid)
        if strict:
            return self._catalog_place(pid, p, room, prod, center_xz, yaw_rad, color, base_m, installation_surface)
        opt = self._color_option(prod, color)
        before=copy.deepcopy(p['scene_state']['placements'])
        pose = self._settle(room, p, prod, self._pose(room, prod, center_xz, yaw_rad, snap, p))
        if wall_id and not pose.wall_id:
            pose = Pose(pose.center_xz, pose.yaw_rad, wall_id)
        bay = self._slot(room, p, prod, pose) if slot else None
        changes = None
        if bay:  # 빌트인: 가까운 장 줄에 끼우고, 겹친 장은 칸을 내준다
            pose, changes = bay.pose, self._apply_slot(room, p, bay)
        r = self._judge(room, p, prod, pose, base_m=base_m)
        if r.size_m is None:
            raise Invalid("제품 치수 정보가 없어 놓을 수 없습니다")
        x = {"placement_id": self.db.next_id("pl"), "sku": sku, "zone_id": None,
             "center_xz": list(pose.center_xz), "yaw_rad": pose.yaw_rad, "size_m": list(r.size_m),
             "wall_id": pose.wall_id, "color": opt.color if opt else None, "hex": opt.hex_approx if opt else None,
             "verdict": r.verdict.value, "reasons": r.reasons, "base_m": r.base_m if r.on else round(r.base_m, 3), "on": r.on,
             "tabletop": can_sit(prod)}  # 올려 둔 것은 _seat처럼 윗면 높이 그대로 (반올림하면 받침 가구가 옆 가구로 잡힌다)
        if floats(prod):
            x["float" if prod.category == ISLAND_HOOD else "hung"] = True
        if is_decor(sku):
            x["kind"] = "decor"  # 꾸미기 가구: 주문·설치 신청에 넣지 않는다
        if mine:  # 내 짐: 어떤 짐인지와 이름을 남겨 짐 목록에 '이 집에 놓음'으로 보인다
            x["mine_id"], x["label"] = mine["id"], mine["label"]
        p["scene_state"]["placements"].append(x)
        if self._undersink(sku) or (needs_counter(prod) and not r.on):  # 인덕션을 조리대 없는 곳에 놓으면 하부장을 같이
            self._add_sink_cabinet(room, p, x)
        self._rejudge_all(room, p)
        self._assert_floor_changes(room,p,before)
        self._save_project(p)
        out = self._rebuild(pid)
        out["placement"] = next(y for y in out["scene_state"]["placements"] if y["placement_id"] == x["placement_id"])
        if changes and any(changes.values()):
            out["slot_changes"] = changes
        return out

    def _spot(self, room: Room, p: dict, prod: Product, exclude: str | None = None, step_m: float = 0.1, where=None):
        if is_flat(prod.sku):
            return None
        near = self._counters(room, p) if prod.category == "dishwasher" and prod.install_type == "built_in" else ()
        visual, shift = model_review_product(prod)
        result = find_spot(room, visual, self.fit_cfg, others=self._others(p, exclude), hidden=self._blocked_off(p), step_m=step_m,
                           near=near, window_walls={o.wall_id for o in room.openings if o.type == "window" and o.wall_id} or None,
                           where=where)
        return self._model_pose_result(prod, result, shift) if result is not None else None

    def _middle(self, room: Room, p: dict, prod: Product, exclude: str | None = None, where=None):
        """벽을 따라 자리가 없을 때(러그·큰 가구): 방 가운데 근처 빈자리. 못 찾으면 None."""
        from recommender.pose import inside_room
        xs = [c for w in room.walls for c in (w.start[0], w.end[0])]
        zs = [c for w in room.walls for c in (w.start[1], w.end[1])]
        cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
        cands = sorted(((cx + i * 0.25, cz + j * 0.25) for i in range(-12, 13) for j in range(-12, 13)),
                       key=lambda q: (q[0] - cx) ** 2 + (q[1] - cz) ** 2)
        for c in cands:
            if not inside_room(room, c) or (where is not None and not where(c)):
                continue
            r = self._judge(room, p, prod, Pose(c, 0.0), exclude)
            if r.verdict.value != "no_fit":
                return r
        return None

    def _bay(self, room: Room, p: dict, prod: Product, where=None):
        """빌트인이 들어갈 장 칸: 넓은 장부터 양 끝을 내어 보고 들어가는 첫 자리. 없으면 None."""
        if is_decor(prod.sku) or not slotable(prod) or product_size(prod) is None:
            return None
        w = product_size(prod)[0]
        for cab in sorted(self._slot_hosts(room, p), key=lambda x: -x["size_m"][0]):
            a, half = cab["yaw_rad"] - math.pi / 2, cab["size_m"][0] / 2 - w / 2
            if half < 0:
                continue
            for u in (half, -half):
                pose = Pose((cab["center_xz"][0] + math.cos(a) * u, cab["center_xz"][1] + math.sin(a) * u), cab["yaw_rad"])
                if where is not None and not where(pose.center_xz):
                    continue
                bay = self._slot(room, p, prod, pose)
                if bay is None:
                    continue
                q = self._scratch(p)
                self._apply_slot(room, q, bay, new_id=lambda: "preview")
                r = self._judge(room, q, prod, bay.pose)
                if r.verdict.value != "no_fit":
                    return r
        return None

    def _auto_spot(self, room: Room, p: dict, prod: Product):
        """auto_place가 놓을 자리 (판정 결과). 어디에도 안 들어가면 None."""
        return self._auto_spot_in(room, p, prod)[0]

    def _areas(self, room: Room, p: dict) -> list:
        """자리 찾기에 쓰는 영역: 그려 둔 영역이 있으면 그것, 없으면 벽으로 닫힌 방을 이름(도면 글자 등)으로 (recommender.areas)."""
        from recommender.areas import PURPOSES, Area, OpenArea, purposes_of_name
        pid = p["project_id"]
        zones = self.db.list("zone", parent=pid)
        if zones:
            def label(z):  # 이름을 안 붙이면 서버가 용도 키(kitchen)를 이름으로 넣어 둔다
                n = z.get("name")
                return PURPOSES.get(z["purpose"], z["purpose"]) if not n or n == z["purpose"] else n
            return [Area(z["zone_id"], label(z),
                         {z["purpose"], *purposes_of_name(z.get("name"))}, z.get("polygon_m") or []) for z in zones]
        try:
            rooms = self.rooms(pid)["rooms"]
        except Exception:  # 방을 못 나누는 집(벽이 열린 스캔 등)은 이름 자리로만
            rooms = []
        named = [r for r in rooms if purposes_of_name(r["name"])]
        if len(rooms) >= 2 and named:
            return [Area(None, r["name"], set(purposes_of_name(r["name"])), r["polygon"]) for r in named]
        # 방이 하나로만 잡혀도(벽이 다 닫히지 않은 스캔) 주방·거실처럼 용도가 다른 이름이 있으면 이름 자리마다 가른다.
        # 안 그러면 영역이 없어 냉장고가 거실에, 벽걸이 TV가 주방 벽에 간다 (12-15). 닫힌 칸은 그 칸 안에서만,
        # 닫힌 칸 밖 이름은 집 전체 상자에서 닫힌 칸을 뺀 곳을 나눈다 (가운데 선이 벽을 넘어 거실 쪽을 주방으로 치지 않게)
        if not room.walls:
            return []
        from worker.rooms import split_by_spots

        from .kitchen_area import in_poly
        spots = [(lb.text, purposes_of_name(lb.text), tuple(lb.at)) for lb in room.labels if purposes_of_name(lb.text)]
        closed = [r["polygon"] for r in rooms if len(r["polygon"]) >= 3]
        out = []
        for r in rooms:
            mine = [x for x in spots if in_poly(x[2], r["polygon"])]
            if len({k[0] for _, k, _ in mine}) >= 2:
                out += [Area(None, n, set(k), [list(q) for q in poly])
                        for (n, k, _), poly in zip(mine, split_by_spots(r["polygon"], [x[2] for x in mine])) if len(poly) >= 3]
            elif purposes_of_name(r["name"]):
                out.append(Area(None, r["name"], set(purposes_of_name(r["name"])), r["polygon"]))
        loose = [x for x in spots if not any(in_poly(x[2], c) for c in closed)]
        if loose:
            xs = [v for w in room.walls for v in (w.start[0], w.end[0])]
            ys = [v for w in room.walls for v in (w.start[1], w.end[1])]
            box = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
            out += [OpenArea(None, n, set(k), [list(q) for q in poly], holes=closed)
                    for (n, k, _), poly in zip(loose, split_by_spots(box, [x[2] for x in loose])) if len(poly) >= 3]
        return out if len({a.name for a in out}) >= 2 else []

    def _auto_spot_in(self, room: Room, p: dict, prod: Product):
        """(판정 결과, 찾은 범위, 처음 찾아본 범위). 맞는 영역 → 다른 용도 영역 피하기 → 베란다·현관만 피하기 → 어디든 차례로 찾는다."""
        from recommender.areas import search_order, wanted
        order = search_order(self._areas(room, p), wanted(prod.category, prod.zone_fit))
        for region in order:
            r = self._auto_spot_where(room, p, prod, None if region.kind == "any" else region.ok)
            if r is not None:
                return r, region, order[0]
        return None, order[-1], order[0]

    def _auto_spot_where(self, room: Room, p: dict, prod: Product, where=None):
        sku = prod.sku
        floor_first = prod.category in FLOOR_FIRST  # 미니 와인셀러·냉장고: 바닥 자리가 없을 때만 가구 위
        r = (self._spot(room, p, prod, where=where) if floor_first else None) or self._on_top(room, p, prod, where=where)
        if r is None and needs_counter(prod):  # 조리대가 없으면 하부장 자리를 찾아 그 위에 (place_at이 하부장을 같이 놓는다)
            r = self._spot(room, p, decor_product("decor:basecab", self.SINK_CABINET_M), where=where)
        r = r or self._spot(room, p, prod, where=where) or (self._middle(room, p, prod, where=where) if is_decor(sku) or prod.category in OPEN_FLOOR else None)
        if (r is None or self._slot(room, p, prod, r.pose) is None) and (bay := self._bay(room, p, prod, where=where)):
            r = bay  # 장 줄 옆에 빈자리가 없으면 장 한 칸을 내어 그 안에
        return r

    def auto_place(self, pid: str, sku: str, color: str | None = None, size_m=None, mine: dict | None = None) -> dict:
        """벽을 따라 가장 잘 들어가는 자리를 찾아 놓는다 (러그는 방 가운데). 어디에도 안 들어가면 Invalid."""
        prod, room, p = self._item(sku, size_m), self.get_room(pid), self.get_project(pid)
        if is_hood(prod):  # 후드: 후드 없는 인덕션이 있으면 그 후보 자리에 단다 (목록에서 고른 것이 곧 확정)
            cook = self._hoodless(p)
            if cook is not None:
                return self.hood_add(pid, cook["placement_id"])
        r, region, first = self._auto_spot_in(room, p, prod)
        if r is None:
            raise Invalid("이 집에서 들어가는 자리를 못 찾았어요. 가구를 치우거나 다른 크기를 골라 보세요")
        out = self.place_at(pid, sku, list(r.pose.center_xz), r.pose.yaw_rad, snap=False, color=color,
                            wall_id=r.pose.wall_id, size_m=size_m, mine=mine)
        out["area"] = self._area_note(region, first)  # 화면이 'OO에 놓았어요'·'OO 영역에 자리가 없어…'를 고른다
        return out

    @staticmethod
    def _area_note(region, first) -> dict:
        missed = first.name if first.kind == "in" and region.kind != "in" else None  # 맞는 영역은 있었는데 자리가 없었다
        return {"kind": region.kind, "name": region.name, "missed": missed}

    def auto_spot(self, pid: str, sku: str, size_m=None) -> dict:
        """'배치하기' 미리 보기를 띄울 자리: auto_place가 놓을 자리·판정을 저장 없이 (place_at과 같은 순서로 다듬는다).
        direct=True면 고를 자리가 없는 제품(후드 없는 인덕션 위 후드)이라 화면이 곧장 auto-place를 부른다."""
        prod, room, p = self._item(sku, size_m), self.get_room(pid), self.get_project(pid)
        if is_hood(prod) and self._hoodless(p) is not None:
            return {"found": False, "direct": True}
        r, region, first = self._auto_spot_in(room, p, prod)
        if r is None:
            return {"found": False, "direct": False}
        q = self._scratch(p)
        pose = self._settle(room, q, prod, Pose(tuple(r.pose.center_xz), r.pose.yaw_rad))
        if r.pose.wall_id and not pose.wall_id:
            pose = Pose(pose.center_xz, pose.yaw_rad, r.pose.wall_id)
        if bay := self._slot(room, q, prod, pose):
            pose = bay.pose
            self._apply_slot(room, q, bay, new_id=lambda: "preview")
        j = self._judge(room, q, prod, pose)
        if j.size_m is None:
            return {"found": False, "direct": False}
        hung = self._catalog_surface_kind(prod) == "wall"
        surface = {"kind": "wall", "id": j.pose.wall_id} if hung and j.pose.wall_id else {"kind": "countertop", "id": j.on} if j.on else None
        how = "hang" if hung else "top" if j.on else "bay" if bay else "wall" if j.pose.wall_id else "free"  # 화면 한 줄 안내 (areas.js spotText)
        return {"found": True, "direct": False, "how": how, "pose": {"center_xz": list(j.pose.center_xz), "yaw_rad": j.pose.yaw_rad, "wall_id": j.pose.wall_id},
                "base_m": round(j.base_m, 3), "size_m": list(j.size_m), "verdict": j.verdict.value, "reasons": j.reasons,
                "area": self._area_note(region, first), "surface": surface}

    def copy_placement(self, pid: str, placement_id: str) -> dict:
        """복사: 같은 것(크기·색 그대로)을 옆 빈자리에 하나 더 놓는다."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        if x.get("stack_on") or self._laundry_linked(p,placement_id):
            raise Invalid("적층 제품은 단품 복사로 연결을 중복할 수 없어요")
        size = x.get("size_m") if is_decor(x["sku"]) else None
        prod = self._item(x["sku"], size)
        cx, cz = x["center_xz"]
        w = x["size_m"][0] if x.get("size_m") else 1.0
        height = x.get("base_m") if x.get("hung") or x.get("float") else None  # 걸거나 매단 것은 같은 높이로
        best = None
        for k in range(1, 9):  # 옆으로 조금씩 밀면서 처음으로 들어가는 자리
            for sgn in (1, -1):
                ux, uz = math.cos(x["yaw_rad"] - math.pi / 2), math.sin(x["yaw_rad"] - math.pi / 2)
                c = (cx + sgn * ux * (w + 0.05) * k, cz + sgn * uz * (w + 0.05) * k)
                r = self._judge(room, p, prod, Pose(c, x["yaw_rad"], x.get("wall_id")), base_m=height)
                if r.verdict.value != "no_fit":
                    best = r
                    break
            if best:
                break
        best = best or self._spot(room, p, prod) or self._middle(room, p, prod)
        if best is None:
            raise Invalid("복사본을 놓을 빈자리가 없어요")
        r = self.place_at(pid, x["sku"], list(best.pose.center_xz), best.pose.yaw_rad, snap=False, color=x.get("color"),
                          wall_id=best.pose.wall_id, size_m=size, base_m=height)
        if is_decor(x["sku"]) and (x.get("hex") or x.get("part_colors") or x.get("top_hex")):  # 칠한 가구는 색도 그대로
            p = self.get_project(pid)
            twin = self._find_placement(p, r["placement"]["placement_id"])
            twin["hex"] = x.get("hex")
            if x.get("top_hex"):
                twin["top_hex"] = x["top_hex"]
            if x.get("part_colors"):
                twin["part_colors"] = dict(x["part_colors"])
            self._save_project(p)
            r["placement"] = twin
        if x.get("cab"):  # 맞춤장은 부재·마감 그대로 (안에 넣은 가전은 따라가지 않는다)
            p = self.get_project(pid)
            twin = self._find_placement(p, r["placement"]["placement_id"])
            twin["cab"] = {k: v for k, v in copy.deepcopy(x["cab"]).items() if k != "appliance"}
            self._rejudge_all(self.get_room(pid), p)
            self._save_project(p)
            r["placement"] = twin
        return r

    def fit_gap(self, pid: str, placement_id: str) -> dict:
        """빈틈에 맞추기: 장·가벽의 폭을 양옆 벽·가전 사이에 꽉 차게 늘린다. 옆 가전이 요구하는 옆 여유는 남긴다."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        if not is_decor(x["sku"]) or is_flat(x["sku"]):
            raise Invalid("빈틈에 맞추기는 장·가벽 같은 가구만 돼요")
        prod = self._item(x["sku"], x.get("size_m"))
        pose = Pose(tuple(x["center_xz"]), x["yaw_rad"], x.get("wall_id"))
        found = fill_width(room, prod, pose, self.fit_cfg, others=self._gap_others(p, placement_id),
                           hidden=self._blocked_off(p), base=float(x.get("base_m") or 0.0))
        if found is None:
            raise Invalid("양옆이 막힌 빈틈이 아니에요. 벽이나 가전 사이에 놓고 다시 눌러 보세요")
        center, w = found
        if w * 1000 > MAX_DECOR_MM:
            raise Invalid("빈틈이 너무 넓어요. 벽이나 가전 가까이에 놓고 다시 눌러 보세요")
        return self.move_placement(pid, placement_id, list(center), x["yaw_rad"], snap=False,
                                   size_m=[w, x["size_m"][1], x["size_m"][2]])

    def set_wall_hidden(self, pid: str, wall_id: str, hidden: bool = True) -> dict:
        """벽 철거(가상): 스캔한 벽을 3D·판정에서 뺀다. 되돌리면 다시 세운다."""
        room, p = self.get_room(pid), self.get_project(pid)
        if not any(w.wall_id == wall_id for w in room.walls):
            raise NotFound(f"벽 없음: {wall_id}")
        hs = p["scene_state"].setdefault("hidden_walls", [])
        if hidden and wall_id not in hs:
            hs.append(wall_id)
        if not hidden and wall_id in hs:
            hs.remove(wall_id)
        self._carry_room_paint(pid, p, room)
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._rebuild(pid)

    def set_opening_hidden(self, pid: str, opening_id: str, hidden: bool = True) -> dict:
        """스캔·도면에서 읽은 문·창을 없앤다(벽으로 메운다). 잘못 읽은 문도 지울 수 있다. 되돌리면 다시 생긴다."""
        room, p = self.get_room(pid), self.get_project(pid)
        hs = p["scene_state"].setdefault("hidden_openings", [])
        if not any(o.opening_id == opening_id for o in room.openings) and (hidden or opening_id not in hs):
            raise NotFound(f"문·창 없음: {opening_id}")  # 지운 뒤 그 자리를 새 문·창이 차지해 빠진 것은 되살리기만 받는다 (되살릴 것 없이 목록에서 뺀다)
        if hidden and opening_id not in hs:
            hs.append(opening_id)
        if not hidden and opening_id in hs:
            hs.remove(opening_id)
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._rebuild(pid)

    def set_opening_size(self, pid: str, opening_id: str, width_m: float | None = None, height_m: float | None = None,
                         sill_m: float | None = None, style: str | None = None, offset_m: float | None = None,
                         wall_id: str | None = None) -> dict:
        """스캔·도면에서 읽은 문·창의 폭(과 높이, 창 아래 높이, 창 종류)을 바꾼다. 가운데는 그대로, 옆 문·창이나 벽 끝에 걸리면 조금 비켜난다.
        offset_m을 주면 벽을 따라 그 자리로 옮긴다 (3D에서 끌어 놓은 자리). wall_id도 주면 그 벽의 그 자리로."""
        from worker.tidy import MAX_W_M, MIN_W_M, NoRoom, resize_opening

        p = self.get_project(pid)
        room = self._load_room(pid)
        op = next((o for o in room.openings if o.opening_id == opening_id), None)
        if op is None:
            raise NotFound(f"문·창 없음: {opening_id}")
        name = "창" if op.type == "window" else "문"
        live, hidden = hidden_aside(room, p)  # 지운 문·창 자리로도 옮기고 넓힌다
        try:
            fixed = hidden_back(resize_opening(live, opening_id, width_m, height_m, sill_m, style, offset_m, wall_id), hidden, {opening_id})
        except KeyError:
            raise NotFound(f"벽 없음: {wall_id}")
        except NoRoom:
            raise Invalid(f"그 폭으로는 벽에 자리가 모자라요. 옆 {'문·창' if len(room.openings) > 1 else '벽'}에 닿지 않게 줄여 주세요")
        except ValueError as e:
            if str(e) == "height":
                raise Invalid(f"{name} 높이는 천장보다 낮게 적어 주세요")
            if str(e) == "offset":
                raise Invalid(f"다른 벽으로 옮길 때는 {name}을 놓을 자리도 같이 보내 주세요")
            raise Invalid(f"{name} 폭은 {MIN_W_M * 1000:.0f} ~ {MAX_W_M * 1000:.0f} mm 사이로 적어 주세요")
        self._save_room(pid, fixed)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        return self._rebuild(pid)

    def auto_align(self, pid: str, placement_id: str) -> dict:
        """자동 정렬: 가까운 벽이 있으면 그 벽에 붙이고, 없거나 붙여도 안 들어가면 가장 잘 들어가는 자리로 옮긴다."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        prod = self._item(x["sku"], x.get("size_m"))
        to = self._align_target(room, p, prod, x["center_xz"], x["yaw_rad"], placement_id)
        if to is None:
            raise Invalid("이 집에서 들어가는 자리를 못 찾았어요. 가구를 치우거나 다른 크기를 골라 보세요")
        return self.move_placement(pid, placement_id, list(to.center_xz), to.yaw_rad, snap=True)

    def _align_target(self, room: Room, p: dict, prod: Product, at, yaw: float, exclude: str) -> Pose | None:
        """벽에 붙이기로 갈 자리: 붙는 벽이 있으면 그 벽, 아니면 가장 가까운 벽, 그것도 안 되면 가장 잘 들어가는 자리."""
        snapped = self._pose(room, prod, at, yaw, True, p)
        if snapped.wall_id and self._judge(room, p, prod, snapped, exclude).verdict.value != "no_fit":
            return snapped
        near = self._near_wall_spot(room, p, prod, tuple(at), exclude)
        if near:  # 멀리 떨어져 있어도 가장 가까운 벽으로 곧장 간다 (집 반대편의 '좋은 자리'로 보내지 않는다)
            return near
        r = self._spot(room, p, prod, exclude)
        return r.pose if r else None

    def align_spot(self, pid: str, sku: str, center_xz, yaw_rad: float, size_m=None) -> dict:
        """배치 미리보기의 '벽에 붙이기': 놓인 제품의 auto_align이 옮길 자리를 저장 없이 (move_placement와 같은 순서로 다듬는다)."""
        prod, room, p = self._item(sku, size_m), self.get_room(pid), self.get_project(pid)
        d = prod.product_dims_mm
        q = self._scratch(p)
        x = {"placement_id": "preview", "sku": sku, "center_xz": list(center_xz), "yaw_rad": float(yaw_rad),
             "size_m": [d.w / 1000, d.h / 1000, d.d / 1000]}
        q["scene_state"]["placements"].append(x)
        to = self._align_target(room, q, prod, x["center_xz"], x["yaw_rad"], "preview")
        if to is None:
            return {"found": False}
        pose = self._settle(room, q, prod, self._pose(room, prod, to.center_xz, to.yaw_rad, True, q), "preview")
        at, blocked = self._sweep_move(room, q, x, pose.center_xz, pose.yaw_rad, end_only=False, floor_only=can_sit(prod))
        if blocked:
            pose = Pose(at, pose.yaw_rad, None)
        if bay := self._slot(room, q, prod, pose, "preview"):
            pose = bay.pose
        j = self._judge(room, q, prod, pose, "preview")
        return {"found": True, "pose": {"center_xz": list(pose.center_xz), "yaw_rad": pose.yaw_rad, "wall_id": pose.wall_id},
                "verdict": j.verdict.value, "reasons": j.reasons}

    ALIGN_SLIDE_M = 1.5  # 곧장 간 자리가 막혔으면 그 벽을 따라 이만큼까지 옆으로 비켜 본다

    def _near_wall_spot(self, room: Room, p: dict, prod: Product, at: tuple, exclude: str) -> Pose | None:
        """벽에 붙이기: 가까운 벽부터, 곧장 간 자리와 그 옆(10 cm씩)에서 처음으로 들어가는 자리."""
        if floats(prod) or prod.sku in MOUNT_SKUS or is_flat(prod.sku):
            return None
        gone = set(p["scene_state"].get("hidden_walls") or [])
        walls = sorted((w for w in room.walls if w.wall_id not in gone),
                       key=lambda w: point_segment_distance(at, tuple(w.start), tuple(w.end)))
        steps = [0.0] + [s * i * 0.1 for i in range(1, int(self.ALIGN_SLIDE_M / 0.1) + 1) for s in (1, -1)]
        for w in walls[:3]:
            for shift in steps:
                pose = against_wall(room, self._placing(prod), w, at, self.fit_cfg, shift)
                if pose and self._judge(room, p, prod, pose, exclude).verdict.value != "no_fit":
                    return pose
        return None

    def suggest(self, pid: str, skus: list[str], limit: int = 3) -> dict:
        """후보 제품 가운데 이 집 벽을 따라 실제로 들어가는 자리가 있는 것만 골라 준다 (적합 먼저)."""
        room, p = self.get_room(pid), self.get_project(pid)
        others = [y for y in p["scene_state"]["placements"] if y.get("size_m")]
        rank = {"fit": 0, "conditional": 1, "unknown": 2}
        found = []
        for i, sku in enumerate(dict.fromkeys(skus)):
            try:
                prod = self.catalog.get(sku)
            except KeyError:
                continue
            r = find_spot(room, prod, self.fit_cfg, others=others, hidden=self._hidden(p), step_m=0.25)
            if r is None:
                continue
            found.append((rank.get(r.verdict.value, 3), i, {"sku": sku, "verdict": r.verdict.value, "wall_id": r.pose.wall_id}))
            if sum(t[0] == 0 for t in found) >= limit:
                break  # 적합이 limit개 모이면 뒤 제품은 순서상 앞설 수 없다. 자리 찾기가 제품마다 1초 넘게 서버를 붙잡는다
        found.sort(key=lambda t: t[:2])
        return {"items": [t[2] for t in found[:limit]]}

    def _find_placement(self, p: dict, placement_id: str) -> dict:
        x = next((y for y in p["scene_state"]["placements"] if y.get("placement_id") == placement_id), None)
        if x is None:
            raise NotFound(f"배치 없음: {placement_id}")
        return x

    def move_placement(self, pid: str, placement_id: str, center_xz=None, yaw_rad: float | None = None,
                       snap: bool = True, color: str | None = None, sku: str | None = None, size_m=None,
                       hex: str | None = None, base_m: float | None = None, slot: bool = True, top_hex: str | None = None,
                       part: str | None = None, check: bool | str = True, carry: bool = True) -> dict:
        """part: 색을 바꿀 부위(상판·다리·쿠션 등). 없으면 가구의 대표 색(hex).
        check: 옮기는 길에 다른 가구·벽이 있으면 처음 닿는 자리에서 멈춘다 (service_groups).
               "end" = 화면이 같은 계산으로 길을 검사해 온 자리라 도착 자리만 본다. False = 안 본다 (그룹 이동·되돌리기).
        carry: 빌트인 정수기와 그 하부장은 한쪽을 옮기면 다른 쪽도 같이 간다. 둘 다 같이 옮기는 그룹 이동은 False."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        before=copy.deepcopy(p['scene_state']['placements'])
        if x.get("stack_on") or self._laundry_linked(p,placement_id):
            if ((sku is not None and sku!=x["sku"]) or (size_m is not None and list(size_m)!=x.get("size_m"))
                    or (base_m is not None and abs(base_m-(x.get("base_m") or 0))>1e-6)):
                raise Invalid("적층 모델·치수·높이는 단품 변경할 수 없어요. 위 건조기를 먼저 빼 주세요")
            if x.get("stack_on") and (center_xz is not None or yaw_rad is not None):
                placement_id=x["stack_on"]
                x=self._find_placement(p,placement_id)
                base_m,size_m=None,None
        changes, blocked = None, None
        if center_xz is not None and x.get("in_cab"):
            x.pop("in_cab")  # 장에 넣은 가전을 따로 끌어 옮기면 장에서 빼낸다
        if center_xz is not None and (x.get("cab") or {}).get("run"):
            self._run_detach(p, x)  # 벽면 세트 장을 끌어 옮기면 세트에서 빠진다
        if top_hex is not None:
            # 상판 색은 상판이 있는 가구만 (아일랜드 식탁·아일랜드·하부장·싱크대)
            if x["sku"] not in TOP_COLOUR_SKUS:
                raise Invalid("상판이 있는 가구만 상판 색을 고를 수 있어요")
            x["top_hex"] = top_hex.upper() or None  # 빈 글자 = 원래 상판
        if base_m is not None:  # 벽에 건 높이 (벽걸이 제품만. 천장·바닥을 넘는 값은 판정할 때 맞춘다)
            if x["sku"] == "decor:hood" or (cab_kind(x["sku"]) and CAB_KINDS[cab_kind(x["sku"])].get("hang")) or (not is_decor(x["sku"]) and mount_kind(self.catalog.get(x["sku"])) == WALL):
                x["base_m"], x["hung"] = float(base_m), True
                if x.get("cab"):
                    x["cab"]["base_mm"] = round(float(base_m) * 1000)
        if hex is not None:
            # 색을 마음대로 고르는 건 꾸미기 가구만 (LG 제품 색은 카탈로그에 있는 색만)
            if not is_decor(x["sku"]):
                raise Invalid("LG 제품은 제품에 있는 색만 고를 수 있어요")
            if part:  # 부위별 색은 part_colors에, 대표 색은 hex에 (예전에 칠한 가구와 같은 자리)
                parts = x.setdefault("part_colors", {})
                if hex:
                    parts[part] = hex.upper()
                else:
                    parts.pop(part, None)
            else:
                x["hex"] = hex.upper() or None  # 빈 글자 = 원래 색
        if size_m is not None:
            # 크기 조절은 꾸미기 가구만 (LG 제품 치수는 LGE.COM 값 그대로)
            if not is_decor(x["sku"]):
                raise Invalid("LG 제품은 크기를 바꿀 수 없어요")
            prod = self._item(x["sku"], size_m)
            d = prod.product_dims_mm
            if x.get("cab"):  # 맞춤장: 외경이 바뀌면 부재는 그대로 두고 안쪽을 다시 계산한다
                inside = next((y["sku"] for y in p["scene_state"]["placements"] if y.get("in_cab") == placement_id), None)
                x["cab"] = self._cab_cfg(self._cab_held({**x["cab"], "outer_mm": {"w": round(d.w), "h": round(d.h), "d": round(d.d)}}, inside))
                x["size_m"] = [x["cab"]["outer_mm"][a] / 1000 for a in "whd"]  # 안에 든 제품 설치 규격보다 작아지지 않는다
            else:
                x["size_m"] = [d.w / 1000, d.h / 1000, d.d / 1000]
        if sku is not None and sku != x["sku"] and is_decor(x["sku"]):
            raise Invalid("꾸미기 가구는 다른 것으로 바꿀 수 없어요")
        if sku is not None and sku != x["sku"]:
            # 색·재질 바꾸기 = 같은 모델 안의 다른 SKU로 바꾸기 (모양·치수가 같아서 자리는 그대로)
            if self.catalog.family_of(sku) is not self.catalog.family_of(x["sku"]):
                raise Invalid(f"{x['sku']}와 같은 모델이 아니라 바꿀 수 없음: {sku}")
            opt = self._color_option(self.catalog.get(sku), None)
            x["sku"] = sku
            x["color"], x["hex"] = (opt.color, opt.hex_approx) if opt else (None, None)
        prod = self._item(x["sku"], x.get("size_m"))
        if color is not None:
            opt = self._color_option(prod, color)
            x["color"], x["hex"] = opt.color, opt.hex_approx
        if center_xz is not None or yaw_rad is not None:
            pose = self._pose(room, prod, center_xz if center_xz is not None else x["center_xz"],
                              yaw_rad if yaw_rad is not None else x["yaw_rad"], snap, p)
            pose = self._settle(room, p, prod, pose, placement_id)
            if center_xz is not None and x.get("size_m"):
                at, blocked = self._sweep_move(room, p, x, pose.center_xz, pose.yaw_rad, end_only=check == "end",floor_only=not check or can_sit(prod))
                if blocked:
                    pose = Pose(at, pose.yaw_rad, None)
            turned_only = center_xz is None or math.dist(pose.center_xz, x["center_xz"]) < 1e-3
            bay = self._slot(room, p, prod, pose, placement_id) if slot and not turned_only else None
            if bay:  # 빌트인을 장 줄로 옮겼으면 끼우고, 겹친 장은 칸을 내준다
                pose, changes = bay.pose, self._apply_slot(room, p, bay)
            elif floats(prod):
                pass  # 벽에 건 것은 벽에서 떼지 않는다
            elif turned_only:  # 제자리에서 돌리기만 했으면
                pose = self._off_wall(room, p, prod, pose, placement_id)
            self._carry(p, x, pose)
            was = (tuple(x["center_xz"]), x["yaw_rad"])
            x["center_xz"], x["yaw_rad"], x["wall_id"] = list(pose.center_xz), pose.yaw_rad, pose.wall_id
            x["zone_id"] = None  # 옮긴 순간부터 자유 배치
            if x.get("catalog_strict") and center_xz is not None and can_sit(prod) and not floats(prod):
                # 확정 배치도 끌어 옮기면 그 자리 윗면(없으면 바닥)으로. 판정은 적어 둔 받침·높이로 하니 여기서 같이 바꾼다
                host = surface_under(pose.center_xz, self._tops(room, p, prod, placement_id))
                x["base_m"], x["on"] = (host["top_m"], host["id"]) if host else (0.0, None)
                x["installation_surface"] = {"kind": "countertop", "id": host["id"]} if host else None
            if self._inset(x["sku"]):  # 같이 놓은 하부장도 따라온다 (같은 장 그대로, 놓인 모양 그대로)
                cab = next((y for y in p["scene_state"]["placements"] if y.get("host_of") == placement_id), None)
                if cab is not None and self._undersink(x["sku"]):  # 정수기 하부장은 같은 장 그대로 따라온다
                    if carry:
                        self._rigid(cab, was, pose, x.get("wall_id"))
                else:  # 인덕션: 하부장을 빼고, 옮긴 자리에 조리대가 없으면 다시 놓는다
                    p["scene_state"]["placements"] = [y for y in p["scene_state"]["placements"] if y.get("host_of") != placement_id]
                    if self._undersink(x["sku"]) or not surface_under(pose.center_xz, self._tops(room, p, prod, placement_id)):
                        self._add_sink_cabinet(room, p, x)
            elif x.get("host_of") and carry:  # 빌트인 정수기를 품은 하부장을 옮기면 정수기도 같이
                y = next((q for q in p["scene_state"]["placements"] if q["placement_id"] == x["host_of"]), None)
                if y is not None and self._undersink(y["sku"]):
                    self._rigid(y, was, pose, x.get("wall_id"))
        if x.get("cab") and center_xz is not None:
            self._cab_mate_rules(room, p)  # 끌어다 옆 장에 붙여도 걸레받이·손잡이 규칙을 맞춘다
        self._rejudge_all(room, p)
        self._assert_floor_changes(room,p,before)
        self._save_project(p)
        out = self._rebuild(pid)
        out["placement"] = self._find_placement(out_p := self.get_project(pid), placement_id)
        out["scene_state"] = out_p["scene_state"]
        if changes and any(changes.values()):
            out["slot_changes"] = changes
        if blocked:
            out["blocked"] = blocked
        return out

    @staticmethod
    def _rigid(y: dict, was: tuple, pose: Pose, wall_id: str | None) -> None:
        """한 묶음으로 같이 가는 것(정수기 ↔ 그 하부장): 옮긴 것과 같은 만큼 옮기고 같은 만큼 돌린다."""
        turn = pose.yaw_rad - was[1]
        c, n = math.cos(turn), math.sin(turn)
        dx, dz = y["center_xz"][0] - was[0][0], y["center_xz"][1] - was[0][1]
        y["center_xz"] = [pose.center_xz[0] + dx * c - dz * n, pose.center_xz[1] + dx * n + dz * c]
        y["yaw_rad"] = y["yaw_rad"] + turn
        y["wall_id"] = wall_id
        y["zone_id"] = None

    @staticmethod
    def _carry(p: dict, host: dict, pose: Pose) -> None:
        """식탁·아일랜드를 옮기거나 돌리면 그 위에 올려 둔 것도 같이 간다."""
        turn = pose.yaw_rad - host["yaw_rad"]
        c, n = math.cos(turn), math.sin(turn)
        for y in p["scene_state"]["placements"]:
            if y.get("on") != host["placement_id"]:
                continue
            dx, dz = y["center_xz"][0] - host["center_xz"][0], y["center_xz"][1] - host["center_xz"][1]
            y["center_xz"] = [pose.center_xz[0] + dx * c - dz * n, pose.center_xz[1] + dx * n + dz * c]
            y["yaw_rad"] = y["yaw_rad"] + turn
            y["wall_id"] = None

    def delete_placement(self, pid: str, placement_id: str, keep_inside: bool = False) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        if keep_inside:  # 맞춤장만 지운다: 장과 같이 만든 가전도 장에서 빼서 그 자리에 남긴다
            for y in p["scene_state"]["placements"]:
                if y.get("in_cab") == placement_id:
                    app_out(y)
                    y.pop("cab_made", None)
        self._drop_placement(p, placement_id)
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._rebuild(pid)

    def _drop_placement(self, p: dict, placement_id: str) -> None:
        """놓은 것 하나 빼기 (저장은 부른 쪽이). 여러 개 지우기(service_select)도 같은 규칙을 쓴다."""
        self._find_placement(p, placement_id)
        if self._laundry_linked(p,placement_id):
            raise Invalid("적층 건조기를 먼저 분리하거나 빼 주세요")
        # 빌트인 정수기와 같이 놓은 하부장, 맞춤장과 같이 만든 가전도 같이 뺀다. 원래 놓여 있던 가전을 장에 연결만 했으면 남긴다
        for y in p["scene_state"]["placements"]:
            if y.get("in_cab") == placement_id and not y.get("cab_made", True):
                app_out(y)  # 설계안이 데려온 가전이면 처음 놓였던 자리로
        p["scene_state"]["placements"] = [y for y in p["scene_state"]["placements"]
                                          if y.get("placement_id") != placement_id and y.get("host_of") != placement_id
                                          and y.get("in_cab") != placement_id]
        if "locked" in p["scene_state"]:  # 지운 물건은 고정 목록에서도 뺀다
            p["scene_state"]["locked"] = [i for i in p["scene_state"]["locked"] if i != placement_id]

    def set_locked(self, pid: str, item_id: str, locked: bool = True) -> dict:
        """고정: 놓은 물건이나 스캔 가구를 화면에서 끌어도 안 움직이게 한다. 목록만 적고 자리는 건드리지 않는다."""
        room, p = self.get_room(pid), self.get_project(pid)
        known = {y["placement_id"] for y in p["scene_state"]["placements"]} | {o.object_id for o in room.objects}
        if item_id not in known:
            raise NotFound(f"물건 없음: {item_id}")
        ids = [i for i in p["scene_state"].get("locked", []) if i != item_id and i in known]
        p["scene_state"]["locked"] = ids + [item_id] if locked else ids
        self._save_project(p)
        return self.get_project(pid)

    def set_object_hidden(self, pid: str, object_id: str, hidden: bool = True) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        if not any(o.object_id == object_id for o in room.objects):
            raise NotFound(f"가구 없음: {object_id}")
        hs = self._hidden(p)
        if hidden and object_id not in hs:
            hs.append(object_id)
        if not hidden and object_id in hs:
            hs.remove(object_id)
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._rebuild(pid)

    def set_object_color(self, pid: str, object_id: str, hex: str | None, part: str | None = None) -> dict:
        """스캔 가구 색 바꾸기. 스캔 파일은 그대로 두고 scene_state.object_colors에만 적는다. None이면 원래 색.
        part(상판·다리·쿠션 등)를 주면 그 부위 색만 scene_state.object_part_colors에 적는다."""
        room, p = self.get_room(pid), self.get_project(pid)
        if not any(o.object_id == object_id for o in room.objects):
            raise NotFound(f"가구 없음: {object_id}")
        if part:
            every = p["scene_state"].setdefault("object_part_colors", {})
            mine = every.setdefault(object_id, {})
            if hex is None:
                mine.pop(part, None)
            else:
                mine[part] = hex.upper()
            if not mine:
                every.pop(object_id, None)
            self._save_project(p)
            return self.get_project(pid)
        colors = p["scene_state"].setdefault("object_colors", {})
        if hex is None:
            colors.pop(object_id, None)
        else:
            colors[object_id] = hex.upper()
            ((p["scene_state"].get("object_designs") or {}).get(object_id) or {}).pop("front", None)  # 붙박이장은 나중에 칠한 색이 보인다
        self._save_project(p)
        return self.get_project(pid)

    def set_objects_hidden(self, pid: str, hidden: bool = True, object_ids: list[str] | None = None) -> dict:
        """스캔 가구를 한꺼번에 치우거나 되돌린다. object_ids가 없으면 전부."""
        room, p = self.get_room(pid), self.get_project(pid)
        known = [o.object_id for o in room.objects]
        ids = known if object_ids is None else object_ids
        missing = [i for i in ids if i not in known]
        if missing:
            raise NotFound(f"가구 없음: {', '.join(missing)}")
        hs = self._hidden(p)
        if hidden:
            hs.extend(i for i in ids if i not in hs)
        else:
            p["scene_state"]["hidden_objects"] = [i for i in hs if i not in ids]
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._rebuild(pid)

    OBJ_SIZE_MIN_M, OBJ_SIZE_MAX_M = (0.05, 0.02, 0.05), (8.0, 3.5, 8.0)  # 스캔 가구 폭·높이·깊이 (m)

    def object_homes(self, pid: str) -> dict:
        """집에 원래 있던 가구가 처음 있던 자리 {id: {center_xz, yaw_rad}}. 화면이 가까이 끌면 제자리에 넣어 준다. 크기를 바꾼 것과 그 사이 벽이 옮겨 와 안 맞는 것은 뺀다."""
        from recommender.collide import floors_from
        p, room = self.get_project(pid), self.get_room(pid)
        poses = p["scene_state"].get("object_poses") or {}
        walls, floors = [o for o in self._obstacles(room, p, []) if o.get("key")], floors_from(room)
        return {o.object_id: {"center_xz": [o.position[0], o.position[2]], "yaw_rad": o.yaw_rad}
                for o in self._load_room(pid).objects
                if not (poses.get(o.object_id) or {}).get("size_m") and self._home_open(o, walls, floors)}

    HOME_SLACK_M = 0.05  # 처음부터 벽에 걸쳐 있던 만큼은 봐준다 (스캔 자리 오차)

    def _home_open(self, base, walls: list[dict], floors: list) -> bool:
        """처음 자리에 지금도 설 수 있는지: 벽을 옮기거나 새로 세워 그 자리를 잘랐으면 아니다."""
        from recommender.collide import _object, fits_floor, penetration
        me = _object(base.model_dump())
        me = {**me, "w": max(0.01, me["w"] - 2 * self.HOME_SLACK_M), "d": max(0.01, me["d"] - 2 * self.HOME_SLACK_M)}
        return fits_floor([me], (0, 0), floors) and not any(penetration(me, w)[0] > 0 for w in walls)

    def move_object(self, pid: str, object_id: str, center_xz, yaw_rad: float, size_m=None, check: str = "path") -> dict:
        """스캔 가구를 옮기거나 돌리거나 크기를 바꾼다. 스캔 파일은 그대로 두고 scene_state.object_poses에만 적는다.

        size_m [폭, 높이, 깊이]를 주면 그 크기로 (바닥 높이는 그대로). 안 주면 전에 바꾼 크기를 그대로 둔다.
        크기를 바꿀 때는 끝 손잡이로 늘린 자리를 그대로 쓴다 (길 검사 없이 바닥 안에만 들면 된다. 겹침은 판정이 알려 준다).
        check "end": 화면이 길을 검사해 온 자리라 도착 자리만 본다 (move_placement와 같다).
        처음 있던 자리로는 길·벽 검사 없이 돌아간다. 원래 벽에 맞닿아 있던 자리라 1 mm만 겹쳐도 못 들어가던 것 (지예 12-19)."""
        from recommender.collide import _object, fits, floors_from, fits_floor, penetration, sweep, thin_walls, tucks
        raw, p = self._load_room(pid), self.get_project(pid)
        base = next((o for o in raw.objects if o.object_id == object_id), None)
        if base is None:
            raise NotFound(f"가구 없음: {object_id}")
        if len(center_xz) != 2:
            raise Invalid("center_xz는 [x, z]")
        room = self.get_room(pid)
        obj = next(o for o in room.objects if o.object_id == object_id)
        poses = p["scene_state"].setdefault("object_poses", {})
        old = poses.get(object_id) or {}
        size = old.get("size_m")
        if size_m is not None:
            if len(size_m) != 3 or not all(lo <= float(v) <= hi for v, lo, hi in zip(size_m, self.OBJ_SIZE_MIN_M, self.OBJ_SIZE_MAX_M)):
                raise Invalid("size_m은 [폭, 높이, 깊이] m (폭·깊이 0.05~8, 높이 0.02~3.5)")
            size = [round(float(v), 4) for v in size_m]
            if all(abs(a - b) < 5e-4 for a, b in zip(size, (base.bbox_m.w, base.bbox_m.h, base.bbox_m.d))):
                size = None  # 스캔 크기로 돌아왔다
            # 지금 자리에 새 크기를 씌운 모습에서 출발한다
            obj = base.posed({"center_xz": [obj.position[0], obj.position[2]], "yaw_rad": obj.yaw_rad, "size_m": size})
        mover=_object(obj.model_dump())
        mover['yaw']=float(yaw_rad)+math.pi/2
        floors=floors_from(room)
        delta=[float(center_xz[0])-mover['xz'][0],float(center_xz[1])-mover['xz'][1]]
        home = False
        if size_m is not None:
            hit = {"delta": delta, "hit": None}
        else:
            cat = {o.object_id: o.category for o in room.objects}
            obs=thin_walls([o for o in self._obstacles(room,p,[]) if o['id']!=object_id and not tucks(obj.category, cat.get(o['id']))])
            turn = float(yaw_rad) - base.yaw_rad
            home = (size is None and math.dist(center_xz, (base.position[0], base.position[2])) <= 1e-3
                    and abs(math.atan2(math.sin(turn), math.cos(turn))) <= 1e-3)
            if home:  # 그 사이 새로 놓거나 옮겨 온 것만 막는다 (벽·그대로 있는 가구와는 처음부터 그 간격이었다)
                first = _object(base.model_dump())
                taken = next((o for o in obs if not o.get("key") and (o["id"] in poses or o["id"] not in cat) and penetration(first, o)[0] > 0.002), None)
                home = taken is None and self._home_open(base, [o for o in obs if o.get("key")], floors)
            if home or (check == "end" and fits_floor([mover], delta, floors) and fits([mover], delta, obs)):
                hit = {"delta": delta, "hit": None}
            else:
                hit=sweep([mover],delta,obs,floors=floors)
        at=[mover['xz'][0]+hit['delta'][0],mover['xz'][1]+hit['delta'][1]]
        if not home and not fits_floor([mover],hit['delta'],floors):
            raise Invalid('가구 전체가 도면의 바닥 안에 들어와야 해요')
        if home:
            poses.pop(object_id, None)
        else:
            poses[object_id] = {"center_xz": at, "yaw_rad": float(yaw_rad), **({"size_m": size} if size else {})}
        self._save_project(p)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        out=self._rebuild(pid)
        if hit['hit']:
            out['blocked']=self._thing(room,p,hit['hit'])
        return out

    def reset_object(self, pid: str, object_id: str) -> dict:
        room, p = self._load_room(pid), self.get_project(pid)
        if not any(o.object_id == object_id for o in room.objects):
            raise NotFound(f"가구 없음: {object_id}")
        (p["scene_state"].get("object_poses") or {}).pop(object_id, None)
        self._save_project(p)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        return self._rebuild(pid)

    # ---- 살아 보기: 집 위치·방향 (S6~S8) ----
    def set_site(self, pid: str, north_deg: float | None = None, region: str | None = None,
                 address: str | None = None, auto_north: bool = False) -> dict:
        """north_deg: 평면도 위쪽에서 북쪽까지 시계 방향 각도. region: 시·도 (채광용 위도·경도).
        address: 주소로 위도·경도를 찾고, 건물 외곽선이 있으면 그 방향으로 북쪽도 잡는다.
        auto_north: 북쪽을 추정한다 (가장 큰 창이 남쪽을 본다고 가정). 스캔에는 나침반 정보가 없다.
        도면 방위표(plan)나 직접 돌린 나침반(manual)으로 정한 북쪽은 주소·추정이 덮어쓰지 않는다 (주소는 해 위치만)."""
        from sim.orientation import estimate_north, north_known

        p = self.get_project(pid)
        site = dict(p.get("site") or {"region": "서울", **REGIONS["서울"]})
        if region is not None:
            if region not in REGIONS:
                raise Invalid(f"지역은 {', '.join(REGIONS)} 중 하나")
            site.update(region=region, **REGIONS[region])
            site.pop("address", None)
            site.pop("approx", None)
            site.pop("area", None)
            site.pop("axis_deg", None)
        if address is not None:
            from sim.geocode import GeocodeError, geocode

            try:
                g = geocode(address)
            except GeocodeError as e:
                raise Invalid(str(e)) from e
            near = min(REGIONS, key=lambda k: (REGIONS[k]["lat"] - g["lat"]) ** 2 + (REGIONS[k]["lon"] - g["lon"]) ** 2)
            site.update(region=near, lat=g["lat"], lon=g["lon"], address=g["address"], axis_deg=g["axis_deg"], approx=g["approx"], area=g["area"])
            auto_north = True
        if auto_north and north_deg is None and not north_known(site):
            est = estimate_north(self.get_room(pid), site.get("axis_deg"))
            if est:
                site.update(north_deg=est["north_deg"], north_basis=est["basis"])
        if north_deg is not None:
            if not 0 <= north_deg < 360:
                raise Invalid("north_deg는 0 이상 360 미만")
            site.update(north_deg=float(north_deg), north_basis="manual")
        p["site"] = site
        return self._save_project(p)

    def _sun_site(self, p: dict, day: str, time: str | None):
        """프로젝트 위치·북쪽 + 날짜·시각 → (Site, 날짜, 시각). 북쪽을 안 정했으면 Invalid."""
        import math
        from datetime import date as _date, datetime as _dt

        from sim.daylight import KST, Site

        site = p.get("site") or {}
        if site.get("north_deg") is None:
            raise Invalid("채광을 보려면 먼저 평면도에서 북쪽 방향을 지정하세요")
        try:
            d = _date.fromisoformat(day)
            hh, mm = (int(x) for x in (time or "12:00").split(":"))
            when = _dt(d.year, d.month, d.day, hh, mm, tzinfo=KST)
        except ValueError as e:
            raise Invalid(f"날짜·시간 형식 오류 (YYYY-MM-DD, HH:MM): {e}") from e
        th = math.radians(site["north_deg"])
        return Site(lat=site["lat"], lon=site["lon"], north_rad=math.atan2(-math.cos(th), math.sin(th))), d, when

    def daylight(self, pid: str, day: str, time: str | None = None, heatmap: bool = True, path: bool = False) -> dict:
        """그 시각 해(3D 빛 방향·색·세기)와 볕 드는 자리. heatmap=False면 하루 직사광 격자를 건너뛴다(시간 슬라이더용).
        path=True면 하루 해 경로(5분 간격)도 준다: 화면이 시각 사이를 이어 그려 채광이 부드럽게 바뀐다."""
        from sim.daylight import daily_sun_hours, sun_light, sun_patches, sun_path
        from sim.orientation import UNKNOWN_NORTH_NOTE, north_known, window_facings

        p = self.get_project(pid)
        s, d, when = self._sun_site(p, day, time)
        site = p["site"]
        room = self.get_room(pid)
        pts = {x["placement_id"]: tuple(x["center_xz"]) for x in p["scene_state"]["placements"] if x.get("placement_id")}
        daily = daily_sun_hours(room, s, d, points=pts) if heatmap else None
        notes = daily.pop("assumptions") if daily else []
        return {"site": site, "date": d.isoformat(), "time": when.strftime("%H:%M"),
                "sun": sun_light(s, when),
                "patches": [{**x, "polygon": [[round(a, 3), round(b, 3)] for a, b in x["polygon"]]} for x in sun_patches(room, s, when)],
                "path": sun_path(s, d) if path else None,
                "facings": window_facings(room, site["north_deg"]),
                "daily": daily, "north_known": north_known(site),
                "assumptions": notes + [f"위치: {site['region']} (위도 {site['lat']}, 경도 {site['lon']})"]
                + ([] if north_known(site) else [UNKNOWN_NORTH_NOTE])}

    # ---- 제품 자리에서 살아 보기: 채광·와이파이를 결과 문장으로 ----
    SUN_SHY = ("refrigerator", "kimchi_refrigerator", "wine_cellar", "freezer")  # 직사광을 피해 설치하는 제품

    def life_check(self, pid: str, day: str | None = None) -> dict:
        """놓은 제품마다 그 자리의 하루 직사광 시간과 와이파이 세기. 북쪽·공유기를 안 정했으면 status=unknown."""
        from datetime import date as _date

        from sim.daylight import sun_hours_at
        from sim.wifi import WifiConfig, grade, rssi_at

        p, room = self.get_project(pid), self.get_room(pid)
        # 가구·가벽은 채광·와이파이 안내가 필요 없다 (LG 가전만)
        pls = [x for x in p["scene_state"]["placements"] if x.get("placement_id") and not is_decor(x["sku"])]
        items = {x["placement_id"]: {} for x in pls}
        day = day or _date.today().isoformat()
        from sim.orientation import north_known

        estimated = not north_known(p.get("site"))
        sp = p
        if (p.get("site") or {}).get("north_deg") is None:
            # 북쪽을 아직 안 정했으면 저장하지 않고 추정값으로 계산한다 (가장 큰 창이 남쪽을 본다고 가정)
            from sim.orientation import estimate_north
            est = estimate_north(room, (p.get("site") or {}).get("axis_deg"))
            if est:
                base = {"region": "서울", **REGIONS["서울"], **(p.get("site") or {})}
                sp = {**p, "site": {**base, "north_deg": est["north_deg"]}}
        try:
            site, d, _ = self._sun_site(sp, day, None)
        except Invalid as e:
            if "형식" in str(e):
                raise
            site = None
        hours = sun_hours_at(room, site, d, {x["placement_id"]: tuple(x["center_xz"]) for x in pls}) if site else {}
        rt = p["scene_state"].get("router")
        cfg = WifiConfig.from_env(rt.get("band", "5")) if rt else None
        for x in pls:
            k = x["placement_id"]
            try:
                cat = self.catalog.get(x["sku"]).category
            except KeyError:
                cat = ""
            if site is None:
                items[k]["daylight"] = {"status": "unknown", "hours": None, "label": "집 방향을 정하면 알려 드려요"}
            else:
                h = float(hours[k])
                shy = cat in self.SUN_SHY and h >= 1
                label = (f"하루 약 {h:.1f}시간 볕이 들어요" if h >= 0.5 else "직사광이 거의 안 들어요") + (" · 직사광은 피하는 게 좋아요" if shy else "")
                items[k]["daylight"] = {"status": "warn" if shy else "ok", "hours": round(h, 1), "estimated": estimated,
                                        "label": label + (" (집 방향은 큰 창 기준 추정)" if estimated else "")}
            if cfg is None:
                items[k]["wifi"] = {"status": "unknown", "grade": None, "dbm": None, "label": "공유기 자리를 정하면 알려 드려요"}
            else:
                # 공유기 높이(올려 둔 가구 윗면)와 제품 가운데 높이 사이로 잰다
                mid = (x.get("base_m") or 0.0) + (x["size_m"][1] / 2 if x.get("size_m") else 0.0)
                v = rssi_at(room, tuple(rt["center_xz"]), tuple(x["center_xz"]), cfg, blockers=self._metal_blockers(p, exclude=k),
                            tx_h=float(rt.get("height_m") or 0.0), rx_h=mid)
                g = grade(v, cfg)
                items[k]["wifi"] = {"status": "warn" if g == "weak" else "ok", "grade": g, "dbm": round(v, 1),
                                    "label": {"good": "연결이 잘 돼요", "ok": "연결돼요", "weak": "신호가 약해요"}[g]}
        return {"date": d.isoformat() if site else day, "items": items}

    # ---- 살아 보기: 와이파이 (S7) ----
    METAL = ("refrigerator", "kimchi_refrigerator")
    WIFI_RX_M = 1.0

    def _metal_blockers(self, p: dict, exclude: str | None = None) -> list:
        from recommender.pose import rect
        import math as _m
        out = []
        for x in p["scene_state"]["placements"]:
            if exclude and x.get("placement_id") == exclude:
                continue
            try:
                cat = self.catalog.get(x["sku"]).category
            except KeyError:
                continue
            if cat in self.METAL and x.get("size_m"):
                out.append((rect(tuple(x["center_xz"]), x["yaw_rad"] - _m.pi / 2, x["size_m"][0], x["size_m"][2]),
                            (x.get("base_m") or 0.0) + x["size_m"][1]))
        return out

    WIFI_BANDS = ("2.4", "5", "6")
    CHANNEL_MHZ = (20, 40, 80, 160)
    ENCLOSURES = ("open", "cabinet", "metal")
    # 웹 apps/web/js/wifi/materials.js의 MATERIALS와 같은 이름
    WALL_MATERIALS = ("drywall", "wood", "glass", "double_glass", "lowe_glass", "brick", "concrete", "reinforced_concrete", "bathroom", "metal")

    def set_router(self, pid: str, center_xz, band: str = "5", yaw_rad: float | None = None,
                   channel_mhz: int | None = None, enclosure: str | None = None) -> dict:
        if band not in self.WIFI_BANDS:
            raise Invalid("band는 2.4, 5, 6")
        if channel_mhz is not None and channel_mhz not in self.CHANNEL_MHZ:
            raise Invalid("채널 폭은 20, 40, 80, 160 MHz")
        if enclosure is not None and enclosure not in self.ENCLOSURES:
            raise Invalid("설치 상태는 open, cabinet, metal")
        if len(center_xz) != 2:
            raise Invalid("center_xz는 [x, z]")
        p = self.get_project(pid)
        prev = p["scene_state"].get("router") or {}
        # 방향은 화면 표시용 (신호 계산은 무지향). 자리만 옮기면 원래 방향을 그대로 둔다
        yaw = float(yaw_rad) if yaw_rad is not None else float(prev.get("yaw_rad", 0.0))
        xz = (float(center_xz[0]), float(center_xz[1]))
        rt = {"center_xz": list(xz), "band": band, "yaw_rad": yaw, "height_m": 0.0}  # 높이는 저장할 때 채운다
        for k, v in (("channel_mhz", channel_mhz), ("enclosure", enclosure)):  # 안 주면 전에 정한 값
            if v is not None or prev.get(k) is not None:
                rt[k] = v if v is not None else prev[k]
        p["scene_state"]["router"] = rt
        return self._save_project(p)

    def set_wall_material(self, pid: str, wall_id: str, material: str | None) -> dict:
        """와이파이 계산에 쓰는 벽 재질. 스캔으로는 알 수 없어서 고르지 않으면 바깥벽 철근콘크리트·안쪽 콘크리트로 본다."""
        room, p = self.get_room(pid), self.get_project(pid)
        added = {x["placement_id"] for x in p["scene_state"].get("placements", []) if x.get("sku") in ("decor:wall", "decor:partition")}
        if wall_id not in {w.wall_id for w in room.walls} | added:
            raise NotFound(f"벽 없음: {wall_id}")
        if material is not None and material not in self.WALL_MATERIALS:
            raise Invalid(f"모르는 벽 재질: {material}")
        wm = p["scene_state"].setdefault("wall_materials", {})
        if material is None:
            wm.pop(wall_id, None)
        else:
            wm[wall_id] = material
        return self._save_project(p)

    # 공유기를 올려 둘 수 있는 것: 놓은 것(가전·가구) 중 윗면이 2.2 m 이하인 것(웹 3D도 같은 규칙),
    # 스캔 가구 중 탁자·수납장. 가벽·파티션·러그는 빼고
    SURFACE_MAX_M = 2.2
    NOT_SURFACE = frozenset({"decor:wall", "decor:partition", "decor:rug", "decor:plant", "decor:lamp"})
    SURFACE_SCANNED = frozenset({"table", "storage"})

    def _surface_top(self, p: dict, xz: tuple[float, float]) -> float:
        """그 자리 아래 가구 윗면 높이(m). 아무것도 없으면 바닥(0). 겹치면 가장 높은 윗면."""
        return self._surface_under(p, xz)[0]

    def _surface_under(self, p: dict, xz: tuple[float, float]) -> tuple[float, str | None]:
        """그 자리 아래 가장 높은 윗면 (높이 m, 배치 id 또는 스캔 가구 id). 바닥이면 (0, None)."""
        def inside(c, yaw, w, d):
            dx, dz = xz[0] - c[0], xz[1] - c[1]
            u = dx * math.cos(yaw) + dz * math.sin(yaw)
            v = -dx * math.sin(yaw) + dz * math.cos(yaw)
            return abs(u) <= w / 2 and abs(v) <= d / 2

        tops: list[tuple[float, str | None]] = [(0.0, None)]
        for x in p["scene_state"].get("placements", []):
            if x["sku"] in self.NOT_SURFACE or not x.get("size_m"):
                continue
            w, h, d = x["size_m"]
            # 놓은 제품은 폭 방향이 yaw - 90° (웹 3D·동선과 같은 규칙)
            top = float(x.get("base_m") or 0.0) + h  # 식탁 위에 올려 둔 가전이면 그 가전 윗면
            if top <= self.SURFACE_MAX_M and inside(x["center_xz"], x.get("yaw_rad", math.pi / 2) - math.pi / 2, w, d):
                tops.append((top, x["placement_id"]))
        hidden = set(p["scene_state"].get("hidden_objects") or [])
        poses = p["scene_state"].get("object_poses") or {}  # 지금 저장하려는 자리 (DB의 옛 자리 말고)
        for o in self._load_room(p["project_id"]).objects:
            if o.category not in self.SURFACE_SCANNED or o.object_id in hidden:
                continue
            o = o.posed(poses.get(o.object_id))
            if inside((o.position[0], o.position[2]), o.yaw_rad, o.bbox_m.w, o.bbox_m.d):
                tops.append((o.position[1] + o.bbox_m.h / 2, o.object_id))
        top, ref = max(tops, key=lambda t: t[0])
        return round(top, 3), ref

    def wifi(self, pid: str, band: str | None = None) -> dict:
        from sim.wifi import WifiConfig, coverage, grade

        p = self.get_project(pid)
        rt = p["scene_state"].get("router")
        if not rt:
            raise Invalid("와이파이를 보려면 먼저 평면도에 공유기를 놓으세요 (또는 추천 자리 찾기)")
        cfg = WifiConfig.from_env(band or rt.get("band", "5"))
        room = self._standing(self.get_room(pid), p)
        # 받는 쪽은 손에 든 기기 높이(1 m)로 본다. 공유기를 선반 위에 올리면 냉장고 너머로도 닿는다
        g = coverage(room, tuple(rt["center_xz"]), cfg, blockers=self._metal_blockers(p),
                     tx_h=float(rt.get("height_m") or 0.0), rx_h=self.WIFI_RX_M)
        g["router_height_m"] = float(rt.get("height_m") or 0.0)
        from sim.daylight import _inside
        zones = []
        for z in self.list_zones(pid):
            vs = [g["values"][j][i] for j in range(g["ny"]) for i in range(g["nx"])
                  if g["values"][j][i] is not None and _inside((g["origin"][0] + (i + .5) * g["cell_m"], g["origin"][1] + (j + .5) * g["cell_m"]), z["polygon_m"])]
            share = {k: round(sum(1 for v in vs if grade(v, cfg) == k) / len(vs), 3) for k in ("good", "ok", "weak")} if vs else {}
            zones.append({"zone_id": z["zone_id"], "name": z.get("name") or z["purpose"], "share": share,
                          "min_dbm": min(vs) if vs else None})
        g["zones"] = zones
        g["band"] = cfg.band
        return g

    def wifi_best(self, pid: str, band: str = "5") -> dict:
        from sim.wifi import WifiConfig, best_router_spot

        p = self.get_project(pid)
        cfg = WifiConfig.from_env(band)
        spot, worst = best_router_spot(self.get_room(pid), cfg, cell_m=0.25, blockers=self._metal_blockers(p))
        return {"center_xz": [round(spot[0], 3), round(spot[1], 3)], "min_dbm": round(worst, 1), "band": band}

    # ---- 살아 보기: 동선 (S8) ----
    MARKS = {"sink": "싱크대", "entrance": "현관", "start": "출발"}
    DOOR, SINK = "decor:door", "decor:sink"
    DOOR_GAP_DEPTH_M = 0.5  # 문 자리에서 벽 두께를 넘겨 트는 깊이

    def set_mark(self, pid: str, name: str, center_xz=None) -> dict:
        if name not in self.MARKS:
            raise NotFound(f"표시 이름은 {', '.join(self.MARKS)}")
        p = self.get_project(pid)
        marks = p["scene_state"].setdefault("marks", {})
        if center_xz is None:
            marks.pop(name, None)
        else:
            if len(center_xz) != 2 or not all(math.isfinite(float(v)) for v in center_xz):
                raise Invalid("center_xz는 숫자 [x, z]")
            marks[name] = [float(center_xz[0]), float(center_xz[1])]
        return self._save_project(p)

    def flow(self, pid: str) -> dict:
        import math as _m

        from recommender.pose import rect
        from sim.flow import FlowConfig, plan_routes

        p = self.get_project(pid)
        room = self._standing(self.get_room(pid), p)
        marks = p["scene_state"].get("marks") or {}
        if "entrance" in marks:  # 고객이 현관을 직접 찍었으면 그 자리 가장 가까운 문을 현관으로
            ex, ey = marks["entrance"]
            doors = [o for o in room.openings if o.type in ("door", "opening") and o.wall_id]
            if doors:
                def dpos(o):
                    w = room.wall(o.wall_id)
                    L = _m.dist(w.start, w.end) or 1
                    u = (o.offset_m + o.width_m / 2) / L
                    return (w.start[0] + (w.end[0] - w.start[0]) * u, w.start[1] + (w.end[1] - w.start[1]) * u)
                keep = min(doors, key=lambda o: _m.dist(dpos(o), (ex, ey)))
                room = room.model_copy(update={"openings": [o for o in room.openings if o.type == "window" or o is keep]})
        targets, extra, gaps, names, cats, sink_at = {}, [], [], {}, {}, None
        for x in p["scene_state"]["placements"]:
            if not x.get("size_m") or not x.get("placement_id"):
                continue
            w, _, d = x["size_m"]
            yaw = x["yaw_rad"]
            if is_flat(x["sku"]):  # 러그는 밟고 지나간다
                continue
            if x["sku"] == self.DOOR and x.get("verdict") != "no_fit":  # 열리는 문은 벽에 난 길
                gaps.append(rect(tuple(x["center_xz"]), yaw - _m.pi / 2, w, max(d, self.DOOR_GAP_DEPTH_M)))
                continue
            extra.append(rect(tuple(x["center_xz"]), yaw - _m.pi / 2, w, d))
            reach = d / 2 + 0.35  # 제품 정면 앞에 서는 자리
            if x["sku"] == self.SINK:  # 놓은 싱크대 앞이 작업 삼각형의 싱크 자리
                sink_at = (x["center_xz"][0] + _m.cos(yaw) * reach, x["center_xz"][1] + _m.sin(yaw) * reach)
            if is_decor(x["sku"]):  # 가구·가벽은 피해 가기만, 걸어가는 목적지는 LG 가전
                continue
            targets[x["placement_id"]] = (x["center_xz"][0] + _m.cos(yaw) * reach, x["center_xz"][1] + _m.sin(yaw) * reach)
            try:
                prod = self._item(x["sku"], x.get("size_m"))
                names[x["placement_id"]], cats[x["placement_id"]] = prod.name, prod.category
            except KeyError:
                names[x["placement_id"]] = x["sku"]
        if sink_at or "sink" in marks:
            targets["sink"], names["sink"] = sink_at or tuple(marks["sink"]), self.MARKS["sink"]
        tri = None
        fr = next((k for k, c in cats.items() if c in ("refrigerator", "kimchi_refrigerator")), None)
        ck = next((k for k, c in cats.items() if c == "cooktop"), None)
        if fr and ck and "sink" in targets:
            tri = (fr, "sink", ck)
        out = plan_routes(room, targets, FlowConfig.from_env(), hidden=p["scene_state"].get("hidden_objects") or [],
                          extra=extra, triangle=tri, start=marks.get("start"), gaps=gaps)
        out["names"] = names
        out["cats"] = cats  # 웹이 "냉장고 앞까지 걸어가요"처럼 종류 이름으로 말하게
        out["marks"] = marks
        return out

    def remove_product(self, pid: str, zone_id: str, sku: str) -> dict:
        p = self.get_project(pid)
        p["scene_state"]["placements"] = [x for x in p["scene_state"]["placements"]
                                          if not (x["sku"] == sku and x.get("zone_id") == zone_id)]
        self._save_project(p)
        return self._rebuild(pid)

    def render(self, pid: str, day: str | None = None, time: str | None = None) -> dict:
        """렌더 이미지. 날짜·시각을 주고 북쪽이 정해져 있으면 채광과 같은 해로 비춘다."""
        sun = None
        if day:
            from sim.daylight import sun_light

            p = self.get_project(pid)
            if (p.get("site") or {}).get("north_deg") is not None:
                s, _, when = self._sun_site(p, day, time)
                sun = sun_light(s, when)
        return self._rebuild(pid, render=True, sun=sun)

    def surface_placements(self, placements: list[dict], find) -> list[dict]:
        """렌더가 재질대로 그리게, 재질을 아는 제품의 배치에 겉면 값(surface)을 붙인다. 저장된 상태는 건드리지 않는다"""
        from .surface import surface_for

        out = []
        for pl in placements:
            prod = find(pl.get("sku")) if not str(pl.get("sku") or "").startswith("decor:") else None
            look = surface_for(prod) if prod else None
            out.append({**pl, "surface": look} if look else pl)
        return out

    def _scene_inputs(self, pid: str, sun: dict | None = None):
        """지금 집 모습: (방, 스캔 파일, 장면 상태). 치운 가구와 철거한 벽은 빠져 있다"""
        p = self.get_project(pid)
        room = self.get_room(pid)
        hidden = set(p["scene_state"].get("hidden_objects") or [])
        if hidden:  # 치운 가구는 3D·렌더에서 뺀다
            room = room.model_copy(update={"objects": [o for o in room.objects if o.object_id not in hidden]})
        room = self._standing(room, p)  # 철거한 벽과 그 벽의 문·창도 뺀다
        usdz = self.root / p["scan"]["usdz"] if p["scan"].get("usdz") else None  # 도면으로 만든 집은 스캔 파일이 없다
        state = {**p["scene_state"], "title": f"{pid} · {p['style'].get('prompt') or ''}".strip(" ·")}
        state["placements"] = self.surface_placements(state.get("placements") or [], self.catalog.get)
        if any(o.category == "sink" for o in room.objects):
            state["bath_sinks"] = sorted(self._bath_sinks(pid))
        if sun:
            state["sun"] = sun
        return room, usdz, state

    def home_thumb(self, pid: str) -> str | None:
        """'최근에 만든 집' 카드 그림(SVG). 그림은 저장하지 않고 그때그때 그린다"""
        from worker.home_thumb import thumb_svg

        room, _, state = self._scene_inputs(pid)
        return thumb_svg(room, state)

    def scene_file(self, pid: str) -> Path:
        """웹 3D 파일. 예전 벽 규칙으로 만든 집(배포 전에 만든 집)이면 지금 규칙으로 다시 만든다 (지예 12-21)"""
        from worker.glb import RULES

        p = self.get_project(pid)
        out = self.pdir(pid) / "scene" / "scene.glb"
        if p.get("scene") and p["scene"].get("rules") != RULES and out.exists():
            self._rebuild(pid)
        return out

    def _rebuild(self, pid: str, render: bool = False, sun: dict | None = None) -> dict:
        from worker.glb import RULES
        from worker.runner import build_scene

        room, usdz, state = self._scene_inputs(pid, sun)
        res = build_scene(room, usdz, state, self.pdir(pid) / "scene", render=render)
        p = self.db.get("project", pid)
        p["scene"] = {"glb": str(res["glb"].relative_to(self.root)),
                      "png": str(res["png"].relative_to(self.root)) if res.get("png") else (p.get("scene") or {}).get("png"),
                      "engine": res["engine"], "built_at": now(), "rules": RULES}
        self._save_project(p)
        return {"project_id": pid, "scene": p["scene"], "scene_state": p["scene_state"],
                "png_path": str(self.root / p["scene"]["png"]) if p["scene"].get("png") else None}

    # ---- F8·F9 추천 ----
    def check_fit(self, pid: str, zone_id: str, sku: str) -> dict:
        return self._model_fit(self.get_room(pid), self._zone_model(pid, zone_id), self.catalog.get(sku)).to_dict()

    def recommend(self, pid: str, zone_id: str, category: str | None = None, include_no_fit: bool = True) -> dict:
        zone = self._zone_model(pid, zone_id)
        prods = self.catalog.search(category=category)
        room = self.get_room(pid)
        visual = [model_review_product(p)[0] for p in prods]
        items = recommend_zone(room, zone, visual, self.fit_cfg, include_no_fit=include_no_fit)
        reviewed = False
        for item in items:
            prod = self.catalog.get(item["product"]["sku"])
            if model_review_for(prod.sku) is not None:
                reviewed = True
                item["product"] = prod.model_dump()
                item["fit"] = self._model_fit(room,zone,prod).to_dict()
        if reviewed:
            if not include_no_fit:
                items = [x for x in items if x["fit"]["verdict"] != "no_fit"]
            items.sort(key=lambda x:(FIND_ORDER.index(x["fit"]["verdict"]),-(x["cmf"][0]["score"] if x["cmf"] else 0)))
        return {"zone": self.get_zone(pid, zone_id), "items": items,
                "margins_mm": {"scanned": self.fit_cfg.margin_scanned_mm, "measured": self.fit_cfg.margin_measured_mm}}

    def find(self, cond: Conditions, pid: str | None = None, zone_id: str | None = None) -> dict:
        """조건으로 제품 찾기. 같은 모델의 색만 다른 제품은 가장 앞선 것 하나로 묶는다.

        공간 판정은 직접 넣은 치수가 있으면 그 값, 없으면 그려 둔 영역(zone_id, 안 주면 제품 용도에 맞는 첫 영역) 기준."""
        zone_fit, used_zone = None, None
        typed = cond.space_w or cond.space_h or cond.space_d
        if pid and not typed:
            room = self.get_room(pid)
            zones = [self._zone_model(pid, zone_id)] if zone_id else \
                [self._zone_model(pid, z["zone_id"]) for z in self.list_zones(pid)]
            if zones:
                used_zone = zones[0].zone_id if zone_id or len(zones) == 1 else None

                def zone_fit(p: Product):
                    z = next((z for z in zones if z.purpose in p.zone_fit or kind_of(z.purpose) in p.zone_fit), None)
                    return self._model_fit(room, z, self.catalog.get(p.sku)).to_dict() if z else None
        products = (self.catalog.products if cond.verified_space else
                    [model_review_product(p)[0] for p in self.catalog.products])
        res = find_products(products, replace(cond, limit=None), self.fit_cfg, zone_fit)
        reviewed = False
        for item in res["items"]:
            prod = self.catalog.get(item["product"]["sku"])
            review = model_review_for(prod.sku) if not cond.verified_space else None
            if review is not None:
                reviewed = True
                item["product"] = prod.model_dump()
                # zone callback 결과는 이미 사본 중심을 본체 중심으로 되돌렸다.
                if (item.get("fit") or {}).get("source") != "zone":
                    item["fit"] = self._model_fit_dict(prod,item.get("fit"))
                item["reasons"].append(self._model_note(review))
        if reviewed and cond.sort == "recommended":
            res["items"].sort(key=lambda x:(FIND_ORDER.index(x["fit"]["verdict"]) if x.get("fit") else 0,
                                            find_slack(x["fit"]) if x.get("fit") and x["fit"]["verdict"] != "no_fit" else 0))
        fam_of = {v["sku"]: (f, v) for f in self.catalog.visible_families() for v in f["variants"]}
        seen, items = set(), []
        for it in res["items"]:
            f, v = fam_of[it["product"]["sku"]]
            if f["family_id"] in seen:
                continue
            seen.add(f["family_id"])
            items.append({**it, "family_id": f["family_id"], "family_name": f["name"], "variants": len(f["variants"]),
                          "thumb": v.get("thumb")})
        return {"items": items[:cond.limit] if cond.limit else items, "total": len(items), "facets": res["facets"],
                "zone_id": used_zone,
                "margins_mm": {"scanned": self.fit_cfg.margin_scanned_mm, "measured": self.fit_cfg.margin_measured_mm}}

    def install_check(self, pid: str) -> dict:
        """설치 전 확인 목록: 놓은 제품마다 자리·앞 공간·잴 벽·들여오는 길·현장 확인 항목."""
        p, room = self.get_project(pid), self.get_room(pid)
        # 꾸미기 가구는 사는 물건이 아니라 빼고 LG 제품만 본다
        pls = [x for x in p["scene_state"]["placements"] if not is_decor(x.get("sku"))]
        self._appliance_site_sync(room, p)
        result = install_checklist(room, pls, self.catalog.get)
        by_id = {x["placement_id"]: x for x in pls}
        for item in result["items"]:
            item["feasibility"] = assess(by_id[item["placement_id"]], self.catalog.get(item["sku"]), item,
                                         p.get("install_answers", {}).get(item["placement_id"]))
            item["answers"] = copy.deepcopy(p.get("install_answers", {}).get(item["placement_id"], {}))
            site = self._appliance_site_review(room, p, by_id[item["placement_id"]])
            if site.get("supported"):
                item["site"] = site
                item["feasibility"] = merged_feasibility(item["feasibility"], by_id[item["placement_id"]], site)
        self._ho_annotate(pid, result["items"])  # 함께 보는 기준본에서 누가 확인했는지 (판정은 그대로)
        return result

    def save_install_answer(self, pid: str, placement_id: str, condition_type: str, value=None,
                            confirmed=None, photo: str | None = None) -> dict:
        p = self.get_project(pid)
        if not any(x["placement_id"] == placement_id for x in p["scene_state"]["placements"]):
            raise NotFound(placement_id)
        placement = self._find_placement(p, placement_id)
        room = self.get_room(pid)
        value, site = self._site_answer_value(room, p, placement, condition_type, value, confirmed)
        answers = p.setdefault("install_answers", {}).setdefault(placement_id, {})
        answers[condition_type] = {"value": value, "confirmed": confirmed, "photo": photo,
                                   "verified_by": "customer", "updated_at": now()}
        if site.get("supported"):
            answers[condition_type]["geometry_signature"] = site_signature(room, p, placement)
            self._rejudge_all(room, p)
            answers[condition_type]["geometry_signature"] = site_signature(room, p, placement)
            self._appliance_site_sync(room, p)
        self._save_project(p)
        return next(x for x in self.install_check(pid)["items"] if x["placement_id"] == placement_id)["feasibility"]

    def estimate_benefits(self, pid: str, models: list[str] | None = None,
                          preferred_channel: str | None = "LGE.COM",
                          preferred_card_issuer: str | None = None,
                          include_affiliate_cards: bool = True) -> dict:
        """놓은 LG 제품(또는 지정한 모델 목록)에 대해 LG_benefits n8n 수집 API 기준 최대 할인 예상가를 계산한다."""
        p = self.get_project(pid)
        if models is None:
            skus = [x["sku"] for x in p["scene_state"]["placements"] if x.get("sku") and not is_decor(x.get("sku"))]
        else:
            skus = list(models)
        catalog_prices: dict[str, int] = {}
        catalog_names: dict[str, str] = {}
        catalog_categories: dict[str, str] = {}
        for sku in skus:
            try:
                prod = self.catalog.get(sku)
            except NotFound:
                continue
            catalog_names[sku] = prod.name
            if getattr(prod, "category", None):
                catalog_categories[sku] = str(prod.category)
            if isinstance(prod.price_krw, int):
                catalog_prices[sku] = prod.price_krw
        snapshot, fallback_used, error_note = self.benefit_client.get_snapshot()
        available_skus = {p.sku for p in self.catalog.products if p.on_sale}
        return calc_benefits(
            skus,
            snapshot,
            catalog_prices=catalog_prices,
            preferred_channel=preferred_channel,
            preferred_card_issuer=preferred_card_issuer,
            fallback_used=fallback_used,
            error_note=error_note,
            available_skus=available_skus,
            catalog_names=catalog_names,
            catalog_categories=catalog_categories,
            include_affiliate_cards=include_affiliate_cards,
        )

    def results(self, pid: str) -> dict:
        """F10 결과 화면 데이터 한 번에."""
        return {"project": self.get_project(pid), "room": self.get_room(pid).model_dump(),
                "zones": [{**z, "recommendation": self.recommend(pid, z["zone_id"])["items"]} for z in self.list_zones(pid)]}
