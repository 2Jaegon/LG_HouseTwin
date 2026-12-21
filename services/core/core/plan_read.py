"""도면 그림(PNG·JPG·WEBP·PDF)에서 벽·문·창 좌표를 읽는다.

그림을 읽는 일만 AI가 한다. 읽은 좌표를 다듬고 집 모양으로 만드는 계산은 worker/plan_room.py가 한다.
API 키는 서버 .env에만 둔다 (Claude > OpenAI > Gemini 순, STYLE_AI_PROVIDER로 고른다. ai_style.pick_provider).
"""
from __future__ import annotations

import base64
import hashlib
import io
import logging
import math
import os
import time
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from worker.plan_room import PlanBuiltinCandidate, PlanRead, PlanSpace, better_reading

from .ai_style import CHAT_PROVIDERS, GEMINI_MODEL, MODEL, OPENAI_MODEL, chat_client, openai_extra, pick_provider

log = logging.getLogger(__name__)
# 한 번만 기다린다. 시간 초과 뒤 다시 보내면 실패를 알리기까지 3분이 걸린다
TIMEOUT_S = float(os.getenv("PLAN_AI_TIMEOUT_S") or 120)
# medium은 치수 적힌 도면에서 90초를 넘겨 시간 초과가 났고, low는 20~56초에 같은 치수로 읽었다 (2026-12-02 PC 실측)
PLAN_OPENAI_EFFORT = os.getenv("PLAN_AI_OPENAI_EFFORT") or "low"
PLAN_OPENAI_MODEL = os.getenv("PLAN_AI_OPENAI_MODEL") or OPENAI_MODEL
PLAN_MODEL = os.getenv("PLAN_AI_MODEL") or MODEL
# 가벼운 모델이 치수 적힌 아파트 도면(19,860 mm)을 7초에 치수대로, 방 이름까지 읽었다. 무료 등급 큰 모델(3.8 flash·4 hydrogen)은
# 혼잡해서 120초 시간 초과가 잦았다 (2026-12-06 실측). 큰 모델을 고르면 혼잡할 때 ai_style.GeminiChat이 가벼운 모델로 다시 보낸다
PLAN_GEMINI_MODEL = os.getenv("PLAN_AI_GEMINI_MODEL") or GEMINI_MODEL
PLAN_GEMINI_EFFORT = os.getenv("PLAN_AI_GEMINI_EFFORT") or "low"
# 무료 Gemini는 혼잡하면 503을 자주 준다 (2026-12-07 실측: 4번 중 3번). 숫자 읽기가 503 한 번에 다음 길로 넘어가지 않게
# 이만큼 쉬고 한 번 더 묻는다. 시간 초과는 다시 묻지 않는다 (위 TIMEOUT_S)
BUSY_WAIT_S = float(os.getenv("PLAN_AI_BUSY_WAIT_S") or 3)
# 방 이름은 덤이 아니다: 못 읽으면 발코니를 몰라 바깥 턱이 천장까지 막히고 영역이 전부 '방 N'이 된다
# (젼집 도면, 2026-12-10 Gemini 503 두 번). 혼잡이면 3·6·9초 쉬며 네 번까지 묻는다
SPACE_TRIES = 4
NAMES_FAILED_NOTE = "방 이름을 읽지 못해 발코니·방 구분 없이 만들었어요. 발코니 바깥 턱이 천장까지 막혀 보일 수 있으니 잠시 뒤 도면으로 다시 만들어 주세요"

SYSTEM = """집 평면도 한 장을 보고 벽, 문, 창의 위치를 mm 좌표로 옮겨 적는다.

좌표
- 단위는 mm. x는 그림의 오른쪽, y는 그림의 아래쪽으로 커진다. 집의 왼쪽 위 바깥 모서리를 (0, 0) 근처에 둔다.
- 벽은 중심선의 양 끝점으로 적는다. 꺾이는 곳마다 벽을 나눈다. 이어지는 벽은 끝점 좌표가 정확히 같아야 한다.
- 바깥벽은 한 바퀴 돌아 닫히게 차례대로 먼저 적고(exterior=true), 그다음 방을 나누는 안쪽 벽을 적는다(exterior=false).
- 가구, 치수선, 글자, 발코니 난간은 벽이 아니다.

크기
- 도면에 적힌 치수 숫자를 그대로 쓴다(scale_from="dimensions"). 숫자가 벽마다 다 있지 않으면 적힌 숫자와 그림 비율로 나머지를 정한다.
- 치수가 하나도 없어도 멈추지 않는다. 방문(여닫이문의 문짝이나 열리는 호)이 하나라도 보이면 그 폭을 900 mm로 보고 그림 비율로 모든 좌표를 정한다(scale_from="door_width"). 어림값이어도 괜찮다.
- 치수도 없고 문도 전혀 보이지 않을 때만 scale_from="none"으로 하고 벽은 비운다.

문과 창
- door: 여닫이·미닫이 방문과 현관문. 열리는 호(부채꼴)가 그려져 있으면 문이다. 양개문(호 두 개가 가운데서 만나는 문)처럼 문짝이 벽 위 가는 선으로 그려져 있어도 창이 아니라 문이다.
- window: 벽에 난 창 (벽 위 가는 겹줄이나 흰 칸, 호가 없다).
- sliding_door: 방·거실에서 발코니로 나가는 바닥까지 내려오는 큰 유리문.
- balcony_window: 발코니 바깥쪽 벽에 난 큰 창. 방과 발코니 사이 벽에 창이 있고 그 바깥 발코니 벽에도 창이 있으면 바깥쪽 창이 balcony_window다.
- wall은 그 문·창이 있는 벽이 walls 목록에서 몇 번째인지(0부터), offset_mm는 그 벽의 (x1, y1) 끝에서 문·창이 시작하는 곳까지의 거리다.

붙박이장
- '붙박이장' 또는 '붙박이 장' 글자는 builtins에 따로 적는다. 일반 수납장·옷장·드레스룸을 붙박이장으로 바꾸지 않는다.
- outline_mm은 장 자체 외곽 네 꼭짓점, frontline_mm은 문 전면선 양 끝점이다. 벽과 같은 mm 좌표로 보이는 선만 옮긴다.
- walls와 정확히 같은 원점·축척을 사용한다. 글자 위치가 아니라 장 윤곽의 실제 모서리를 따른다.
  벽에 붙은 장의 뒤쪽은 벽 중심선이 아니라 실내 쪽 벽면이다. 벽 두께 안에 장을 놓거나 좌표를 임의로 평행이동하지 않는다.
- 글자만 있으면 anchor_mm에 글자 위치만 적고 outline_mm·frontline_mm은 비운다. 방이나 벽 전체 크기로 채우지 않는다.
- height_mm은 높이로 명시된 숫자만, door_count는 보이는 문짝 수만 적고 모르면 null. 낮은 장이라고 명시되어야 low=true다.
- 붙박이장 때문에 벽·문·창을 추가하거나 지우지 않는다. 장 외곽과 문 전면선은 건축 벽이 아니다.

평면도가 아니거나 너무 흐려서 벽을 알아볼 수 없으면 readable=false로 하고 reason에 한국어 한 문장으로 이유를 쓴다.
벽이 많아 복잡하거나 일부 위치·치수가 또렷하지 않은 것만으로는 readable=false로 하지 않는다. 보이는 대로 어림해서 끝까지 적는다. 길이는 나중에 실제로 재서 바로잡는다."""
# 치수가 없을 때 "문 폭으로 어림해도 되냐"고 되물으면 한 번 더 물어야 해서 시간이 두 배가 된다. 처음부터 된다고 말해 둔다
ASK = "이 도면의 벽, 문, 창을 옮겨 적어 주세요. 치수가 없으면 문 폭을 900 mm로 어림해서, 되묻지 말고 끝까지 적어 주세요."
GO_ON = "네, 정확하지 않아도 괜찮아요. 복잡하거나 흐린 곳은 보이는 대로 대략 어림하고, 치수가 없으면 문 폭을 900 mm로 잡아서 그대로 옮겨 적어 주세요. 다시 묻지 말고 끝까지 적어 주세요."
# 이런 말로 손을 놓으면 어림해도 된다고 답하고 한 번 더 받는다. "평면도가 아니다"·"흐리다"는 다시 묻지 않는다
_SCALE_WORDS = ("치수", "스케일", "축척", "문 폭", "900", "mm", "크기", "가정", "어림", "복잡", "명확", "정확", "어렵", "좌표")
# 평면도가 아니거나 흐리거나 너무 작다는 말이 같이 있으면 다시 묻지 않는다 (어림해도 된다고 하면 없는 벽을 지어낸다)
_NOT_PLAN_WORDS = ("아닌", "아니", "사진", "흐려", "흐릿", "흐린", "작아", "해상도", "알아볼 수 없", "볼 수 없")


