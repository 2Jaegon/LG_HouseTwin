"""Purchase availability is independent of physical compatibility and site verdicts."""
import copy
from datetime import datetime,timezone,timedelta
from urllib.parse import urlparse
STATES={'orderable':'주문 가능','sale_alert':'판매 알림','ready_for_sale':'판매예정 · 알림','information_only':'정보만 제공','discontinued':'단종','sold_out':'품절','needs_confirmation':'확인 필요'}
def korea_date():return datetime.now(timezone(timedelta(hours=9))).date().isoformat()
def safe_official_url(row):
    u=urlparse(row.get('official_url') or '')
    return u.scheme=='https' and u.netloc=='www.lge.co.kr' and u.path.startswith('/product/')
def current_record(row,as_of):
    r=copy.deepcopy(row);fresh=bool(r.get('checked_at')==as_of and r.get('source') and safe_official_url(r));r['fresh_for_demo']=fresh;r['effective_state']=r.get('state','needs_confirmation') if fresh else 'needs_confirmation';r['label']=STATES.get(r['effective_state'],'확인 필요');r['purchase_allowed']=bool(fresh and r['effective_state']=='orderable' and r.get('orderable') is True and r.get('full_sales_code'))
    return r
def commerce_context(skus,group,catalog,installation_result,as_of=None):
    as_of=as_of or korea_date();records=catalog.get('records',{});units=[current_record(records.get(s,{'sku':s,'full_sales_code':None,'state':'needs_confirmation','orderable':False,'checked_at':None,'source':None,'official_url':None}),as_of) for s in skus]
    offer=next((o for o in catalog.get('offers',{}).values() if set(skus)=={o['components']['lower'],o['components']['upper']}),None)
    sale=current_record(offer['set_sale'],as_of) if offer else None;kit=group.get('kit');kit_record=current_record(records.get(kit,{'sku':kit,'state':'needs_confirmation','orderable':False,'checked_at':None,'source':None,'official_url':None}),as_of) if kit else None
    matching=bool(offer and group.get('mode')=='stacked' and kit==offer['components']['kit']);set_allowed=bool(matching and offer.get('buy_button_permitted') and sale['purchase_allowed']);set_link=sale['official_url'] if set_allowed else None
    unit_links=[]
    if not set_allowed and not (offer and group.get('mode')=='stacked' and offer['purpose']=='set_purchase_demo'):
        unit_links=[{'sku':r['sku'],'full_sales_code':r['full_sales_code'],'url':r['official_url'],'label':'LG 공식몰에서 단품 보기','checked_at':r['checked_at']} for r in units if r['purchase_allowed']]
    items=[]
    if set_allowed:
        items=[{'kind':'set','sku':offer['sku'],'full_sales_code':sale['full_sales_code'],'quantity':1,'unit_price_krw':sale['price_krw'],'component_skus':[offer['components'][k] for k in ['lower','upper','kit']],'components_included_in_set_price':True,'component_prices_added':False,'price_source':sale['source'],'checked_at':sale['checked_at']}]
    elif group.get('mode') in ['standalone','one_body'] and len(units)==1 and units[0]['purchase_allowed']:
        r=units[0];items=[{'kind':'unit','sku':r['sku'],'full_sales_code':r['full_sales_code'],'quantity':1,'unit_price_krw':r.get('price_krw'),'price_source':r['source'],'checked_at':r['checked_at']}]
    total=sum(i['unit_price_krw']*i['quantity'] for i in items) if items and all(isinstance(i['unit_price_krw'],int) for i in items) else None
    physical=installation_result.get('compatibility',{}).get('status','needs_confirmation');site=installation_result.get('site',{});installation_label='설치 확인 필요' if site.get('status')=='unknown' else site.get('label','설치 확인 필요')
    if offer and offer['purpose']=='placement_validation' and group.get('mode')=='stacked':guidance='직렬 호환 확인 · 키트 조달 확인 필요' if physical=='confirmed' else '직렬 호환 확인 필요 · 키트 조달 확인 필요'
    elif set_allowed:guidance='공식몰 세트 주문 가능 · '+installation_label
    elif sale and not sale['fresh_for_demo']:guidance='공식몰 판매 상태 재확인 필요 · '+installation_label
    else:guidance='판매 상태와 설치 조건을 각각 확인해 주세요.'
    kit_status={'sku':kit,'standalone_sale':kit_record,'supply_context':'included_in_set' if set_allowed else 'standalone_kit_orderable' if kit_record and kit_record['purchase_allowed'] else 'needs_confirmation','included_with_offer_sku':offer['sku'] if set_allowed else None,'independent_stock_assumed':False}
    delivery=offer.get('delivery_snapshot') if set_allowed and offer else None
    if delivery and delivery.get('source',{}).get('checked_at')!=as_of:delivery=None
    return {'schema_version':1,'as_of_korea_date':as_of,'physical_compatibility':physical,'installation_status':site.get('status','unknown'),'installation_label':installation_label,'offer_sku':offer['sku'] if offer else None,'set_sale':sale,'unit_sales':units,'kit_procurement':kit_status,'set_purchase_link':set_link,'set_purchase_label':'LG 공식몰에서 세트 구매' if set_link else None,'unit_purchase_links':unit_links,'purchase_summary':{'items':items,'purchase_item_count':len(items),'total_krw':total,'currency':'KRW','component_prices_added':False,'quote':False},'components':offer['components'] if offer else None,'guidance':guidance,'delivery_snapshot':delivery,'no_real_purchase_performed':True}
