from pathlib import Path
import json,hashlib,struct,shutil
from PIL import Image,ImageDraw
R=Path(__file__).resolve().parents[2];D=R/'docs/water/evaluated-30';M=R/'models/lg/water-purifiers'
def read(p):return json.loads(p.read_text('utf8'))
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=read(D/'results.json');assert len(rows)==30 and len({r['sku'] for r in rows})==30
index=read(R/'integration/water/index-delta.json');cat=read(R/'integration/water/catalog-delta.json');contracts={}
review=read(R/'docs/water/WD523VCT-review/appearance-review.json')
for item in review['items']:
 if item['item'] in ['base_details','seams']:item.update(grade=.5,points=2.5,reason='Added native cover boundaries and feet from official photographs. Size, shape and manufacturing joints remain approximate; not full agreement.')
review.update(score=sum(x['points'] or 0 for x in review['items']),previous_score=57.5,previous_evidence='../WD523VCT-review/appearance-review.json',glb_sha256=sha(M/'WD523VCT/web/WD523VCT.glb'),before_image='../WD523VCT-review/threequarter-after.png',before_after_camera_identical=True)
review['comparison_views']=[dict(view=v,official='../WD523VCT-review/'+v+'-official.png',render=v+'.png',official_sha256=sha(R/'docs/water/WD523VCT-review'/(v+'-official.png')),render_sha256=sha(R/'docs/water/WD523VCT-case-review'/(v+'.png'))) for v in ['front','side','threequarter']]
write(R/'docs/water/WD523VCT-case-review/appearance-review.json',review)
inventory=[]
for row in rows:
 s=row['sku'];F=M/s;G=F/'web'/f'{s}.glb';assert sha(G)==row['glb_sha256'];c=read(F/'metadata/contract.json');raw=G.read_bytes();gltf=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]]);nodes=[n['name'] for n in gltf['nodes'] if n.get('name')]
 if c.get('appearance',{}).get('score') is not None and c['asset'].get('glb_sha256')!=row['glb_sha256']:
  c['appearance_history']=c.get('appearance_history',[])+[dict(**c['appearance'],glb_sha256=c['asset']['glb_sha256'])]
  c['appearance']=dict(score=None,status='reexported_visual_review_pending')
 if s=='WD523VCT':c['appearance']=dict(score=review['score'],denominator=100,status='below_threshold_incomplete_evidence',evidence='docs/water/WD523VCT-case-review/appearance-review.json',unreviewed_points=5)
 c['asset'].update(glb_sha256=row['glb_sha256'],evaluated_modifiers_exported=True,roundtrip_evidence=f'docs/water/evaluated-30/{s}/result.json');write(F/'metadata/contract.json',c);contracts[s]=c
 pm=read(F/'metadata/parts-motion.json');pm.update(node_names=nodes,glb_sha256=row['glb_sha256']);write(F/'metadata/parts-motion.json',pm)
 write(R/'integration/water/catalog/water-purifiers'/f'{s}.json',c);index['models'][s].update(parts=nodes,glb_sha256=row['glb_sha256'],appearance_verified=False)
 for dest in (R/'integration/water/overlay').rglob(s+'.glb'):shutil.copy2(G,dest)
 assert all((D/s/(v+'.png')).exists() for v in ['front','side','threequarter'])
 inventory.append(dict(sku=s,placement=c['placement'],glb_repaired=row['glb_changed'],source_evaluated_mesh_match=True,pivots_preserved=True,appearance_score=c['appearance']['score'],appearance_pass=False,installation_full_verified=False,actual_editor_pass=False,remaining=['Exact-SKU official multiview comparison and >90 acceptance','Unpublished connection/service geometry and confirmed site routes','Actual development editor HTTP connection and captured UI regression'],glb_sha256=row['glb_sha256']))
cat['products']=[contracts[x['sku']] for x in cat['products']];write(R/'integration/water/catalog-delta.json',cat);write(R/'integration/water/index-delta.json',index)
write(D/'inventory.json',dict(denominator=30,glb_repaired=sum(r['glb_changed'] for r in rows),source_evaluated_mesh_match=30,appearance_pass=0,installation_full_verified=0,actual_editor_pass=0,products=inventory))
sheet=Image.new('RGB',(1500,6*240),'white');draw=ImageDraw.Draw(sheet)
for i,row in enumerate(rows):
 im=Image.open(D/row['sku']/'threequarter.png').convert('RGB');im.thumbnail((280,210));x=(i%5)*300;y=(i//5)*240;sheet.paste(im,(x,y));draw.text((x+10,y+215),row['sku'],fill='black')
sheet.save(D/'30-final-glb-contact-sheet.jpg',quality=90)
lines=['# Purifier 30 evaluated GLB checkpoint','', '| SKU | GLB repair | Source mesh match | Appearance score | Appearance pass | Install full | Editor |','|---|---|---|---|---|---|---|']
for r in inventory:lines.append(f"| {r['sku']} | {r['glb_repaired']} | yes | {r['appearance_score']} | no | unverified | blocked |")
lines += ['','Base commit 36e9b0ea. WD523VCT actual Fusion case cover and feet refinement; F3D/STEP reopened, Blender/GLB regenerated. Existing source modifiers exported for every applicable SKU; no speculative geometry shared across colors.','All 30 remain below final acceptance: a file/mesh test is not visual certification or physical installation approval. Same-PC HTTP connect blocked by WinError 10013; prior browser policy block preserved without retry or bypass.','Next: official multiview comparison per SKU; missing exact installation connection/pivot/service geometry; actual editor access. Do not invent missing values or mark untested acceptance complete.']
(D/'PROGRESS.md').write_text('\n'.join(lines),'utf8');print('Reconciled 30 current hashes, metadata, catalog and evidence')
