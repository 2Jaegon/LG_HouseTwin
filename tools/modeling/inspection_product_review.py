"""Refresh exact product identity/type without extrapolating a family hinge."""
from inspection_intake import R,read,write,sha
from priority_batch_20261202 import exact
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
