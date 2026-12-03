"""Preserve earlier exact-SKU reconstruction sources, and acquire exact support PDFs."""
from intake import *
import shutil,subprocess
H=R.parent/'LG-Official-Appliances-20261122'

def choose(sku,allpaths):
 ps=[p for p in allpaths if p.name==sku+'.json' and p.parent.name=='metadata' and 'handoffs' in p.parts and not any(x in str(p) for x in ['485SKU','developer-handoff'])]
 def score(p):
  a=re.findall(r'(?:batch|\-b)(\d+)',str(p));return(max(map(int,a)) if a else -1,-len(str(p)))
 ps.sort(key=score,reverse=True)
 for p in ps:
  family=p.parent.parent
  fs={ext:next(iter(family.rglob('*'+ext)),None) for ext in ['.f3d','.step','.blend','.glb']}
  if all(fs.values()):return p,fs
 donor={'Z490MPSF11.AKOR':'Z495GBB271.AKOR','Z403MEEF53.AKOR':'Z495GBB271.AKOR'}.get(sku)
 if donor:return choose(donor,allpaths)
 raise RuntimeError('No preserved exact-SKU originals: '+sku)

def acquire(q,allpaths):
 m=R/'models/lg/kimchi-refrigerators'/q['sku'];meta,files=choose(q['sku'],allpaths);inputs=[]
 for ext,p in files.items():
  dest=m/'source/baseline'/p.name;dest.parent.mkdir(exist_ok=True,parents=True)
  if dest.exists():assert sha(dest)==sha(p)
  else:shutil.copyfile(p,dest)
  inputs.append(dict(source_original=str(p),working_copy=dest.relative_to(m).as_posix(),sha256=sha(p),bytes=p.stat().st_size))
 shutil.copyfile(meta,m/'references/prior-metadata.json')
 exact_original=meta.stem==q['sku']
 write(m/'metadata/lineage.json',dict(sku=q['sku'],inputs=inputs,prior_metadata_original=str(meta),prior_metadata_sku=meta.stem,own_exact_SKU_baseline=exact_original,originals_preserved=True,scope='Existing reconstructed family master; not factory CAD. '+('Prior exact-SKU source continued.' if exact_original else 'Exact-SKU CAD absent. Existing Z495 reconstruction is an editable donor ONLY: adapt dimensions, split heights, liners and parts using target exact photos/specs; no manufacturer family identity claimed.')))
 support_url='https://www.lge.co.kr/support/product-'+q['model'];p=T/(q['model']+'-support.html')
 if not p.exists():get(support_url,p)
 html=p.read_text('utf8');assert q['model'] in html
 links=re.findall(r'<a[^>]+href="([^"]+)"[^>]+data-type="PDF"',html)
 assert links,q['model']
 docs=[]
 for i,u in enumerate(dict.fromkeys(links)):
  out=m/'references/manual'/f'manual-{i+1}.pdf';info=get(u,out) if not out.exists() else dict(url=u,sha256=sha(out),bytes=out.stat().st_size)
  assert out.read_bytes().startswith(b'%PDF')
  docs.append(dict(info,path=out.relative_to(m).as_posix(),linked_from_exact_support=True,review_status='downloaded_not_read',support_url=support_url,support_html_sha256=sha(p)))
 sources=read(m/'references/sources.json');sources.update(support_url=support_url,documents=docs,manual_review_status='downloaded_not_read');write(m/'references/sources.json',sources)
 return dict(sku=q['sku'],source_files=len(inputs),manuals=len(docs),prior=meta.relative_to(H).as_posix())

if __name__=='__main__':
 paths=[H/x for x in subprocess.check_output(['rg','--files',str(H),'-g','*.json'],text=True,encoding='utf8').splitlines()]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  rows=list(pool.map(lambda q:acquire(q,paths),read(D/'selection.json')['models']))
 write(D/'original-intake.json',dict(models=rows,source_library_preserved=True));print(json.dumps(rows,ensure_ascii=False,indent=2))
