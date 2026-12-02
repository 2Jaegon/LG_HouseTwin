"""Refresh exact product identity/type without extrapolating a family hinge."""
from inspection_intake import R,read,write,sha
import urllib.request,json,re,hashlib
def exact(model):
 url='https://www.lge.co.kr/product/refrigerators/'+model.lower()
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as response:raw=response.read()
 chunks=[json.loads(x) for x in re.findall(r'self\.__next_f\.push\((.*?)\)</script>',raw.decode('utf8'),re.S)];text=''.join(c[1] for c in chunks if len(c)>1 and isinstance(c[1],str));decoder=json.JSONDecoder()
 def obj(marker):
  i=text.index(marker);return decoder.raw_decode(text[text.rfind('{',0,i):])[0]
 unit=obj('"tabLabel":"'+model+'"');identity=obj('"salesModelCode":"'+model+'"');assert unit['tabLabel']==identity['salesModelCode']==model
 return dict(model=model,sku=model+'.'+identity['salesSuffixCode'],identity={k:identity[k] for k in ['modelId','modelName','salesModelCode','salesSuffixCode']},product_url=url,accessed='2026-12-02',product_html_sha256=hashlib.sha256(raw).hexdigest(),fields=[dict(section=s['title'],label=x['name'],value=x['value']) for s in unit['sections'] for x in s['items']])

import concurrent.futures
def one(item):
 sku=item['sku'];m=R/'models/lg/refrigerators'/sku
 try:
  q=exact(item['model']);assert q['sku']==sku,(q['sku'],sku)
  field=next((x['value'] for x in q['fields'] if x['label']=='설치타입'),None)
  typ='fit_max' if field and 'Fit' in field else 'built_in_type' if field and '빌트인' in field else 'freestanding' if field and ('프리스탠딩' in field or '프리' in field) else 'unknown'
  q.update(full_SKU_identity_verified=True,product_type=typ,official_type_label=field,review_scope='exact identity, installation-type and existing WHD/angle fields; previously accepted gallery/layout retained',retrieval_date='2026-12-02')
  write(m/'references/inspection-v1/official-product.json',q)
  print(sku,field,typ,flush=True);return sku,typ,None
 except Exception as e:
  write(m/'references/inspection-v1/official-product.json',dict(sku=sku,status='not confirmed in this retrieval',error=str(e),product_type='unknown',retrieval_date='2026-12-02',existing_references_preserved=True));print('UNCONFIRMED',sku,str(e),flush=True);return sku,'unknown',str(e)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,read(R/'docs/modeling/inspection-models.json')['models']))
 write(R/'docs/modeling/inspection-product-review.json',dict(exact_identity_type_review=rows,no_hinge_path_inferred_from_type=True))
