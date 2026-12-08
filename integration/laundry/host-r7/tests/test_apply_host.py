import importlib.util,json,hashlib
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('apply_host',Path(__file__).parents[1]/'apply_host.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

@pytest.fixture
def setup(tmp_path,monkeypatch):
    target=tmp_path/'app';bundle=tmp_path/'bundle';files={}
    for name,old,new in [('services/core/core/service.py',b'original service',b'laundry service'),('apps/web/js/laundrypanel.js',None,b'new panel')]:
        p=target/name;p.parent.mkdir(parents=True,exist_ok=True)
        if old is not None:p.write_bytes(old)
        p=bundle/'payload'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(new)
        files[name]={'before_sha256':mod.sha(old) if old is not None else None,'after_sha256':mod.sha(new),'bytes':len(new)}
    (bundle/'manifest.json').write_text(json.dumps({'revision':'fixture','files':files}),encoding='utf8')
    for name in ['storage/project.json','apps/web/models/products/fridge.glb']:
        p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'PRESERVE')
    monkeypatch.setattr(mod,'HERE',bundle)
    return target,bundle,tmp_path/'receipt.json'

def test_apply_and_rollback_preserve_other_appliance_and_project_bytes(setup):
    target,bundle,receipt=setup
    assert mod.apply(target,receipt)['passed']
    assert (target/'services/core/core/service.py').read_bytes()==b'laundry service'
    assert mod.rollback(target,receipt)['passed']
    assert (target/'services/core/core/service.py').read_bytes()==b'original service'
    assert not (target/'apps/web/js/laundrypanel.js').exists()
    assert (target/'storage/project.json').read_bytes()==(target/'apps/web/models/products/fridge.glb').read_bytes()==b'PRESERVE'

def test_late_preflight_conflict_prevents_all_mutation(setup):
    target,bundle,receipt=setup
    p=target/'apps/web/js/laundrypanel.js';p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'OTHER WORK')
    with pytest.raises(ValueError,match='Preflight refused'):mod.apply(target,receipt)
    assert (target/'services/core/core/service.py').read_bytes()==b'original service'
    assert not receipt.exists()

def test_rollback_preserves_changes_made_after_apply(setup):
    target,bundle,receipt=setup
    mod.apply(target,receipt)
    (target/'apps/web/js/laundrypanel.js').write_bytes(b'NEWER WORK')
    with pytest.raises(ValueError,match='Rollback conflict'):mod.rollback(target,receipt)
    assert (target/'services/core/core/service.py').read_bytes()==b'laundry service'
    assert (target/'apps/web/js/laundrypanel.js').read_bytes()==b'NEWER WORK'

def test_change_during_apply_is_preserved_and_earlier_writes_are_restored(setup,monkeypatch):
    target,bundle,receipt=setup
    original=mod.atomic
    def competing_writer(path,raw):
        original(path,raw)
        if path==target/'services/core/core/service.py' and raw==b'laundry service':
            p=target/'apps/web/js/laundrypanel.js';p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'CONCURRENT WORK')
    monkeypatch.setattr(mod,'atomic',competing_writer)
    with pytest.raises(ValueError,match='Target changed during apply'):mod.apply(target,receipt)
    assert (target/'services/core/core/service.py').read_bytes()==b'original service'
    assert (target/'apps/web/js/laundrypanel.js').read_bytes()==b'CONCURRENT WORK'
