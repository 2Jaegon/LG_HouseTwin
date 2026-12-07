"""도면 읽기 새 순서: 벽·눈금은 그림 픽셀에서 코드가 찾고, AI에게는 치수 숫자만 묻는다.

먼저 치수 줄마다 잘라 낸 그림(읽을 줄만 빨갛게)을 한 번에 보내 줄마다 숫자를 받는다. 그 숫자가 그림 눈금과
안 맞으면 도면 전체를 보내 변마다 줄마다 숫자를 받는다. 그래도 못 하면(치수선이 없음, 그림이 아님)
예전처럼 AI가 벽 좌표를 읽는다.
"""
import base64
import io
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from core.plan_read import DimRead, DimSide, RowNums, RowRead, read_plan
from plan_synth import draw_plan
from worker.plan_pixels import find_walls, straighten
from worker.plan_room import PlanRead, PlanWall, room_from_plan
from worker.plan_ticks import find_chains

pytestmark = pytest.mark.slow  # 도면 이미지를 그려서 읽어 오래 걸린다

OLD = PlanRead(readable=True, scale_from="dimensions",
               walls=[PlanWall(x1=0, y1=0, x2=3000, y2=0), PlanWall(x1=3000, y1=0, x2=3000, y2=3000),
                      PlanWall(x1=3000, y1=3000, x2=0, y2=3000), PlanWall(x1=0, y1=3000, x2=0, y2=0)])


def dims_of(values):
    return DimRead(sides=[DimSide(side=s, rows=rows) for s, rows in values.items()])


def rows_of(data, values):
    """잘라 보낸 차례대로 그 줄에 적힌 숫자. 왼쪽·오른쪽 줄은 돌린 그림이라 왼쪽→오른쪽 = 아래→위"""
    im = straighten(Image.open(io.BytesIO(data)).convert("RGB"))
    chains = find_chains(im, find_walls(im))
    seen: dict[str, int] = {}
    out = []
    for i, c in enumerate(chains):
        ri = seen.get(c.side, 0)
        seen[c.side] = ri + 1
        vals = values[c.side][ri]
        out.append(RowNums(row=i + 1, values=list(reversed(vals)) if c.side in ("left", "right") else vals))
    return RowRead(rows=out)


class Fake:
    """묻는 형식(response_format)에 따라 답한다"""

    def __init__(self, rows=None, dims=None):
        self.asked, self.sent, self._rows, self._dims = [], [], rows, dims
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        fmt = kw["response_format"].__name__  # 다른 테스트가 모듈을 다시 읽어도 되게 이름으로
        self.asked.append(fmt)
        self.sent.append(kw)
        parsed = {"RowRead": self._rows, "DimRead": self._dims}.get(fmt, OLD)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed, refusal=None))])


def images(kw):
    out = []
    for part in kw["messages"][1]["content"]:
        if part["type"] == "image_url":
            out.append(Image.open(io.BytesIO(base64.b64decode(part["image_url"]["url"].split(",", 1)[1]))))
    return out


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.delenv("PLAN_PIXELS", raising=False)


def test_each_dimension_row_is_read_from_its_own_crop():
    data, truth = draw_plan("c")
    c = Fake(rows=rows_of(data, truth["values"]))
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked == ["RowRead", "SpaceRead"]
    assert len(images(c.sent[0])) == 8   # 위·아래·왼쪽·오른쪽 두 줄씩, 한 번에
    assert read.exact and read.scale_from == "dimensions"
    room = room_from_plan(read)
    xs = [p[0] for w in room.walls for p in (w.start, w.end)]
    ys = [p[1] for w in room.walls for p in (w.start, w.end)]
    assert round(max(xs) - min(xs), 3) == 19.86 and round(max(ys) - min(ys), 3) == 15.54
    assert any("15,290" in n for n in read.notes)
    assert read.dim_values["top"][0] == [5000, 5970, 3550, 2540, 2800]
    assert read.dim_values["left"][0] == [1000, 4120, 4500, 3820, 2100]   # 위→아래 차례로 돌려 놓는다


def test_tilted_scan_is_straightened_before_cropping_rows():
    data, truth = draw_plan("c", rotate_deg=1.5)
    c = Fake(rows=rows_of(data, truth["values"]))
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked == ["RowRead", "SpaceRead"] and read.exact
    room = room_from_plan(read)
    xs = [p[0] for w in room.walls for p in (w.start, w.end)]
    assert round(max(xs) - min(xs), 3) == 19.86


def test_row_crops_are_enlarged():
    data, truth = draw_plan("a", k=0.03)
    c = Fake(rows=rows_of(data, truth["values"]))
    read_plan(data, "image/png", "a.png", client=c, provider="openai")
    assert all(max(im.size) >= 1400 for im in images(c.sent[0]))


def test_rows_that_do_not_fit_are_asked_again_from_the_whole_picture():
    data, truth = draw_plan("c")
    c = Fake(rows=RowRead(rows=[]), dims=dims_of(truth["values"]))
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked == ["RowRead", "DimRead", "SpaceRead"] and read.exact
    assert max(images(c.sent[1])[0].size) >= 1600   # 도면 전체도 숫자가 보이게 키운다


def test_numbers_that_do_not_fit_the_picture_fall_back_to_reading_walls():
    data, _ = draw_plan("a")
    c = Fake(rows=RowRead(rows=[]), dims=DimRead(sides=[]))
    read = read_plan(data, "image/png", "a.png", client=c, provider="openai")
    assert c.asked == ["RowRead", "DimRead", "PlanRead"] and not read.exact


