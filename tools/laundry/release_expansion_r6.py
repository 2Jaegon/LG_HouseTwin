"""Release only the exact binaries linked to scored images and actual-editor receipts."""
import json,copy
from pathlib import Path
from expansion_r6 import ROOT,MODELS,QA,SKUS,GROUPS,dump,digest
REVISION='r6-batch01'
PLAN_CATEGORY='dryers'

def rubric_for(contract):
    sku='FX25GAR' if contract['category']=='washer' else 'RD20ENER'
    template=next(x for x in json.loads((ROOT/'docs/laundry/visual-review.json').read_text(encoding='utf-8')) if x['sku']==sku)
    interface=contract.get('appearance_interface',{})
    if contract['category']=='wash_tower':
        source=interface['source'];assert digest(ROOT/source['file'])==source['sha256']
        domain=next(x for x in template['closed']['items'] if x['domain']=='glass_controls_and_detail')
        domain['criteria'][0]['name']='해당 원바디 중앙 조작부·상하 독립 표시'
        finishes=next(x for x in template['closed']['items'] if x['domain']=='color_and_material')
        finishes['criteria'][0]['name']='해당 SKU 세탁부·건조부 도장 색조'
        finishes['criteria'][4]['name']='해당 SKU 측판·상판 색·재질'
    if interface.get('control_profile')=='plain_dial_right_led':
        source=interface['source'];assert digest(ROOT/source['file'])==source['sha256']
        domain=next(x for x in template['closed']['items'] if x['domain']=='glass_controls_and_detail')
        assert domain['criteria'][0]['name']=='다이얼 내부 LCD'
        domain['criteria'][0]['name']='모델별 기계식 다이얼·우측 LED 표시부'
        finishes=next(x for x in template['closed']['items'] if x['domain']=='color_and_material')
        finishes['criteria'][2]['name']='해당 모델 문 링 색·재질'
        finishes['criteria'][4]['name']='해당 모델 측판·상판 색·재질'
    return template

def validate(sku,assessment,editor):
    assert assessment['reviewed_final_images'] is True, 'Final images require explicit review'
    contract=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'))
    template=rubric_for(contract)
    scored={}
    for state in ['closed','open']:
        domains=[]
        for domain in template[state]['items']:
            entries=assessment[state][domain['domain']]
            assert len(entries)==len(domain['criteria'])
            assert all(e['grade'] in [0,.5,1] and e['reason'] for e in entries)
            values=[e['grade'] for e in entries]
            domains.append({'domain':domain['domain'],'weight':domain['weight'],
                            'criteria':[{'name':old['name'],**new} for old,new in zip(domain['criteria'],entries)],
                            'points':domain['weight']*sum(values)/len(values)})
        score=sum(d['points'] for d in domains);assert score>=90,(sku,state,score)
        scored[state]={'total':score,'domains':domains}
    evidence=json.loads((MODELS/sku/'qa/appearance-evidence-r6.json').read_text(encoding='utf-8'))
    for ref in evidence['image_sources']:assert digest(ROOT/ref['file'])==ref['sha256'],ref['file']
    renders=json.loads((MODELS/sku/'qa/glb-r6.json').read_text(encoding='utf-8'))
    required={'closed-front.png','closed-threequarter.png','closed-side.png','mid-threequarter.png','open-front.png','open-threequarter.png','control-detail.png','drum-detail.png'}
    required.update(contract.get('appearance_interface',{}).get('additional_required_render_views',[]))
    assert required.issubset({r['file'] for r in renders['renders']})
    for ref in renders['renders']:assert digest(MODELS/sku/'qa'/ref['file'])==ref['sha256']
    assert editor['sku']==sku
    if contract['category']=='wash_tower':
        assert all(editor.get(k) is True for k in ['one_body','independent_door_channels','one_sku_preserved','saved_reload_one_sku_and_two_angles','one_body_not_unit_pair','invalid_states_and_pairing_rejected','field_inputs_save_reload_and_move_recheck','one_purchase_item'])
    else:
        assert editor['standalone_and_parallel'] and editor['independent_doors'] and editor['saved_reload_pose_and_skus'] and editor['unknown_stacking_rejected']
    for kind in ['closed','interactive','open']:
        actual=digest(MODELS/sku/'web'/(sku+'-'+kind+'.glb'))
        assert actual==evidence['asset_sha256'][kind]==editor['asset_sha256'][kind],(sku,kind,'stale QA receipt')
        if 'reviewed_asset_sha256' in assessment:
            assert actual==assessment['reviewed_asset_sha256'][kind],(sku,kind,'appearance assessment belongs to different binaries')
    if 'reviewed_render_sha256' in assessment:
        for row in renders['renders']:
            assert row['sha256']==assessment['reviewed_render_sha256'][row['file']],(sku,row['file'],'appearance images changed after review')
    assert renders['source_glb_sha256']==evidence['asset_sha256']['interactive']
    return {'sku':sku,'revision':REVISION,'target':90,'approved':True,
            'review_scope':'Existing R1/R2 fixed qualitative exterior rubric; no manufacturer certification or real-world accuracy percentage.',
            'closed':scored['closed'],'open':scored['open'],'evidence':evidence,'remaining_differences':assessment['remaining_differences'],
            'rubric_control_profile':contract.get('appearance_interface',{}).get('control_profile','round_lcd'),
            'rubric_adaptation_scope':'Same domain weights, criterion counts and 0/0.5/1 scale. Control-type criterion follows the exact official photo. For one-body products every door/interior criterion evaluates both assemblies; a shortfall in either receives the lower grade.',
            'physical_motion_verified':False,'field_installation_approved':False,'actual_editor_verified':True}

