"""Read exact LG Korean dishwasher pages; preserve field-level evidence and originals."""
from pathlib import Path
import concurrent.futures, hashlib, html, json, re, sys, urllib.request
import lg_parser as PARSER
from urllib.parse import urljoin

ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT.parent
OUT=ROOT/'models/lg/dishwashers'
DATE='2026-12-02'
ORDER=['DUE4BGL1E','DUE1BGL1E','DUE6BGE','DUE6BGL2E','DUE6EWL2E','DEE6BGE','DUE6BGL1E','DUE5BGL1E','DUE6BGL3E','DUE4BGE','DUE1BGLE','DUE5BGL2E','DEE6EWE','DUE5MBL2E','DUB61TBE','DUE6GLE','DUE5BGHE','DUE5BGE','DUE6BGLE','DUE6GLHE','DUE6PFL3E']
RANKS=[8,12,1,2,3,4,5,6,7,9,11,13,14,16,17,18,20,21,22,23,24]

def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as r:return r.read(),r.url

def download(url,path):
    if not path.exists():
        b,final=get(url);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b)
    else:b=path.read_bytes();final=url
    return {'url':url,'resolved_url':final,'file':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'checked_at':DATE}

def collect(sku):
    folder=OUT/sku/'references';folder.mkdir(parents=True,exist_ok=True)
    url='https://www.lge.co.kr/product/dishwashers/'+sku.lower()
    result={'sku':sku,'source_url':url,'checked_at':DATE,'official_rank':RANKS[ORDER.index(sku)],'rank_source':'user-provided 2026-12-02 snapshot; live ranking separately archived','exact_identity_verified':False}
    try:
        result['page']=download(url,folder/'product.html');raw=(folder/'product.html').read_text('utf8');stream=PARSER.rsc(raw)
        identity=next((v for v in PARSER.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku),None)
        if not identity:raise ValueError('Exact salesModelCode not found')
        result['identity']={k:identity.get(k) for k in ['modelId','modelName','modelDisplayName','salesModelCode','salesSuffixCode','url','modelReleaseDate']}
        result['full_model_code']=sku+'.'+identity['salesSuffixCode'];result['exact_identity_verified']=True
        units=(PARSER.first(stream,'initialSpecData',dict) or {}).get('units',[])
        matched=[u for u in units if u.get('tabLabel')==sku or u.get('key')==identity['modelId']]
        result['units']=matched
        fields={v['name']:v['value'] for u in matched for s in u.get('sections',[]) for v in s.get('items',[])}
        result['specs']=fields
        result['gallery']=[]
        media=PARSER.first(stream,'allMedias',list) or []
        for i,m in enumerate(x for x in media if x.get('type')=='IMAGE'):
            u=urljoin('https://www.lge.co.kr',m['url']);u=u.replace('https://www.lge.co.kr/kr/images/','https://static.lge.co.kr/kr/images/')
            try:result['gallery'].append({**download(u,folder/'gallery'/f'{i:02d}.jpg'),'alt':m.get('alt'),'reviewed':False})
            except Exception as exc:result['gallery'].append({'url':u,'error':str(exc)})
        result['dimension_images']=[]
        for u in matched:
            if u.get('summaryImageUrl'):
                img=urljoin('https://static.lge.co.kr',u['summaryImageUrl'])
                try:result['dimension_images'].append(download(img,folder/'dimension.jpg'))
                except Exception as exc:result['dimension_images'].append({'url':img,'error':str(exc)})
        result['faqs']=PARSER.first(stream,'initialFaqItems',list) or []
        result['official_color_relations']=PARSER.color_links(PARSER.first(stream,'optionGroup',dict))
        result['manual_candidates']=[]
        support='https://www.lge.co.kr/support/product-'+sku
        try:
            result['support']=download(support,folder/'support.html');sr=(folder/'support.html').read_text('utf8')
            result['support']['exact_title_match']=bool(re.search(r'<title>[^<]*'+sku,sr,re.I))
            for m in re.finditer(r'(?:https?:[^\s"<>]+downloadFile[^\s"<>]*|fileId[\s\S]{0,90})',html.unescape(sr)):
                t=m.group(0)
                result['manual_candidates'].append(t[:300])
        except Exception as exc:result['support']={'url':support,'error':str(exc)}
        result['status']='official_product_read'
    except Exception as exc:result.update(status='needs_evidence',error=str(exc))
    dump(folder/'evidence.json',result)
    return {'sku':sku,'status':result['status'],'full_code':result.get('full_model_code'),'specs':result.get('specs',{}),'gallery_count':len(result.get('gallery',[]))}

def main():
    wanted=[s for s in sys.argv[1:] if s in ORDER] or ORDER
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(collect,wanted):
            print(json.dumps(result,ensure_ascii=False),flush=True)
    shared=OUT/'shared/references'
    urls={'guide':'https://www.lge.co.kr/story/user-guide/dishwashers-install-guide','faq':'https://www.lge.co.kr/story/useful-tip/dishwashers-faq','ranking':'https://www.lge.co.kr/best-ranking/todays?categoryId=CT50000086&categoryName=%EC%8B%9D%EA%B8%B0%EC%84%B8%EC%B2%99%EA%B8%B0&superCategoryId=CT50000064','manual-due6':'https://gscs-b2c.lge.com/open/downloadFile?fileId=47eEeOZ5yQ3pVzw1uosMxg'}
    records=[]
    for key,url in urls.items():
        try:records.append({'id':key,**download(url,shared/(key+('.pdf' if 'manual' in key else '.html')))})
        except Exception as exc:records.append({'id':key,'url':url,'error':str(exc)})
    dump(shared/'sources.json',records)

if __name__=='__main__':main()
