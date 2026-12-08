"""Verify the installed delta without deleting the old 36 cache-compatible laundry assets."""
from pathlib import Path
import argparse,base64,hashlib,json

def main():
 p=argparse.ArgumentParser();p.add_argument('--target',required=True,type=Path);p.add_argument('--baseline-receipt',required=True,type=Path);a=p.parse_args()
 root=a.target.resolve();here=Path(__file__).resolve().parent;m=json.loads((here/'manifest.json').read_text(encoding='utf8'));r=json.loads(a.baseline_receipt.read_text(encoding='utf8'))
 def original(name):return base64.b64decode(r['before_base64'][name])
 def before(name):return json.loads(original(name))
 def current(name):return json.loads((root/name).read_text(encoding='utf8'))
 sku_set=set(m['asset_model_skus']);index_name='apps/web/models/products/index.json';index=current(index_name);old_index=before(index_name)
 unchanged={sku for sku in old_index['models'] if sku not in sku_set}
 for name in [index_name,'apps/web/models/products/handoff.json']:
  old=before(name)['models'];new=current(name)['models'];assert set(old)==set(new)
  assert all(old[sku]==new[sku] for sku in unchanged),name+' unrelated record changed'
 models=root/'apps/web/models/products';used={row['file'] for row in index['models'].values()}
 used|={row['file'] for row in current('apps/web/models/products/companions.json')['models'].values()}
 retired={old_index['models'][sku]['file'] for sku in sku_set}-used
 extras={f.name for f in models.glob('*.glb')}-used
 assert extras==retired,{'unexpected_orphans':sorted(extras-retired),'missing_retired':sorted(retired-extras)}
 for sku in sku_set:
  row=old_index['models'][sku];path=models/row['file'];assert path.is_file()
  assert hashlib.sha256(path.read_bytes()).hexdigest()==row['asset_sha256'],sku+' original GLB changed'
  assert hashlib.sha256((models/index['models'][sku]['file']).read_bytes()).hexdigest()==index['models'][sku]['asset_sha256']
 old_reg=before('data/catalog/laundry_r6.json')['models'];new_reg=current('data/catalog/laundry_r6.json')['models'];towers={sku for sku,row in old_reg.items() if row['category']=='wash_tower'}
 assert all(old_reg[sku]==new_reg[sku] for sku in towers)
 print(json.dumps({'passed':True,'unrelated_model_records_preserved':len(unchanged),'tower_registry_records_preserved':len(towers),'old_laundry_glbs_preserved_for_existing_urls':len(retired),'new_rear_glbs_verified':len(sku_set),'unexplained_extra_glbs':0},ensure_ascii=False))
if __name__=='__main__':main()
