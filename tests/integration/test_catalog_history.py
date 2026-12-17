"""Historical import snapshots accept only the reviewed installation changes."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from tests import catalog_history
from . import test_laundry_r7_assets as laundry
from . import test_uploaded_appliance_models as uploaded

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = json.loads((ROOT / "tests/fixtures/all-model-installation-updates-20261216.json").read_text(encoding="utf8"))
PRODUCTS = json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf8"))["products"]
HANDOFF = json.loads((ROOT / "apps/web/models/products/handoff.json").read_text(encoding="utf8"))["models"]
CHECKS = [
    (laundry, "test_product_facts_and_non_laundry_models_and_choices_are_unchanged"),
    (uploaded, "test_unrelated_products_and_shared_files_are_preserved_and_replaced_files_are_recoverable"),
]


def test_all_model_history_restores_exact_catalog_without_mutating_current_values():
    current = deepcopy(PRODUCTS)
    restored = catalog_history.before_all_model_installation_updates(current)
    assert current == PRODUCTS
    assert laundry.canonical(restored) == FIXTURE["products"]["before_sha256"]
    assert len(FIXTURE["products"]["changes"]) == 68
    assert {field for change in FIXTURE["products"]["changes"].values() for field in change["after"]} == {
        "clearance_mm", "install_mm", "spec_notes"
    }


@pytest.mark.parametrize("sku,field", [
    (sku, field) for sku, change in FIXTURE["products"]["changes"].items()
    for field in change["after"]
])
def test_history_rejects_every_unreviewed_installation_value(sku, field):
    current = deepcopy(PRODUCTS)
    row = next(p for p in current if p["sku"] == sku)
    if isinstance(row[field], dict):
        key = next(iter(row[field]))
        row[field][key] = "unexpected"
    else:
        row[field].append("unexpected source note")
    with pytest.raises(AssertionError, match=sku):
        catalog_history.before_all_model_installation_updates(current)


def test_handoff_history_restores_exact_metadata_without_mutating_current_review():
    current = deepcopy(HANDOFF)
    restored = catalog_history.before_all_model_envelope_reviews(current)
    assert current == HANDOFF
    assert laundry.canonical(restored) == FIXTURE["handoff"]["before_sha256"]
    assert set(FIXTURE["handoff"]["changes"]) == {
        "X321GB3S", "X321MB3S", "X321SG3S", "Y321GB3S", "Y321MW3S", "Y321SS3S", "Z321GC3CS", "Z321SG3CS"
    }


@pytest.mark.parametrize("sku", list(FIXTURE["handoff"]["changes"]))
def test_handoff_history_rejects_unreviewed_envelope_values(sku):
    current = deepcopy(HANDOFF)
    current[sku]["model_review"]["model_bbox_mm"]["d"] += 1
    with pytest.raises(AssertionError, match=sku):
        catalog_history.before_all_model_envelope_reviews(current)


@pytest.mark.parametrize("module,check_name", CHECKS, ids=["laundry-r7", "uploaded-appliances"])
@pytest.mark.parametrize("sku,field", [
    ("W1213GG", "price_krw"),
    ("W1213GG", "product_dims_mm"),
    ("W1213GG", "sku"),
    ("W1213GG", "model_3d"),
    ("W1213GG", "source_url"),
    ("W1213GG", "clearance_mm"),
    ("G646GBB031", "price_krw"),
    ("X321GB3S", "clearance_mm"),
])
def test_actual_import_snapshots_still_reject_unexpected_product_facts(monkeypatch, module, check_name, sku, field):
    original_read = module.read

    def changed_read(path):
        data = original_read(path)
        if path == ROOT / "data/catalog/products.json":
            row = next(p for p in data["products"] if p["sku"] == sku)
            assert field in row
            row[field] = "unexpected"
        return data

    monkeypatch.setattr(module, "read", changed_read)
    with pytest.raises(AssertionError):
        getattr(module, check_name)()


@pytest.mark.parametrize("field", ["handoff_sku", "color", "family_id", "revision", "size_note"])
def test_actual_import_snapshot_still_rejects_unexpected_handoff_metadata(monkeypatch, field):
    changed = deepcopy(HANDOFF)
    changed["X321GB3S"][field] = "unexpected"
    monkeypatch.setattr(laundry, "HANDOFF", changed)
    with pytest.raises(AssertionError):
        laundry.test_product_facts_and_non_laundry_models_and_choices_are_unchanged()