DIM_SYSTEM = """집 평면도 둘레의 치수선에 적힌 숫자만 옮겨 적는다. 벽이나 방은 적지 않는다.

- 변(top·bottom·left·right)마다, 집에 가장 가까운 치수 줄부터 바깥 줄 차례로 적는다. 전체 길이 한 칸짜리 줄도 한 줄이다.
- 한 줄 안에서는 위·아래 줄은 왼쪽→오른쪽, 왼쪽·오른쪽 줄은 위→아래 차례로 적는다.
- 숫자는 쉼표만 빼고 적힌 그대로 적는다 (5,970 → 5970, 5.97 → 5.97). 단위를 바꾸거나, 고치거나, 더해서 맞추지 않는다.
- 방 안에 적힌 치수, 면적(㎡·평), 방 이름은 적지 않는다.
- 치수선이 없는 변은 빼고, 하나도 없으면 sides를 비운다."""
DIM_ASK = "이 도면 둘레 치수선의 숫자를 변마다 줄마다 옮겨 적어 주세요."
DIM_MIN_SIDE = 1600   # 숫자 글자가 작은 도면은 키워서 보낸다 (집도면은 593 px, 숫자 높이 7 px)


class DimSide(BaseModel):
    side: Literal["top", "bottom", "left", "right"]
    rows: list[list[float]] = Field(description="집에 가까운 줄부터. 줄마다 적힌 숫자 그대로 차례대로")


class DimRead(BaseModel):
    sides: list[DimSide] = Field(default_factory=list)

    def values(self) -> dict[str, list[list[float]]]:
        out: dict[str, list[list[float]]] = {}
        for s in self.sides:
            out.setdefault(s.side, []).extend([[float(v) for v in row if v > 0] for row in s.rows if row])
        return out


ROW_SYSTEM = """집 평면도의 치수선을 한 줄씩 잘라 낸 그림들이다. 그림마다 빨갛게 칠한 치수선이 하나 있다.
그림마다 빨간 선에 딸린 치수 숫자만 왼쪽에서 오른쪽 차례로 옮겨 적는다.
- 숫자는 쉼표만 빼고 적힌 그대로 적는다 (5,970 → 5970, 5.97 → 5.97). 단위를 바꾸거나, 고치거나, 더해서 맞추지 않는다.
- 회색 선에 딸린 숫자, 잘려서 반만 보이는 글자, 방 이름, 면적은 적지 않는다.
- 숫자가 안 보이면 그 그림의 values를 비운다. 그림 번호(row)는 그림 앞에 적힌 번호를 그대로 쓴다."""
ROW_ASK = "그림마다 빨간 선의 치수 숫자를 왼쪽부터 차례로 옮겨 적어 주세요."


class RowNums(BaseModel):
    row: int = Field(description="그림 번호 (1부터)")
    values: list[float] = Field(default_factory=list, description="빨간 선의 숫자 적힌 그대로, 왼쪽→오른쪽 차례")


class RowRead(BaseModel):
    rows: list[RowNums] = Field(default_factory=list)


