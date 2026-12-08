"""Freeze the fourteen own-source handoffs and collect exact-model image evidence."""
from pathlib import Path
import json,hashlib,shutil
from PIL import Image,ImageOps,ImageDraw
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v4';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
D.mkdir(parents=True,exist_ok=True);assert not (D/'before-registry.json').exists(),'Preserve earlier intake'
registry=read(R/'docs/modeling/installation-20261204/registry.json');skus=read(R/'docs/modeling/motion-self-collision-20261208/geometry-v3/handoff.json')['configured_full_extension_blocked_models'];assert len(skus)==14
shutil.copyfile(R/'docs/modeling/installation-20261204/registry.json',D/'before-registry.json');shutil.copyfile(R/'docs/modeling/motion-self-collision-20261208/audit.json',D/'before-audit.json')
rows=[]
for sku in skus:
 c=next(x for x in registry['models'] if x['sku']==sku);m=R/c['model_path'];before=D/'before'/sku;before.mkdir(parents=True,exist_ok=True);contract=read(m/'metadata/inspection-contract.json');assert sha(m/c['asset'])==c['asset_sha256'];src=m/contract['editable_sources']['BLEND'];assert src.is_file()
 for p in (m/'metadata').glob('*.json'):shutil.copyfile(p,before/p.name)
 sources=read(m/'references/sources.json');gallery=sorted((m/'references/gallery').glob('*.jpg'));sheet=Image.new('RGB',(1000,((len(gallery)+3)//4)*290),'white');draw=ImageDraw.Draw(sheet)
 for i,p in enumerate(gallery):
  im=ImageOps.contain(Image.open(p).convert('RGB'),(244,260));x=i%4*250;y=i//4*290;sheet.paste(im,(x+(250-im.width)//2,y+25));draw.text((x+4,y+5),p.name,fill='black')
 sheet.save(D/(sku+'-gallery.jpg'),quality=92)
 rows.append(dict(sku=sku,model=c['model'],model_path=c['model_path'],previous_registry=c,previous_source=src.relative_to(R).as_posix(),previous_source_sha256=sha(src),previous_motion_sha256=sha(m/'metadata/parts-motion.json'),previous_controller_sha256=sha(R/c['controller']),official_sources=sources,exact_gallery=[dict(file=p.relative_to(R).as_posix(),sha256=sha(p))for p in gallery],review_status='contact sheet prepared; visual review recorded separately',physical_kinematics='needs_verification'))
(D/'intake.json').write_text(json.dumps(dict(revision='remaining14-photo-motion-20261208',models=rows,source_scope='Each own latest source continued; per-SKU original binary identities frozen; no G646 kinematics copied into other families.'),ensure_ascii=False,indent=2)+'\n','utf8');print('OWN_SOURCE_INTAKE',len(rows))