def main():
    assessments=json.loads((QA/'assessments.json').read_text(encoding='utf-8'))
    result=json.loads((QA/'editor/results.json').read_text(encoding='utf-8'));assert result['passed'] and not result['errors']
    reviews=[]
    # Validate every gate before modifying the default catalog.
    for sku in SKUS:reviews.append(validate(sku,assessments[sku],next(r for r in result['rows'] if r['sku']==sku)))
    registry=json.loads((MODELS/'shared/asset-registry-r6.json').read_text(encoding='utf-8'))
    commerce_path=MODELS/'shared/commerce.json';commerce=json.loads(commerce_path.read_text(encoding='utf-8'));preserved=copy.deepcopy(commerce)
    planpath=ROOT/'docs/laundry/expansion-60/PLAN-56.json';plan=json.loads(planpath.read_text(encoding='utf-8'))
    for review in reviews:
        sku=review['sku'];p=MODELS/sku/'metadata/contract.json';c=json.loads(p.read_text(encoding='utf-8'))
        c['qa'].update(appearance_closed_score=review['closed']['total'],appearance_open_score=review['open']['total'],release_gate='appearance_and_editor_pass_installation_pending',editor_verified=True,appearance_review=(QA/'visual-review.json').relative_to(ROOT).as_posix())
        c['commerce'].update(model_ready=True,purchase_catalog_visible=True,review_only=False)
        c['geometry_reuse'].update(approved=True,scope='Photo-reviewed display geometry only. No exact kit, plumbing-port or mechanical coordinate equivalence is asserted.')
        dump(p,c)
        if sku not in registry['release_approved']:registry['release_approved'].append(sku)
        registry['review_skus']=[s for s in registry['review_skus'] if s!=sku]
        row=next(r for r in plan['selected'][PLAN_CATEGORY] if r['sku']==sku)
        row.update(asset_exists=True,appearance_approved=True,geometry_group=GROUPS[sku],modeling_status='r6_appearance_editor_pass_installation_pending',built_in_r6=True,physical_installation_approved=False)
        # Exact personal-order evidence remains independent of installation and other SKU states.
        commerce['records'][sku]={'sku':sku,'full_sales_code':c['full_sales_code'],'state':'orderable' if row['personal_orderable'] else 'needs_confirmation',
                                  'orderable':bool(row['personal_orderable']),'official_url':row['source']['url'],'checked_at':row['source']['checked_at'],
                                  'source':row['source'],'price_krw':None,'purchase_source':'exact standalone SKU official PDP; no set availability inference'}
    assert commerce['offers']==preserved['offers']
    assert all(commerce['records'][k]==v for k,v in preserved['records'].items() if k not in SKUS)
    legacy_groups={json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8'))['geometry_group'] for s in registry['legacy_skus']}
    released_groups={json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8'))['geometry_group'] for s in registry['release_approved']}
    plan.update(completed_new_skus=len(registry['release_approved']),remaining_new_candidates=51-len(registry['release_approved']),new_unique_geometry_count=len(released_groups-legacy_groups))
    dump(MODELS/'shared/asset-registry-r6.json',registry);dump(commerce_path,commerce);dump(planpath,plan);dump(QA/'visual-review.json',reviews)
    print('RELEASE_GATES_PASSED',[(r['sku'],r['closed']['total'],r['open']['total']) for r in reviews])

if __name__=='__main__':main()