def busy():
    import httpx
    import openai
    req = httpx.Request("POST", "https://ai.invalid/v1/chat/completions")
    return openai.InternalServerError("busy", response=httpx.Response(503, request=req), body=None)


class Busy(Fake):
    """fails[형식] 번만큼 혼잡(503)으로 실패한 뒤 Fake처럼 답한다"""

    def __init__(self, fails, ai_read=OLD, **kw):
        super().__init__(**kw)
        self._fails, self._ai_read = dict(fails), ai_read

    def _parse(self, **kw):
        fmt = kw["response_format"].__name__
        if self._fails.get(fmt, 0) > 0:
            self._fails[fmt] -= 1
            self.asked.append(fmt + "!")
            raise busy()
        if fmt == "PlanRead":
            self.asked.append(fmt)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=self._ai_read, refusal=None))])
        return super()._parse(**kw)


@pytest.fixture
def no_wait(monkeypatch):
    monkeypatch.setattr("core.plan_read.BUSY_WAIT_S", 0)


def test_busy_service_is_asked_once_more_before_giving_up_on_the_rows(no_wait):
    data, truth = draw_plan("c")
    c = Busy({"RowRead": 1}, rows=rows_of(data, truth["values"]))
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked == ["RowRead!", "RowRead", "SpaceRead"] and read.exact


def openings_of(read):
    return sorted((o.type, round(o.width_mm, -2)) for o in read.openings)


def test_windows_come_from_the_picture_even_when_no_numbers_could_be_read(no_wait):
    """숫자 읽기가 혼잡으로 다 실패하고 AI가 벽 좌표를 읽어도(창은 빠뜨리고), 벽·문·창은 그림 픽셀 그대로.
    AI에게서는 집 전체 가로·세로만 빌린다"""
    data, truth = draw_plan("c")
    ok = read_plan(data, "image/png", "c.png", client=Fake(rows=rows_of(data, truth["values"])), provider="openai")
    ai = PlanRead(readable=True, scale_from="dimensions",
                  walls=[PlanWall(x1=0, y1=0, x2=19860, y2=0), PlanWall(x1=19860, y1=0, x2=19860, y2=15540),
                         PlanWall(x1=19860, y1=15540, x2=0, y2=15540), PlanWall(x1=0, y1=15540, x2=0, y2=0)])
    c = Busy({"RowRead": 2, "DimRead": 2}, ai_read=ai)
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked == ["RowRead!", "RowRead!", "DimRead!", "DimRead!", "PlanRead", "SpaceRead"]
    assert read.exact
    assert openings_of(read) == openings_of(ok) and any(o.type != "door" for o in read.openings)
    room = room_from_plan(read)
    xs = [p[0] for w in room.walls for p in (w.start, w.end)]
    assert abs(max(xs) - min(xs) - 19.86) < 0.05
    assert any("전체 크기" in n for n in read.notes)


def test_ai_size_that_does_not_match_the_picture_shape_is_not_used(no_wait):
    data, _ = draw_plan("c")
    c = Busy({"RowRead": 2, "DimRead": 2})   # AI가 정사각형 3 m 집으로 읽음: 그림 모양과 다르다
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked == ["RowRead!", "RowRead!", "DimRead!", "DimRead!", "PlanRead"] and not read.exact


def test_picture_without_dimension_lines_does_not_ask_for_numbers():
    im = Image.new("RGB", (900, 700), "white")
    d = ImageDraw.Draw(im)
    for box in ([100, 100, 800, 112], [100, 588, 800, 600], [100, 100, 112, 600], [788, 100, 800, 600], [440, 100, 448, 600]):
        d.rectangle(box, fill=(30, 30, 30))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    c = Fake()
    read_plan(buf.getvalue(), "image/png", "x.png", client=c, provider="openai")
    assert c.asked == ["PlanRead"]


def test_server_can_turn_the_picture_way_off(monkeypatch):
    monkeypatch.setenv("PLAN_PIXELS", "0")
    data, truth = draw_plan("a")
    c = Fake(rows=rows_of(data, truth["values"]))
    read_plan(data, "image/png", "a.png", client=c, provider="openai")
    assert c.asked == ["PlanRead"]


def test_broken_picture_bytes_go_the_old_way():
    c = Fake()
    read_plan(b"\x89PNG", "image/png", "a.png", client=c, provider="openai")
    assert c.asked == ["PlanRead"]


@pytest.mark.parametrize("where", ["worker.plan_pixels.find_walls", "worker.plan_vector.vectorize", "worker.plan_ticks.row_crop"])
def test_any_error_in_the_picture_way_falls_back_instead_of_failing_the_upload(monkeypatch, where):
    # 3D 조감도처럼 낯선 그림에서 픽셀 계산이 터져도 업로드는 실패하지 않고 예전 방식으로 읽는다
    import importlib

    mod, name = where.rsplit(".", 1)

    def boom(*a, **k):
        raise IndexError("이상한 그림")

    monkeypatch.setattr(importlib.import_module(mod), name, boom)
    data, truth = draw_plan("c")
    c = Fake(rows=rows_of(data, truth["values"]) if "find_walls" not in where else None, dims=dims_of(truth["values"]))
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    if "row_crop" in where:  # 줄 잘라 묻기만 안 되면 도면 전체로 숫자를 묻는다
        assert c.asked == ["DimRead", "SpaceRead"] and read.exact
    else:
        assert c.asked[-1] == "PlanRead" and not read.exact
