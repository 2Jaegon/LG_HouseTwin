from research import *
from ranking_queue import Parser
rank_source=fetch('https://www.lge.co.kr/best-ranking/todays?categoryId=CT50000107',OUT/'shared/references/dryer-ranking.html')
rows=[]
for name in ['washer-ranking','dryer-ranking']:
    p=Parser();p.feed((OUT/'shared/references'/(name+'.html')).read_text('utf8'));rows += [{'category_snapshot':name,**x} for x in p.rows]
dump(ROOT/'docs/laundry/ranking-observations.json',{'checked_at':DATE,'not_actual_sales':True,'rows':rows})
path=ROOT/'docs/laundry/candidates.json';data=json.loads(path.read_text('utf8'));known={r['full_sales_code'] for r in data['items']};extra=[]
for category in ['washer-ranking','dryer-ranking']:
    options=[r for r in rows if r['category_snapshot']==category and r['attributes']['data-sku'].startswith(('FX','FG') if category=='washer-ranking' else ('RD','RG')) and r['attributes']['data-sku'] not in known]
    for row in options[:4]:
        attrs=row['attributes'];full=attrs['data-sku'];sku=full.split('.')[0];url='https://www.lge.co.kr/product'+row['url']+'?modelId='+attrs['data-modelid']+'&pdpType=PURCHASE';dest=OUT/'shared/references/candidates'/(full+'.html')
        try:
            source=fetch(url,dest);stream=P.rsc(dest.read_text('utf8'));mi=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku and v.get('modelId')==attrs['data-modelid']),None);status=P.first(stream,'modelStatus',dict);buttons=P.first(stream,'buttonStatus',dict) or {};units=(P.first(stream,'initialSpecData',dict) or {}).get('units',[]);fields={i['name']:i['value'] for u in units if u.get('tabLabel')==sku for s in u.get('sections',[]) for i in s['items']};eligible=bool(mi and sku+'.'+mi['salesSuffixCode']==full and status and status['code']=='ACTIVE' and buttons.get('directPurchaseYn')=='Y' and buttons.get('obsBtnRule')=='enable' and buttons.get('buttonDisplayType') in ['PURCHASE','PURCHASE_CONSULT'] and 'B2C' in mi.get('partnerGrps',[]))
            extra.append({'sku':sku,'full_sales_code':full,'source':source,'release_month':fields.get('동일모델의 출시년월'),'official_rank':row.get('official_rank'),'rank_scope':'오늘의 베스트랭킹 / '+category+' / '+DATE+'; 실판매량 아님','sale_status':status,'button_evidence':buttons,'new_purchase_eligible':eligible,'model_ready':False,'unique_shape_status':'미검토; CAD 형상 수에 포함하지 않음'})
        except Exception as exc:extra.append({'sku':sku,'full_sales_code':full,'release_month':None,'official_rank':row.get('official_rank'),'source':{'url':url},'error':str(exc),'new_purchase_eligible':False,'model_ready':False})
for c in data['items']:
    rank=next((r for r in rows if r['attributes']['data-sku']==c['full_sales_code']),None)
    if rank:c['official_rank']=rank.get('official_rank');c['rank_scope']='오늘의 베스트랭킹 / '+rank['category_snapshot']+' / '+DATE+'; 실판매량 아님'
data['items']+=extra;data['items'].sort(key=lambda x:(x.get('release_month') or '',-(x.get('official_rank') or 999999)),reverse=True);data['scope']='초기 조합 단품 + 현재 공식 랭킹에서 읽은 후속 드럼 후보. 전체 공식몰 전수/최신순 완전성은 미확인. 출시년월 최신순, 같은 월 공식 랭킹 우선; 미확인 순위 null.';dump(path,data);print(json.dumps([{'sku':c['full_sales_code'],'release':c.get('release_month'),'rank':c.get('official_rank'),'eligible':c['new_purchase_eligible']} for c in data['items']],ensure_ascii=False))
