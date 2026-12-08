"""Stage two exact FX23 washers only after front/door/control/side/manual comparison."""
import copy,json,re
from pathlib import Path
from expansion_r6 import ROOT,MODELS,dump,digest
QA=ROOT/'docs/laundry/expansion-60/batch-03';SKUS=['FX23GNGR','FX23WNAR']
GROUPS={s:'LW-FX25' for s in SKUS}
PALETTES={'FX23GNGR':{'front':'#263b33','cabinet':'#131718','metallic':.03,'inner_door':'#343a38'},'FX23WNAR':{'front':'#efefeb','cabinet':'#efefeb','metallic':.03,'inner_door':'#a3a5a3'}}

def stage():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'));manuals={r['sku']:r for r in json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'))}
    original=json.loads((MODELS/'FX25GAR/metadata/contract.json').read_text(encoding='utf-8'))
    for sku in SKUS:
        row=next(r for r in plan['selected']['washers'] if r['sku']==sku);specs={i['name']:i['value'] for u in row['spec_units'] for section in u['sections'] for i in section['items']}
        assert row['identity_verified'] and row['personal_orderable'] and row['full_sales_code']==sku+'.AKOR2'
        assert [int(v) for v in re.findall(r'\d+',specs['크기 (WxHxD, mm)'])]==[700,990,830]
        assert [int(v) for v in re.findall(r'\d+',specs['도어 열림 시 크기 (WxHxD, mm)'].replace(',',''))]==[700,990,1410]
        c=copy.deepcopy(original);c.update(sku=sku,full_sales_code=row['full_sales_code'],name=row['model_info']['modelDisplayName'],release_month=row['release_month'],official_rank=row['official_rank'],geometry_group=GROUPS[sku])
        c['sources']={'product':row['source'],'support':manuals[sku]['support_source']};c['asset']['file']='lg-laundry/'+sku+'-interactive.glb'
        c['commerce']={**{k:row[k] for k in ['sku','full_sales_code','source','release_month','official_rank']},'rank_scope':row['rank_scope'],'sale_status':row['status'],'button_evidence':row['button_evidence'],'new_purchase_eligible':True,'model_ready':False,'purchase_catalog_visible':False,'review_only':True}
        c['finish']={'name':specs['색상'],'hex_approx':PALETTES[sku]['front'],'cabinet_hex_approx':PALETTES[sku]['cabinet'],'inner_door_hex_approx':PALETTES[sku]['inner_door'],'measured_color':False,'calibration_note':'Exact-SKU official photos; visual PBR estimate, not measured paint or moulded polymer.'}
        gallery=Path(row['source']['file']).parent/'gallery';c['motion'].update(direction_evidence=(gallery/'05.jpg').as_posix(),official_pivot_mm=None,official_max_angle_deg=None,official_handle_projection_mm=None,swept_envelope_official=None)
        c['motion']['official_open_depth'].update(value=1410,source=row['source'])
        c['motion']['preview'].update(angle_deg=115,angle_source='Exact-SKU official open photo05 and side09; approximate visualization posture, never a verified mechanical maximum.',physical_collision_eligible=False)
        c['installation']={'manual':{**manuals[sku],'model':sku,'page':None,'unit':None,'datum':None,'exact_support_current_link_verified':True},'profiles':{},'required_unverified':['actual_door_path','exact_kit_offsets_installed_height','actual_water_and_drain_routes','manufacturer_total_hose_limits','floor_power_hidden_pipes_delivery_assembly_access'],'power':{'voltage':220,'frequency_hz':60,'source':row['source'],'locator':'고지정보 / 정격전압'}}
        c['geometry_reuse']={'approved':False,'candidate_source_group':'LW-FX25','derived_group':'LW-FX25','scope':'Shared display envelope, round LCD control/door/drawer and side press layout candidate; exact connection/mount coordinates remain unverified.','comparison':'docs/laundry/expansion-60/batch-03/geometry-comparison.json'}
        c['qa']={'appearance_closed_score':None,'appearance_open_score':None,'appearance_revision':'r6-batch03','release_gate':'review_pending','editor_verified':False,'physical_installation_approved':False};dump(MODELS/sku/'metadata/contract.json',c)
    p=MODELS/'shared/asset-registry-r6.json';r=json.loads(p.read_text(encoding='utf-8'));r['review_skus']=list(dict.fromkeys(r['review_skus']+SKUS));dump(p,r)
    dump(QA/'progress.json',{'revision':'r6-batch03','review_skus':SKUS,'new_completed_skus':0,'used_geometry_groups':['LW-FX25'],'new_unique_shapes':0,'reused_existing_shapes':1,'appearance_approved':False,'actual_editor_verified':False,'physical_installation_approved':False})
    print('FX23_TWO_STAGED_FOR_REVIEW_ONLY')

if __name__=='__main__':stage()
