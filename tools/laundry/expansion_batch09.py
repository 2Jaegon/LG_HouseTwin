"""Exact-photo classic one-body variants. Reuse the approved physical frame, not CAD color clones."""
from pathlib import Path
import copy,json,re
from expansion_r6 import ROOT,MODELS,dump,digest
QA=ROOT/'docs/laundry/expansion-60/batch-09'
SKUS=['W2321EEAM','W2421EGAMR','W2421GEAMR','W2421GGAMR','W2421WAMR']
GROUP='LT-W-Classic-830-r6';GROUPS={s:GROUP for s in SKUS}
PHOTO_LAYOUT={s:({'front':1,'threequarter':7,'side':12,'open':5,'control':4} if s=='W2321EEAM' else {'front':1,'threequarter':3,'side':9,'open':8,'control':12}) for s in SKUS}
PALETTES={
 'W2321EEAM':{'front':'#ece8dc','upper_front':'#ece8dc','cabinet':'#15191b','metallic':.03,'roughness':.40},
 'W2421EGAMR':{'front':'#ece8dc','upper_front':'#202e29','cabinet':'#15191b','metallic':.03,'roughness':.40},
 'W2421GEAMR':{'front':'#202e29','upper_front':'#ece8dc','cabinet':'#15191b','metallic':.03,'roughness':.40},
 'W2421GGAMR':{'front':'#202e29','upper_front':'#202e29','cabinet':'#15191b','metallic':.03,'roughness':.40},
 'W2421WAMR':{'front':'#efefed','upper_front':'#efefed','cabinet':'#efefed','metallic':.02,'roughness':.42}}

