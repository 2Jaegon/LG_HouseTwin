"""Stage five exact FG washers only after front/door/control/side/manual comparison."""
import copy,json,re
from pathlib import Path
from expansion_r6 import ROOT,MODELS,dump,digest
QA=ROOT/'docs/laundry/expansion-60/batch-04';SKUS=['FG19VNR','FG19WNR','FG21GNR','FG21KNR','FG21VNR']
GROUPS={s:'LW-FG19-21-770-r6' for s in SKUS}
PALETTES={'FG19VNR':{'front':'#727675','cabinet':'#15181a','metallic':.55,'roughness':.33,'inner_door':'#3e4443'},'FG19WNR':{'front':'#efefeb','cabinet':'#efefeb','metallic':.03,'inner_door':'#3e4443'},'FG21GNR':{'front':'#26332e','cabinet':'#15181a','metallic':.03,'inner_door':'#3e4443'},'FG21KNR':{'front':'#282a2b','cabinet':'#141618','metallic':.12,'inner_door':'#3e4443'},'FG21VNR':{'front':'#727675','cabinet':'#15181a','metallic':.55,'roughness':.33,'inner_door':'#3e4443'}}

def stage():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'));manuals={r['sku']:r for r in json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'))}
    original=json.loads((MODELS/'FG24EN/metadata/contract.json').read_text(encoding='utf-8'))
    for sku in SKUS:
        row=next(r for r in plan['selected']['washers'] if r['sku']==sku);specs={i['name']:i['value'] for u in row['spec_units'] for section in u['sections'] for i in section['items']}
        assert row['identity_verified'] and row['personal_orderable'] and row['full_sales_code']==sku+'.AKOR2'
        assert [int(v) for v in re.findall(r'\d+',specs['크기 (WxHxD, mm)'])]==[700,990,770]
        assert [int(v) for v in re.findall(r'\d+',specs['도어 열림 시 크기 (WxHxD, mm)'].replace(',',''))]==[700,990,1360]
        c=copy.deepcopy(original);c.update(sku=sku,full_sales_code=row['full_sales_code'],name=row['model_info']['modelDisplayName'],release_month=row['release_month'],official_rank=row['official_rank'],geometry_group=GROUPS[sku],outer_dimensions_mm={'width':700,'height':990,'depth':770})
        c['sources']={'product':row['source'],'support':manuals[sku]['support_source']};c['asset']['file']='lg-laundry/'+sku+'-interactive.glb'
        c['commerce']={**{k:row[k] for k in ['sku','full_sales_code','source','release_month','official_rank']},'rank_scope':row['rank_scope'],'sale_status':row['status'],'button_evidence':row['button_evidence'],'new_purchase_eligible':True,'model_ready':False,'purchase_catalog_visible':False,'review_only':True}
        c['finish']={'name':specs['색상'],'hex_approx':PALETTES[sku]['front'],'cabinet_hex_approx':PALETTES[sku]['cabinet'],'inner_door_hex_approx':PALETTES[sku]['inner_door'],'measured_color':False,'calibration_note':'Exact-SKU official photos; visual PBR estimate, not measured paint or moulded polymer.'}
        gallery=Path(row['source']['file']).parent/'gallery';open_photo=9 if sku=='FG19VNR' else 5;c['motion'].update(direction_evidence=(gallery/f'{open_photo:02}.jpg').as_posix(),official_pivot_mm=None,official_max_angle_deg=None,official_handle_projection_mm=None,swept_envelope_official=None)
        control_photo=10 if sku=='FG21KNR' else 12
        c['appearance_interface']={'control_profile':'plain_dial_right_led','source':{'file':(gallery/f'{control_photo:02}.jpg').as_posix(),'sha256':digest(ROOT/gallery/f'{control_photo:02}.jpg'),'official_url':row['source']['url'],'checked_at':row['source']['checked_at']}}
        if sku=='FG19VNR':c['appearance_interface']['additional_required_render_views']=['open-side.png']
        c['motion']['official_open_depth'].update(value=1360,source=row['source'])
        c['motion']['preview'].update(pivot_m=[-.282,.55,.355],angle_deg=115,angle_source=f'Exact-SKU official opened photo{open_photo:02}; photo-based visualization posture only, never a verified mechanical maximum.',physical_collision_eligible=False)
        c['installation']={'manual':{**manuals[sku],'model':sku,'page':None,'unit':None,'datum':None,'exact_support_current_link_verified':True},'profiles':{},'required_unverified':['actual_door_path','exact_kit_offsets_installed_height','actual_water_and_drain_routes','manufacturer_total_hose_limits','floor_power_hidden_pipes_delivery_assembly_access'],'power':{'voltage':220,'frequency_hz':60,'source':row['source'],'locator':'고지정보 / 정격전압'}}
        c['geometry_reuse']={'approved':False,'candidate_source_group':'LW-FG24EN','derived_group':GROUPS[sku],'scope':'Shared display shape across these five exact 770mm SKUs; new shallower cabinet and drum, plain dial. Foot/port/mount equivalence not asserted.','comparison':'docs/laundry/expansion-60/batch-04/geometry-comparison.json'}
        c['qa']={'appearance_closed_score':None,'appearance_open_score':None,'appearance_revision':'r6-batch04','release_gate':'review_pending','editor_verified':False,'physical_installation_approved':False};dump(MODELS/sku/'metadata/contract.json',c)
    p=MODELS/'shared/asset-registry-r6.json';r=json.loads(p.read_text(encoding='utf-8'));r['review_skus']=list(dict.fromkeys(r['review_skus']+SKUS));dump(p,r)
    dump(QA/'progress.json',{'revision':'r6-batch04','review_skus':SKUS,'new_completed_skus':0,'used_geometry_groups':['LW-FG19-21-770-r6'],'new_unique_shapes':1,'reused_existing_shapes':0,'appearance_approved':False,'actual_editor_verified':False,'physical_installation_approved':False})
    print('FG_FIVE_STAGED_FOR_REVIEW_ONLY')

if __name__=='__main__':stage()
