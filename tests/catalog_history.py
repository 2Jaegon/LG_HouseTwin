"""명시적으로 승인된 후속 설치 수치만 되돌려 과거 자산 보존 해시를 검사한다."""
import json
from pathlib import Path


def before_jiyeon_installation_updates(products):
    fixture = json.loads((Path(__file__).parent / 'fixtures/jiyeon-installation-updates-20261216.json').read_text(encoding='utf8'))
    assert set(fixture['changes']) == {'T873MEE111', 'S836MEE022', 'B053S14', 'K135LW123'}
    out = []
    for product in before_all_model_installation_updates(products):
        change = fixture['changes'].get(product['sku']) if product else None
        if change:
            assert {k: product.get(k) for k in change['after']} == change['after'], product['sku']
            product = {**product, **change['before']}
            for key in change['absent_before']:
                product.pop(key, None)
        out.append(product)
    return out


def _all_model_installation_history():
    fixture = json.loads((Path(__file__).parent / 'fixtures/all-model-installation-updates-20261216.json').read_text(encoding='utf8'))
    assert fixture['base'] == 'fc2714f2' and fixture['updated'] == '559be0a8'
    return fixture


def _before_reviewed_change(row, change, sku):
    # Validate the entire changed value before reversing it. Added keys/notes and
    # missing keys are not accepted as another instance of the reviewed update.
    assert set(change['before']).isdisjoint(change['absent_before']), sku
    assert set(change['before']) | set(change['absent_before']) == set(change['after']), sku
    assert set(change['after']) <= row.keys(), sku
    assert {key: row[key] for key in change['after']} == change['after'], sku
    restored = {**row, **change['before']}
    for key in change['absent_before']:
        restored.pop(key)
    return restored


def before_all_model_installation_updates(products):
    """Reverse only the 68 reviewed SKU/field values for old import hashes."""
    changes = _all_model_installation_history()['products']['changes']
    assert len(changes) == 68
    assert all(set(change['after']) <= {'clearance_mm', 'install_mm', 'spec_notes'} for change in changes.values())
    return [
        _before_reviewed_change(product, changes[product['sku']], product['sku'])
        if product and product['sku'] in changes else product
        for product in products
    ]


def before_all_model_envelope_reviews(models):
    """Preserve every old handoff field; reverse only the eight exact reviews."""
    changes = _all_model_installation_history()['handoff']['changes']
    assert set(changes) == {
        'X321GB3S', 'X321MB3S', 'X321SG3S', 'Y321GB3S', 'Y321MW3S', 'Y321SS3S', 'Z321GC3CS', 'Z321SG3CS'
    }
    assert all(change['before'] == {} and change['absent_before'] == ['model_review']
               and set(change['after']) == {'model_review'} for change in changes.values())
    return {
        sku: _before_reviewed_change(row, changes[sku], sku) if sku in changes else row
        for sku, row in models.items()
    }
