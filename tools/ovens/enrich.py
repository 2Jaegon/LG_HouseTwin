from research import *
def main():
 rows=[]
 for sku in ORDER:
  p=M/sku/'metadata/contract.json';m=json.loads(p.read_text('utf8'));raw=M/sku/'references/product.html';status=None
  if raw.exists():
   stream=P.rsc(raw.read_text('utf8'));identity=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku),None)
   wrapper=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and isinstance(v.get('modelInfo'),dict) and v['modelInfo'].get('salesModelCode')==sku),None)
   if wrapper:status=wrapper.get('modelStatus')
  m['official_mall_sale_status']=status;m['current_consumer_purchase_verified']=bool(status and status.get('code')=='ACTIVE')
  if status and status.get('code')=='NOT_FOR_SALE':m['channel']='LG consumer product information only; current official-mall purchase unavailable'
  if sku=='MZ3217BGS':
   dest=M/sku/'references/support.html'
   try:
    src=get('https://www.lge.co.kr/support/product-'+sku,dest);codes=re.findall(sku+r'[.][A-Z0-9]{3,15}',dest.read_text('utf8'));m['full_model_code']['value']=next(iter(codes),None);m['full_model_code']['source']=src['url']
   except Exception as e:m['full_model_code']['reason']=str(e)
  dump(p,m);rows.append({'sku':sku,'release':m['release_month']['value'],'channel':m['channel'],'official_mall_sale_status':status,'full_code':m['full_model_code']['value']})
 dump(D/'identity-and-channels.json',rows);print(json.dumps(rows,ensure_ascii=False))
if __name__=='__main__':main()