def main():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    mappings=json.loads((ROOT/'docs/laundry/expansion-60/remaining-review/tower-manual-evidence.json').read_text(encoding='utf-8'))
    base=json.loads((MODELS/'W2421EEAMR/metadata/contract.json').read_text(encoding='utf-8'))
    assert base['qa']['appearance_closed_score']>=90 and base['qa']['editor_verified']
    rulepath=MODELS/'shared/site-installation-rules.json';rules=json.loads(rulepath.read_text(encoding='utf-8'));preserved=copy.deepcopy(rules['models']);mapping_rows=[];comparison=[]
    for sku in SKUS:
        row=next(x for x in plan['selected']['towers'] if x['sku']==sku);mapping=copy.deepcopy(next(x for x in mappings if x['sku']==sku));assert row['identity_verified'] and row['personal_orderable']
        for m in mapping['manuals'].values():
            assert m['exact_component_support_link_verified'] and m['sha256']=='19a904c5699a8fb1d5987c1a1cf3f693276201814adee5b910768fe791a1caee' and digest(ROOT/m['file'])==m['sha256']
            m.update(manual_content_reviewed=True,manual_review_scope='Identical complete PDF SHA to batch08; actual pages4,14,50–55,57 visually reviewed. Not whole76-page exhaustive approval.')
        mapping.pop('modeling_approved',None);mapping['exact_main_sku_component_mapping_verified']=True;mapping_rows.append(mapping)
        manual=mapping['manuals']['washer'];gallery=Path(row['source']['file']).parent/'gallery';layout=PHOTO_LAYOUT[sku]
        def remap(value):
            if isinstance(value,list):return [remap(v) for v in value]
            if not isinstance(value,dict):return value.replace('W2421EEAMR',sku) if isinstance(value,str) else value
            result={k:remap(v) for k,v in value.items()}
            if value.get('sha256')==manual['sha256'] and 'component_mapping' in value:
                result.update(model=sku,url=manual['url'],file=manual['file'],checked_at=manual['checked_at'],component_mapping=mapping['declared_components'],mapping_source=row['source'],support_urls=[m['support_url'] for m in mapping['manuals'].values()])
            return result
        p=remap(copy.deepcopy(rules['models']['W2421EEAMR']));p['sku']=sku;rules['models'][sku]=p
        c=remap(copy.deepcopy(base));c.update(sku=sku,full_sales_code=row['full_sales_code'],name=row['model_info']['modelDisplayName'],release_month=row['release_month'],official_rank=row.get('official_rank'))
        spec={i['name']:i['value'] for u in row['spec_units'] if u.get('tabLabel')==sku for sec in u['sections'] for i in sec['items']}
        assert [int(n) for n in re.findall(r'\d+',spec['크기 (WxHxD, mm)'].replace(',',''))]==[700,1890,830]
        assert [int(n) for n in re.findall(r'\d+',spec['도어 열림 시 크기 (WxHxD, mm)'].replace(',',''))]==[700,1890,1410]
        c['sources']={'product':row['source'],'component_manual_mapping':mapping}
        c['components'].update(declared=mapping['declared_components'],mapping_source=row['source'])
        c['commerce']={**{k:row[k] for k in ['sku','full_sales_code','source','release_month','official_rank']},'rank_scope':row.get('rank_scope'),'sale_status':row['status'],'button_evidence':row['button_evidence'],'new_purchase_eligible':bool(row['personal_orderable']),'model_ready':False,'purchase_catalog_visible':False,'review_only':True,'purchase_unit_count':1,'component_prices_added':False}
        palette=PALETTES[sku];c['finish'].update(name=spec['색상 (세탁/건조)'],hex_approx=palette['front'],upper_hex_approx=palette['upper_front'],cabinet_hex_approx=palette['cabinet'])
        c['motion']['direction_evidence']=(gallery/f"{layout['open']:02}.jpg").as_posix();c['motion']['official_open_depth']['source']=row['source']
        for d in c['motion']['preview']['doors']:d['source']=c['motion']['direction_evidence'];d['estimate_scope']=f"Exact-SKU official photo{layout['open']:02} visual pose and shared silhouette comparison only; not maximum/measured hinge or collision approval."
        c['installation']['manual_mapping']=mapping;c['installation']['manual']=manual|{k:base['installation']['manual'][k] for k in ['page','pdf_page','unit','datum','model_rules_reviewed','exact_component_mapping_verified']}
        c['appearance_interface']['source']={'file':(gallery/f"{layout['control']:02}.jpg").as_posix(),'sha256':digest(ROOT/gallery/f"{layout['control']:02}.jpg"),'official_url':row['source']['url'],'checked_at':row['source']['checked_at']}
        c['geometry_reuse'].update(approved=False,reuse_source_sku='W2421EEAMR',reuse_source_group=GROUP,scope='Exact photo comparison of body/front, both doors and hinges, central control, drawer/filter, side and exact component-manual interfaces; share display geometry and SKU materials only. No mechanical port/hinge equivalence asserted.')
        c['qa'].update(appearance_closed_score=None,appearance_open_score=None,appearance_revision='r6-batch09',release_gate='review_pending',editor_verified=False);c['qa'].pop('appearance_review',None)
        dump(MODELS/sku/'metadata/contract.json',c)
        comparison.append({'sku':sku,'full_sales_code':row['full_sales_code'],'dimensions_mm':c['outer_dimensions_mm'],'whole_open_depth_mm':1410,'official_rank':row.get('official_rank'),'photo_layout':layout,'front':'Dedicated1890mm one-body frame; same central two-row touch outline, lower-left recessed drawer and service cover.','two_doors':'Same visible large circular fronts, left hinge directions and separate inner liners/glass/latches; exact pivots/maxima/port coordinates remain unknown.','drums':'Photo-matched lower three-wing perforated washer rear and upper concentric dryer rear/filter; capacity labels do not prove engineering equivalence.','control':'Same two-row central circular display silhouette; fine printed typography remains simplified and is assessed separately.','installation_interface':'Each exact main SKU declares its own two components. Their exact support PDFs share the complete19a904… hash; conditional tap/height, branches and independent drains are evidence-mapped per main SKU.','finish':c['finish'],'comparison_sources':[{'file':(gallery/f'{i:02}.jpg').as_posix(),'sha256':digest(ROOT/gallery/f'{i:02}.jpg')} for i in dict.fromkeys(layout.values())]})
    assert all(rules['models'][s]==v for s,v in preserved.items());dump(rulepath,rules)
    registry_path=MODELS/'shared/asset-registry-r6.json';registry=json.loads(registry_path.read_text(encoding='utf-8'));registry['review_skus']=list(dict.fromkeys(registry['review_skus']+SKUS));dump(registry_path,registry)
    dump(QA/'manual-evidence.json',mapping_rows);dump(QA/'geometry-comparison.json',{'group':GROUP,'used_geometry_groups':1,'new_unique_geometry_groups':0,'new_native_CAD_files':0,'new_from_scratch_exterior_families':0,'color_cad_clones':0,'rows':comparison,'physical_installation_interface_equivalence_approved':False})
    dump(QA/'progress.json',{'revision':'r6-batch09','review_skus':SKUS,'appearance_approved':False,'actual_editor_verified':False,'physical_installation_approved':False})
    print('CLASSIC_FIVE_STAGED_REVIEW_ONLY_NO_NEW_CAD',SKUS)
if __name__=='__main__':main()
