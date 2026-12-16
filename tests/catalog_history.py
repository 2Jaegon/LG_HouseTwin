"""명시적으로 승인된 후속 설치 수치만 되돌려 과거 자산 보존 해시를 검사한다."""
import json
from pathlib import Path


def before_jiyeon_installation_updates(products):
    fixture = json.loads((Path(__file__).parent / 'fixtures/jiyeon-installation-updates-20261216.json').read_text(encoding='utf8'))
    assert set(fixture['changes']) == {'T873MEE111', 'S836MEE022', 'B053S14', 'K135LW123'}
    out = []
    for product in products:
        change = fixture['changes'].get(product['sku']) if product else None
        if change:
            assert {k: product.get(k) for k in change['after']} == change['after'], product['sku']
            product = {**product, **change['before']}
            for key in change['absent_before']:
                product.pop(key, None)
        out.append(product)
    return out
