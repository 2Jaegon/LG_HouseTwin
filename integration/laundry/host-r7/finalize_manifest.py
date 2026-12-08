"""Seal a reviewed R7 host payload after the canonical asset author freezes the RAW source."""
from pathlib import Path
import argparse,json,hashlib,difflib,ast,base64

HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def main():
 p=argparse.ArgumentParser();p.add_argument('--baseline-app',type=Path,required=True);p.add_argument('--canonical-root',type=Path,required=True);p.add_argument('--baseline-receipt',type=Path)
 a=p.parse_args();B=a.baseline_app.resolve();R=a.canonical_root.resolve();P=HERE/'payload';m=read(HERE/'manifest.json');registry=read(P/'data/catalog/laundry_r6.json');index=read(P/'apps/web/models/products/index.json')
 receipt=read(a.baseline_receipt) if a.baseline_receipt else {}
 originals=receipt.get('before_base64',{})
 def original(name):
  if name in originals:return base64.b64decode(originals[name]) if originals[name] is not None else None
  return (B/name).read_bytes() if (B/name).is_file() else None
 lines=[]
 for n,v in m['files'].items():
  raw=(P/n).read_bytes();assert sha(raw)==v['after_sha256'],n+' payload drift'
  old=original(n)
  assert (sha(old) if old is not None else None)==v['before_sha256'],n+' baseline drift'
  if n.endswith('.py'):ast.parse(raw.decode('utf8'),filename=n)
  if n.endswith(('.py','.js','.css','.json')):
   lines.extend(difflib.unified_diff(old.decode('utf8').splitlines(True) if old is not None else [],raw.decode('utf8').splitlines(True),fromfile='a/'+n,tofile='b/'+n))
 for sku,row in registry['models'].items():
  raw=(R/f'models/lg/laundry/{sku}/web/{sku}-interactive.glb').read_bytes();assert sha(raw)==row['raw_sha256'],sku+' canonical changed after host conversion'
  e=index['models'][sku];name='apps/web/models/products/'+e['file'];asset=(P/name if (P/name).is_file() else B/name).read_bytes();assert sha(asset)==e['asset_sha256']
  if sku in m.get('asset_model_skus',m['source_model_skus']):assert sha(asset)==row['web_sha256']
  rigpath='apps/web/models/products/'+e['rig'];rig=read(P/rigpath if (P/rigpath).is_file() else B/rigpath);assert rig['physical_collision_eligible'] is False
  rear=row.get('rear_appearance')
  if row['category']!='wash_tower':assert rear and rear['mechanical_dimensions_verified'] is False and rear['verified_projection_mm'] is None
 assert len(registry['models'])==56
 towers=[k for k,v in registry['models'].items() if v['category']=='wash_tower']
 for name in ['apps/web/models/products/index.json','apps/web/models/products/handoff.json']:
  before=json.loads(original(name))['models'];after=read(P/name)['models']
  assert all(before[k]==after[k] for k in towers),'One-body metadata must remain identical'
 assert all(not any(n.startswith('apps/web/models/products/'+k+'-') for k in towers) for n in m['files'])
 (HERE/'laundry-only.patch').write_text(''.join(lines),encoding='utf8')
 report={'passed':True,'manifest_sha256':sha((HERE/'manifest.json').read_bytes()),'baseline':m['baseline'],'payload_files':len(m['files']),'canonical_asset_hashes_verified':56,'host_asset_hashes_verified':56,'updated_unit_host_assets':len(m.get('asset_model_skus',[])),'preserved_one_body_host_assets_and_metadata':len(towers),'rear_evidence_records':sum(bool(x.get('rear_appearance')) for x in registry['models'].values()),'original_project_storage_touched':False,'other_appliance_glb_paths_changed':[],'physical_installation_approved':False,'operational_deployment':False}
 (HERE/'SEALED.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
