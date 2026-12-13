"""저장본 이름 뒤 조사 (apps/web/js/josa.js). ‘테스트용’로 → ‘테스트용’으로처럼 받침에 맞춘다."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "apps/web/js/josa.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def josa(cases):
    code = f"""
import {{ josa }} from {json.dumps(JS.as_uri())};
console.log(JSON.stringify({json.dumps(cases)}.map(([w, p]) => josa(w, p))));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


def test_follows_final_consonant():
    assert josa([["테스트용", "으로"], ["화이트 주방", "으로"], ["주방 1안", "으로"], ["다크 주방 2", "으로"]]) == ["으로", "으로", "으로", "로"]
    # ㄹ 받침은 '로' (서울로), 숫자 1·7·8도 ㄹ
    assert josa([["거실 타일", "으로"], ["저장 1", "으로"], ["저장 3", "으로"]]) == ["로", "로", "으로"]
    assert josa([["테스트용", "을"], ["저장 2", "을"], ["저장 1", "을"]]) == ["을", "를", "을"]
    assert josa([["테스트용", "은"], ["화이트", "은"]]) == ["은", "는"]


def test_unknown_ending_uses_both_forms():
    assert josa([["Plan B", "을"], ["Kitchen", "으로"]]) == ["을(를)", "(으)로"]


def test_server_ro_matches_web_rule():
    """서버 문장도 같은 규칙: 'TV·에어컨로'가 아니라 'TV·에어컨으로' (docs/hauni-flow/PLAN.md P1-3)"""
    from recommender.runs import ro
    assert [ro(w) for w in ("TV·에어컨", "냉장고", "거실 타일", "4인 이상", "저장 3", "내추럴 화이트")] == \
        ["TV·에어컨으로", "냉장고로", "거실 타일로", "4인 이상으로", "저장 3으로", "내추럴 화이트로"]


def test_combo_note_never_says_put_and_dropped_for_one_appliance():
    """하우니가 고른 가전: 모든 조합에 들어간 것만 '넣었어요', 하나라도 빠진 것은 따로 말한다 (P1-3)"""
    from core.service_combos import auto_cats_note
    combos = [{"missing": ["에어컨"]}, {"missing": ["에어컨"]}, {"missing": ["에어컨", "공기청정기"]}]
    msg = auto_cats_note(["tv", "air_conditioner", "air_purifier"], combos)
    assert "TV로 넣었어요" in msg
    assert "에어컨은 이 집에 들어갈 자리가 없어 넣지 못했어요" in msg
    assert "공기청정기는 자리가 맞지 않아 빠진 조합이 있어요" in msg
    assert msg.count("넣었어요") == 1 and "에어컨로" not in msg
    assert auto_cats_note(["tv", "air_conditioner"], [{"missing": []}]) == " 가전은 이 공간에 흔히 두는 TV·에어컨으로 넣었어요."
