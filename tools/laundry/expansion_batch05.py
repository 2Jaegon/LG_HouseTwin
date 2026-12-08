"""Stage five exact traditional-interface SKUs using three audited prior native families."""
import copy,json,re
from pathlib import Path
from expansion_r6 import ROOT,MODELS,dump,digest
QA=ROOT/'docs/laundry/expansion-60/batch-05'
SKUS=['F24WDLPR','F24VDSPR','F24WDWPR','F21VDSKR','F19WDWPR']
GROUPS={s:'LW-F24-Traditional-830-r6' if s.startswith('F24') else 'LW-F21-Traditional-770-r6' if s=='F21VDSKR' else 'LW-F19-WhiteDoor-770-r6' for s in SKUS}
PALETTES={s:{'front':'#737775' if s in ['F24VDSPR','F21VDSKR'] else '#efefeb','cabinet':'#737775' if s in ['F24VDSPR','F21VDSKR'] else '#efefeb','metallic':.5 if s in ['F24VDSPR','F21VDSKR'] else .03,'roughness':.37 if s in ['F24VDSPR','F21VDSKR'] else .4,'inner_door':'#8a9091','accent':'#b6a283' if s=='F24WDLPR' else '#b9c0c2'} for s in SKUS}

def stage():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    manuals={r['sku']:r for r in json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'))}
    template=json.loads((MODELS/'FX25GAR/metadata/contract.json').read_text(encoding='utf-8'))
    for sku in SKUS:
        row=next(r for r in plan['selected']['washers'] if r['sku']==sku)
        assert row['identity_verified'] and row['personal_orderable'] and row['full_sales_code']==sku+'.AKOR2'
        specs={i['name']:i['value'] for u in row['spec_units'] for section in u['sections'] for i in section['items']}
        dims=[int(v) for v in re.findall(r'\d+',specs['크기 (WxHxD, mm)'])];opened=[int(v) for v in re.findall(r'\d+',specs['도어 열림 시 크기 (WxHxD, mm)'].replace(',',''))]
        assert dims==[700,990,830 if sku.startswith('F24') else 770]
        assert opened==[700,990,1410 if dims[2]==830 else 1360]
        c=copy.deepcopy(template);c.update(sku=sku,full_sales_code=row['full_sales_code'],name=row['model_info']['modelDisplayName'],release_month=row['release_month'],official_rank=row['official_rank'],geometry_group=GROUPS[sku],outer_dimensions_mm=dict(zip(['width','height','depth'],dims)))
        c['sources']={'product':row['source'],'support':manuals[sku]['support_source']};c['asset']['file']='lg-laundry/'+sku+'-interactive.glb'
        c['commerce']={**{k:row[k] for k in ['sku','full_sales_code','source','release_month','official_rank']},'rank_scope':row['rank_scope'],'sale_status':row['status'],'button_evidence':row['button_evidence'],'new_purchase_eligible':True,'model_ready':False,'purchase_catalog_visible':False,'review_only':True}
        c['finish']={'name':specs['색상'],'hex_approx':PALETTES[sku]['front'],'cabinet_hex_approx':PALETTES[sku]['cabinet'],'inner_door_hex_approx':PALETTES[sku]['inner_door'],'accent_hex_approx':PALETTES[sku]['accent'],'measured_color':False,'calibration_note':'Exact SKU photo based PBR estimate; not colorimetry or manufacturer optical data.'}
        gallery=Path(row['source']['file']).parent/'gallery';open_photo=4 if sku=='F24WDLPR' else 5;control_photo=8 if sku=='F21VDSKR' else 9
        c['appearance_interface']={'control_profile':'plain_dial_right_led','geometry_profile':'traditional_white_door' if sku=='F19WDWPR' else 'traditional_dial','display_readout_scope':'Static decorative type example; no appliance telemetry or real program duration','source':{'file':(gallery/f'{control_photo:02}.jpg').as_posix(),'sha256':digest(ROOT/gallery/f'{control_photo:02}.jpg'),'official_url':row['source']['url'],'checked_at':row['source']['checked_at']}}
        if sku=='F21VDSKR':c['appearance_interface']['additional_required_render_views']=['open-side.png']
        c['motion'].update(direction_evidence=(gallery/f'{open_photo:02}.jpg').as_posix(),official_pivot_mm=None,official_max_angle_deg=None,official_handle_projection_mm=None,swept_envelope_official=None)
        c['motion']['official_open_depth'].update(value=opened[2],source=row['source'])
        c['motion']['preview'].update(pivot_m=[-.282,.55,dims[2]/2000-.03],angle_deg=115,angle_source=f'Exact SKU opened photo{open_photo:02}; photo-based display pose, not verified maximum or actual pivot.',physical_collision_eligible=False)
        c['installation']={'manual':{**manuals[sku],'model':sku,'page':None,'unit':None,'datum':None,'exact_support_current_link_verified':True},'profiles':{},'required_unverified':['actual_door_path','exact_kit_offsets_installed_height','actual_water_and_drain_routes','manufacturer_total_hose_limits','floor_power_hidden_pipes_delivery_assembly_access'],'power':{'voltage':220,'frequency_hz':60,'source':row['source'],'locator':'고지정보 / 정격전압'}}
        c['geometry_reuse']={'approved':False,'derived_group':GROUPS[sku],'prior_native_family_reused':True,'scope':'Prior native feet/side presses/grips retained; new hollow cabinet/drum, moving door and curved traditional control fascia. No physical port/kit interface equivalence is asserted.','comparison':'docs/laundry/expansion-60/batch-05/geometry-comparison.json'}
        c['qa']={'appearance_closed_score':None,'appearance_open_score':None,'appearance_revision':'r6-batch05','release_gate':'review_pending','editor_verified':False,'physical_installation_approved':False};dump(MODELS/sku/'metadata/contract.json',c)
    p=MODELS/'shared/asset-registry-r6.json';registry=json.loads(p.read_text(encoding='utf-8'));registry['review_skus']=list(dict.fromkeys(registry['review_skus']+SKUS));dump(p,registry)
    dump(QA/'progress.json',{'revision':'r6-batch05','review_skus':SKUS,'new_completed_skus':0,'used_geometry_groups':sorted(set(GROUPS.values())),'catalog_geometry_groups_added_after_review':3,'prior_native_families_reused':3,'new_openable_derived_shapes':3,'color_cad_clones':False,'appearance_approved':False,'actual_editor_verified':False,'physical_installation_approved':False})
    print('FIVE_TRADITIONAL_MODELS_STAGED_FOR_REVIEW_ONLY')

if __name__=='__main__':stage()