SPACE_SYSTEM = """집 평면도에서 방 하나씩 잘라 낸 그림들이다. 그림마다 빨간 테두리 안이 그 칸이다(칸 밖은 흐리게 했다).
그림 번호마다 빨간 테두리 안에 적힌 방 이름을 옮겨 적는다. 그림 하나에 한 줄씩, 모든 그림을 적는다.

- names: 빨간 테두리 안에 적힌 방 이름 글자를 적힌 그대로 (예: 침실, 거실, 주방 및 식당, 드레스룸, 발코니, 현관).
  한 칸에 이름이 둘 이상 적혀 있으면 위에 적힌 것부터(같은 높이면 왼쪽부터) 차례로 다 적는다. 흐린 칸 밖 글자는 적지 않는다.
- 글자가 없으면 그려진 것으로 알 수 있을 때만 적는다 (변기·욕조·세면대 → 욕실, 계단 → 계단실, X 친 네모 → 엘리베이터).
  모르면 비운다. 숫자 치수, 면적은 적지 않는다.
- '붙박이장'·'붙박이 장'은 방 이름이 아니다. names 대신 builtins에 장마다 따로 적는다. 일반 수납장·옷장·드레스룸을 바꾸지 않는다.
- builtins의 outline은 장 자체 외곽 네 꼭짓점, frontline은 그 장 문 전면선 양 끝점, anchor는 글자 위치다.
  좌표는 각 잘린 그림의 왼쪽 위 (0,0), 오른쪽 아래 (1,1)이다. 빨간 칸 테두리나 방 벽을 장 외곽으로 대신 쓰지 않는다.
- 글자만 보이면 anchor와 label만 적고 outline·frontline은 비운다. 빠진 선이나 깊이를 추정하지 않는다.
- height_mm은 높이로 명시된 숫자만, door_count는 보이는 문짝 수만 적고 모르면 null. 낮은 장이라고 명시되어야 low=true다."""
SPACE_ASK = "그림마다 빨간 테두리 안에 적힌 방 이름을 옮겨 적어 주세요. n은 그림 번호입니다."
CROP_MIN_SIDE = 320


class SpaceBuiltin(BaseModel):
    label: str = "붙박이장"
    outline: list[tuple[float, float]] = Field(default_factory=list)
    frontline: list[tuple[float, float]] = Field(default_factory=list)
    anchor: tuple[float, float] | None = None
    height_mm: float | None = None
    door_count: int | None = None
    low: bool = False


class SpaceCell(BaseModel):
    n: int
    names: list[str] = Field(default_factory=list)
    builtins: list[SpaceBuiltin] = Field(default_factory=list)


class SpaceRead(BaseModel):
    cells: list[SpaceCell] = Field(default_factory=list)


NORTH_SYSTEM = """집 평면도에 그려진 방위표(나침반)만 찾는다. 벽이나 방은 보지 않는다.

- 방위표는 'N' 글자(또는 '북')가 붙은 화살표나 나침반 기호다. 그런 기호가 또렷하게 보일 때만 has_compass=true로 한다.
- 화살표가 가리키는 북쪽이 그림 위쪽에서 시계 방향으로 몇 도인지 north_deg에 적는다 (위쪽 0, 오른쪽 90, 아래쪽 180, 왼쪽 270).
- 방위표가 없거나, 'N' 없는 화살표·치수선·문 호뿐이면 has_compass=false, north_deg=0으로 한다. 집 모양이나 창 위치로 짐작하지 않는다."""
NORTH_ASK = "이 도면에 방위표(N 화살표)가 있나요? 있으면 북쪽이 그림 위쪽에서 시계 방향으로 몇 도인지 적어 주세요."


class NorthRead(BaseModel):
    has_compass: bool = Field(description="N 글자가 붙은 방위표가 또렷하게 보이면 true")
    north_deg: float = Field(0, description="그림 위쪽에서 북쪽까지 시계 방향 각도 (방위표가 없으면 0)")


def _ask_north(client, provider: str, part: dict) -> tuple[float | None, bool]:
    """(북쪽 각도 또는 None, 물어봤는지). 실패하면 (None, False): 도면은 그대로 만들고 다음에 다시 묻는다"""
    try:
        got = _ask(client, provider, NORTH_SYSTEM, [part, {"type": "text", "text": NORTH_ASK}], schema=NorthRead)
    except Exception as e:  # noqa: BLE001 - 방위표는 덤이다
        log.warning("도면 방위표 읽기 실패 (%s): %s", provider, e)
        return None, False
    if not isinstance(got, NorthRead) or not got.has_compass or not math.isfinite(got.north_deg):
        return None, True
    return round(got.north_deg % 360, 1) % 360, True


def read_north(data: bytes, content_type: str, filename: str = "floorplan", client=None, provider: str | None = None) -> tuple[float | None, bool]:
    """도면 방위표만 묻는다 (방위표를 묻기 전에 읽어 둔 캐시용). 키가 없으면 (None, False)"""
    provider = provider or pick_provider()
    if provider is None:
        return None, False
    try:
        client = client or _new_client(provider)
    except Exception as e:  # noqa: BLE001
        log.warning("도면 방위표 읽기 준비 실패 (%s): %s", provider, e)
        return None, False
    return _ask_north(client, provider, _image_parts(data, content_type, filename, provider)[0])


class PlanReadError(Exception):
    """도면을 읽지 못한 이유를 사용자에게 그대로 보여 준다."""


def _image_parts(data: bytes, content_type: str, filename: str, provider: str) -> list[dict]:
    b64 = base64.standard_b64encode(data).decode()
    pdf = content_type == "application/pdf"
    if provider == "gemini":  # Gemini 호환 주소는 PDF도 data URL로 받는다
        part = {"type": "image_url", "image_url": {"url": f"data:{content_type};base64,{b64}"}}
    elif provider == "openai":
        part = ({"type": "file", "file": {"filename": filename, "file_data": f"data:application/pdf;base64,{b64}"}} if pdf
                else {"type": "image_url", "image_url": {"url": f"data:{content_type};base64,{b64}", "detail": "high"}})
    else:
        part = {"type": "document" if pdf else "image", "source": {"type": "base64", "media_type": content_type, "data": b64}}
    return [part, {"type": "text", "text": ASK}]


REVIEW = """두 번째 그림은 방금 이 도면에서 옮겨 적은 결과를 다시 그린 것이다. 검은 선과 숫자는 벽과 그 번호, 파란 선은 창, 주황 선은 문이다. 아래 JSON이 그 결과다.
원래 도면과 하나씩 견줘 보고, 고친 전체 결과를 같은 형식으로 다시 적는다.
- 도면에는 있는데 빠진 벽(비스듬한 벽, 밖으로 튀어나온 부분 포함), 창, 문을 더한다. 바깥벽에 난 창은 하나도 빠뜨리지 않는다.
- 도면에 없는데 적힌 것은 뺀다. 위치나 길이가 눈에 띄게 다른 것은 고친다.
- 맞는 것은 좌표를 그대로 둔다. 좌표 원점과 크기 기준(scale_from)은 바꾸지 않는다.
- 벽을 더하거나 빼면 문과 창의 wall 번호를 새 목록 순서에 맞게 다시 매긴다.
- 보라색 윤곽은 붙박이장 외곽, 초록색 선은 그 장의 문 전면선, 갈색 십자는 윤곽 없이 읽힌 글자 위치다(b1, b2...).
  원본의 붙박이장 실제 윤곽·전면선과 하나씩 대조한다. 글자 위치를 외곽으로 삼지 않는다.
- 장과 벽은 반드시 같은 원점·축척이다. 장 뒤쪽이 벽 중심선이 아닌 실내면에 닿는지, 벽 안을 침범하지 않는지 확인한다.
  도면에 연결된 치수가 있으면 그 치수선 양 끝과 장 외곽을 함께 대조한다. 맞추기 위한 임의 평행이동은 하지 않는다.
- 붙박이장 글자만 있거나 모순을 고칠 근거가 부족하면 label·anchor_mm은 남기고 outline_mm·frontline_mm을 비워 확인 필요로 남긴다.
  없는 장·문짝·높이를 만들거나 일반 수납장·드레스룸을 붙박이장으로 바꾸지 않는다."""
