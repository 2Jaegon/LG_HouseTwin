"""이격 정보가 빠졌을 때 빠진 쪽만 말한다 (docs/specs/fit-rules.md '이격 정보가 없을 때')."""
from core.models import Clearance, Dims, Product
from recommender.pose import _clear, clearance_unknown_label


def _p(**cl):
    return Product(sku="x", name="x", category="refrigerator", zone_fit=["kitchen"], install_type="freestanding",
                   product_dims_mm=Dims(w=900, h=1800, d=700), clearance_mm=Clearance(**cl), cmf_options=[],
                   source_url=None, source_checked_at=None)


def test_only_missing_sides_are_named():
    side, back, top, missing = _clear(_p(side=4, top=9, back=None))
    assert (side, top, back) == (0.004, 0.009, 0.0) and missing == ("뒤",)
    assert clearance_unknown_label(missing) == "뒤 여유 정보 없음 (제품 크기만으로 판단)"


def test_all_missing_and_all_known():
    assert _clear(_p())[3] == ("옆", "위", "뒤")
    assert clearance_unknown_label(("옆", "위", "뒤")) == "옆·위·뒤 여유 정보 없음 (제품 크기만으로 판단)"
    assert _clear(_p(side=10, top=10, back=20))[3] == ()
    assert _clear(_p(side_total=20, top=10, back=20))[3] == ()   # 한쪽만 띄우면 되는 값도 옆 값으로 친다
