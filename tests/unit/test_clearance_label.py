"""이격 정보가 빠졌을 때 빠진 쪽만 말한다 (docs/specs/fit-rules.md '이격 정보가 없을 때')."""
from core.models import Clearance, Dims, Product
from recommender.pose import _clear, clearance_unknown_label


def _p(dims=(900, 1800, 700), req=(None, None, None), **cl):
    return Product(sku="x", name="x", category="refrigerator", zone_fit=["kitchen"], install_type="freestanding",
                   product_dims_mm=Dims(w=dims[0], h=dims[1], d=dims[2]), required_space_mm=Dims(w=req[0], h=req[1], d=req[2]),
                   clearance_mm=Clearance(**cl), cmf_options=[], source_url=None, source_checked_at=None)


def test_required_space_fills_missing_sides():
    """가이드가 뒤 여유 대신 '깊이 700 이상(제품+후면 여유)'처럼 필요 공간으로 적은 쪽은 모르는 게 아니다."""
    side, back, top, missing = _clear(_p(dims=(914, 1860, 675), req=(None, 1869, 700), side=4, top=9))
    assert missing == () and abs(back - 0.025) < 1e-9 and abs(top - 0.009) < 1e-9 and side == 0.004


def test_required_space_never_lowers_a_stated_clearance_and_clamps_at_zero():
    side, back, top, missing = _clear(_p(dims=(911, 1860, 698), req=(919, 1875, 700), side=4, top=15, back=25))
    assert (round(side, 4), round(top, 4), round(back, 4)) == (0.004, 0.015, 0.025) and missing == ()
    # 빌트인 식기세척기: 장 안쪽 치수가 몸체보다 작게 적혀도(받침 조절 등) 여유는 0, 모르는 쪽 없음
    side, back, top, missing = _clear(_p(dims=(600, 850, 570), req=(598, 815, 567)))
    assert (side, back, top, missing) == (0.0, 0.0, 0.0, ())
    # 필요 공간이 없는 쪽은 그대로 모름
    assert _clear(_p(dims=(900, 949, 700), req=(None, 949, 741), back=50))[3] == ("옆",)


def test_only_missing_sides_are_named():
    side, back, top, missing = _clear(_p(side=4, top=9, back=None))
    assert (side, top, back) == (0.004, 0.009, 0.0) and missing == ("뒤",)
    assert clearance_unknown_label(missing) == "뒤 여유 정보 없음 (제품 크기만으로 판단)"


def test_all_missing_and_all_known():
    assert _clear(_p())[3] == ("옆", "위", "뒤")
    assert clearance_unknown_label(("옆", "위", "뒤")) == "옆·위·뒤 여유 정보 없음 (제품 크기만으로 판단)"
    assert _clear(_p(side=10, top=10, back=20))[3] == ()
    assert _clear(_p(side_total=20, top=10, back=20))[3] == ()   # 한쪽만 띄우면 되는 값도 옆 값으로 친다