SKETCH_PX = 1000
SKETCH_COLORS = {"door": (230, 126, 34), "window": (41, 128, 185), "sliding_door": (41, 128, 185), "balcony_window": (41, 128, 185)}


def plan_sketch(plan: PlanRead) -> bytes:
    """읽은 벽·문·창을 다시 그린 그림(PNG). AI가 원래 도면과 견줘 볼 수 있게 벽 번호를 적는다."""
    from PIL import Image, ImageDraw

    xs = [v for w in plan.walls for v in (w.x1, w.x2)]
    ys = [v for w in plan.walls for v in (w.y1, w.y2)]
    x0, y0, span = min(xs), min(ys), max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    k, pad = (SKETCH_PX - 120) / span, 60

    def px(x: float, y: float) -> tuple[float, float]:
        return (x - x0) * k + pad, (y - y0) * k + pad

    im = Image.new("RGB", (int((max(xs) - x0) * k) + 2 * pad, int((max(ys) - y0) * k) + 2 * pad), "white")
    d = ImageDraw.Draw(im)
    for w in plan.walls:
        d.line([px(w.x1, w.y1), px(w.x2, w.y2)], fill=(20, 20, 20), width=7 if w.exterior else 4)
    for o in plan.openings:
        if not 0 <= o.wall < len(plan.walls):
            continue
        w = plan.walls[o.wall]
        L = ((w.x2 - w.x1) ** 2 + (w.y2 - w.y1) ** 2) ** 0.5 or 1.0
        ux, uy = (w.x2 - w.x1) / L, (w.y2 - w.y1) / L
        a, b = o.offset_mm, o.offset_mm + o.width_mm
        d.line([px(w.x1 + ux * a, w.y1 + uy * a), px(w.x1 + ux * b, w.y1 + uy * b)], fill=SKETCH_COLORS[o.type], width=11)
    from worker.plan_builtins import is_builtin_label

    for i, c in enumerate(plan.builtins, 1):
        if not is_builtin_label(c.label):
            continue
        outline = c.outline_mm if all(math.isfinite(v) for p in c.outline_mm for v in p) else []
        front = c.frontline_mm if all(math.isfinite(v) for p in c.frontline_mm for v in p) else []
        if len(outline) >= 3:
            d.line([px(*p) for p in outline + outline[:1]], fill=(125, 60, 152), width=3)
        if len(front) == 2:
            d.line([px(*p) for p in front], fill=(0, 128, 90), width=6)
        at = c.anchor_mm or (outline[0] if outline else None)
        if at is not None and all(math.isfinite(v) for v in at):
            x, y = px(*at)
            if not outline and not front:
                d.line([(x - 7, y), (x + 7, y)], fill=(160, 110, 0), width=3)
                d.line([(x, y - 7), (x, y + 7)], fill=(160, 110, 0), width=3)
            d.text((x + 9, y + 3), f"b{i}" + (" ?" if not outline else ""), fill=(160, 110, 0))
    for i, w in enumerate(plan.walls):
        cx, cy = px((w.x1 + w.x2) / 2, (w.y1 + w.y2) / 2)
        d.rectangle([cx - 11, cy - 8, cx + 11, cy + 8], fill="white")
        d.text((cx, cy), str(i), fill=(200, 0, 0), anchor="mm")
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def _busy(e: Exception) -> bool:
    """혼잡·요청 한도(429·5xx). 시간 초과·연결 끊김은 아니다"""
    code = getattr(e, "status_code", None)
    return code == 429 or (isinstance(code, int) and code >= 500)


def _ask(client, provider: str, system: str, content: list[dict], schema=PlanRead, tries: int = 2):
    for i in range(1, tries):
        try:
            return _ask_once(client, provider, system, content, schema)
        except Exception as e:
            if not _busy(e):
                raise
            log.warning("도면 읽기 AI 혼잡, %.0f초 뒤 한 번 더 (%s): %s", BUSY_WAIT_S * i, provider, e)
            time.sleep(BUSY_WAIT_S * i)
    return _ask_once(client, provider, system, content, schema)


def _ask_once(client, provider: str, system: str, content: list[dict], schema=PlanRead):
    if provider in CHAT_PROVIDERS:
        if provider == "gemini":
            model, extra = PLAN_GEMINI_MODEL, {"reasoning_effort": PLAN_GEMINI_EFFORT}
        else:
            model = PLAN_OPENAI_MODEL
            extra = {"reasoning_effort": PLAN_OPENAI_EFFORT} if openai_extra(PLAN_OPENAI_MODEL) else {}
        r = client.chat.completions.parse(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
            response_format=schema,
            **extra,
        )
        msg = r.choices[0].message
        return None if getattr(msg, "refusal", None) else msg.parsed
    r = client.beta.messages.parse(
        model=PLAN_MODEL, max_tokens=8000, system=system,
        messages=[{"role": "user", "content": content}], output_format=schema,
    )
    return None if r.stop_reason == "refusal" else getattr(r, "parsed_output", None)


def _review(client, provider: str, plan_parts: list[dict], first: PlanRead) -> PlanRead:
    """읽은 결과를 그림으로 다시 그려 도면과 같이 보여 주고 고친 결과를 받는다. 받아들일지는 코드가 정한다."""
    try:
        sketch = _image_parts(plan_sketch(first), "image/png", "sketch.png", provider)[0]
        text = {"type": "text", "text": REVIEW + "\n\n" + first.model_dump_json()}
        second = _ask(client, provider, SYSTEM, [plan_parts[0], sketch, text])
    except Exception as e:  # noqa: BLE001 - 다시 보기는 덤이다: 실패하면 처음 읽은 것을 그대로 쓴다
        log.warning("도면 다시 보기 실패 (%s): %s", provider, e)
        return first
    return better_reading(first, second)


