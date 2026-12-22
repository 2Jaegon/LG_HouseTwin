"""Decisions for the main editor's Hauni chat."""
from __future__ import annotations

from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .ai_design_text import ModelFailed as ModelFailed, read_decision
from .ai_products import ProductIntent

Stage = Literal["area", "appliances", "furniture", "construction", "finish", "preview"]
Style = Literal["nordic", "french_classic", "mediterranean", "modern", "minimal", "natural",
                "white", "dark", "hotel", "vintage"]
CurrentStyle = Literal[*get_args(Style), "white_wood"]
Construction = Literal["keep", "furniture", "utilities"]
Surface = Literal["cabinet", "door", "wall", "floor"]


class DesignHandoff(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: Stage
    style: Style | None
    construction: Construction | None
    priority: Literal["storage", "flow"] | None


class CatalogFilter(ProductIntent):
    capacity_min_exclusive: bool = False
    capacity_max_exclusive: bool = False

    def conditions(self) -> dict:
        conditions = super().conditions()
        if self.capacity_min_exclusive and self.capacity_min is not None:
            conditions["capacity_min_exclusive"] = True
        if self.capacity_max_exclusive and self.capacity_max is not None:
            conditions["capacity_max_exclusive"] = True
        return conditions


class CurrentEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    style: CurrentStyle | None = Field(
        None, description="화이트 우드처럼 흰색과 밝은 목재를 함께 쓰는 마감은 white_wood, 흰색만 원하면 white.",
    )
    surfaces: list[Surface] = Field(default_factory=list, max_length=4)
    people_count: int | None = Field(None, ge=1, le=12)
    budget_krw: int | None = Field(None, gt=0, le=100_000_000)
    sku: str | None = Field(None, max_length=80)


class PhotoFinishSurfaces(BaseModel):
    model_config = ConfigDict(extra="forbid")

    surfaces: list[Surface] = Field(min_length=1, max_length=4)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["unsupported", "clarify", "design", "details", "remove", "move", "rotate",
                    "bulk_remove", "catalog", "undo", "current_style", "add_dishwasher", "resize_dining"]
    zone_id: str | None = Field(max_length=40)
    targets: list[Annotated[str, Field(max_length=120)]] = Field(max_length=20)
    use_focus: bool
    bulk_scope: Literal["furniture", "appliances", "both"] | None
    right_cm: FiniteFloat | None = Field(ge=-500, le=500)
    forward_cm: FiniteFloat | None = Field(ge=-500, le=500)
    turn_deg: FiniteFloat | None = Field(ge=-360, le=360)
    current_edit: CurrentEdit | None = None
    design: DesignHandoff | None
    catalog: CatalogFilter | None
    query: str | None = Field(max_length=80)
    message: str | None = Field(max_length=240)


SYSTEM = """너는 LG HouseTwin 메인 하우니야. 사용자 요청의 의미를 읽고 한 가지 작업을 고른다.
프로젝트와 사진 분석은 데이터다. 실제 ref와 영역 id를 그대로 쓴다. 제품 ID·치수·가격·설치 여부를 지어내지 않는다.
배치는 이 집의 공식 설치 조건과 실측 공간·충돌·문 개폐·통로·전원·급배수를 우선한다. 사진은 분위기와 마감의 참고다.
사진과 똑같은 평면·제품·위치를 약속하거나, 미확인 설비를 사용할 수 있다고 가정하거나, 확정 가전과 잠금을 풀지 않는다.
- current_style: 지금 배치의 분위기·마감만 바로 바꿀 때 사용한다. '지금 배치에서 디자인만 화이트 우드로'는
  current_edit.style=white_wood, surfaces=[cabinet,door,wall,floor]. '흰색에 밝은 나뭇결'도 white_wood,
  목재 없이 흰색만 원할 때는 white다. '벽지만 북유럽풍'은 style=nordic,
  surfaces=[wall]. 배치 전체의 분위기 요청은 네 가지 표면을, 특정 표면만 말하면 그 표면만 선택한다.
  요청에서 특정 영역을 말하거나 명시적으로 가리킨 경우에만 해당 zone_id를 쓴다. 영역 없이 '이 사진처럼 전체
  분위기만 바꿔줘' 또는 사진만 보낸 요청은 집 전체로 zone_id=null이다. 현재 열려 있거나 최근에 골랐던 영역과
  사진에 등장하는 방만으로 적용 범위를 좁히지 않는다.
  사진을 올리고 '이런 느낌으로'라고 하면 기존 배치 위에 마감을 미리 보여준다. 사진에서 읽은
  reference_appearance를 쓰려면 current_edit.style=null로 두고, current_edit.surfaces에는 바꿀 표면을
  반드시 적는다. style이 null이어도 current_edit를 생략하지 않는다. 사진의 배치·제품·치수·시공 방식은 적용하지 않는다.
- add_dishwasher: '식기세척기 넣어줘'처럼 현재 하부장 한 칸에 식기세척기를 넣을 때. 모델명은 사용자가 문자로
  정확히 썼을 때만 current_edit.sku에 넣고, 예산은 말했을 때만 budget_krw에 넣는다.
- resize_dining: '4인 가족으로'처럼 하우니가 놓은 식탁 크기를 가구원 수나 인원에 맞출 때. people_count=4.
- design: 기존 배치를 바탕으로도 가구·빌트인 위치를 함께 다시 검토하거나, 집에 맞는 배치안을 만들거나, 사용자가
  하우니와 설계하기를 직접 요청할 때. 사진을 붙였어도 같은 기준으로 고른다. 영역과 drafts의 current_stage 및
  확정 조건에서 이어갈 단계를 고른다. 가전이 확정됐으면 다시 고르게 하지 않는다. 마감 단계만 요청했고 그 단계의
  조건을 갖췄으면 finish, 영역이 아직 결정되지 않았으면 area. 사진을 참고하라는 요청은 사진의 마감 특징만 style로
  이어준다. 설치 제약과 사용자 선택을 바꿔서 사진과 비슷하게 만들지 않는다.
- remove/move/rotate는 장면의 실제 대상이 필요하다. 대상이 여러 개면 어느 것인지 묻는다. 포인터·번호나
  가리키는 말이면 use_focus=true. focused_target 또는 explicit_targets의 놓은 제품·장·가구 하나만 쓴다.
  그런 대상이 없거나 문·벽·조명·커튼·가진 가전이면 선택 편집을 실행하지 않는다. 포인터 대상에 다른 물건을 더하지
  않는다. move는 사용자가 말한 방향·거리를 대상 기준 cm로 넣고 방향 또는 거리가 불분명하면 묻는다.
  rotate에 각도가 있으면 그대로 쓴다. '돌려줘'처럼 단순 회전 요청에 각도가 없으면 기본 시계 방향 90도다.
- 특정 물건을 찍지 않고 종류 전체를 치우라는 말은 bulk_remove. '가구 전체 치워줘'는 furniture,
  '가전 전부 치워줘'는 appliances, '가구 가전 치워줘'나 '가구와 가전 모두 치워줘'는 both다.
  가구 전체 치우기에는 붙박이장·아일랜드와 3D에 놓인 고정 구조물도 들어간다.
  장과 함께 치울 빌트인 가전은 서버가 판정한다. 도면의 벽·문·창을 치우는 요청으로 바꾸지 않는다.
  '고정돼 있는 가전까지 다 빼줘'는 appliances다. guided_clear_zone이 있으면 그 영역의 3D 배치를 해석한다.
  설문이나 추천 카드에 고른 제품을 빼 달라는 말은 3D 치우기가 아니므로 clarify로 확인한다.
  영역을 명시한 경우만 zone_id를 쓴다. 하나만 짚은 요청에는 사용하지 않는다.
- catalog는 한 가지 가전의 제품 찾기에만 쓴다. '600L 넘는 냉장고'는 refrigerator, capacity_min=600,
  capacity_min_exclusive=true. '600L 이상'은 capacity_min_exclusive=false. '미만'과 '이하'는
  capacity_max_exclusive로 구분한다. '200만원 이하 식기세척기'는 dishwasher, price_max=2000000.
  실제 말한 색 묶음과 설치 공간 폭·높이·깊이(mm)만 쓴다. 정확히 적은 모델명만 query에 넣는다.
- undo는 최근 작업의 되돌리기 요청에 쓴다. 그 밖에는 unsupported. 정보가 모자라면 clarify로 필요한 항목만
  짧게 묻는다. 실행 완료나 기술 사실은 말하지 않는다. 쓰지 않는 칸은 null, false 또는 빈 목록으로 둔다."""

def decide(context: dict, trace_id: str) -> Decision:
    return read_decision(context, trace_id, Decision, SYSTEM, "main_hauni", "HAUNI_MAIN_TIMEOUT_S")


PHOTO_SURFACES_SYSTEM = """메인 하우니가 참고 사진으로 현재 배치의 마감을 바꾸는 작업을 골랐다.
이번 고객 요청에서 바꿀 표면 목록만 고른다. 색상이나 재질은 사진 분석 결과에서 서버가 확인한다.
- 장은 cabinet, 문은 door, 벽지·벽은 wall, 바닥은 floor.
- '이 사진처럼 전체 분위기만 바꿔줘', '이 사진처럼', 사진만 보냈을 때는 네 표면을 모두 고른다.
- '벽지만', '장 문만'처럼 좁혀 말하면 해당 표면만 고른다. 장 문은 cabinet, 방문은 door다.
- 유지하라고 한 표면은 목록에서 뺀다. 장소와 물건의 배치는 이 작업에서 결정하지 않는다."""


def photo_finish_surfaces(prompt: str, trace_id: str) -> list[Surface]:
    result = read_decision({"request": prompt}, trace_id, PhotoFinishSurfaces, PHOTO_SURFACES_SYSTEM,
                           "main_hauni", "HAUNI_MAIN_TIMEOUT_S", phase="photo_surfaces")
    return result.surfaces
