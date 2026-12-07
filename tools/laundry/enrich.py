"""Reviewed manual requirements; current SKU-specific commerce; source scoped compatibility."""
from research import *
def main():
    supplement=json.loads((OUT/'shared/references/supplement.json').read_text('utf8'));byid={x['id']:x for x in supplement}
    table=json.loads((OUT/'shared/compatibility.json').read_text('utf8'));last=byid['set-kfg21enr8en'];text=(ROOT/last['file']).read_text('utf8')
    if all(v in P.rsc(text) for v in ['FG21ENR','RG18EN','WMKITE1']):
        p=next(x for x in table['pairs'] if x['lower']=='FG21ENR');p.update(compatibility='confirmed',independently_verified=True,source={k:last[k] for k in ['url','resolved_url','file','sha256','checked_at']})
    dump(OUT/'shared/compatibility.json',table)
    for sku in ['FX25GAR','FX25EAR','RD20ENER']:
        path=OUT/sku/'metadata/contract.json';m=json.loads(path.read_text('utf8'));washer=m['category']=='washer';manual=byid.get(sku+'-manual',byid['FX25GAR-manual' if washer else 'RD20ENER-manual']);source={k:manual[k] for k in ['url','file','sha256','checked_at']};source['page']=47 if washer else 38;source['model']=sku;source['unit']='mm';source['datum']='제품 해당 면과 벽/상부 경계 사이의 순수 여유'
        installation=m['installation'];installation['manual']={**source,'exact_support_current_link_verified':manual['current_exact_support_link_verified'],'common_manual':True}
        installation['profiles']={'standalone':{'wall_clearance_mm':{'left':20 if washer else 50,'right':20 if washer else 50,'rear':100,'top':5 if washer else 200},'source':source,'obstacle_scope':'wall; do not copy to parallel central gap'}}
        if not washer:installation['profiles']['stacked']={'wall_clearance_mm':{'left':50,'right':50,'rear':100,'top':None},'source':source,'obstacle_scope':'wall; exact mounting offsets still unknown'}
        installation['water_pressure_kpa']={'min':50,'max':1000,'source':{**source,'page':51,'unit':'kPa','datum':'공급 급수 수압'}} if washer else None
        installation['electrical']={'voltage_v':220,'grounded_required':True,'dedicated_outlet_required':True,'source':{**source,'page':48 if washer else 39,'unit':'V','datum':'제품별 실제 연결 콘센트'}}
        installation['dryer_drain_modes_verified']={'standalone':['tank','external_hose'],'parallel':['tank','external_hose'],'stacked':['external_hose'],'source':{**source,'page':40,'unit':None,'datum':'건조기 배수 연결; 스팀용 급수통 조건은 이 SKU에 적용하지 않음'}} if not washer else None
        installation['required_unverified']=['actual_door_path','delivery_route','site_power_water_drain','floor_level','kit_mounting_geometry' if not washer else 'service_and_drawer_access']
        m['motion']['official_open_depth']['datum']='공식 규격도 깊이 기준선: 제품 후면 측 기준선부터 열린 문 최전단. 직렬 장착 기준면은 미공개'
        m['outer_dimension_datum_note']='공식 명목 W/H/D. 깊이의 개별 돌출부 포함 관계는 도면만으로 완전히 확정하지 않음. 제조 공차 미공개.'
        dump(path,m)
    candidates=json.loads((ROOT/'docs/laundry/candidates.json').read_text('utf8'));fg=byid['fg24en-akor2'];mi=fg['model_info'].get('modelInfo',fg['model_info']);f={i['name']:i['value'] for u in fg['spec_units'] for s in u['sections'] for i in s['items']}
    row=next(x for x in candidates['items'] if x['sku']=='FG24EN');row.update(full_sales_code='FG24EN.AKOR2',release_month=f.get('동일모델의 출시년월'),sale_status=fg['status'],button_evidence=fg['buttons'],source={k:fg[k] for k in ['url','resolved_url','file','sha256','checked_at']},new_purchase_eligible=fg['status']['code']=='ACTIVE' and fg['buttons']['directPurchaseYn']=='Y' and fg['buttons']['obsBtnRule']=='enable')
    candidates['items'].sort(key=lambda x:(x['release_month'] or '',-(x.get('official_rank') or 999999)),reverse=True);dump(ROOT/'docs/laundry/candidates.json',candidates)
    dump(ROOT/'docs/laundry/manual-review.json',{'verified_current_exact_support':['FX25GAR','RD20ENER'],'shared_manual_variant_pending':['FX25EAR'],'inspected_pages':{'FX25GAR':[47],'RD20ENER':[38,40]},'manufacturer_tolerance_available':False,'stacked_installed_height_available':False,'exact_motion_available':False,'conflicts':[{'item':'RD20ENER rear clearance','guide_generic_mm':50,'exact_manual_mm':100,'used_mm':100,'scope':'wall clearance; manual p38 exact support link'}]})
if __name__=='__main__':main()