MIN_PIXEL_WALLS = 4
SIZE_SHAPE_TOL = 0.1   # AI가 읽은 집 크기의 가로·세로 축척이 그림과 이만큼 넘게 다르면 그 크기를 쓰지 않는다


def _enlarge(img) -> bytes:
    from PIL import Image

    k = DIM_MIN_SIDE / max(img.size)
    if k > 1:
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    return _png(img)


def _png(img) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def _read_rows(img, chains, walls, filename: str, client, provider: str) -> dict[str, list[list[float]]] | None:
    """치수 줄마다 잘라 낸 그림(읽을 줄만 빨갛게)을 한 번에 보내 줄마다 숫자를 받는다. 어느 줄인지는 코드가 안다."""
    from worker.plan_ticks import row_crop, text_side

    sides = text_side(img, chains, walls)
    content: list[dict] = []
    for i, c in enumerate(chains):
        content.append({"type": "text", "text": f"그림 {i + 1}"})
        content.append(_image_parts(_png(row_crop(img, c, chains, walls, sides)), "image/png", filename, provider)[0])
    content.append({"type": "text", "text": ROW_ASK})
    got = _ask(client, provider, ROW_SYSTEM, content, schema=RowRead)
    if got is None:
        return None
    by_row = {r.row: [float(v) for v in r.values if v > 0] for r in got.rows}
    values: dict[str, list[list[float]]] = {}
    for i, c in enumerate(chains):
        vals = by_row.get(i + 1) or []
        if not vals:
            continue
        if c.side in ("left", "right"):  # 돌린 그림의 왼쪽→오른쪽은 원래 그림의 아래→위
            vals = vals[::-1]
        values.setdefault(c.side, []).append(vals)
    return values or None


def _fits(img, values, walls):
    from worker.plan_vector import vectorize

    if not values:
        return None
    res = vectorize(img, values, walls)
    if res is None:
        log.info("도면 치수 숫자가 그림 눈금과 맞지 않는다: %s", values)
    return res


NEAR_BEST = 0.9  # 벽에서 가장 먼 점의 이 비율까지는 같은 만큼 먼 것으로 본다


def _inner_point(poly: list) -> tuple[float, float]:
    """칸 안에서 벽과 가장 먼 점 (ㄱ자 칸은 무게중심이 칸 밖일 수 있다)"""
    from worker.rooms import _inside

    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    edges = list(zip(poly, poly[1:] + poly[:1]))

    def clear(x, y):
        best = float("inf")
        for (ax, ay), (bx, by) in edges:
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, ((ax + t * dx - x) ** 2 + (ay + t * dy - y) ** 2) ** 0.5)
        return best

    n = 24
    pts = [(min(xs) + (max(xs) - min(xs)) * (i + 0.5) / n, min(ys) + (max(ys) - min(ys)) * (j + 0.5) / n)
           for i in range(n) for j in range(n)]
    mid = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    far = {p: clear(*p) for p in pts if _inside(p, poly)}
    if not far:
        return mid
    # 긴 칸은 벽에서 똑같이 먼 점이 한 줄로 늘어선다. 그중 칸 가운데와 가장 가까운 점 (첫 점을 고르면 한쪽 끝으로 쏠린다)
    top = max(far.values()) * NEAR_BEST
    return min((p for p, c in far.items() if c >= top), key=lambda p: (p[0] - mid[0]) ** 2 + (p[1] - mid[1]) ** 2)


def _to_px(knots, mm: float) -> float:
    """눈금(px ↔ mm)을 거꾸로: mm → 그림 px. 눈금 밖은 가장 가까운 두 눈금으로 늘린다"""
    ks = sorted({(k.mm, k.px) for k in knots})
    if len(ks) < 2:
        return mm
    i = 1
    while i < len(ks) - 1 and ks[i][0] < mm:
        i += 1
    (m0, p0), (m1, p1) = ks[i - 1], ks[i]
    return p0 + (mm - m0) * (p1 - p0) / ((m1 - m0) or 1)


def space_crops(img, res, *, include_transforms=False):
    """벽으로 닫힌 칸마다 그 칸만 잘라 낸 그림(칸 테두리는 빨갛게, 칸 밖은 흐리게) → (그림 목록, 칸 안의 한 점 m 목록)"""
    from types import SimpleNamespace

    from PIL import Image, ImageDraw

    from worker.rooms import find_rooms

    walls = [SimpleNamespace(wall_id=f"w{i}", start=(w.x1 / 1000, w.y1 / 1000), end=(w.x2 / 1000, w.y2 / 1000))
             for i, w in enumerate(res.plan.walls)]
    cells, _ = find_rooms(walls)
    k = max(DIM_MIN_SIDE / max(img.size), 1.0)
    big = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS) if k > 1 else img
    px = lambda p: (_to_px(res.knots["x"], p[0] * 1000) * k, _to_px(res.knots["y"], p[1] * 1000) * k)  # noqa: E731
    crops, points, transforms = [], [], []
    for c in cells:
        poly = [px(p) for p in c["polygon"]]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        pad = max(12, round((max(xs) - min(xs) + max(ys) - min(ys)) * 0.08))
        box = (max(0, round(min(xs)) - pad), max(0, round(min(ys)) - pad),
               min(big.width, round(max(xs)) + pad), min(big.height, round(max(ys)) + pad))
        crop = big.crop(box).convert("RGB")
        mask = Image.new("L", crop.size, 0)
        ImageDraw.Draw(mask).polygon([(x - box[0], y - box[1]) for x, y in poly], fill=255)
        crop = Image.composite(crop, Image.blend(crop, Image.new("RGB", crop.size, "white"), 0.7), mask)
        ImageDraw.Draw(crop).line([(x - box[0], y - box[1]) for x, y in poly + poly[:1]], fill=(220, 0, 0), width=3)
        if max(crop.size) < CROP_MIN_SIDE:  # 작은 칸은 키워서 글자가 보이게
            f = CROP_MIN_SIDE / max(crop.size)
            crop = crop.resize((round(crop.width * f), round(crop.height * f)), Image.LANCZOS)
        crops.append(crop)
        points.append(_inner_point(c["polygon"]))
        transforms.append({"box": box, "scale": k})
    return (crops, points, transforms) if include_transforms else (crops, points)


