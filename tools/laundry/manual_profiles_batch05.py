"""Five exact traditional washer manuals, including the rear hose retainer."""
import copy,json,re
from expansion_batch05 import ROOT,MODELS,QA,SKUS,dump,digest

def main():
    rows=json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'));path=MODELS/'shared/site-installation-rules.json';rules=json.loads(path.read_text(encoding='utf-8'));preserved=copy.deepcopy(rules['models']);review=[]
    for row in rows:
        assert row['sha256']=='078a160a72c7a8b45a161edd941ec7095bbf9b8db7bdb69466c5829720cae01c'
        sku=row['sku'];pages=(ROOT/'tmp/F24WDLPR-manual.txt').read_text(encoding='utf-8').split('\f');norm=[re.sub(r'\s+','',p) for p in pages];assert digest(ROOT/row['file'])==row['sha256']
        assert '10cm' in norm[33] and '2cm' in norm[33] and '0.5cm' in norm[33] and '77cm' in norm[33] and '136cm' in norm[33]
        assert '220V' in norm[33] and '50cm' in norm[36] and '50kPa' in norm[37] and '1000kPa' in norm[37] and '반드시냉수급수구' in norm[37]
        assert '배수호스고정부' in norm[36] and '자르지마세요' in norm[36]
        def source(page,datum,unit=None):return {k:row[k] for k in ['url','file','sha256','checked_at']}|{'model':sku,'pdf_page':page,'printed_page':page,'page':page,'locator':f'정확 SKU 공통 설명서 / PDF p.{page}','datum':datum,'unit':unit,'support_url':row['support_source']['url'],'mapping':'exact SKU support page current manual link','installation_modes':['standalone','parallel','stacked']}
        p=copy.deepcopy(preserved['FX25GAR']);p['sku']=sku
        p['sources']={'location':source(34,'단독 설치 도면 A(후면), B(좌우), C(상부); 본체 외곽에서 벽·상부 경계','mm'),'electrical':source(34,'실제 220V 전용 콘센트·접지 내부 배선','V'),'floor':source(40,'네 다리 접촉 바닥면·수평 조정·조임너트'),'hose':source(37,'제품 배수구부터 설비 연결 끝까지 실제 경로, 마감 바닥 기준 끝 높이','mm'),'water':source(38,'냉수 급수구 연결과 실측 수압; 온수 사용 시 별도 연결 확인 필요','kPa'),'access':source(13,'정확 제품의 문·세제함·서비스 커버·배수 펌프 접근')}
        p['wall_clearance_mm']={'standalone':{'left':20,'right':20,'rear':100,'top':5},'stacked':None}
        # The manual names genuine extension parts, but supplies no total/usable lengths for this SKU.
        for name in ['replacement_hose_lengths_mm','extension_piece_lengths_mm','manufacturer_total_hose_limit_mm']:p['inlet'][name]=None
        for name in ['extension_piece_lengths_mm','manufacturer_total_hose_limit_mm']:p['drain'][name]=None
        p['inlet'].update(pressure_kpa=[50,1000],cold_only_allowed=True,hot_cold_separate=True)
        p['electrical']['grounded_single_product_multi_outlet_option']={'source':source(5,'새 접지형16A 이상 멀티 콘센트에 이 제품만 단독 연결할 수 있는 예외; 실제 배선/회로 확인 필요'),'minimum_rating_a':16,'new_required':True,'only_this_appliance':True,'automatic_acceptance_enabled':False}
        p['drain'].update(max_end_height_mm=500,height_datum='finished_floor',end_on_floor_required=True,rear_retainer_must_stay=True)
        p['unknown_numeric_requirements']=sorted(set(p['unknown_numeric_requirements']+['actual_hot_connection_if_used','exact_kit_mounting_coordinates','model_specific_hose_part_applicability']))
        rules['models'][sku]=p
        cpath=MODELS/sku/'metadata/contract.json';c=json.loads(cpath.read_text(encoding='utf-8'));c['installation']['manual'].update(page=34,pdf_page=34,datum=p['sources']['location']['datum'],unit='mm',model_specific_conditions_reviewed=True)
        c['installation']['manual']['model_rules_reviewed']=True;c['installation']['manual'].pop('modeling_approved',None)
        c['installation']['profiles']={m:{'wall_clearance_mm':v,'source':p['sources']['location']} for m,v in p['wall_clearance_mm'].items()}
        c['installation']['drain_rear_retainer_requirement']={'required':True,'source':p['sources']['hose']}
        c['installation']['electrical']=p['electrical']|{'source':p['sources']['electrical']};c['installation']['access_required']=p['access_required'];c['installation']['water_connection_scope']={'automatic_route_check':'cold-water minimum connection only','cold_only_allowed':True,'source':p['sources']['water'],'hot_connection_if_used':'separate field connection evidence required; not certified from the cold route'}
        dump(cpath,c);review.append({'sku':sku,'manual':row['url'],'sha256':row['sha256'],'anatomy_page':13,'standalone_installation_page':34,'electrical_page':34,'drain_page':37,'water_pressure_and_cold_only_page':38,'floor_page':40,'unsupported_miniwash_diagram_not_applied':True,'numeric_kit_offsets_verified':False,'actual_site_verified':False,'single_product_multi_outlet_exception_automatic_acceptance':False})
    assert all(rules['models'][s]==v for s,v in preserved.items() if s not in SKUS)
    dump(path,rules);dump(QA/'manual-review.json',review)
    print('TRADITIONAL_EXACT_RULES_ADDED_NO_OTHER_MODEL_RULES_CHANGED')

if __name__=='__main__':main()
