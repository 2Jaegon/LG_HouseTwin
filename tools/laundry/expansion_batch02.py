"""Next eleven exact dryer candidates; reuse reviewed native families, never register drafts by count."""
from pathlib import Path
import json
import expansion_r6 as common
from batch02_sources import QA,SKUS
ROOT=common.ROOT;MODELS=common.MODELS;dump=common.dump;digest=common.digest
COLORS={'RD25VSR':('#686b65','#131718',.45),'RD25ESER':('#ece8dc','#131718',.03),'RD25TSR':('#b4a497','#131718',.03),
        'RD20WNR':('#efefeb','#efefeb',.03),'RD21GSGR':('#354942','#131718',.03),'RD25GSGR':('#354942','#131718',.03),
        'RD20GNGR':('#354942','#131718',.03),'RD20KNR':('#272b29','#131718',.08),'RD25ASR':('#bca398','#131718',.03),
        'RD25ISR':('#efefeb','#efefeb',.03),'RD25IS':('#efefeb','#efefeb',.03)}
PALETTES={s:{'front':v[0],'cabinet':v[1],'metallic':v[2],'roughness':.35 if v[2]>.4 else .4} for s,v in COLORS.items()}
PALETTES['RD20WNR']['inner_door']='#a3a5a3'
GROUPS={s:'LD-RD25-Steam-824-r6' if s.startswith('RD25') else 'LD-RD20-Steam-824-r6' if s=='RD21GSGR' else 'LD-RD20ENER-824' for s in SKUS}

def stage():
    common.SKUS=SKUS;common.QA=QA;common.PALETTES=PALETTES;common.GROUPS=GROUPS
    common.stage()
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    for sku in SKUS:
        row=next(r for r in plan['selected']['dryers'] if r['sku']==sku)
        path=MODELS/sku/'metadata/contract.json';c=json.loads(path.read_text(encoding='utf-8'))
        c['name']=row['model_info']['modelDisplayName']
        index=5 if sku.startswith('RD25') else 4
        c['motion']['direction_evidence']=(Path(row['source']['file']).parent/'gallery'/f'{index:02}.jpg').as_posix()
        c['motion']['preview']['angle_source']=f'Exact SKU official open photo{index:02}; visualization only, mechanical maximum and pivot unknown.'
        c['geometry_reuse']['comparison']='docs/laundry/expansion-60/batch-02/geometry-comparison.json'
        c['qa']['appearance_revision']='r6-batch02'
        dump(path,c)
    registry=MODELS/'shared/asset-registry-r6.json';value=json.loads(registry.read_text(encoding='utf-8'))
    value['review_skus']=list(dict.fromkeys(value['review_skus']+SKUS));dump(registry,value)
    dump(QA/'progress.json',{'revision':'r6-batch02','candidate_skus':SKUS,'new_completed_skus':0,'used_geometry_groups':sorted(set(GROUPS.values())),'new_unique_shapes':1,'reused_existing_shapes':2,'appearance_approved':False,'editor_verified':False,'installation_approved':False})
    print('BATCH02_STAGED_FOR_REVIEW',len(SKUS))

if __name__=='__main__':stage()
