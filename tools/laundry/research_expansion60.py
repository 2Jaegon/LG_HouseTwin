"""Exact personal-purchase SKU research; no model or installation approval is inferred."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone,timedelta
import json,urllib.request,hashlib,re
import lg_parser as P
from ranking_queue import Parser
R=Path(__file__).resolve().parents[2];D=R/'models/lg/laundry/shared/references/expansion-60-20261207';Q=R/'docs/laundry/expansion-60';Q.mkdir(parents=True,exist_ok=True);DATE=datetime.now(timezone(timedelta(hours=9))).date().isoformat()
def save(url,path):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as response:data=response.read();resolved=response.url
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
 return {'url':url,'resolved_url':resolved,'file':path.relative_to(R).as_posix(),'sha256':hashlib.sha256(data).hexdigest(),'checked_at':DATE}
def collect(row):
 full=row['sku'];sku=full.split('.')[0];category=row['group'];url=row['url'];folder=D/'products'/full
 result={'sku':sku,'full_sales_code':full,'category':category,'official_rank':row.get('official_rank'),'rank_scope':row.get('rank_scope'),'asset_exists':(R/f'models/lg/laundry/{sku}/web/{sku}-interactive.glb').exists(),'appearance_approved':sku in ['FX25GAR','FX25EAR','RD20ENER'],'geometry_group':None,'modeling_status':'planned_not_built','physical_installation_approved':False}
 try:
  result['source']=save(url,folder/'product.html');stream=P.rsc((folder/'product.html').read_text('utf8'));info=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku and v.get('salesSuffixCode')==full.split('.')[1]),None);status=P.first(stream,'modelStatus',dict);buttons=P.first(stream,'buttonStatus',dict) or {};units=(P.first(stream,'initialSpecData',dict) or {}).get('units',[]);fields={i['name']:i['value'] for u in units if u.get('tabLabel')==sku for s in u.get('sections',[]) for i in s.get('items',[])}
  result.update(identity_verified=bool(info),model_info=info,status=status,button_evidence=buttons,release_month=fields.get('동일모델의 출시년월'),spec_units=units,media=P.first(stream,'allMedias',list) or [],option_group=P.first(stream,'optionGroup',dict))
  result['personal_orderable']=bool(info and status and status.get('code')=='ACTIVE' and buttons.get('directPurchaseYn')=='Y' and buttons.get('obsBtnRule')=='enable' and buttons.get('buttonDisplayType') in ['PURCHASE','PURCHASE_CONSULT'] and 'B2C' in info.get('partnerGrps',[]))
 except Exception as e:result.update(error=str(e),personal_orderable=False,identity_verified=False)
 (folder/'evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');return result
def main():
 ranks={}
 for name,cat in [('washer-ranking','CT50000101'),('dryer-ranking','CT50000107'),('tower-ranking-correct','CT50387000')]:
  path=D/(name+'.html');save('https://www.lge.co.kr/best-ranking/todays?categoryId='+cat,path);parser=Parser();parser.feed(path.read_text('utf8'))
  for x in parser.rows:
   full=x.get('attributes',{}).get('data-sku')
   if full and x.get('official_rank') is not None:ranks[full]=(x['official_rank'],name+' / '+DATE+'; official ranking, not actual sales')
 rows={}
 for category in ['washers','dryers','towers']:
  for m in json.loads((Q/(category+'-candidates.json')).read_text('utf8')):
   full=m['sku'];url=m.get('modelUrlPath')
   if not url:continue
   if not url.startswith('/product/'):url='/product'+url
   rank,scope=ranks.get(full,(None,None));rows[full]={'sku':full,'group':category,'url':'https://www.lge.co.kr'+url+'?modelId='+m['modelId']+'&pdpType=PURCHASE','official_rank':rank,'rank_scope':scope}
 for full,category in [('FX25GAR.AKOR2','washers'),('FX25EAR.AKOR2','washers'),('FG24EN.AKOR2','washers'),('RD20ENER.AKOR','dryers'),('RG20GN.AKOR','dryers')]:
  if full not in rows:
   sku=full.split('.')[0];rank,scope=ranks.get(full,(None,None));rows[full]={'sku':full,'group':category,'url':'https://www.lge.co.kr/product/'+('washing-machines/' if category=='washers' else 'dryers/')+sku.lower(),'official_rank':rank,'rank_scope':scope}
 results=[]
 with ThreadPoolExecutor(max_workers=6) as pool:
  for future in as_completed([pool.submit(collect,row) for row in rows.values()]):
   r=future.result();results.append(r);print('RESEARCHED',r['full_sales_code'],r.get('release_month'),r.get('personal_orderable'),flush=True)
 reserved={'washers':['FX25GAR.AKOR2','FX25EAR.AKOR2','FG24EN.AKOR2'],'dryers':['RD20ENER.AKOR','RG20GN.AKOR'],'towers':[]};chosen={}
 def month(r):
  nums=re.findall(r'\d+',str(r.get('release_month') or ''));return (int(nums[0]),int(nums[1])) if len(nums)>=2 else (0,0)
 for category in reserved:
  pool=[r for r in results if r['category']==category and r['identity_verified'] and r.get('personal_orderable') and month(r)!=(0,0)];pool.sort(key=lambda r:(-month(r)[0],-month(r)[1],r.get('official_rank') if r.get('official_rank') is not None else 999999,r['full_sales_code']));held=[r for r in results if r['full_sales_code'] in reserved[category] and r['identity_verified']];fresh=[r for r in pool if r['full_sales_code'] not in reserved[category]];chosen[category]=held+fresh[:max(0,20-len(held))];chosen[category].sort(key=lambda r:(-month(r)[0],-month(r)[1],r.get('official_rank') if r.get('official_rank') is not None else 999999,r['full_sales_code']))
 for category,items in chosen.items():
  for i,r in enumerate(items):r['planned_order']=i+1;r['purchase_catalog_role']='new_purchase_candidate' if r['personal_orderable'] else 'existing_component_only_or_confirmation'
 report={'checked_at':DATE,'targets':{'washers':20,'dryers':20,'towers':20},'selected_counts':{k:len(v) for k,v in chosen.items()},'existing_assets_included':True,'not_modeling_completion':True,'shape_count_pending_front_door_control_and_interface_comparison':True,'discovery_scope':'official category modelList and bestRankingProductList union; full category/latest completeness still needs pagination review','selected':chosen,'all_researched':results};(Q/'queue.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
 labels={'washers':'세탁기','dryers':'건조기','towers':'워시타워'};text='\n\n'.join('['+labels[k]+' '+str(len(items))+'개]\n'+'\n'.join(r['full_sales_code'] for r in items) for k,items in chosen.items());(Q/'MODEL-PLAN-60-KO.txt').write_text(text+'\n','utf8',newline='\n');print(text,flush=True)
if __name__=='__main__':main()