def _px_mm(knots, value):
    ks = sorted({(k.px, k.mm) for k in knots})
    if len(ks) < 2:
        raise ValueError("붙박이장 좌표를 바꿀 눈금이 부족해요")
    i = 1
    while i < len(ks) - 1 and ks[i][0] < value:
        i += 1
    (p0, m0), (p1, m1) = ks[i - 1], ks[i]
    return m0 + (value - p0) * (m1 - m0) / ((p1 - p0) or 1)


def _crop_builtin(item, transform, res, fallback, image_size):
    """정규화 crop 좌표를 기존 도면 눈금으로 바꾼다. 눈금/좌표가 불명확하면 글자 후보만 남긴다."""
    box, scale = transform["box"], transform["scale"]

    def px(p):
        if not all(math.isfinite(v) and 0 <= v <= 1 for v in p):
            raise ValueError("그림 밖 좌표")
        return ((box[0] + p[0] * (box[2] - box[0])) / scale,
                (box[1] + p[1] * (box[3] - box[1])) / scale)

    def mm(p):
        x, y = px(p)
        axes = getattr(res, "axes", {})
        if "x" in axes and "y" in axes:
            return round(axes["x"].free(x, y <= image_size[1] / 2), 1), round(axes["y"].free(y, x <= image_size[0] / 2), 1)
        return round(_px_mm(res.knots["x"], x), 1), round(_px_mm(res.knots["y"], y), 1)

    anchor = tuple(v * 1000 for v in fallback)
    outline, front = [], []
    if item.anchor is not None:
        try:
            anchor = mm(item.anchor)
        except (ValueError, KeyError, IndexError, OverflowError):
            pass  # 글자 위치만 단위를 잘못 답해도 별도로 유효한 외곽 근거를 버리지 않는다.
    try:
        outline, front = [mm(p) for p in item.outline], [mm(p) for p in item.frontline]
    except (ValueError, KeyError, IndexError, OverflowError):
        outline, front = [], []
    return PlanBuiltinCandidate(label=item.label, outline_mm=outline, frontline_mm=front, anchor_mm=anchor,
                                height_mm=item.height_mm, door_count=item.door_count, low=item.low)


def _refine_builtin(candidate, img, res):
    """AI의 후보 위치를 기존 픽셀 선으로 확인한다. 선이 모호하면 글자 후보만 남긴다."""
    from worker.plan_builtins import pixel_outline
    from worker.plan_pixels import find_walls

    if not candidate.outline_mm or not candidate.frontline_mm:
        return candidate
    knots = res.knots
    if any(len(knots.get(axis, [])) < 2 for axis in ("x", "y")):
        return candidate.model_copy(update={"outline_mm": [], "frontline_mm": []})
    # AI crop 결과는 벽에 맞춘 축으로 mm가 됐다. 검색 위치를 되돌릴 때도 그 축을 사용한다.
    axes = getattr(res, "axes", {})
    near = candidate.anchor_mm or candidate.outline_mm[0]
    near_px = (_to_px(knots["x"], near[0]), _to_px(knots["y"], near[1]))
    adjusted = {}
    for axis, lo in (("x", near_px[1] <= img.height / 2), ("y", near_px[0] <= img.width / 2)):
        if axis in axes:
            selected = axes[axis].sides[lo]
            adjusted[axis] = selected if len(selected) >= 3 else axes[axis].line
        else:
            adjusted[axis] = knots[axis]
    to_px = lambda p: (_to_px(adjusted["x"], p[0]), _to_px(adjusted["y"], p[1]))
    scales = [abs((ks[-1].mm - ks[0].mm) / (ks[-1].px - ks[0].px)) for ks in knots.values() if ks[-1].px != ks[0].px]

    def snap(axis, value):
        nearest = min(knots[axis], key=lambda k: abs(k.px - value))
        return nearest.px if abs(nearest.px - value) <= 2 else value

    result = pixel_outline(img, [to_px(p) for p in candidate.outline_mm], [to_px(p) for p in candidate.frontline_mm],
                           find_walls(img), sum(scales) / len(scales), snap=snap)
    if result is None:
        return candidate.model_copy(update={"outline_mm": [], "frontline_mm": [],
                                            "evidence": [*candidate.evidence, "pixel_outline_unverified"]})
    mm = lambda p: (round(_px_mm(knots["x"], p[0]), 1), round(_px_mm(knots["y"], p[1]), 1))
    return candidate.model_copy(update={"outline_mm": [mm(p) for p in result[0]],
                                        "frontline_mm": [mm(p) for p in result[1]],
                                        "evidence": [*candidate.evidence, "pixel_outline"]})


def _read_spaces(img, res, filename: str, client, provider: str, *, builtins=None) -> list[PlanSpace]:
    """벽으로 닫힌 칸마다 잘라 낸 그림을 한 번에 보내 그림마다 적힌 방 이름을 받는다. 어느 칸인지는 코드가 안다."""
    from worker.plan_builtins import is_builtin_label

    crops, points, transforms = space_crops(img, res, include_transforms=True)
    if not crops:
        return []
    content: list[dict] = []
    for i, c in enumerate(crops, 1):
        content.append({"type": "text", "text": f"그림 {i}"})
        content.append(_image_parts(_png(c), "image/png", filename, provider)[0])
    content.append({"type": "text", "text": SPACE_ASK})
    got = _ask(client, provider, SPACE_SYSTEM, content, schema=SpaceRead, tries=SPACE_TRIES)
    cells = getattr(got, "cells", None)  # 거절·빈 답이면 없다 (isinstance는 모듈을 다시 읽으면 어긋난다)
    if not cells:
        return []
    out = []
    for cell in cells:
        if not 1 <= cell.n <= len(points):
            continue
        x, y = points[cell.n - 1]
        names = [n.strip() for n in cell.names if n.strip() and not is_builtin_label(n)]
        if builtins is not None:
            items = [item for item in getattr(cell, "builtins", []) if is_builtin_label(item.label)]
            for item in items:
                candidate = _crop_builtin(item, transforms[cell.n - 1], res, (x, y), img.size)
                builtins.append(_refine_builtin(candidate, img, res))
            if not items and any(is_builtin_label(n) for n in cell.names):
                builtins.append(PlanBuiltinCandidate(anchor_mm=(round(x * 1000, 1), round(y * 1000, 1))))
        if names:
            out.append(PlanSpace(names=names, x_mm=round(x * 1000, 1), y_mm=round(y * 1000, 1)))
    return out


