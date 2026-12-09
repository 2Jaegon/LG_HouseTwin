"""이격 최소·최대 원칙 (docs/specs/fit-rules.md '이격 범위').

LG 공식 자료끼리 이격 값이 다르면 작은 값을 최소(side·top·back), 큰 값을 최대(*_max)로 둔다.
최소로도 안 들어가면 불가, 최소는 되지만 최대가 안 되면 조건부(여유 빠듯), 최대까지 되면 가능.
"""
import math

from core.models import Clearance, Dims, Product
from recommender.fit import FitConfig, Verdict
from recommender.pose import Pose, check_pose
from tests.unit.test_pose import room

UP = math.pi / 2
CFG = FitConfig(margin_scanned_mm=30, margin_measured_mm=5)
codes = lambda r: {x["code"] for x in r.reasons}  # noqa: E731


def purifier(h=1800, **cl):
    return Product(sku="T-R", name="범위 테스트", category="air_purifier", zone_fit=["kitchen"], install_type="freestanding",
                   product_dims_mm=Dims(w=900, h=h, d=700), clearance_mm=Clearance(side=0, top=0, **cl),
                   source_url=None, source_checked_at=None, demo_only=True)


def at_back_gap(gap_m):
    """등이 벽 w1(안쪽 면 y=0.05)을 보고, 벽과 gap_m 떨어진 자리."""
    return Pose((2.0, 0.05 + gap_m + 0.35), UP)


def test_between_min_and_max_is_conditional_with_short_label():
    r = check_pose(room(), purifier(back=50, back_max=100), at_back_gap(0.09), CFG)
    assert r.verdict == Verdict.CONDITIONAL and "clearance_short" in codes(r)
    label = next(x["label"] for x in r.reasons if x["code"] == "clearance_short")
    assert "뒤" in label and "100" in label


def test_below_min_is_no_fit_and_above_max_is_fit():
    assert check_pose(room(), purifier(back=50, back_max=100), at_back_gap(0.04), CFG).verdict == Verdict.NO_FIT
    r = check_pose(room(), purifier(back=50, back_max=100), at_back_gap(0.14), CFG)
    assert r.verdict == Verdict.FIT and "clearance_short" not in codes(r)


def test_no_max_means_same_as_min():
    r = check_pose(room(), purifier(back=50), at_back_gap(0.09), CFG)
    assert r.verdict == Verdict.FIT and "clearance_short" not in codes(r)


def test_top_max_against_ceiling():
    # 천장 2.4: 제품 2.3 + 위 최소 0.05는 되고, 위 최대 0.2는 안 된다
    r = check_pose(room(), purifier(h=2300, back=0, top_max=200), Pose((2.0, 1.5), 0.0), CFG)
    assert r.verdict == Verdict.CONDITIONAL and "clearance_short" in codes(r)
