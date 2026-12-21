"""하우니 맞춤장 말 읽기 (core/cab_talk). 가전·채우기·문 색·냉장고 자리·저장 같은 말을 규칙으로 읽는다. AI는 쓰지 않는다."""
import pytest

from core.cab_talk import read_cab


def test_fridge_included_in_a_cabinet():
    said = read_cab("냉장고를 포함한 맞춤장 설계해 줘")
    assert said["apps"] == ["refrigerator"] and said["fill"] is None and said["finish"] is None


@pytest.mark.parametrize("text,fill", [("키큰장으로 채워 줘", "tall"), ("팬트리로 해 줘", "tall"), ("상부장 빼 줘", "base"),
                                       ("상부장 없이 하부장만", "base"), ("하부장이랑 상부장 넣어 줘", "base_wall"),
                                       ("가전 칸만 만들어 줘", "none"), ("옷장으로 채워", "wardrobe"), ("드레스룸으로", "dressroom")])
def test_fill_words(text, fill):
    assert read_cab(text)["fill"] == fill


@pytest.mark.parametrize("text,finish", [("화이트로 바꿔 줘", "warmwhite_matte"), ("우드 톤으로", "lightoak"), ("문 색 차콜로", "charcoal_matte"),
                                         ("그레이로", "grey_matte"), ("네이비 해 줘", "navy_matte"), ("월넛으로 바꿔", "walnut")])
def test_door_colour_words(text, finish):
    assert read_cab(text)["finish"] == finish


def test_add_and_drop_appliances():
    assert read_cab("김치냉장고도 넣어 줘")["apps"] == ["kimchi_refrigerator"]
    said = read_cab("오븐은 빼 줘")
    assert said["apps"] == [] and said["drop"] == ["oven"]


@pytest.mark.parametrize("text,at", [("냉장고 오른쪽으로 옮겨 줘", "right"), ("냉장고는 왼쪽 끝에", "left")])
def test_fridge_side(text, at):
    assert read_cab(text)["at"] == at


@pytest.mark.parametrize("text", ["이대로 저장해 줘", "좋아요 저장", "마음에 들어 이걸로 해", "확정해 줘"])
def test_save_words(text):
    assert read_cab(text)["save"]


def test_other_model_words():
    assert read_cab("다른 냉장고로 바꿔 줘")["other_model"] == "refrigerator"
    assert read_cab("모델 바꿔 줘")["other_model"] == "any"
    assert read_cab("상부장 빼 줘")["other_model"] is None


def test_side_words_name_the_space():
    assert read_cab("주방 쪽에 냉장고장 짜 줘")["spaces"] == ["kitchen"]
    assert read_cab("침실 벽에 붙박이장")["spaces"] == ["bedroom"]
