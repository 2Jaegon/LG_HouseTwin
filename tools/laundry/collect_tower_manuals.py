"""Resolve tower manuals through component model names explicitly declared on each exact tower PDP."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,re,urllib.request
from expansion_r6 import ROOT,dump
Q=ROOT/'docs/laundry/expansion-60/remaining-review'

def fetch(component):
    url='https://www.lge.co.kr/support/product-'+component
    req=lambda u:urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=60)
    with req(url) as h:data=h.read();resolved=h.url
    cache=Q/'cache';cache.mkdir(parents=True,exist_ok=True);support=cache/(component+'-support.html');support.write_bytes(data)
    links=sorted(set(re.findall(r'https://gscs-b2c\.lge\.com/open/downloadFile\?fileId=[A-Za-z0-9_-]+',data.decode('utf-8'))))
    if not links:return {'component':component,'support_url':url,'manual_verified':False,'reason':'No official manual link at exact declared component support page'}
    with req(links[0]) as h:pdf=h.read()
    assert pdf.startswith(b'%PDF');p=cache/(component+'.pdf');p.write_bytes(pdf)
    return {'component':component,'support_url':url,'support_resolved_url':resolved,'support_sha256':hashlib.sha256(data).hexdigest(),'url':links[0],'sha256':hashlib.sha256(pdf).hexdigest(),'file':p.relative_to(ROOT).as_posix(),'checked_at':'2026-12-07','exact_component_support_link_verified':True,'manual_content_reviewed':False}

def main():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'));rows=[]
    for row in plan['selected']['towers']:
        specs={i['name']:i['value'] for u in row['spec_units'] for s in u['sections'] for i in s['items']}
        components={'washer':specs['모델명 (세탁기)'],'dryer':specs['모델명 (건조기)']}
        rows.append({'sku':row['sku'],'full_sales_code':row['full_sales_code'],'product_kind':'wash_tower_one_body','component_mapping_source':row['source'],'component_mapping_locator':'제품 사양 / 고지정보 / 모델명 (세탁기), 모델명 (건조기)','declared_components':components,'standalone_substitution_allowed':False,'modeling_approved':False})
    components=sorted({c for r in rows for c in r['declared_components'].values()})
    with ThreadPoolExecutor(max_workers=4) as pool:manuals={r['component']:r for r in pool.map(fetch,components)}
    for row in rows:row['manuals']={kind:manuals[component] for kind,component in row['declared_components'].items()}
    dump(Q/'tower-manual-evidence.json',rows)
    print('EXACT_TOWER_COMPONENT_MAPS',len(rows),'unique component manuals linked',sum(r.get('exact_component_support_link_verified',False) for r in manuals.values()),'of',len(manuals))

if __name__=='__main__':main()
