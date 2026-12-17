"""추천과 실제 설계 요청은 동일한 모델 단위 설치 검토 범위를 사용한다."""
import pytest

from core.appliance_rank import rank_appliances
from core import config
from core.service import Catalog


@pytest.mark.parametrize("sku", [
    "M616GBB0M1", "Z386GBB281", "Y323MEF", "DUB61TBE", "BEI3QKBLOE",
    "MW23FDI", "ML39BW", "W1213GG", "WU523AWB", "WD520MH",
    "AS305DWWL", "DQ235MWGA", "HY706RWUAB", "SS4RHS60E", "SC5GMR80S",
    "FX23GNGR", "RD20KNTR", "WL2521EGNR", "FH25KA", "OLED65C5ENA",
])
def test_model_with_placement_or_installation_rules_is_eligible(sku):
    from core.plan_eligibility import plan_eligible
    assert plan_eligible(sku)


@pytest.mark.parametrize("sku", ["AS720WA", "HY505RWLAH", "27LX6TPGA", "UNKNOWN-SKU"])
def test_general_site_questions_alone_do_not_enable_planning(sku):
    from core.plan_eligibility import plan_eligible
    assert not plan_eligible(sku)


def test_recommendations_expose_model_specific_capability_and_keep_lookup():
    catalog = Catalog(config.catalog_paths())
    products = [catalog.get(sku) for sku in ("HY706RWUAB", "HY505RWLAH")]
    rows = rank_appliances(products, {}, [], {"wanted": ["humidifier"]})["rows"]
    assert rows["HY706RWUAB"]["capabilities"]["auto_layout"] is True
    assert rows["HY505RWLAH"]["capabilities"]["auto_layout"] is False
    assert rows["HY505RWLAH"]["capabilities"]["lookup"] is True
