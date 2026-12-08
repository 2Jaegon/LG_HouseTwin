"""Archive exact official sales pages separately from compatibility and model evidence."""
from research import ROOT,OUT,P,fetch as archive_fetch,dump
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
import urllib.error
DATE=datetime.now(timezone(timedelta(hours=9))).date().isoformat()
def fetch(url,path):
    source=archive_fetch(url,path);source['checked_at']=DATE;return source
PAGES={
 'KX25GA20ENR':'all-in-one-laundry/kx25ga20enr',
 'KG24E-20G':'all-in-one-laundry/kg24e-20g',
 'WMKITG':'all-in-one-laundry/wmkitg','WMKITE1':'all-in-one-laundry/wmkite1',
 'FX25GAR':'washing-machines/fx25gar-akor2','RD20ENER':'dryers/rd20ener',
 'FG24EN':'washing-machines/fg24en-akor2','RG20GN':'dryers/rg20gn',
 'FX25EAR':'washing-machines/fx25ear-akor2','WMKITE':'all-in-one-laundry/wmkite'}
DEST=OUT/'shared/references/commerce-r3'
def collect(item):
    sku,slug=item;url='https://www.lge.co.kr/product/'+slug;row={'sku':sku,'url':url,'checked_at':DATE,'status':'needs_confirmation'}
    try:
        row['source']=fetch(url,DEST/(sku+'.html'));stream=P.rsc((ROOT/row['source']['file']).read_text('utf8'))
        row['model_info']=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku),None)
        for name in ['modelStatus','buttonStatus','priceInfo','salesInfo','allMedias','initialSpecData']:
            row[name]=P.first(stream,name,list if name=='allMedias' else dict)
        row['partner_groups']=row['model_info'].get('partnerGrps',[]) if row['model_info'] else []
        row['http_status']=200
    except Exception as e:
        row['http_status']=e.code if isinstance(e,urllib.error.HTTPError) else None;row['error']=str(e)
    dump(DEST/(sku+'.json'),row)
    return {'sku':sku,'http_status':row['http_status'],'model':row.get('model_info'),'model_status':row.get('modelStatus'),'buttons':row.get('buttonStatus'),'price':row.get('priceInfo'),'error':row.get('error')}
if __name__=='__main__':
    import json
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(collect,PAGES.items()):print(json.dumps(row,ensure_ascii=False),flush=True)