def _from_pixels(data: bytes, content_type: str, filename: str, client, provider: str, whole=None) -> PlanRead | None:
    """픽셀 계산이 낯선 그림(3D 조감도 등)에서 터져도 업로드를 실패시키지 않는다: 예전 방식으로 읽는다."""
    try:
        return _from_pixels_inner(data, content_type, filename, client, provider, whole)
    except Exception:  # noqa: BLE001 - 이 길은 덤이다. 안 되면 AI가 벽 좌표를 읽는 예전 길로
        log.exception("도면 픽셀 읽기 실패, 예전 방식으로 읽는다: %s", filename)
        return None


# 이 안내가 붙은 읽기의 dim_values는 도면에 적힌 숫자가 아니라 AI가 어림한 집 크기다 (도면 치수 대조에서 뺀다)
SIZE_ONLY_NOTE = "치수 숫자를 읽지 못해 집 전체 크기로만 맞췄어요. 칸마다 길이는 그림 비율이에요"


def _size_values(read: PlanRead | None, chains) -> dict[str, list[list[float]]] | None:
    """AI가 읽은 벽 좌표에서 집 전체 가로·세로만 빌려, 축마다 그림에서 가장 긴 치수선 하나에 건다.
    AI 크기와 그림 속 집 모양(가로:세로)이 다르면 쓰지 않는다 (다른 그림을 읽은 것)"""
    if read is None or not read.readable or not read.walls:
        return None
    xs = [v for w in read.walls for v in (w.x1, w.x2)]
    ys = [v for w in read.walls for v in (w.y1, w.y2)]
    size = {"x": max(xs) - min(xs), "y": max(ys) - min(ys)}
    out, mm_per_px = {}, {}
    for axis, sides in (("x", ("top", "bottom")), ("y", ("left", "right"))):
        c = max((c for c in chains if c.side in sides), key=lambda c: c.ticks[-1] - c.ticks[0], default=None)
        if c is None or size[axis] <= 0:
            continue
        out[c.side] = [[size[axis]]]
        mm_per_px[axis] = size[axis] / ((c.ticks[-1] - c.ticks[0]) or 1)
    if len(mm_per_px) == 2 and abs(mm_per_px["x"] - mm_per_px["y"]) / max(mm_per_px.values()) > SIZE_SHAPE_TOL:
        return None
    return out or None


def _from_pixels_inner(data: bytes, content_type: str, filename: str, client, provider: str, whole=None) -> PlanRead | None:
    """벽·눈금은 그림 픽셀에서 코드가 찾고, AI에게는 치수 숫자만 묻는다 (worker/plan_vector.py).

    먼저 치수 줄마다 잘라 묻고, 숫자가 그림 눈금과 안 맞으면 도면 전체를 보내 다시 묻는다.
    치수선이 안 보이거나, 그래도 안 맞거나, 그림을 열 수 없으면 None: 예전처럼 AI가 벽 좌표를 읽는다.
    """
    if os.getenv("PLAN_PIXELS") == "0" or content_type == "application/pdf":
        return None
    from PIL import Image

    from worker.plan_pixels import find_walls, straighten
    from worker.plan_ticks import find_chains

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        img = img.convert("RGB")
    except Exception:  # noqa: BLE001 - 열 수 없는 그림은 예전 길로
        return None
    img = straighten(img)   # 스캔·사진처럼 기운 도면은 바로 세운 그림에서 벽·눈금을 찾고 잘라 묻는다
    walls = find_walls(img)
    chains = find_chains(img, walls) if len(walls) >= MIN_PIXEL_WALLS else []
    if not chains:
        return None
    values = res = None
    try:
        values = _read_rows(img, chains, walls, filename, client, provider)
        res = _fits(img, values, walls)
    except Exception as e:  # noqa: BLE001 - 줄마다 읽기가 안 되면 도면 전체로 다시 묻는다
        log.warning("도면 치수 줄 읽기 실패 (%s): %s", provider, e)
    if res is None:
        try:
            part = _image_parts(_enlarge(img), "image/png", filename, provider)[0]
            dims = _ask(client, provider, DIM_SYSTEM, [part, {"type": "text", "text": DIM_ASK}], schema=DimRead)
        except Exception as e:  # noqa: BLE001
            log.warning("도면 치수 숫자 읽기 실패 (%s): %s", provider, e)
            dims = None
        values = dims.values() if dims is not None else None
        res = _fits(img, values, walls)
    if res is None and whole is not None:
        # 숫자를 못 읽어도 벽·문·창은 그림 픽셀 그대로 쓴다. AI가 읽은 벽 좌표에서는 집 전체 크기만 빌린다
        # (AI 좌표를 그대로 쓰면 창·문이 답한 모델에 따라 빠진다)
        try:
            values = _size_values(whole(), chains)
        except Exception as e:  # noqa: BLE001
            log.warning("도면 전체 크기 읽기 실패 (%s): %s", provider, e)
            values = None
        res = _fits(img, values, walls)
        if res is not None:
            res.warnings.append(SIZE_ONLY_NOTE)
    if res is None:
        return None
    for n in res.warnings:
        log.warning(n)
    spaces: list[PlanSpace] = []
    builtins: list[PlanBuiltinCandidate] = []
    try:
        spaces = _read_spaces(img, res, filename, client, provider, builtins=builtins)
    except Exception as e:  # noqa: BLE001 - 못 읽어도 벽은 그대로 쓰되, 조용히 넘기지 않는다
        log.warning("도면 방 이름 읽기 실패 (%s): %s", provider, e)
        res.warnings.append(NAMES_FAILED_NOTE)
    return res.plan.model_copy(update={"notes": res.warnings, "dim_values": values, "spaces": spaces, "builtins": builtins})


