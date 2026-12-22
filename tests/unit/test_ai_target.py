"""#번호로 집은 대상 고치기: 키 없이 규칙으로 읽기"""
import pytest

from core.ai_target import read_target, rule_target


@pytest.mark.parametrize("text, want", [
    ("#866c2 지워 줘", ("remove", 0, 0, 0)),
    ("#866c2 빼줘", ("remove", 0, 0, 0)),
    ("#866c2 왼쪽으로 30cm 옮겨 줘", ("move", -30, 0, 0)),
    ("#866c2를 오른쪽으로 0.5m", ("move", 50, 0, 0)),
    ("#866c2 앞으로 100mm 당겨", ("move", 0, 10, 0)),
    ("#866c2 돌려 줘", ("rotate", 0, 0, 90)),
    ("#866c2 왼쪽으로 45도 돌려", ("rotate", 0, 0, -45)),
    ("#866c2 반대로 돌려", ("rotate", 0, 0, 180)),
    ("#866c2 이건 뭐야?", ("none", 0, 0, 0)),
    ("#866c2 이 벽에 맞춤장 설계해 줘", ("cabinet", 0, 0, 0)),
    ("#866c2에 붙박이장 짜 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 수납장 만들어 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 맞춤가구 붙여 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 장 짜 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 여기에 맞춤장 넣고 싶어", ("cabinet", 0, 0, 0)),
    ("#866c2 주방 쪽에 냉장고장 짜 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 냉장고를 포함한 맞춤장 설계해 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 이 벽에 붙박이장 두고 싶어요", ("cabinet", 0, 0, 0)),
    ("#866c2 맞춤장 왼쪽으로 30cm 옮겨 줘", ("move", -30, 0, 0)),
    ("#866c2 수납장 돌려 줘", ("rotate", 0, 0, 90)),
    # 지예 12-22: '가구장'·'상부장'처럼 흔히 쓰는 장 이름도 맞춤장 (전에는 none으로 새 "번호로 고른 물건은…"만 나왔다)
    ("#866c2 여기에 가구장 넣어 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 상부장 달아 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 하부장 짜 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 TV장 만들어 줘", ("cabinet", 0, 0, 0)),
    # 지예 12-22: 주방 벽은 싱크대·조리대까지 든 주방 한 줄로 짠다. '장'이 안 붙은 주방 가구 이름도 맞춤장
    ("#866c2 싱크대 넣어 줘", ("cabinet", 0, 0, 0)),
    ("#866c2 조리대랑 개수대 놓고 싶어", ("cabinet", 0, 0, 0)),
    ("#866c2 주방 가구 짜 줘", ("cabinet", 0, 0, 0)),
])
def test_rule_target(text, want):
    r = rule_target(text)
    assert (r.action, r.right_cm, r.forward_cm, r.turn_deg) == want


def test_read_target_without_key_uses_rules():
    r, engine = read_target("#866c2 지워", [{"hash": "866c2", "kind": "placement", "label": "냉장고"}])
    assert (r.action, engine) == ("remove", "rules")


def test_cabinet_words_win_before_the_ai_reads_them():
    # 운영은 AI가 먼저 읽는다. '#벽 냉장고를 포함한 맞춤장 설계해 줘'가 none 등으로 새면 맞춤장 대화가 안 열린다 (지예 12-21)
    called = []

    class Fake:
        class chat:
            class completions:
                @staticmethod
                def parse(**_):
                    called.append(1)
                    raise RuntimeError("AI")
    r, engine = read_target("#866c2 냉장고를 포함한 맞춤장 설계해 줘", [{"hash": "866c2", "kind": "wall", "label": "벽 5"}], client=Fake())
    assert (r.action, engine) == ("cabinet", "rules") and not called

    # '장 오른쪽에 붙여 줘'처럼 옮기는 말이 섞이면 예전처럼 AI가 읽는다
    read_target("#866c2 장 오른쪽에 붙여 줘", [{"hash": "866c2", "kind": "placement", "label": "맞춤장"}], client=Fake())
    assert called


def test_common_cabinet_names_win_before_the_ai_too():
    called = []

    class Fake:
        class chat:
            class completions:
                @staticmethod
                def parse(**_):
                    called.append(1)
                    raise RuntimeError("AI")
    r, engine = read_target("#866c2 가구장 넣어 줘", [{"hash": "866c2", "kind": "wall", "label": "벽 5"}], client=Fake())
    assert (r.action, engine) == ("cabinet", "rules") and not called
