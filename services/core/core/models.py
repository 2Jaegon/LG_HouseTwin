"""내부 표준 데이터 모델 (기획 §8). 모든 길이는 room.json에서 m, 카탈로그에서 mm."""
from __future__ import annotations

from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

Point2 = tuple[float, float]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- room.json (§8.2) ----------
class ScannedDims(_Strict):
    length_m: float
    height_m: float


class MeasuredDims(_Strict):
    """실측값. null인 항목은 스캔값을 쓴다.

    by: technician·customer = 줄자로 잰 값, floorplan = 도면 치수, reference = 다른 벽을 재서 바로잡은 길이.

    depth_m: 확장 필드 — 벽 앞쪽 가용 깊이(벽면 ~ 맞은편 장애물)를 줄자로 잰 값.
    """

    length_m: Optional[float] = None
    height_m: Optional[float] = None
    depth_m: Optional[float] = None
    by: Optional[str] = None
    at: Optional[str] = None


class Wall(_Strict):
    wall_id: str
    start: Point2
    end: Point2
    thickness_m: Optional[float] = None
    scanned: ScannedDims
    measured: Optional[MeasuredDims] = None
    # 도면으로 만든 벽에서 스캔이 실제로 본 구간 (벽 start에서 m). None이면 벽 전체가 스캔 값, (0, 0)이면 도면에만 있는 벽
    seen_m: Optional[Point2] = None
    # 스캔이 잰 면 쪽 (RoomPlan 벽만): 가운데 줄 + face_side × 왼쪽 법선(-dy, dx) × 두께 반 = 스캔이 잰 면. 도면에 견줄 때 쓴다
    face_side: Optional[Literal[-1, 1]] = None


class Opening(_Strict):
    opening_id: str
    type: Literal["door", "window", "opening"]
    wall_id: Optional[str]
    offset_m: float  # 벽 start에서 개구부 시작까지
    width_m: float
    height_m: float
    sill_m: float = 0.0  # 바닥에서 개구부 하단까지 (창문)
    # 문: 경첩이 벽 start·end 어느 쪽인지(both = 양개문), 벽 start→end를 따라 서서 어느 쪽으로 열리는지. 도면에서만 안다
    hinge: Optional[Literal["start", "end", "both"]] = None
    swing: Optional[Literal["left", "right"]] = None
    # 문 여는 방식: 여닫이(swing), 미닫이(sliding = 도면에 열리는 호 없이 문짝만 그린 문). 이 칸이 없던 예전 집은 여닫이
    operation: Literal["swing", "sliding"] = "swing"
    # 창 종류 (편집기에서 고른 것): fixed 고정창·통창, sliding2 미닫이 2짝, sliding4 미닫이 4짝. None이면 크기로 고른다 (room3d.js openingLook)
    style: Optional[Literal["fixed", "sliding2", "sliding4"]] = None
    # 붙박이장 앞면 (type="opening"): 벽만 뚫어 뒤 수납장이 보이게 한다. 문·트인 곳이 아니라 가구 자리라
    # 화면에 주는 문·창 목록에서 빼고(api get_room·wall_check), 문을 달지 않는다 (지예 2026-12-15)
    closet: bool = False


class Beam(_Strict):
    """보: 통로 위에 천장에서 내려온 벽. 스캔이 잰 것을 도면 집에 얹을 때만 쓴다 (도면은 보를 그리지 않는다). 밑으로 지나다닌다"""
    beam_id: str
    start: Point2
    end: Point2
    thickness_m: float
    bottom_m: float  # 바닥에서 보 밑면까지
    top_m: float     # 바닥에서 보 윗면(천장)까지


class BBox(_Strict):
    w: float
    h: float
    d: float


