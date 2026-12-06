"""도면 칸 읽기: 코드가 벽으로 닫힌 칸마다 잘라 보내고, AI는 그림마다 적힌 방 이름만 답한다."""
from types import SimpleNamespace

from core.plan_read import SpaceCell, SpaceRead, read_plan
from plan_synth import draw_plan
from test_plan_read_pixels import Fake as _Fake, images, rows_of
from worker.plan_room import room_from_plan

import pytest

pytestmark = pytest.mark.slow  # 도면 이미지를 그려서 읽어 오래 걸린다


class Fake(_Fake):
    def __init__(self, rows, spaces=None, boom=False):
        super().__init__(rows=rows)
        self._spaces, self._boom = spaces, boom

    def _parse(self, **kw):
        if kw["response_format"].__name__ == "SpaceRead":
            self.asked.append("SpaceRead")
            self.sent.append(kw)
            if self._boom:
                raise RuntimeError("AI 끊김")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=self._spaces, refusal=None))])
        return super()._parse(**kw)


def test_each_cell_goes_out_as_its_own_crop_and_names_come_back_inside_it():
    data, truth = draw_plan("c")
    c = Fake(rows_of(data, truth["values"]), SpaceRead(cells=[SpaceCell(n=1, names=["거실", " "])]))
    read = read_plan(data, "image/png", "c.png", client=c, provider="openai")
    assert c.asked[-1] == "SpaceRead" and len(images(c.sent[-1])) >= 1  # 칸마다 잘라 낸 그림
    assert [s.names for s in read.spaces] == [["거실"]]
    room = room_from_plan(read)
    assert [lb.text for lb in room.labels] == ["거실"] and room.objects == []


def test_cell_numbers_the_ai_did_not_get_are_ignored_and_failures_do_not_stop_the_upload():
    data, truth = draw_plan("c")
    read = read_plan(data, "image/png", "c.png", client=Fake(rows_of(data, truth["values"]), SpaceRead(cells=[SpaceCell(n=99, names=["침실"])])),
                     provider="openai")
    assert read.exact and read.spaces == []
    read = read_plan(data, "image/png", "c.png", client=Fake(rows_of(data, truth["values"]), boom=True), provider="openai")
    assert read.exact and read.spaces == []
