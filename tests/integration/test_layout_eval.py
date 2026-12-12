"""배치안 평가표(scripts/layout_eval.py)의 기대가 모두 지켜지는지. 표는 docs/hauni-flow/EVAL.md."""
import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("layout_eval", Path(__file__).parents[2] / "scripts" / "layout_eval.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)


@pytest.mark.slow
def test_every_scenario_keeps_its_expectations():
    rows = ev.run()
    bad = [(r["id"], name, seen) for r in rows for name, ok, seen in r["expect"] if not ok]
    assert not bad, bad
    s = ev.summary(rows)
    assert s["shown_le3"] == s["scenarios"] == len(ev.SCENARIOS) and s["distinct_ok"] == s["distinct_all"]