class PlanBuiltinMetadata(_Strict):
    """도면의 한 붙박이장. source_id는 도면 안 형상 ID이고 파일 식별자는 서비스가 관리한다."""
    source_id: str
    label: Literal["붙박이장"] = "붙박이장"
    door_count: int = Field(ge=1)
    evidence: list[str] = Field(default_factory=list)
    estimated_fields: list[str] = Field(default_factory=list)


class PlanBuiltinReview(_Strict):
    source_id: str
    label: Literal["붙박이장"] = "붙박이장"
    message: str


Certainty = Literal["measured", "atMost", "atLeast", "range", "estimated"]


class LidarAxis(_Strict):
    """설치 칸 한 축. measured가 아니면 고객 실측 대상 (range는 low_m…value_m 사이)"""
    value_m: float
    certainty: Certainty
    low_m: Optional[float] = None
    reason: Optional[str] = None


class LidarSlot(_Strict):
    """가전이 든 장 칸 크기 (룸스캔이 LiDAR로 잰 값)"""
    w: Optional[LidarAxis] = None
    h: Optional[LidarAxis] = None
    d: Optional[LidarAxis] = None
    bottom_m: Optional[float] = None


class LidarFront(_Strict):
    """룸스캔이 LiDAR로 잰 가전 앞면. 높이는 바닥에서 m. 상자 가로·세로·자리는 이 값으로 바꿔 둔다"""
    w_m: float
    h_m: float
    bottom_m: float
    top_m: float
    method: Optional[str] = None


class LidarNote(_Strict):
    """룸스캔이 모른다고 남긴 값. message는 고객에게 그대로 보여 줄 수 있는 문장"""
    kind: str
    message: str


class ObjectLidar(_Strict):
    """룸스캔 정보 파일(RoomScan-housetwin.json)에서 이 물체에 붙은 값. 출처는 lidar (scanned·measured와 따로)"""
    front: Optional[LidarFront] = None
    slot: Optional[LidarSlot] = None
    counter_height_m: Optional[float] = None
    unknowns: list[LidarNote] = Field(default_factory=list)
    estimated: list[str] = Field(default_factory=list)  # 룸스캔이 근거 약한 추정으로 바꾼 상자 값 (top·y·width·depth): 실측 대상


class JoinedGroup(_Strict):
    """맞붙은 장·가전 상자 묶음 (룸스캔 joinedGroups). 판정은 상자마다, 화면은 한 장으로 그린다"""
    band: Literal["lower", "tall", "upper"]
    object_ids: list[str]
    top_m: Optional[float] = None  # 하부장 묶음의 LiDAR 상판 높이 (바닥에서)


class RoomObject(_Strict):
    object_id: str
    category: str
    bbox_m: BBox
    position: tuple[float, float, float]  # (x, y=높이 중심, z) — 평면 좌표는 (x, z)
    yaw_rad: float = 0.0
    scan_depth_m: Optional[float] = None  # 스캔이 깊이를 못 재 벽까지 늘린 장이면 스캔이 적은 깊이 (worker/orient.seat_on_wall)
    plan_builtin: Optional[PlanBuiltinMetadata] = None  # 새 도면에서 근거를 읽어 만든 붙박이장만. 기존 스캔/저장본은 그대로
    roomplan_id: Optional[str] = None  # RoomPlan UUID. 룸스캔 정보 파일 usdzNames로 찾은 것만 (USDZ customData.UUID는 그룹 첫 물체 것이라 안 씀)
    lidar: Optional[ObjectLidar] = None

    def posed(self, q: Optional[dict]) -> "RoomObject":
        """scene_state.object_poses의 한 항목(옮긴 자리·돌린 방향·바꾼 크기)을 씌운 모습. 크기를 바꿔도 바닥 높이는 그대로"""
        if not q:
            return self
        x, y, z = self.position
        bbox = self.bbox_m
        if q.get("size_m"):
            w, h, d = q["size_m"]
            y, bbox = y - bbox.h / 2 + h / 2, BBox(w=w, h=h, d=d)
        return self.model_copy(update={"position": (q["center_xz"][0], y, q["center_xz"][1]), "yaw_rad": q["yaw_rad"], "bbox_m": bbox})


