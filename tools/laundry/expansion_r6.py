"""Stage exact-SKU assets for review. A staged model is never a released model."""
from pathlib import Path
import copy, hashlib, json, re

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / 'models/lg/laundry'
QA = ROOT / 'docs/laundry/expansion-60/batch-01'
SKUS = ['RD20KNTR', 'RD21ESER', 'RD20WSQR', 'RD20VNR']
PALETTES = {
    'RD20KNTR': {'front': '#272b29', 'cabinet': '#131718', 'metallic': .08},
    'RD21ESER': {'front': '#ece8dc', 'cabinet': '#131718', 'metallic': .03},
    'RD20WSQR': {'front': '#efefeb', 'cabinet': '#efefeb', 'metallic': .03},
    'RD20VNR': {'front': '#686b65', 'cabinet': '#131718', 'metallic': .45},
}
GROUPS = {s:('LD-RD20-Steam-824-r6' if s in ['RD21ESER','RD20WSQR'] else 'LD-RD20ENER-824') for s in SKUS}

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def stage():
    plan = json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    manuals = {r['sku']: r for r in json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'))}
    old = json.loads((MODELS/'RD20ENER/metadata/contract.json').read_text(encoding='utf-8'))
    rows = []
    for sku in SKUS:
        record = next(r for r in plan['selected']['dryers'] if r['sku']==sku)
        specs = {i['name']:i['value'] for u in record['spec_units'] for s in u['sections'] for i in s['items']}
        assert record['identity_verified'] and record['full_sales_code']==sku+'.AKOR'
        assert [int(n) for n in re.findall(r'\d+', specs['크기 (WxHxD, mm)'])]==[700,990,824]
        source = record['source']
        c = copy.deepcopy(old)
        c.update(sku=sku, full_sales_code=record['full_sales_code'], release_month=record['release_month'], official_rank=record['official_rank'],geometry_group=GROUPS[sku])
        c['sources']={'product':source, 'support':manuals[sku]['support_source']}
        c['asset']['file']='lg-laundry/'+sku+'-interactive.glb'
        c['commerce']={**{k:record[k] for k in ['sku','full_sales_code','source','release_month','official_rank']},
                       'rank_scope':record['rank_scope'], 'sale_status':record['status'],
                       'button_evidence':record['button_evidence'], 'new_purchase_eligible':record['personal_orderable'],
                       'model_ready':False, 'purchase_catalog_visible':False, 'review_only':True}
        c['finish']={'name':specs['색상'], 'hex_approx':PALETTES[sku]['front'], 'cabinet_hex_approx':PALETTES[sku]['cabinet'],
                     'front_metallic_estimate':PALETTES[sku]['metallic'], 'measured_color':False,
                     'calibration_note':'Exact-SKU official front, three-quarter and open photos; photo-estimated PBR, not measured paint.'}
        gallery=Path(record['source']['file']).parent/'gallery'
        c['motion'].update(direction_evidence=(gallery/'04.jpg').as_posix(), official_pivot_mm=None,
                           official_max_angle_deg=None,official_handle_projection_mm=None,swept_envelope_official=None)
        c['motion']['official_open_depth'].update(source=source,value=1380)
        c['motion']['preview'].update(angle_deg=120,angle_source='Exact-SKU open photo04; approximate visualization pose, not maximum angle.',physical_collision_eligible=False)
        c['installation']={'manual':{**manuals[sku], 'model':sku, 'page':None, 'unit':None, 'datum':None,
                                    'exact_support_current_link_verified':True},
                           'profiles':{}, 'required_unverified':['model_specific_clearances','actual_door_path','delivery_route','site_power_water_drain','floor_level','kit_mounting_geometry','drain_mode_and_hose_conditions'],
                           'power':{'voltage':220,'frequency_hz':60,'source':source,'locator':'고지정보 / 정격전압'}}
        c['geometry_reuse']={'approved':False, 'candidate_source_group':'LD-RD20ENER-824', 'derived_group':GROUPS[sku],
                             'scope':'Cosmetic shared body candidate; exact installation connections are still separately unverified.',
                             'comparison':'docs/laundry/expansion-60/batch-01/geometry-comparison.json'}
        c['qa']={'appearance_closed_score':None,'appearance_open_score':None,'appearance_revision':'r6',
                 'release_gate':'review_pending','editor_verified':False,'physical_installation_approved':False}
        dump(MODELS/sku/'metadata/contract.json',c)
        rows.append({'sku':sku,'full_sales_code':c['full_sales_code'],'stage':'metadata_and_reference_ready','appearance_approved':False,'editor_verified':False})
    dump(QA/'progress.json',{'date':'2026-12-07','batch':1,'skus':rows,'new_unique_shapes':0,'shared_existing_geometry_candidate':'LD-RD20ENER-824','physical_installation_approved':False})
    registry=MODELS/'shared/asset-registry-r6.json'
    if not registry.exists():
        dump(registry,{'schema_version':1,'legacy_skus':['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN'],
                       'release_approved':[],'review_skus':SKUS,'note':'Review entries require explicit --include-review-assets for isolated editor QA; never default-published.'})
    print('STAGED',SKUS)

if __name__=='__main__':
    stage()
