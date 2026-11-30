"""Select the existing b125 M876 sources; leave the handoff folder untouched."""
from pathlib import Path
import json,hashlib,shutil
r=Path(__file__).resolve().parents[2];h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130';sku='M876GBB582.AKOR';m=r/'models/lg/refrigerators'/sku
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
data=json.loads((h/'inventory/targets.json').read_text('utf-8'));rows=data if isinstance(data,list) else next(v for v in data.values() if isinstance(v,list));target=next(x for x in rows if x['sku']==sku)
for name in ['source/baseline','source/v2','web','metadata','references/gallery','references/manual','qa','integration']:(m/name).mkdir(parents=True,exist_ok=True)
inputs=[]
for rel in target['baseline_files']:
 src=h/rel;dest=m/'source/baseline'/src.name
 if dest.exists():assert sha(dest)==sha(src),'Existing baseline differs'
 else:shutil.copyfile(src,dest)
 inputs.append({'handoff_relative_path':rel,'repo_path':dest.relative_to(r).as_posix(),'bytes':src.stat().st_size,'sha256':sha(src)})
 if src.suffix in ('.blend','.f3d','.step'):
  work=m/'source/v2'/('M876GBB582-v2'+src.suffix)
  if not work.exists():shutil.copyfile(src,work)
for src in (h/'sources/pilot-images'/sku).glob('*.jpg'):shutil.copyfile(src,m/'references/gallery'/src.name)
ref=json.loads((h/'sources/products'/sku/'reference-index.json').read_text('utf-8'));dump(m/'references/reference-index.json',ref)
manual=[]
for doc in ref['documents']:
 if doc['kind']!='pdf':continue
 src=h/doc['file'];dest=m/'references/manual'/src.name;shutil.copyfile(src,dest);assert sha(dest)==doc['sha256'];manual.append({'path':dest.relative_to(m).as_posix(),'url':doc['url'],'sha256':sha(dest),'exact_support_linked':True})
for name in ['existing-metadata.json','release-record.json']:shutil.copyfile(h/'sources/products'/sku/name,m/'metadata'/name)
dump(m/'metadata/lineage.json',{'sku':sku,'baseline_revision':'continuation-b125-series02','inputs':inputs,'source_handoff_preserved':True,'working_copy_started':True,'baseline_is_closed_draft_only':True})
dump(m/'references/sources.json',{'sku':sku,'product_url':target['product_url'],'support_url':target['support_url'],'manual':manual,'gallery':[{'path':p.relative_to(m).as_posix(),'sha256':sha(p),'review_status':'pending_individual_review'} for p in sorted((m/'references/gallery').glob('*.jpg'))],'official_upper_maximum_deg':135,'upper_value_scope':'refrigerator compartment, exact official product specification','official_lower_maximum_deg':None,'official_magicspace_maximum_deg':None})
p=json.loads((r/'docs/modeling/progress.json').read_text('utf-8'));p['models'][sku]={'status':'baseline_intake_review_WIP','complete':False,'delivery_complete':False,'active_work':True,'closed_score':None,'open_score':None,'physical_accuracy_percent':None,'baseline_revision':'continuation-b125-series02','dimensions_mm':[914,1860,918],'installation_type':'freestanding','features':['four full hinged doors','left and right outer MagicSpace doors separate from full refrigerator doors','right outer KnockOn window','direct-water mini-cube and craft ice in lower freezer'],'last_completed_stage':'Selected existing b125 F3D/STEP/BLEND/GLB and official input references; source inspection pending','next_resume':'Inspect baseline meshes/CAD and official open/MagicSpace pictures; modify existing source, do not generate a replacement generic box','remaining':['baseline geometric and material review','closed exterior correction','open interior and nested door hierarchy','actual GLB export and independent r160 review','editable CAD/BLEND parity'],'lineage':'models/lg/refrigerators/M876GBB582.AKOR/metadata/lineage.json'};dump(r/'docs/modeling/progress.json',p)
print(json.dumps({'baseline_inputs':inputs,'manuals':manual},ensure_ascii=False))
