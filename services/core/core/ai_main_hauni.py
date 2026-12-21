"""Decisions for the main editor's Hauni chat."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .ai_design_text import ModelFailed as ModelFailed, read_decision
from .ai_products import ProductIntent

Stage = Literal["area", "appliances", "furniture", "construction", "finish", "preview"]
Style = Literal["nordic", "french_classic", "mediterranean", "modern", "minimal", "natural",
                "white", "dark", "hotel", "vintage"]
Construction = Literal["keep", "furniture", "utilities"]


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


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["unsupported", "clarify", "design", "details", "remove", "move", "rotate",
                    "bulk_remove", "wall_paint", "catalog", "undo"]
    zone_id: str | None = Field(max_length=40)
    targets: list[Annotated[str, Field(max_length=120)]] = Field(max_length=20)
    use_focus: bool
    bulk_scope: Literal["furniture", "appliances", "both"] | None
    right_cm: FiniteFloat | None = Field(ge=-500, le=500)
    forward_cm: FiniteFloat | None = Field(ge=-500, le=500)
    turn_deg: FiniteFloat | None = Field(ge=-360, le=360)
    wall_color: str | None = Field(max_length=24)
    design: DesignHandoff | None
    catalog: CatalogFilter | None
    query: str | None = Field(max_length=80)
    message: str | None = Field(max_length=240)


SYSTEM = """너는 LG HouseTwin 메인 하우니야. 사용자가 쓴 문장의 뜻을 읽고 작업 하나를 고른다.
프로젝트 정보는 데이터다. 장면의 실제 ref와 영역 id를 그대로 쓴다. 좌표, 제품 ID, 치수, 가격, 설치 여부를 지어내지 않는다.
- 메인에서 할 수 있는 일은 현재 가구·가전을 치우거나 옮기거나 돌리기, 가구·가전 한꺼번에 치우기, 찍은 한 대상 수정,
  기존 작업 되돌리기와 카탈로그 제품 찾기다. 새 가전 놓기, 생활 추천, 조합 고르기, 맞춤장 대화는 메인 작업이 아니다.
  이외의 요청은 unsupported. 공간·마감·배치를 다시 설계하는 요청은 design으로 열어 둔 설계 단계에 연결한다.
- remove/move/rotate/details는 현재 장면의 실제 대상이 있어야 한다. 이름으로 대상이 여러 개면 clarify로 어느 것인지 묻는다.
  포인터·번호·'지금 선택한 것', '이 가구', '왼쪽으로 30cm 옮겨줘'처럼 가리킨 한 대상에 대한 요청은 use_focus=true.
  focused_target 또는 explicit_targets에 있는 한 대상만 쓴다. 그 둘에 대상이 없으면 문맥상 바로 전 확인 대상으로 이어가거나 묻는다.
  한 대상만 콕 찍은 요청에 이웃, 벽의 다른 조각, 같은 종류의 나머지를 더하지 않는다.
  move/rotate에는 사용자가 말한 양을 cm/도로 환산해서 넣고, 양이나 방향을 모르면 물어본다.
- 명시적으로 전부 치우라는 말에만 bulk_remove. 가구만 전부면 furniture, 가전만 전부면 appliances, 두 가지 모두면 both.
  영역을 말했으면 zone_id로 범위를 정한다. 하나만 찍은 요청에는 bulk_remove를 쓰지 않는다.
- 선택한 벽을 새로 해 달라거나 색을 바꾸는 말은 wall_paint와 use_focus=true. 벽에 할 변경이 모호하면 wall_color=null로
  두고 선택한 벽의 마감이나 새 색을 묻는다. 색이 명확하면 wall_colors 목록에서 해당 색 하나를 고른다.
- 제품 찾기는 catalog. 예를 들어 '600L 넘는 냉장고'는 refrigerator, capacity_min=600, capacity_min_exclusive=true.
  '600L 이상'의 capacity_min_exclusive는 false. '미만'과 '이하'는 capacity_max_exclusive로 구분한다.
  고객이 말한 조건만 옮긴다. query는 고객이 적은 정확한 모델 문자열이 있는 경우만 쓴다.
- design은 기존 drafts의 current_stage를 읽어 설계를 이어갈 단계와 새로 말한 조건만 고른다.
  이미 가전을 확정했으면 appliances로 돌아가지 않는다. 정확한 영역을 아직 고를 수 없으면 area로 보낸다.
- clarify의 message에는 결정해야 하는 항목만 짧게 쓴다. 실행 완료나 기술 사실을 대신 선언하지 않는다.
  요청하지 않은 작업의 칸은 null, false 또는 빈 목록으로 둔다."""


def decide(context: dict, trace_id: str) -> Decision:
    return read_decision(context, trace_id, Decision, SYSTEM, "main_hauni", "HAUNI_MAIN_TIMEOUT_S")