class RoomLabel(_Strict):
    """도면에 적힌 방 이름과 그 글자가 있는 칸 안의 한 점 (평면 좌표, m)"""
    text: str
    at: Point2


class Room(_Strict):
    units: Literal["m"] = "m"
    source: str = "ugscan_roomplan_usdz"
    walls: list[Wall]
    openings: list[Opening] = Field(default_factory=list)
    objects: list[RoomObject] = Field(default_factory=list)
    plan_builtin_reviews: list[PlanBuiltinReview] = Field(default_factory=list)
    labels: list[RoomLabel] = Field(default_factory=list)  # 방 이름 글자: 도면에 적힌 이름, 스캔 구역 이름
    floor: Optional[list[Point2]] = None  # 스캔 바닥 테두리 (m). 바닥이 여럿이면 가장 넓은 것
    floors: Optional[list[list[Point2]]] = None  # 방마다 따로인 스캔 바닥 테두리 전부 (m). 바닥은 이 모양들을 따른다
    beams: Optional[list[Beam]] = None  # 스캔이 잰 보 (도면과 합친 집에서 도면 통로 위에 단다). 벽이 아니다
    outline: Optional[list[Point2]] = None  # 처음 벽을 옮기기 전 집 바깥 테두리(벽 가운데 줄, m). 벽 옮기기는 이 밖으로 못 나간다
    turned_deg: Optional[float] = None  # 스캔을 벽 방향에 맞추려고 집 전체를 돌린 각도(°, 평면 x→y 쪽이 +). 안 돌렸으면 없음
    joined_groups: list[JoinedGroup] = Field(default_factory=list)  # 룸스캔 정보 파일의 맞붙은 상자 묶음
    lidar_alignment: Optional[str] = None  # 룸스캔 alignment.verdict. misaligned면 이 스캔의 LiDAR 값은 한 단계 덜 믿는다

    def wall(self, wall_id: str) -> Wall:
        for w in self.walls:
            if w.wall_id == wall_id:
                return w
        raise KeyError(wall_id)


# ---------- zone (§8.3) ----------
class StyleTags(_Strict):
    palette: list[str] = Field(default_factory=list)  # "#RRGGBB"
    materials: list[str] = Field(default_factory=list)


class Zone(_Strict):
    zone_id: str
    purpose: str  # kitchen | living | ...
    polygon_m: list[Point2]
    wall_ids: list[str] = Field(default_factory=list)
    style_tags: StyleTags = Field(default_factory=StyleTags)


# ---------- catalog (§8.4) ----------
class Dims(_Strict):
    w: Optional[float] = None
    h: Optional[float] = None
    d: Optional[float] = None


class Clearance(_Strict):
    side: Optional[float] = None        # 양옆 각각
    left: Optional[float] = None        # 제품 정면에서 본 왼쪽. 명시하면 side보다 우선한다
    right: Optional[float] = None       # 제품 정면에서 본 오른쪽
    side_total: Optional[float] = None  # 한쪽에만 두어도 되는 옆 여유 (정수기: "옆 쪽으로 100mm"). 폭에 한 번만 더한다
    top: Optional[float] = None
    back: Optional[float] = None

    def lateral(self, side: Literal["left", "right"]) -> Optional[float]:
        value = getattr(self, side)
        return self.side if value is None else value


class CmfOption(_Strict):
    color: Optional[str] = None  # LGE.COM 스펙 표에 색상 표기가 없으면 null
    material: Optional[str] = None
    finish: Optional[str] = None
    hex_approx: Optional[str] = None


