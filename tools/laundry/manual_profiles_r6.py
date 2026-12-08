"""Only reviewed exact-model manual rules; never copy installation coordinates from a visual mesh."""
import copy,json,re
from expansion_r6 import ROOT,MODELS,QA,GROUPS,dump

def main():
    rows=json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8'))
    path=MODELS/'shared/site-installation-rules.json';rules=json.loads(path.read_text(encoding='utf-8'))
    preserved=copy.deepcopy(rules['models']);review=[]
    for row in rows:
        sku=row['sku'];pages=(QA/(sku+'-manual.txt')).read_text(encoding='utf-8').split('\f');norm=[re.sub(r'\s+','',p) for p in pages]
        install=next(i+1 for i,p in enumerate(norm) if '설치준비하기' in p)
        drain=next(i+1 for i,p in enumerate(norm) if '배수호스설치하기' in p and i>30)
        floor=next(i+1 for i,p in enumerate(norm) if '4개의수평조정다리' in p and i>30)
        steam=sku in ['RD21ESER','RD20WSQR'];water=install+2 if steam else None
        assert '220V' in norm[install] and '20cm' in norm[install-1] and '5cm' in norm[install-1]
        assert any('동봉된배수호스' in norm[i] for i in range(install-1,drain+1))
        def source(page,datum,unit=None):
            return {k:row[k] for k in ['url','file','sha256','checked_at']}|{'model':sku,'pdf_page':page,'printed_page':page,'page':page,'locator':'설치하기 / PDF p.'+str(page),'datum':datum,'unit':unit,'support_url':row['support_source']['url'],'mapping':'exact SKU support page current manual link','installation_modes':['standalone','parallel','stacked']}
        p=copy.deepcopy(preserved['RD20ENER']);p['sku']=sku
        p['sources']={'location':source(install,'제품 각 면과 벽·상부 경계 사이 순수 여유','mm'),'electrical':source(install+1,'실제 전용 콘센트·접지 내부 배선','V'),'floor':source(floor,'실제 네 다리 접촉 바닥면·수평 조정 상태'),'hose':source(drain,'실제 배수 접속구에서 설비 연결점까지의 경로')}
        p['floor']['maximum_leveling_leg_extension_mm']=None
        p['unknown_numeric_requirements']=sorted(set(p.get('unknown_numeric_requirements',[])+['model_specific_leg_adjustment_with_board','exact_mounting_coordinates']))
        if steam:
            p['sources']['water']=source(water,'후면 스팀 급수 접속구에서 수도 연결점까지 실제 급수 경로')
            p['steam_supply']={'modes':['external_hose','tank'],'tank_conversion_requires_confirmation':True,'source':source(water+1,'실제 급수통 전환·내부 연결 상태와 상부 급수통 접근')}
            p['access_required'].append('steam_fill_tank')
        rules['models'][sku]=p
        cp=MODELS/sku/'metadata/contract.json';c=json.loads(cp.read_text(encoding='utf-8'));c['geometry_group']=GROUPS[sku]
        c['installation']['manual'].update(page=install,pdf_page=install,datum='제품 각 면과 벽·상부 경계 사이 순수 여유',unit='mm',model_specific_conditions_reviewed=True)
        c['installation']['profiles']={mode:{'wall_clearance_mm':v,'source':p['sources']['location']} for mode,v in p['wall_clearance_mm'].items()}
        c['installation']['electrical']=p['electrical']|{'source':p['sources']['electrical']}
        c['installation']['dryer_drain_modes_verified']=copy.deepcopy(p['dryer_modes'])|{'source':p['sources']['hose']}
        if steam:c['installation']['steam_supply']=p['steam_supply']
        dump(cp,c)
        review.append({'sku':sku,'manual':row['url'],'pdf_sha256':row['sha256'],'anatomy_page':12,'installation_page':install,'electrical_page':install+1,'drain_page':drain,'floor_page':floor,'steam_supply_page':water,'steam_tank_conversion_page':water+1 if water else None,'numeric_assembly_coordinates_verified':False,'actual_site_verified':False})
    assert all(rules['models'][k]==v for k,v in preserved.items() if k not in GROUPS)
    dump(path,rules);dump(QA/'manual-review.json',review)
    print('Reviewed profiles added; existing profiles preserved; numeric unknowns retained.')

if __name__=='__main__':main()
