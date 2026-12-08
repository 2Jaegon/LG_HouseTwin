"""Read-only exact Korean official PDP collector; snapshots stay in a fresh local tmp folder."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
import json,hashlib,urllib.request,sys,argparse
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/laundry'));import lg_parser as P
ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path);a=ap.parse_args();D=(a.output or R/'tmp'/('commerce-current-'+datetime.now(timezone(timedelta(hours=9))).strftime('%Y%m%d-%H%M%S'))).resolve();assert D.is_relative_to((R/'tmp').resolve()) and not D.exists();D.mkdir(parents=True);date=datetime.now(timezone(timedelta(hours=9))).date().isoformat();plan=json.loads((R/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'));jobs={r['sku']:{'full':r['full_sales_code'],'url':r['source']['url']} for rows in plan['selected'].values() for r in rows}
for sku,slug in {'KX25GA20ENR':'all-in-one-laundry/kx25ga20enr','KG24E-20G':'all-in-one-laundry/kg24e-20g','WMKITG':'all-in-one-laundry/wmkitg','WMKITE1':'all-in-one-laundry/wmkite1','WMKITE':'all-in-one-laundry/wmkite'}.items():jobs[sku]={'full':None,'url':'https://www.lge.co.kr/product/'+slug}
catalog=json.loads((R/'models/lg/laundry/shared/commerce.json').read_text(encoding='utf-8'))
for sku in ['FX25GAR','FX25EAR','FG24EN']:
 jobs[sku]['url']=catalog['records'][sku]['official_url']
def collect(pair):
 sku,j=pair;row={'sku':sku,'expected_full_sales_code':j['full'],'url':j['url'],'checked_at':date}
 try:
  with urllib.request.urlopen(urllib.request.Request(j['url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as f:raw=f.read();row['resolved_url']=f.url
  (D/(sku+'.html')).write_bytes(raw);stream=P.rsc(raw.decode('utf-8'));info=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku and (not j['full'] or v.get('salesSuffixCode')==j['full'].split('.')[1])),None);row.update(identity_verified=bool(info),model_info=info,modelStatus=P.first(stream,'modelStatus',dict),buttonStatus=P.first(stream,'buttonStatus',dict),priceInfo=P.first(stream,'priceInfo',dict),salesInfo=P.first(stream,'salesInfo',dict),source={'url':j['url'],'resolved_url':row['resolved_url'],'sha256':hashlib.sha256(raw).hexdigest(),'checked_at':date,'file':(D/(sku+'.html')).relative_to(R).as_posix()});row['display_selling_price_krw']=next((v for v in P.values(stream,'obsSellingPrice') if isinstance(v,int) and v>0),None);row['deliverySlot']=P.first(stream,'deliverySlot',list);row['componentsSlot']=next((v for v in P.values(stream,'componentsSlot') if isinstance(v,(list,dict))),None);b=row['buttonStatus'] or {};status=row['modelStatus'] or {};row['personal_orderable']=bool(info and info.get('pageType')=='PURCHASE' and 'B2C' in info.get('partnerGrps',[]) and status.get('code')=='ACTIVE' and b.get('directPurchaseYn')=='Y' and b.get('obsBtnRule')=='enable' and b.get('buttonDisplayType') in ['PURCHASE','PURCHASE_CONSULT'])
 except Exception as e:row.update(error=str(e),personal_orderable=False,identity_verified=False)
 (D/(sku+'.json')).write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('CURRENT_OFFICIAL_SALE',sku,row.get('personal_orderable'),(row.get('modelStatus') or {}).get('code'),flush=True);return row
with ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(collect,jobs.items()))
(D/'summary.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('OFFICIAL_CURRENT_SALES_RESEARCH_FINISHED',len(results))