class Product(_Strict):
    sku: str
    name: str
    category: str
    zone_fit: list[str]
    install_type: Literal["built_in", "built_in_look", "freestanding"]
    product_dims_mm: Dims = Field(default_factory=Dims)
    required_space_mm: Dims = Field(default_factory=Dims)
    clearance_mm: Clearance = Field(default_factory=Clearance)
    door_swing_mm: Optional[float] = None
    cutout_mm: Dims = Field(default_factory=Dims)  # 상판 타공 치수 (쿡탑 등)
    spec_notes: list[str] = Field(default_factory=list)  # 출처 문구 요약 (어떤 값을 어디서 가져왔는지)
    # LGE.COM 스펙 표의 옵션 값 (종류·도어 수·용량·화면 크기 등). 단계별 필터에 쓴다. 표에 없으면 키를 넣지 않는다.
    options: dict[str, Union[str, float]] = Field(default_factory=dict)
    cmf_options: list[CmfOption] = Field(default_factory=list)
    source_url: Optional[str]
    source_checked_at: Optional[str]
    # LGE.COM 제품 페이지의 판매 상태: ACTIVE(판매중) · SOLD_OUT(일시품절) · NOT_FOR_SALE(비매품) · DISCONTINUED(단종). 확인 못 했으면 null
    sale_status: Optional[Literal["ACTIVE", "SOLD_OUT", "NOT_FOR_SALE", "DISCONTINUED"]] = None
    sale_checked_at: Optional[str] = None
    # LGE.COM 제품 페이지의 판매가(원, 회원 로그인 전 화면에 보이는 값). 못 읽었으면 null. 자주 바뀌니 확인한 날을 같이 적는다
    price_krw: Optional[int] = None
    price_checked_at: Optional[str] = None
    # LGE.COM 스펙 표의 에너지 소비효율등급(1~5). 등급이 없는 제품(해당없음·등급 외)이거나 확인 못 했으면 null
    energy_grade: Optional[Literal[1, 2, 3, 4, 5]] = None
    # 등급이 둘인 제품: 에어컨 {"냉방": 1, "난방": 3}, 워시타워 {"세탁": 1, "건조": 3}. 이때 energy_grade는 null
    energy_parts: dict[str, Literal[1, 2, 3, 4, 5]] = Field(default_factory=dict)
    energy_checked_at: Optional[str] = None
    # 정수기 설치 형태(데스크·스탠드·빌트인)와 설치가이드의 현장 치수(mm). 키는 docs/specs/catalog.md
    install_form: Optional[str] = None
    install_mm: dict[str, float] = Field(default_factory=dict)
    needs_drain: Optional[bool] = None  # 배수 호스 연결이 꼭 필요한지. 가이드에 없으면 null
    model_3d: Optional[str] = None
    demo_only: bool = False  # True면 LGE.COM 값이 아닌 시연·테스트용 가상 데이터
    # 화면에 내놓는 모델인지. 카탈로그 파일에는 없고, 불러올 때 data/catalog/lineup.json을 보고 정한다 (core.service.Catalog)
    listed: bool = True
    withdrawn: bool = False  # 결함이 나와 내놓지 않는 모델 (lineup.json의 withdrawn). 조회에도 안 나오고, 저장된 집에서만 열린다
    lineup_family: Optional[str] = None  # 전달받은 묶음의 제품군. 같은 제품군은 목록에서 한 줄로 묶는다
    lineup_note: Optional[str] = None  # 색이 같은데 구성이 다른 모델을 가르는 말 (예: 상단 글라이드 레일 있음)

    @property
    def purchase_eligible(self) -> bool:
        return self.options.get("purchase_eligible") not in ("false", "0", 0, False)

    @property
    def on_sale(self) -> bool:
        """목록·추천에 나와도 되는 제품: 내놓는 모델이고 LGE.COM에서 지금 파는 것 (가상 데이터는 늘 나온다)."""
        return not self.withdrawn and self.purchase_eligible and (self.demo_only or (self.listed and self.sale_status in ("ACTIVE", "SOLD_OUT")))
