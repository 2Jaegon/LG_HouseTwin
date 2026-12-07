"""3D로 만드는 동안의 단계 표. 화면이 이 값을 보고 게이지를 채운다 (기다리는 화면, apps/web/js/makeflow.js).

화면이 만든 임의의 작업 이름(job)마다 지금 단계 하나만 둔다. 서버를 다시 켜면 비어도 된다.
단계: convert(스캔 읽기) · read(도면 읽기) · scene(3D 모형 만들기) · done · error
"""
from __future__ import annotations

import re
import threading
from collections import OrderedDict

JOB_RE = re.compile(r"^[A-Za-z0-9_-]{12,64}$")


def job_id(value: str | None) -> str | None:
    """화면이 보낸 작업 이름. 모양이 이상하면 없는 것으로 본다."""
    return value if value and JOB_RE.match(value) else None


class Progress:
    LIMIT = 500  # 오래된 작업부터 잊는다

    def __init__(self) -> None:
        self._jobs: OrderedDict[str, str] = OrderedDict()
        self._lock = threading.Lock()

    def set(self, job: str | None, stage: str) -> None:
        if not job:
            return
        with self._lock:
            self._jobs[job] = stage
            self._jobs.move_to_end(job)
            while len(self._jobs) > self.LIMIT:
                self._jobs.popitem(last=False)

    def get(self, job: str) -> dict:
        with self._lock:
            return {"stage": self._jobs.get(job)}

    def __len__(self) -> int:
        return len(self._jobs)
