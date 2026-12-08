"""Exact Korean LG SKU evidence snapshots; no inferred purchase eligibility."""
from pathlib import Path
import concurrent.futures, hashlib, importlib.util, json, re, urllib.request
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'models/lg/laundry'
spec=importlib.util.spec_from_file_location('lg_parser',ROOT/'tools/laundry/lg_parser.py')
P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)
DATE='2026-12-03'
PAIRS=[('FX25GAR','RD20ENER','WMKITG','kx25ga20enr'),('FX25EAR','RD20ENER','WMKITE','kx25ea20enr'),('FX24KNTR','RD20KNT','WMKITK','kx24kn-20kr'),('FG24EN','RG20GN','WMKITE1','kg24e-20g'),('FG21ENR','RG18EN','WMKITE1','kfg21enr8en')]
def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
def fetch(url,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=35) as r:body=r.read();final=r.url
    path.write_bytes(body)
    return {'url':url,'resolved_url':final,'file':path.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(body).hexdigest(),'checked_at':DATE,'bytes':len(body)}
def collect(item):
    sku,category=item;folder=OUT/sku/'references';url='https://www.lge.co.kr/product/'+category+'/'+sku.lower()
    result={'sku':sku,'category':category,'checked_at':DATE,'official_rank':None,'purchase_status':'unverified','new_purchase_eligible':False}
    try:
        result['source']=fetch(url,folder/'product.html');raw=(folder/'product.html').read_text('utf8');stream=P.rsc(raw)
        result['model_info']=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku),None)
        units=(P.first(stream,'initialSpecData',dict) or {}).get('units',[])
        result['spec_units']=units
        result['commerce_candidates']={k:list(P.values(stream,k))[:4] for k in ['salesInfo','saleInfo','purchaseInfo','priceInfo','stockInfo','orderStatus','isSoldOut','isDiscontinued','isPurchasable','modelStatusCode','saleStatusCode']}
        result['media']=P.first(stream,'allMedias',list) or []
        result['option_group']=P.first(stream,'optionGroup',dict)
        result['gallery']=[]
        if sku in ['FX25GAR','RD20ENER','FX25EAR']:
            for i,m in enumerate(x for x in result['media'] if x.get('type')=='IMAGE'):
                image=m['url'];image=('https://static.lge.co.kr'+image) if image.startswith('/') else image.replace('www.lge.co.kr/kr/images/','static.lge.co.kr/kr/images/')
                try:result['gallery'].append({**fetch(image,folder/'gallery'/f'{i:02}.jpg'),'alt':m.get('alt'),'reviewed':False})
                except Exception as exc:result['gallery'].append({'url':image,'error':str(exc)})
            for i,u in enumerate(units):
                if u.get('summaryImageUrl'):
                    image=u['summaryImageUrl'];image='https://static.lge.co.kr'+image if image.startswith('/') else image
                    fetch(image,folder/f'dimensions-{i}.jpg')
        result['identity_verified']=bool(result['model_info'])
        result['text_purchase_buttons']=re.findall(r'.{0,70}(?:구매하기|품절|판매 종료|단종|판매하지).{0,70}',raw)[:15]
    except Exception as exc:result['error']=str(exc)
    dump(folder/'evidence.json',result)
    return {'sku':sku,'identity':result.get('identity_verified'),'release':(result.get('model_info') or {}).get('modelReleaseDate'),'specs':result.get('spec_units'),'commerce':result.get('commerce_candidates'),'error':result.get('error')}
def main():
    singles=[(s,'washing-machines') for s in dict.fromkeys(x[0] for x in PAIRS)]+[(s,'dryers') for s in dict.fromkeys(x[1] for x in PAIRS)]
    singles += [('FX25ESC','washing-machines'),('RD22ESE','dryers')]
    sets=[(x[3].upper(),'washing-machines' if x[3]=='kfg21enr8en' else 'all-in-one-laundry') for x in PAIRS]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for v in pool.map(collect,singles+sets):print(json.dumps(v,ensure_ascii=False),flush=True)
    fetch('https://www.lge.co.kr/story/setup-guide/washer-installation-guide',OUT/'shared/references/installation-guide.html')
if __name__=='__main__':main()
