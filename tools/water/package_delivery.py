from pathlib import Path
import json,zipfile,hashlib
R=Path(__file__).resolve().parents[2];D=R/'docs/water';M=R/'models/lg/water-purifiers';OUT=Path('C:/Users/aicam/AppData/Local/Temp/HouseTwin-water-revision4-20261204.zip')
sources=[dict(sku=s,url='https://www.lge.co.kr/product/water-purifiers/'+s.lower(),checked_at='2026-12-04',sections=['스펙','구매','배송'],support_url='https://www.lge.co.kr/support/product-'+s,manual_body_reviewed=False) for s in ['WD522MC','WU523ACB','WU923ACB']]
sources.append(dict(sku='WU523ACB',url='https://gscs-b2c.lge.com/open/downloadFile?fileId=hjZTkCty6kmRULKanW9nA',support_date='2024-07-12',status='link_observed_download_timed_out'))
sources.append(dict(sku='WU923AS',url='https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide',sections=['빌트인 순서 1~4','가이드 영상','설치 비용표'],scope='reference_only',conflict='ceramic video prohibition vs table pricing'))

for item in sources:
 sku=item.get('sku');contract=M/str(sku)/'metadata/contract.json'
 if contract.is_file():
  m=json.loads(contract.read_text('utf8'));item['manual_sections_reviewed']=m.get('manual',{});item['manual_body_reviewed']='partial'
(D/'sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),'utf8')
for rec in json.loads((R/'integration/water/base-files.json').read_text('utf8')):
 assert hashlib.sha256((R.parent/'housetwin-redesign/dist'/rec['path']).read_bytes()).hexdigest()==rec['base_sha256'],'base changed during work'
required=['.f3d','.step','.blend','.glb']
for sku in ['WD522MC','WU523ACB','WU923ACB']:
 for ext in required:
  p=M/sku/('web' if ext=='.glb' else 'source')/(sku+ext);assert p.is_file() and p.stat().st_size>100
files=[]
for folder in ['tools/water','docs/water','models/lg/water-purifiers','integration/water']:
 for p in (R/folder).rglob('*'):
  if not p.is_file() or '__pycache__' in p.parts or p.suffix in ['.blend1','.pyc']:continue
  # Ship only target model-index delta; never ship the whole existing catalogue.
  if p.relative_to(R).as_posix()=='integration/water/overlay/dist/models/products/index.json':continue
  files.append(p)
manifest=dict(status='INCOMPLETE_DEVELOPMENT_CHECKPOINT',appearance_over_90=False,browser_ui_verified=False,operational_deployment=False,files=[dict(path=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files])
OUT.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,p.relative_to(R).as_posix())
 z.writestr('MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2));z.write(D/'README-KO.md','START-HERE.md')
with zipfile.ZipFile(OUT) as z:assert z.testzip() is None
(D/'delivery.json').write_text(json.dumps(dict(path=str(OUT),bytes=OUT.stat().st_size,sha256=hashlib.sha256(OUT.read_bytes()).hexdigest(),status=manifest['status']),indent=2),'utf8')
print(str(OUT));print(OUT.stat().st_size)