def read_plan(data: bytes, content_type: str, filename: str = "floorplan", client=None, provider: str | None = None,
              with_north: bool = False) -> PlanRead:
    """with_north: 도면 방위표(N 화살표)도 읽어 north_deg에 적는다 (채광 북쪽)"""
    provider = provider or pick_provider()
    if provider is None:
        raise PlanReadError("도면을 읽는 기능이 아직 켜져 있지 않아요. 스캔 파일로 만들어 주세요")
    try:
        client = client or _new_client(provider)
    except Exception as e:
        log.warning("도면 읽기 준비 실패 (%s): %s", provider, e)
        raise PlanReadError("도면을 읽다가 멈췄어요. 잠시 뒤에 다시 올려 주세요") from e
    out = _read_plan(data, content_type, filename, client, provider)
    if with_north and out.readable and out.walls:
        n, checked = _ask_north(client, provider, _image_parts(data, content_type, filename, provider)[0])
        out = out.model_copy(update={"north_deg": n, "north_checked": checked})
    return out


def _new_client(provider: str):
    if provider in CHAT_PROVIDERS:
        return chat_client(provider, timeout=TIMEOUT_S, max_retries=0)
    import anthropic
    return anthropic.Anthropic(timeout=TIMEOUT_S, max_retries=0)


def _read_plan(data: bytes, content_type: str, filename: str, client, provider: str) -> PlanRead:
    content = _image_parts(data, content_type, filename, provider)
    asked: dict = {}

    def whole() -> PlanRead | None:
        """AI가 도면 전체에서 벽 좌표를 읽는다. 픽셀 길과 예전 길이 같이 쓰니 한 번만 묻는다 (실패도 기억한다)"""
        if "out" not in asked:
            try:
                asked["out"] = _ask(client, provider, SYSTEM, content)
            except Exception as e:
                asked["error"], asked["out"] = e, None
        if "error" in asked:
            raise asked["error"]
        return asked["out"]

    exact = _from_pixels(data, content_type, filename, client, provider, whole)
    if exact is not None:
        return exact
    try:
        out = whole()
    except Exception as e:
        log.warning("도면 읽기 실패 (%s): %s", provider, e)
        raise PlanReadError("도면을 읽다가 멈췄어요. 잠시 뒤에 다시 올려 주세요") from e
    why = (out.reason or "") if out is not None else ""
    if out is not None and not out.readable and any(w in why for w in _SCALE_WORDS) and not any(w in why for w in _NOT_PLAN_WORDS):
        # 읽을 수는 있는데 크기를 어림해도 되는지 되묻는 경우다. 된다고 답하고 한 번 더 받는다.
        try:
            out = _ask(client, provider, SYSTEM, content[:-1] + [{"type": "text", "text": ASK + " " + GO_ON}])
        except Exception as e:  # noqa: BLE001
            log.warning("도면 다시 읽기 실패 (%s): %s", provider, e)
            raise PlanReadError("도면을 읽다가 멈췄어요. 잠시 뒤에 다시 올려 주세요") from e
    if out is None:
        raise PlanReadError("도면을 읽지 못했어요. 벽이 또렷하게 보이는 도면을 올려 주세요")
    if out.readable and out.walls and os.getenv("PLAN_AI_REVIEW") == "1":
        out = _review(client, provider, content, out)
    if out.readable and out.walls and os.getenv("PLAN_AI_TILES") == "1" and content_type != "application/pdf":
        from .plan_tiles import read_tiles

        out = read_tiles(data, out, client, provider)
    return out


READ_CACHE: OrderedDict[str, PlanRead] = OrderedDict()


def _with_north(out: PlanRead, data: bytes, content_type: str, filename: str) -> PlanRead:
    n, checked = read_north(data, content_type, filename)
    return out.model_copy(update={"north_deg": n, "north_checked": checked})
READ_CACHE_MAX = 32


def read_plan_cached(data: bytes, content_type: str, filename: str = "floorplan", cache_dir: Path | None = None) -> PlanRead:
    """같은 도면 파일을 또 올리면 AI에 다시 묻지 않고 전에 읽은 결과를 쓴다 (한 번에 1분 가까이 걸린다).

    파일 이름은 보지 않고 내용과 읽는 설정(모델·생각 정도·다시 보기)만 본다. 못 읽은 결과는 남기지 않는다.
    cache_dir를 주면 디스크에도 둔다. 머지마다 서버가 다시 켜져 메모리 캐시가 비면 같은 도면도 2~5분씩 다시 읽었다 (2026-12-21 운영).
    """
    key = hashlib.sha256(data).hexdigest() + "|px5-builtins|" + "|".join(os.getenv(k) or "" for k in (
        "STYLE_AI_PROVIDER", "PLAN_AI_MODEL", "PLAN_AI_OPENAI_MODEL", "PLAN_AI_OPENAI_EFFORT", "PLAN_AI_GEMINI_MODEL",
        "PLAN_AI_GEMINI_EFFORT", "PLAN_AI_REVIEW", "PLAN_AI_TILES",
        "PLAN_PIXELS"))
    if key in READ_CACHE:
        READ_CACHE.move_to_end(key)
        if not READ_CACHE[key].north_checked:  # 방위표를 묻기 전에 읽어 둔 도면: 방위표만 묻는다
            READ_CACHE[key] = _with_north(READ_CACHE[key], data, content_type, filename)
        return READ_CACHE[key].model_copy(deep=True)
    disk = Path(cache_dir) / f"{hashlib.sha256(key.encode()).hexdigest()}.json" if cache_dir else None
    out = None
    if disk is not None and disk.exists():
        try:
            out = PlanRead.model_validate_json(disk.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001 - 깨진 파일은 없는 것으로 보고 새로 읽는다
            log.warning("도면 읽기 캐시 파일을 못 읽어 새로 읽어요 (%s): %s", disk.name, e)
    fresh = out is None
    if fresh:
        out = read_plan(data, content_type, filename, with_north=True)
    elif not out.north_checked:
        out = _with_north(out, data, content_type, filename)
        fresh = out.north_checked  # 물어봤으면 디스크에도 다시 적는다
    if out.readable and out.walls and NAMES_FAILED_NOTE not in out.notes:  # 혼잡으로 못 읽은 방 이름은 다음에 다시 묻는다
        READ_CACHE[key] = out.model_copy(deep=True)
        while len(READ_CACHE) > READ_CACHE_MAX:
            READ_CACHE.popitem(last=False)
        if fresh and disk is not None:
            try:
                disk.parent.mkdir(parents=True, exist_ok=True)
                tmp = disk.with_suffix(".tmp")
                tmp.write_text(out.model_dump_json(), encoding="utf-8")
                tmp.replace(disk)
            except OSError as e:  # 못 적어도 집은 만든다
                log.warning("도면 읽기 캐시 파일을 못 적었어요: %s", e)
    return out
