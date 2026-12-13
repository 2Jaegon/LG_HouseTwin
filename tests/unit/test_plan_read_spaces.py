"""도면 칸 읽기: 코드가 벽으로 닫힌 칸마다 잘라 보내고, AI는 그림마다 적힌 방 이름만 답한다."""
from types import SimpleNamespace

import pytest
from core.plan_read import SpaceCell, SpaceRead, read_plan
from plan_synth import draw_plan
from test_plan_read_pixels import Fake as _Fake, images, rows_of
from worker.plan_room import room_from_plan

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


class BusySpaces(Fake):
    """방 이름을 물으면 busy 번만큼 혼잡(503)으로 실패한 뒤 답한다"""

    def __init__(self, rows, spaces, busy):
        super().__init__(rows, spaces)
        self._left = busy

    def _parse(self, **kw):
        if kw["response_format"].__name__ == "SpaceRead" and self._left > 0:
            from test_plan_read_pixels import busy
            self._left -= 1
            self.asked.append("SpaceRead!")
            raise busy()
        return super()._parse(**kw)


@pytest.fixture
def no_wait(monkeypatch):
    monkeypatch.setattr("core.plan_read.BUSY_WAIT_S", 0)


def test_busy_ai_is_asked_again_for_room_names(no_wait):
    """방 이름이 없으면 발코니를 몰라 바깥 턱이 천장까지 막힌다 (젼집 도면, 2026-12-10 Gemini 503 두 번).
    혼잡이면 몇 번 더 기다렸다 묻는다"""
    data, truth = draw_plan("c")
    c = BusySpaces(rows_of(data, truth["values"]), SpaceRead(cells=[SpaceCell(n=1, names=["발코니"])]), busy=3)
    read = read_plan(data, "image/png", "c.png", client=c, provider="gemini")
    assert c.asked[-4:] == ["SpaceRead!"] * 3 + ["SpaceRead"]
    assert [s.names for s in read.spaces] == [["발코니"]]
    assert not any("방 이름" in n for n in read.notes)


def test_room_names_that_never_come_back_leave_a_note_and_are_not_cached(no_wait, monkeypatch):
    """끝내 못 읽으면 조용히 넘기지 않고 안내를 남긴다. 그 읽기는 캐시에 두지 않아 다시 올리면 새로 묻는다"""
    import core.plan_read as pr
    data, truth = draw_plan("c")
    c = BusySpaces(rows_of(data, truth["values"]), SpaceRead(cells=[SpaceCell(n=1, names=["발코니"])]), busy=99)
    read = read_plan(data, "image/png", "c.png", client=c, provider="gemini")
    assert read.spaces == [] and pr.NAMES_FAILED_NOTE in read.notes
    monkeypatch.setattr(pr, "READ_CACHE", type(pr.READ_CACHE)())
    monkeypatch.setattr(pr, "read_plan", lambda *a, **k: read)
    pr.read_plan_cached(data, "image/png", "c.png")
    assert len(pr.READ_CACHE) == 0
