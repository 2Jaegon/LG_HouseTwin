"""Exact manual locators for batch02. Unknown mounting and connection limits stay null."""
import copy,json,re
from expansion_batch02 import ROOT,MODELS,QA,SKUS,GROUPS,dump

def main():
    rows=json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'))
    locators={r['sku']:r for r in json.loads((QA/'manual-locators.json').read_text(encoding='utf-8'))}
    path=MODELS/'shared/site-installation-rules.json';rules=json.loads(path.read_text(encoding='utf-8'))
    preserved=copy.deepcopy(rules['models']);review=[]
    for row in rows:
        sku=row['sku'];loc=locators[sku];install=loc['installation_page'];drain=loc['drain_page'];floor=loc['floor_page'];steam=sku.startswith('RD25') or sku=='RD21GSGR'
        pages=(QA/(sku+'-manual.txt')).read_text(encoding='utf-8').split('\f');norm=[re.sub(r'\s+','',p) for p in pages]
        assert '20cm' in norm[install-1] and '5cm' in norm[install-1] and '10cm' in norm[install-1]
        assert '220V' in norm[loc['electrical_page']-1]
        assert '10mm' in norm[floor-1] and '높이조정판' in norm[floor-1]
        def source(page,datum,unit=None):
            return {k:row[k] for k in ['url','file','sha256','checked_at']}|{'model':sku,'pdf_page':page,'printed_page':page,'page':page,'locator':f'정확 SKU 공식 설명서 / PDF p.{page}','datum':datum,'unit':unit,'support_url':row['support_source']['url'],'mapping':'exact SKU current support manual link','installation_modes':['standalone','parallel','stacked']}
        p=copy.deepcopy(preserved['RD20ENER']);p['sku']=sku
        p['sources']={'location':source(install,'각 본체 면과 벽·상부 경계 사이 순수 여유','mm'),'electrical':source(loc['electrical_page'],'실제 220 V 전용 콘센트·접지 내부 배선','V'),'hose':source(drain,'제품 배수 접속구부터 설비 연결 끝까지 실제 경로'),'floor':source(floor,'네 다리 접촉 바닥·수평 조정 다리·높이 조정판'),'access':source(loc['anatomy_page'],'정확 SKU의 문·물통·필터·서비스 부품 접근')}
        p['floor']['maximum_leveling_leg_extension_mm']=10
        p['unknown_numeric_requirements']=sorted(set(p['unknown_numeric_requirements']+['height_adjustment_board_assembly','exact_kit_mounting_coordinates','actual_inlet_port_coordinates']))
        if steam:
            water=install+2
            assert '급수호스를직접연결하기' in norm[water-1]
            assert '급수통으로급수하기' in norm[water]
            p['sources']['water']=source(water,'후면 스팀 급수구부터 수도 연결점까지 실제 급수 경로')
            p['steam_supply']={'modes':['external_hose','tank'],'tank_conversion_requires_confirmation':True,'source':source(water+1,'실제 급수통 전환·내부 연결과 상부 접근')}
            p['access_required'].append('steam_fill_tank')
        if sku.startswith('RD25'):
            assert '서비스커버' in norm[loc['anatomy_page']-1]
            p['access_required'].append('service_cover')
        rules['models'][sku]=p
        cp=MODELS/sku/'metadata/contract.json';c=json.loads(cp.read_text(encoding='utf-8'))
        c['installation']['manual'].update(page=install,pdf_page=install,datum='각 제품 면에서 벽·상부 경계까지 여유',unit='mm',model_specific_conditions_reviewed=True)
        c['installation']['profiles']={m:{'wall_clearance_mm':v,'source':p['sources']['location']} for m,v in p['wall_clearance_mm'].items()}
        c['installation']['electrical']=p['electrical']|{'source':p['sources']['electrical']}
        c['installation']['dryer_drain_modes_verified']=copy.deepcopy(p['dryer_modes'])|{'source':p['sources']['hose']}
        c['installation']['access_required']=p['access_required']
        if steam:c['installation']['steam_supply']=p['steam_supply']
        dump(cp,c)
        review.append(loc|{'manual_url':row['url'],'steam_supply_page':install+2 if steam else None,'steam_tank_conversion_page':install+3 if steam else None,'service_cover':sku.startswith('RD25'),'actual_site_verified':False,'verified_by':'Exact manual text and visual p.12/p.44/p.46/p.48 representative shared PDFs; exact SHA per SKU.'})
    assert all(rules['models'][s]==p for s,p in preserved.items() if s not in SKUS)
    dump(path,rules);dump(QA/'manual-review.json',review)
    print('BATCH02_EXACT_PROFILES',len(review),'existing profiles preserved')

if __name__=='__main__':main()
