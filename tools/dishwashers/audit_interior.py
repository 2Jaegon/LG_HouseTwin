"""Compare factual contracts with the previous delivery; appearance is preview only."""
from research import *
import copy,subprocess

BASELINE='b61ae713f465a65b6b3218bb0dd754d5e6167588'

def main():
    rows=[]
    for sku in ORDER:
        p=OUT/sku/'metadata/contract.json';rel=p.relative_to(ROOT).as_posix()
        old=json.loads(subprocess.check_output(['git','show',BASELINE+':'+rel],cwd=ROOT))
        current=json.loads(p.read_text('utf8'));a=copy.deepcopy(old);b=copy.deepcopy(current)
        before_preview=a['motion'].pop('preview');after_preview=b['motion'].pop('preview')
        assert a==b,sku+' factual contract changed'
        for key in ['axis','max_angle_deg','rack_travel_mm','auto_angle_deg']:
            assert current['motion'][key]['value'] is None
        assert not current['installation'].get('approved_alternatives',[])
        rows.append({'sku':sku,'geometry_group':current['geometry_group'],'contract_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                     'all_factual_fields_unchanged':True,'unsupported_physical_motion_values_remain_null':True,
                     'installation_rules_and_sources_unchanged':True,
                     'preview_before':before_preview,'preview_after':after_preview,
                     'official_photo':f'models/lg/dishwashers/{sku}/references/gallery/'+('03.jpg' if sku in ['DUE4BGL1E','DUE1BGL1E'] else '02.jpg'),
                     'official_source':current['sources']['product']['url']})
    report={'passed':True,'date':'2026-12-03','baseline_commit':BASELINE,'sku_count':len(rows),
            'installation_fact_changes':0,'physical_unknowns_filled':0,
            'appearance_method':'Own editable geometry reconstructed from saved exact-SKU official photos. No official photo textures or generated proof images.',
            'preview_changes':'Estimated hinge height, door lower-edge envelope, rack support height and complete visible rack envelopes. These do not certify actual kinematics.',
            'records':rows}
    dump(ROOT/'docs/dishwashers/interior-fact-audit.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='records'},ensure_ascii=False))

if __name__=='__main__':main()
