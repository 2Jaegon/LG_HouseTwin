"""R7의 데이터와 검증된 웹 자산만 이관한다. 첨부 소스 코드·명령은 실행하지 않는다."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[2]
MODELS=ROOT/'apps/web/models/products'
ARCHIVE=ROOT/'archive/laundry-r6-replaced-2026-12-09'
REVISION='LG-Laundry-R7-56-Web'
CATEGORIES={'washer','dryer','wash_tower'}
PREFIX='integration/laundry/host-r7/payload/'

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
def sha(data):return hashlib.sha256(data).hexdigest()

def import_archive(path:Path,baseline:str='cc272656'):
    if not re.fullmatch(r'[0-9a-f]{7,40}',baseline):raise ValueError('baseline은 로컬 커밋 해시여야 해요')
    def previous(name):return json.loads(subprocess.check_output(['git','show',f'{baseline}:{name}'],cwd=ROOT,text=True,encoding='utf-8'))
    old_index=previous('apps/web/models/products/index.json')['models']
    old_handoff=previous('apps/web/models/products/handoff.json')['models']
    old_lineup=previous('data/catalog/lineup.json')['models']
    registry_file=ROOT/'data/catalog/laundry_r6.json'
    registry=read(registry_file);index=read(MODELS/'index.json');handoff=read(MODELS/'handoff.json')
    lineup=read(ROOT/'data/catalog/lineup.json');products=read(ROOT/'data/catalog/products.json')['products']
    cats={p['sku']:p['category'] for p in products}
    digest=hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
    with ZipFile(path) as z:
        catalog=json.loads(z.read('MODEL-CATALOG.json'));rows=catalog['models']
        ids={r['sku'] for r in rows}
        assert len(rows)==len(ids)==56
        assert all(re.fullmatch(r'[A-Z0-9]+',sku) for sku in ids)
        assert ids==set(registry['models']) and len({r['full_sales_code'] for r in rows})==56
        supplied_index=json.loads(z.read(PREFIX+'apps/web/models/products/index.json'))['models']
        supplied_handoff=json.loads(z.read(PREFIX+'apps/web/models/products/handoff.json'))['models']
        supplied_registry=json.loads(z.read(PREFIX+'data/catalog/laundry_r6.json'))['models']
        manifest=json.loads(z.read('integration/laundry/host-r7/manifest.json'))['files']
        for row in rows:
            sku=row['sku'];source=row['assets']['interactive'];entry=supplied_index[sku]
            assert source['file']==f'models/lg/laundry/{sku}/web/{sku}-interactive.glb'
            raw=z.read(source['file']);assert sha(raw)==source['sha256'] and len(raw)==source['bytes']
            assert row['category']==registry['models'][sku]['category']==cats[sku]
            assert row['outer_dimensions_mm']==registry['models'][sku]['dimensions_mm']
            filename=entry['file'];target=(MODELS/filename).resolve()
            assert target.parent==MODELS.resolve() and re.fullmatch(sku+r'-interactive-[0-9a-f]{6}\.glb',filename)
            member=PREFIX+'apps/web/models/products/'+filename
            if member in z.namelist():
                packed=z.read(member)
                assert sha(packed)==manifest['apps/web/models/products/'+filename]['after_sha256']==entry['asset_sha256']
                target.write_bytes(packed)
            else:assert target.is_file() and sha(target.read_bytes())==entry['asset_sha256']
            index['models'][sku]=copy.deepcopy(entry)
            info={**handoff['models'][sku],**copy.deepcopy(supplied_handoff[sku])}
            info.update(package_id=REVISION,asset_revision='R7',archive_sha256=digest,raw_sha256=source['sha256'])
            handoff['models'][sku]=info
            model=registry['models'][sku]
            model.update(raw_sha256=source['sha256'],archive_sha256=digest,asset_revision='R7',
                         raw_bytes=source['bytes'],web_sha256=entry['asset_sha256'],web_bytes=target.stat().st_size,
                         geometry_reused=old_index[sku]['file']==filename,physical_installation_approved=False)
            if 'rear_appearance' in supplied_registry[sku]:
                rear=copy.deepcopy(supplied_registry[sku]['rear_appearance'])
                assert rear.get('mechanical_dimensions_verified') is False
                assert rear.get('display_positions_are_connection_points') is False
                model['rear_appearance']=rear
            rig_file=(MODELS/entry['rig']).resolve();assert rig_file.is_relative_to((MODELS/'rigs').resolve())
            rig=read(rig_file);assert rig['physical_collision_eligible'] is False
            assert all(h['official_max_deg'] is None for h in rig['hinges'].values())
            rig['package_id']=REVISION;save(rig_file,rig)
            if model['purchase_eligible']:
                lineup['models'][sku]={**lineup['models'][sku],'family_id':REVISION+':'+model['geometry_group']}
            else:lineup['models'].pop(sku,None)
    retired=sorted(s for s in old_lineup if cats.get(s) in CATEGORIES and s not in ids)
    for sku in retired:lineup['models'].pop(sku,None)
    registry.update(revision=REVISION,archive_sha256=digest,asset_imported_at='2026-12-09')
    used={v['file'] for v in index['models'].values()}|{v['file'] for v in read(MODELS/'companions.json')['models'].values()}
    assert ARCHIVE.resolve().is_relative_to(ROOT.resolve());ARCHIVE.mkdir(parents=True,exist_ok=True)
    archived=[];changed=0
    for sku in sorted(ids):
        old=old_index[sku];current=index['models'][sku]
        if old['file']==current['file']:continue
        changed+=1;name=old['file']
        assert name not in used
        source=(MODELS/name).resolve();target=(ARCHIVE/name).resolve()
        assert source.parent==MODELS.resolve() and target.parent==ARCHIVE.resolve()
        if source.exists():
            assert sha(source.read_bytes())==old['asset_sha256']
            if target.exists():assert sha(target.read_bytes())==old['asset_sha256'];source.unlink()
            else:shutil.move(str(source),str(target))
        assert sha(target.read_bytes())==old['asset_sha256']
        archived.append({'file':name,'sha256':old['asset_sha256'],'bytes':target.stat().st_size})
    assert changed==36 and len(ids)-changed==20
    report={'revision':REVISION,'baseline':baseline,'archive_sha256':digest,'source_archive':path.name,
            'archive':ARCHIVE.relative_to(ROOT).as_posix(),'archived_files':archived,'changed_models':changed,
            'reused_models':20,'retired_from_new_selection':retired,
            'previous_metadata':{'index':{s:old_index.get(s) for s in sorted(ids)},
                                 'handoff':{s:old_handoff.get(s) for s in sorted(ids)},
                                 'lineup':{s:old_lineup.get(s) for s in sorted(ids|set(retired))}},
            'budget':{'active_bytes':sum((MODELS/n).stat().st_size for n in used),'maximum_active_bytes':275_000_000}}
    assert report['budget']['active_bytes']<=275_000_000
    save(registry_file,registry);save(MODELS/'index.json',index);save(MODELS/'handoff.json',handoff)
    save(ROOT/'data/catalog/lineup.json',lineup);save(ROOT/'data/models/laundry-r7-2026-12-09.json',report)
    (ARCHIVE/'README.md').write_text('R7로 교체되어 활성 index·동반 모델에 참조가 없는 이전 R6 GLB36개다. 원래 파일명과 SHA는 data/models/laundry-r7-2026-12-09.json에 있다. 기존 SKU·집 데이터·설치 근거는 삭제하지 않는다.\n',encoding='utf-8')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('archive',type=Path);parser.add_argument('--baseline',default='cc272656')
    args=parser.parse_args();result=import_archive(args.archive,args.baseline)
    print(json.dumps({k:result[k] for k in ('changed_models','reused_models','budget')}))
