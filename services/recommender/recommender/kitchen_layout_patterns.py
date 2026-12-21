"""사진에서 확인한 작업 순서를 실측으로 검증된 후보에 연결한다."""
from __future__ import annotations

from functools import lru_cache
from itertools import groupby, permutations
import json

from .style_ref import REF_DIR

ROLES = frozenset(("tall", "sink", "dishwasher", "prep", "cooktop"))


@lru_cache(maxsize=1)
def patterns() -> tuple[dict, ...]:
    rows = json.loads((REF_DIR / "kitchen_layout_patterns.json").read_text(encoding="utf-8"))["patterns"]
    return tuple(rows)


def uses_cooktop_first(spec: dict) -> bool:
    return any(wall.get("cooktop_first") for wall in spec.get("walls", ()))


def cook_first_variants(specs: list[dict]) -> list[dict]:
    """사진의 작업 순서를 현재 템플릿에 적용한 뒤 일반 배치 검증을 거친다."""
    layouts = {
        row["layout"] for row in patterns()
        if any("sink" in run and "cooktop" in run
               and (run[0] != "tall" or run.index("cooktop") < run.index("sink"))
               for run in row["runs"])
    }
    variants = []
    for spec in specs:
        if spec["layout"] not in layouts:
            continue
        for i, wall in enumerate(spec["walls"]):
            if {"sink", "cooktop"} <= set(wall["roles"]):
                walls = list(spec["walls"])
                walls[i] = {**wall, "cooktop_first": True}
                variants.append({**spec, "walls": walls})
    return variants


def work_sequence(modules: list[dict]) -> tuple[str, ...]:
    return tuple(role for role, _ in groupby(m["role"] for m in modules
                                            if m["tier"] == "base" and m["role"] in ROLES))


def _matches(run: tuple[str, ...], observed: list[str]) -> bool:
    actual = tuple(role for role in run if role in observed)
    expected = tuple(observed)
    return actual == expected or actual[::-1] == expected


def match(candidate: dict) -> dict | None:
    runs = tuple(run for w in candidate["_walls"] if (run := work_sequence(w["modules"])))
    if not runs:
        return None
    best = None
    for row in patterns():
        if row["layout"] != candidate["layout"]:
            continue
        function = row.get("island_function")
        if function and function != candidate["spec"].get("island_function"):
            continue
        expected = [list(run) for run in row["runs"]]
        if not candidate["apps"].get("dishwasher"):
            expected = [[r for r in run if r != "dishwasher"] for run in expected]
        if not any(all(_matches(run, order) for run, order in zip(group, expected))
                   for group in permutations(runs, len(expected))):
            continue
        score = sum(map(len, expected)) + bool(function)
        if best is None or score > best["score"]:
            best = {"id": row["id"], "label": row["label"], "score": score}
    return best
